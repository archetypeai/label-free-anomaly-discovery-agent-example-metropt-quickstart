#!/usr/bin/env python3
"""Stage 2b (optional): set od's contamination for a review budget, pin it in the agent, check it.

    python run/operating_point.py --episodes-per-week 1
    python run/operating_point.py --contamination 0.02    # a share you chose yourself

od has no normal period to set a false-alarm rate on, but a person reviewing its episodes
has only so much time. Say it as episodes a week. od exposes no threshold; what it exposes
is `contamination`, the share of each file's windows it labels anomaly ("auto", the
default, is LOF's fixed score bar of 1.5). A share fits a detector that is fitted anew on
every file: "the top 1.3% of each file's hours", whatever its scores look like.
1. Choose: on A, B and C, already scored by Stage 2, raise the share in steps of 0.1% and
   stop at the first that would give more episodes a week than the budget; the one before
   it is the share. od's scores don't depend on it, so no new run is needed.
2. Pin: a copy of od with that contamination (the platform's labels follow it), a package
   and a batch deployment, in Stage 2's project.
3. Check: one session on D, the next three weeks (common.NEXT), never scored before. Its
   episodes, from the agent's own labels, against the budget: held or NOT held.

A share holds the windows labelled to a fixed fraction, not the episodes: they can merge or
split, so step 3 is what says whether the budget carries over. No label or report is read.
Ids go to out/operating_point_state.json (run/cleanup.py --state removes them). Writes
eval_out/operating_point/od-metropt_D.csv and operating_point.json.
"""
from __future__ import annotations

import argparse
import datetime
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import od_api  # noqa: E402
from archetypeai import ApiError  # noqa: E402
from common import EVAL_OUT, FILES, NEXT, OUT, epoch, output_file, prepared_file, read_json, rel, write_json  # noqa: E402
from run.discover import BLUEPRINT_KEY, VALUES, check, log, setup  # noqa: E402
from run.review import episodes  # noqa: E402

STATE = OUT / "operating_point_state.json"
DIR = EVAL_OUT / "operating_point"
WEEK_S = 7 * 86400


def weeks(lo: str, hi: str) -> float:
    return (epoch(hi) - epoch(lo)) / WEEK_S


def bar(o: pd.DataFrame, c: float | str) -> float:
    """The score od labels above at contamination c: LOF's 1.5 for "auto", else the file's (1 - c) quantile."""
    if c == "auto":
        return 1.5
    return float(np.percentile(o.anomaly_score.dropna().to_numpy(dtype=float), 100 * (1 - c)))


def count(o: pd.DataFrame, c: float | str) -> int:
    """Episodes a person would review if od labelled at c: windows over its bar, merged when back to back."""
    lab = np.where(o.anomaly_score.to_numpy(dtype=float) > bar(o, c), "anomaly", "normal")
    return len(episodes(o.assign(predicted_label=lab)))


def choose(outs: dict[str, pd.DataFrame], budget: float, span: float) -> tuple[float, tuple]:
    """The largest share, stepping up, before the first that gives more than budget a week."""
    chosen, breach = None, None
    for c in np.round(np.arange(0.001, 0.5, 0.001), 3):
        n = sum(count(o, float(c)) for o in outs.values())
        if n / span > budget:
            breach = (float(c), n)
            break
        chosen = float(c)
    if chosen is None:
        raise SystemExit(f"even 0.1% of each file gives more than {budget:g} episodes a week")
    return chosen, breach


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--episodes-per-week", type=float, metavar="N", help="the review budget")
    g.add_argument("--contamination", type=float, help="pin this share instead of choosing one")
    args = ap.parse_args()

    outs = {}
    for name in FILES:
        p = output_file(name)
        if not p.exists():
            raise SystemExit(f"{rel(p)} missing: run run/discover.py")
        outs[name] = pd.read_csv(p)
    span = sum(weeks(*FILES[n]) for n in FILES)
    if args.contamination is not None:
        c, budget = args.contamination, None
        n = sum(count(o, c) for o in outs.values())
        print(f"contamination {c:g}: {n} episodes in A, B and C ({n / span:.2f} a week)")
    else:
        budget = args.episodes_per_week
        c, breach = choose(outs, budget, span)
        n = sum(count(o, c) for o in outs.values())
        print(f"budget {budget:g} a week over {span:.1f} weeks of A, B and C: at most {budget * span:.1f} episodes")
        print(f"  contamination {c:g} (the top {c:.1%} of each file's hours): {n} episodes ({n / span:.2f} a week)"
              + (f"; {breach[0]:g} would give {breach[1]}" if breach else ""))
    print("  per file: " + ", ".join(f"{k} {count(o, c)} episodes over {bar(o, c):.2f}" for k, o in outs.items()))
    print(f"  od's default (auto, over 1.5): {sum(count(o, 'auto') for o in outs.values())} episodes")

    st = read_json(STATE) if STATE.exists() else {}
    if st.get("contamination") not in (None, c):
        raise SystemExit(f"{rel(STATE)} pins contamination {st['contamination']}: run run/cleanup.py --state "
                         f"{rel(STATE)} --yes and move it aside to pin {c:g}")
    st["contamination"], st["budget"] = c, budget
    key = f"{BLUEPRINT_KEY}-c{c:g}".replace(".", "p")
    setup(st, key=key, values={**VALUES, "contamination": c}, state=STATE)

    name = next(iter(NEXT))
    src, out = prepared_file(name), DIR / f"od-metropt_{name}.csv"
    if not src.exists():
        raise SystemExit(f"{rel(src)} missing: run prep/prepare.py")
    if not (out.exists() and not check(out, src)):
        run = st.get("run", {})
        if "session" not in run or run.get("status") in {*od_api.TERMINAL_BAD, "incomplete"}:
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            fid = od_api.upload(src, f"od-metropt-qs-{src.stem}-{stamp}.csv")
            ses = od_api.agents().sessions.create(st["deployment"], source=[fid])["id"]
            st["run"] = run = {"file_id": fid, "session": ses, "started": stamp}
            write_json(STATE, st)
            log(f"{name}: uploaded {fid}, session {ses}")
        t0 = time.time()
        od_api.wait(od_api.agents().sessions.get, run["session"], {"completed"}, every_s=10, timeout_s=3600,
                    label=f"{name}: session {run['session']}")
        DIR.mkdir(parents=True, exist_ok=True)
        for _ in range(40):                      # a completed session can still be writing its output
            out.write_bytes(od_api.download_result(run["session"]))
            if not check(out, src):
                break
            time.sleep(15)
        else:
            run["status"] = "incomplete"
            write_json(STATE, st)
            raise SystemExit(f"{name}: output incomplete after 10 min: {check(out, src)}; rerun to retry")
        run["status"] = "completed"
        write_json(STATE, st)
        log(f"{name}: {time.time() - t0:.0f} s -> {rel(out)}")

    o = pd.read_csv(out)
    flagged = o.predicted_label.eq("anomaly")
    t = bar(o, c)
    disagree = int((flagged != (o.anomaly_score > t)).sum())
    eps = sorted(episodes(o), key=lambda e: -o.anomaly_score[e].max())
    w = weeks(*NEXT[name])
    print(f"\n{name}: {NEXT[name][0]} to {NEXT[name][1]}, never scored before; contamination {c:g} "
          f"puts its bar at {t:.2f}")
    print(f"  {int(flagged.sum())} windows labelled anomaly in {len(eps)} episodes, {len(eps) / w:.2f} a week; "
          f"labels disagreeing with score > {t:.3f}: {disagree}")
    print(f"  at od's default (auto, over 1.5) the same scores give {count(o, 'auto')} episodes")
    held = None if budget is None else len(eps) / w <= budget
    if budget is not None:
        print(f"budget: {len(eps)} episode(s) in {w:.1f} weeks = {len(eps) / w:.2f} a week, against {budget:g} "
              f"set on A, B and C: " + ("held" if held else "NOT held: set it on more weeks, or lower the budget"))
    when = lambda ts: pd.Timestamp(ts, unit="s").strftime("%a %b %d %H:%M")  # noqa: E731
    rows = [dict(rank=k, start=when(o.start_timestamp[e[0]]), end=when(o.finish_timestamp[e[-1]]),
                 start_epoch=int(o.start_timestamp[e[0]]), end_epoch=int(o.finish_timestamp[e[-1]]),
                 hours=len(e), peak=round(float(o.anomaly_score[e].max()), 3)) for k, e in enumerate(eps, 1)]
    for r in rows:
        print(f"  {r['rank']}. {r['start']} -> {r['end']}  {r['hours']:2d} h  peak {r['peak']:.2f}")
    write_json(DIR / "operating_point.json", {"budget": budget, "contamination": c, "bar": round(t, 3), "file": name,
                                              "weeks": round(w, 2), "episodes": rows, "held": held,
                                              "labels_disagreeing": disagree, "blueprint": key})
    print(f"wrote {rel(DIR / 'operating_point.json')}; Stage 4 grades D's episodes against the reports")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as e:
        raise SystemExit(f"the platform refused: {e}")
