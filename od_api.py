"""The Agent Lifecycle 2.0 calls this example makes, on the official Archetype AI python client
(https://github.com/archetypeai/python-client, `pip install archetypeai`).

od (batch):                 project -> copy of `od` (with this example's values) -> package ->
                            batch deployment -> a session per input file -> its results.
interpretation-agent:       the same project -> a copy -> package -> serving deployment -> one
                            session -> a query per episode.
Every object lives in the project. The client is tagged `agent_skills`.
"""
from __future__ import annotations

import os
import re
import tempfile
import time
from pathlib import Path

import requests
from archetypeai import ApiError, ArchetypeAI

from common import REPO

TERMINAL_BAD = {"failed", "cancelled", "canceled", "stopped"}
# What a platform call can raise: the platform's refusal or no answer at all (ApiError, and
# ApiConnectionError, a subclass), or, from clients before 26.12.7.0, a 5xx it gave up on
# (ValueError) or the network itself.
ERRORS = (ApiError, ValueError, requests.RequestException)

_LOADED = False
_CLIENT: ArchetypeAI | None = None


def load_dotenv(path: Path = REPO / ".env") -> None:
    """The repo's .env wins over the shell: keys are per deployment, and a key exported
    for another deployment is the usual reason a run fails. Says which it uses, once."""
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    source = "the shell"
    if path.exists():
        for line in path.read_text().splitlines():
            m = re.match(r"\s*(ATAI_API_KEY|ATAI_API_ENDPOINT)\s*=\s*(.*)", line)
            if m:
                os.environ[m[1]] = m[2].strip().strip("'\"")
                source = ".env"
    key = os.environ.get("ATAI_API_KEY", "")
    print(f"using {os.environ.get('ATAI_API_ENDPOINT')} with key …{key[-4:]} (from {source})", flush=True)


def root() -> str:
    """The deployment root, whether ATAI_API_ENDPOINT ends in /api or not."""
    load_dotenv()
    ep = os.environ.get("ATAI_API_ENDPOINT", "").rstrip("/")
    key = os.environ.get("ATAI_API_KEY", "")
    if not ep or not key or key == "your-api-key":
        raise SystemExit("set ATAI_API_KEY and ATAI_API_ENDPOINT in .env (see .env.example)")
    return re.sub(r"/(api|v\d+\.\d+)$", "", ep)


def client() -> ArchetypeAI:
    """One client per run. The first call checks the key with one cheap request, so a wrong
    key, endpoint or deployment says so plainly."""
    global _CLIENT
    if _CLIENT is None:
        endpoint = root() + "/api"
        c = ArchetypeAI(os.environ["ATAI_API_KEY"], api_endpoint=endpoint, client="agent_skills")
        try:
            c.agents.sessions.list(limit=1)
        except ApiError as e:
            raise SystemExit(f"{root()}: {e}. The key is not accepted there (a wrong key, a key for another "
                             "deployment, or an expired trial). Check ATAI_API_KEY and ATAI_API_ENDPOINT in .env.")
        _CLIENT = c
    return _CLIENT


check_key = client


def agents():
    return client().agents


def transient(e: Exception) -> bool:
    """A failure worth trying again: no answer, or a 5xx the client gave up on; never a 4xx."""
    if isinstance(e, (requests.ConnectionError, requests.Timeout)):
        return True
    if isinstance(e, ApiError):
        status = getattr(e, "status_code", None)
        return type(e).__name__ == "ApiConnectionError" or (status is not None and status >= 500)
    return isinstance(e, ValueError)            # a client before 26.12.7.0 giving up on a 5xx


def not_found(e: ApiError) -> bool:
    """A 404, read from the platform's error code (clients before 26.12.7.0 carry no HTTP status)."""
    return any(isinstance(x, dict) and x.get("code") == "not_found" for x in getattr(e, "errors", None) or [])


def status_of(get, object_id: str) -> str | None:
    """An object's status, or None once it is gone; `get` is e.g. agents().sessions.get."""
    try:
        return get(object_id).get("status")
    except ApiError as e:
        if not_found(e):
            return None
        raise


def gone(call, object_id: str) -> bool:
    """Make a call, e.g. agents().packages.delete; True when it worked or the object is already gone."""
    try:
        call(object_id)
        return True
    except ApiError as e:
        if not_found(e):
            return True
        print(f"    {e}")
        return False


def list_all(list_fn, **filters) -> list:
    """Every item of a paginated list; the cursor is opaque and passed back as is."""
    items, after = [], None
    while True:
        page = list_fn(limit=1000, after=after, **filters)
        items += page.get("data", [])
        if not page.get("has_more"):
            return items
        after = page["next_cursor"]


def find_project(name: str) -> str | None:
    found = [p for p in list_all(client().projects.list) if p["name"] == name]
    return found[0]["id"] if found else None


def find_blueprint(project_id: str, key: str) -> str | None:
    found = [b for b in agents().blueprints.list(project_id=project_id, key=key)["data"]
             if b.get("blueprint_key") == key]
    return found[0]["id"] if found else None


def wait(get, object_id: str, ok: set, every_s: int = 5, timeout_s: int = 1800, label: str = "") -> dict:
    """Poll `get` (e.g. agents().packages.get) until `status` is in `ok`; stop on a terminal failure.
    No answer, or a 5xx the client gave up on, is polled again; a refusal (4xx) is raised."""
    t0, last = time.time(), None
    while time.time() - t0 < timeout_s:
        try:
            obj = get(object_id)
        except ERRORS as e:
            if not transient(e):
                raise
            time.sleep(every_s)
            continue
        s = obj.get("status")
        if s != last:
            print(f"    {label or object_id}: {s}", flush=True)
            last = s
        if s in ok:
            return obj
        if s in TERMINAL_BAD:
            raise SystemExit(f"{object_id}: {s}: {str(obj.get('error') or obj)[:800]}")
        time.sleep(every_s)
    raise SystemExit(f"{object_id}: still {last} after {timeout_s} s")


def upload(path: Path, name: str) -> str:
    """Upload a CSV under `name` (the client sends a file under its own name); returns its file id."""
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / name
        try:
            os.link(path, copy)
        except OSError:
            copy.write_bytes(path.read_bytes())
        return client().files.local.upload(str(copy))["file_id"]


def end_session(session_id: str) -> None:
    """Cancel a session still going, then delete it; one already gone counts as done."""
    sessions = agents().sessions
    s = status_of(sessions.get, session_id)
    if s is None:
        return
    if s in {"pending", "running", "paused"}:
        sessions.cancel(session_id)
    sessions.delete(session_id)


def download_result(session_id: str) -> bytes:
    """The session's output file. A result ref is a root path (/api/files/…/content), which the
    client has no method for: fetched with the client's own request helper."""
    res = agents().sessions.get_results(session_id)["data"]
    if not res:
        raise SystemExit(f"session {session_id}: no results")
    ref = (res[0].get("data") or res[0])["ref"]
    url = root() + ref if ref.startswith("/api/") else root() + "/api" + ref
    try:
        r = client().files.local.requests_download(url)
    except ApiError as e:                        # 26.12.7.0 raises on a non-200
        raise SystemExit(f"session {session_id}: result download failed: {e}")
    if r.status_code != 200:
        raise SystemExit(f"session {session_id}: result download -> {r.status_code}: {r.text[:300]}")
    return r.content
