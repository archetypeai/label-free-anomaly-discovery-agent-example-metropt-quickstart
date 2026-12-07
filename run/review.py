#!/usr/bin/env python3
"""Stage 3: Review. What a person would read: the unusual episodes, and what they look like.

Not part of the Label-Free Anomaly Discovery Agent: this example's own post-processing of
its output (Stage 2), run locally. The agent's output is the score and label per window.

    python run/review.py
    python run/review.py --top 5
    python run/review.py --episodes-per-week 1     # a review budget: what a person can look at
    python run/review.py --sensor-attribution      # the run of discover.py --sensor-attribution, with od's split

No label or report is read. For each file:
1. Episodes: od's flagged windows (score over its 1.5), merged when back to back, ranked by
   their highest score.
   With --episodes-per-week, the list is cut to what that budget allows over the
   file's span (rounded down): the top-ranked episodes, as many as there is time to
   review. od's labels don't change; the budget only decides which flags a person reads.
3. What each episode looks like, from the input itself: for every channel, how far the
   episode's typical level (mean) and spread (std) sit from the file's usual hour, as a
   robust z (median and interquartile range over the file's valid hours), and how much of
   the time the compressor runs (Motor_current over 1 A) and runs under load (over 5.5 A;
   per the dataset: ~0 A off, ~4 A running offloaded, ~7 A under load). This is a description of
   the data, not od's reasoning: od does not say which sensors drove a score.
4. With --sensor-attribution (on the output of discover.py --sensor-attribution): which sensors od itself
   says drove the episode. Its `sensor_score_<channel>` columns split each window's score
   above 1 by sensor; summed over the episode, each channel's share of that excess is shown,
   and whether its top channel is the one the description above puts first.
Writes eval_out/review/review.md and review.json (eval_out/review_attr/ with --sensor-attribution).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import CHANNELS, EVAL_OUT, FILES, STEP_S, WINDOW, epoch, output_file, prepared_file, rel, write_json  # noqa: E402

MOTOR_ON_A = 1.0          # Motor_current above 1 A: the compressor is running
MOTOR_LOAD_A = 5.5        # above 5.5 A: running under load (~7 A), not offloaded (~4 A)
SHOW = 3                  # features shown per episode


def window_features(name: str, o: pd.DataFrame) -> pd.DataFrame:
    """Per output window: each channel's mean and std, and the motor's duty, from the input."""
    d = pd.read_csv(prepared_file(name))
    rows = []
    for i in range(len(o)):
        w = d.iloc[i * WINDOW:(i + 1) * WINDOW]
        f = {f"{c} level": w[c].mean() for c in CHANNELS} | {f"{c} spread": w[c].std() for c in CHANNELS}
        f["motor on"] = (w.Motor_current > MOTOR_ON_A).mean()
        f["under load"] = (w.Motor_current > MOTOR_LOAD_A).mean()
        rows.append(f)
    return pd.DataFrame(rows)


def episodes(o: pd.DataFrame) -> list[list[int]]:
    """Flagged windows, merged when one ends where the next begins (no gap between)."""
    out, cur = [], []
    for i in np.flatnonzero((o.predicted_label == "anomaly").to_numpy()):
        if cur and o.start_timestamp[i] - o.finish_timestamp[cur[-1]] > STEP_S:
            out.append(cur)
            cur = []
        cur.append(int(i))
    return out + ([cur] if cur else [])


def when(ts: float) -> str:
    return pd.Timestamp(ts, unit="s").strftime("%a %b %d %H:%M")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--top", type=int, default=5, help="episodes shown per file")
    ap.add_argument("--episodes-per-week", type=float, metavar="N",
                    help="a review budget: keep the N-a-week top-ranked episodes (replaces --top)")
    ap.add_argument("--sensor-attribution", action="store_true",
                    help="read discover.py --sensor-attribution's output and show od's per-sensor split")
    args = ap.parse_args()
    stage, out = ("discover_attr", EVAL_OUT / "review_attr") if args.sensor_attribution else ("discover", EVAL_OUT / "review")
    agree = []
    md, js = ["# Review: unusual episodes found by the Label-Free Anomaly Discovery Agent", ""], {}
    for name in FILES:
        p = output_file(name, stage)
        if not p.exists():
            raise SystemExit(f"{rel(p)} missing: run run/discover.py" + (" --sensor-attribution" if args.sensor_attribution else ""))
        o = pd.read_csv(p)
        valid = ~o.invalid.astype(str).str.lower().eq("true")
        feats = window_features(name, o)
        base = feats[valid]
        med, iqr = base.median(), (base.quantile(.75) - base.quantile(.25)).replace(0, np.nan)
        eps = sorted(episodes(o), key=lambda e: -o.anomaly_score[e].max())
        hours = len(o) * WINDOW * STEP_S / 3600
        keep, budget = args.top, ""
        if args.episodes_per_week is not None:
            weeks = (epoch(FILES[name][1]) - epoch(FILES[name][0])) / (7 * 86400)
            keep = int(args.episodes_per_week * weeks)
            budget = (f" Review budget {args.episodes_per_week:g} a week over {weeks:.1f} weeks: "
                      + (f"the top {keep} of {len(eps)} episodes, the last kept peaking at "
                         f"{o.anomaly_score[eps[keep - 1]].max():.2f}." if 0 < keep < len(eps) else
                         "no episode fits it." if keep == 0 else
                         f"all {len(eps)} episodes fit it."))
        head = (f"## File {name}: {FILES[name][0]} to {FILES[name][1]}\n\n{int(valid.sum())} hours scored; "
                f"{int((o.predicted_label == 'anomaly').sum())} flagged (score over 1.5) in {len(eps)} episodes; "
                f"usually the compressor runs {med['motor on']:.0%} of an hour, under load {med['under load']:.0%}."
                f"{budget}\n")
        print(head.replace("## ", "=== ").replace("\n\n", "\n"))
        cols = "| # | from | to | hours | peak score | running | under load | what stands out (robust z vs the usual hour) |"
        md += [head, cols + (" od's attribution (share of score above 1) |" if args.sensor_attribution else ""),
               "|---|---|---|---|---|---|---|---|" + ("---|" if args.sensor_attribution else "")]
        js[name] = []
        for k, e in enumerate(eps[:keep], 1):
            z = ((feats.loc[e].median() - med) / iqr).drop(["motor on", "under load"]).dropna()
            top = z.reindex(z.abs().sort_values(ascending=False).index)[:SHOW]
            stand = ", ".join(f"{f} {v:+.0f}" for f, v in top.items())
            row = dict(rank=k, start=when(o.start_timestamp[e[0]]), end=when(o.finish_timestamp[e[-1]]),
                       hours=len(e), peak=round(float(o.anomaly_score[e].max()), 3),
                       motor_on=round(float(feats.loc[e, "motor on"].mean()), 2),
                       under_load=round(float(feats.loc[e, "under load"].mean()), 2), stands_out=stand,
                       start_epoch=int(o.start_timestamp[e[0]]), end_epoch=int(o.finish_timestamp[e[-1]]),
                       reviewed=True)
            line = (f"{k}. {row['start']} -> {row['end']}  {len(e):2d} h  peak {row['peak']:.2f}  "
                    f"running {row['motor_on']:.0%}, loaded {row['under_load']:.0%}  {stand}")
            cell = ""
            if args.sensor_attribution:
                a = o.loc[e, [f"sensor_score_{c}" for c in CHANNELS]].sum()
                a.index = CHANNELS
                share = (a / a.sum()).sort_values(ascending=False)
                attr = ", ".join(f"{c} {v:.0%}" for c, v in share[:SHOW].items())
                row |= dict(attribution={c: round(float(v), 3) for c, v in share.items()},
                            top_agrees=share.index[0] == top.index[0].split()[0])
                agree.append(row["top_agrees"])
                line += f"\n       od: {attr}" + ("" if row["top_agrees"] else "  (top differs)")
                cell = f" {attr} |"
            js[name].append(row)
            print("  " + line)
            md.append(f"| {k} | {row['start']} | {row['end']} | {len(e)} | {row['peak']:.2f} | "
                      f"{row['motor_on']:.0%} | {row['under_load']:.0%} | {stand} |{cell}")
        if len(eps) > keep:
            print(f"  ... {len(eps) - keep} more episodes")
            md.append(f"\n{len(eps) - keep} more episodes in review.json.")
        js[name] += [] if len(eps) <= keep else [
            dict(rank=k, start=when(o.start_timestamp[e[0]]), end=when(o.finish_timestamp[e[-1]]),
                 start_epoch=int(o.start_timestamp[e[0]]), end_epoch=int(o.finish_timestamp[e[-1]]),
                 hours=len(e), peak=round(float(o.anomaly_score[e].max()), 3), reviewed=False)
            for k, e in enumerate(eps[keep:], keep + 1)]
        md.append("")
        print()
    if agree:
        msg = (f"od's top sensor is the description's top channel in {sum(agree)} of {len(agree)} "
               "reviewed episodes")
        print(msg)
        md.append(msg + ".")
    out.mkdir(parents=True, exist_ok=True)
    (out / "review.md").write_text("\n".join(md) + "\n")
    write_json(out / "review.json", js)
    print(f"wrote {rel(out / 'review.md')}, {rel(out / 'review.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
