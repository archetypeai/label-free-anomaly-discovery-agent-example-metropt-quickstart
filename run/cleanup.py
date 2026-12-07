#!/usr/bin/env python3
"""Delete what Stage 2 made on the platform. A dry run unless --yes.

    python run/cleanup.py           # what would be deleted
    python run/cleanup.py --yes     # delete it
    python run/cleanup.py --state out/discover_state.json --yes   # the run without --sensor-attribution

From the ids in out/discover_attr_state.json (discover.py --sensor-attribution), in the order each one frees the next: sessions
(cancelled first if still going; found from the deployment too, so ones this script
never recorded go as well), the deployment (stopped first), the package, the copy of od,
then the project if nothing else is left in it. Uploaded files stay. An id already gone
counts as done, so a rerun finishes an interrupted cleanup.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from archetypeai import ApiError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import od_api  # noqa: E402
from common import OUT, read_json, rel, write_json  # noqa: E402


gone = od_api.gone


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state", type=Path, default=OUT / "discover_attr_state.json")
    ap.add_argument("--yes", action="store_true", help="delete; without it, only list")
    args = ap.parse_args()
    st = read_json(args.state)
    agents = od_api.agents()
    if st.get("endpoint") and st["endpoint"] != od_api.root():
        raise SystemExit(f"{rel(args.state)} is for {st['endpoint']}, not {od_api.root()}")

    sessions = {r["session"] for r in st.get("runs", {}).values() if r.get("session")}
    if st.get("deployment"):
        try:
            sessions |= {s["id"] for s in od_api.list_all(agents.sessions.list, deployment_id=st["deployment"])
                         if s.get("deployment_id", st["deployment"]) == st["deployment"]}
        except ApiError:
            pass
    plan = [*(("session", s) for s in sorted(sessions)), ("deployment", st.get("deployment")),
            ("package", st.get("package")), ("blueprint", st.get("blueprint")), ("project", st.get("project"))]
    plan = [(k, v) for k, v in plan if v]
    for kind, oid in plan:
        print(f"  {kind:<10} {oid}")
    if not args.yes:
        print(f"\ndry run: {len(plan)} objects; rerun with --yes to delete them")
        return 0

    ok = True
    for kind, oid in plan:
        if kind == "session":
            try:
                status = od_api.status_of(agents.sessions.get, oid)
            except ApiError:
                status = None
            if status in {"pending", "running", "paused"}:
                gone(agents.sessions.cancel, oid)
            done = gone(agents.sessions.delete, oid)
        elif kind == "deployment":
            if od_api.status_of(agents.deployments.get, oid) not in {None, "stopped", "failed"}:
                gone(agents.deployments.stop, oid)
            done = gone(agents.deployments.delete, oid)
        elif kind == "package":
            done = gone(agents.packages.delete, oid)
        elif kind == "blueprint":
            done = gone(agents.blueprints.delete, oid)
        else:
            try:
                left = agents.blueprints.list(project_id=oid, limit=10)["data"]
            except ApiError as e:
                print(f"    {e}")
                left = None
            if left:
                print(f"  kept    project {oid}: it still holds {len(left)} other blueprint(s)")
                continue
            done = left is not None and gone(od_api.client().projects.delete, oid)
        print(f"  {'deleted' if done else 'FAILED '} {kind} {oid}")
        ok &= done
    if ok:
        args.state.rename(args.state.with_suffix(".deleted.json"))
        print(f"\nall deleted; {rel(args.state)} moved aside")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as e:
        raise SystemExit(f"the platform refused: {e}")
