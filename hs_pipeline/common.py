"""Shared contract for the Hidden Systems modular pipeline (GlobeFlip-style).

Every module is a pure step  inputs (files) -> outputs (files)  that writes
runs/<ep>/<module>.status.json:

  {"module", "ep", "state", "input_hash", "outputs", "attempts", "why",
   "needs": {"who": "ai"|"human", "what": ...} | null, "t"}

state:  done      outputs valid for input_hash (re-run = no-op: idempotent)
        paused    waiting for outside input (opening photo, story, hints);
                  ONE wake per (ep, module, reason); other episodes continue
        deferred  box busy; never queued (--no-wait), next tick retries; no wake
        retry     recoverable failure, attempts < max_attempts
        failed    unrecoverable (or attempts exhausted) -> ONE wake
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
EPISODES = ROOT / "episodes"
CONFIG = Path(__file__).resolve().parent / "config.json"
ROUTINIZER = Path("/home/box/routinizer")
DONE, PAUSED, DEFERRED, RETRY, FAILED = "done", "paused", "deferred", "retry", "failed"


def load_cfg(path: Path | None = None) -> dict:
    return json.loads(Path(path or os.environ.get("HS_PIPELINE_CONFIG") or CONFIG).read_text())


def be_nice(level: int = 19):
    try:
        os.nice(max(0, level - os.nice(0)))
    except OSError:
        pass


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def run_dir(ep: str) -> Path:
    d = RUNS / ep
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_episode(ep: str) -> dict:
    p = EPISODES / f"{ep}.json"
    if not p.exists():
        raise FileNotFoundError(f"no episode spec {p.relative_to(ROOT)}")
    return json.loads(p.read_text())


def input_hash(files, extra=None) -> str:
    h = hashlib.sha256()
    for f in files:
        f = Path(f)
        h.update(str(f.relative_to(ROOT) if f.is_absolute() and ROOT in f.parents else f).encode())
        h.update(f.read_bytes() if f.is_file() else b"<missing>")
    h.update(json.dumps(extra, sort_keys=True, default=str).encode())
    return h.hexdigest()[:16]


def status_path(ep: str, module: str) -> Path:
    return run_dir(ep) / f"{module}.status.json"


def read_status(ep: str, module: str) -> dict | None:
    p = status_path(ep, module)
    return json.loads(p.read_text()) if p.exists() else None


def write_status(ep: str, module: str, st: dict) -> dict:
    st = {"module": module, "ep": ep, "t": now(), **st}
    p = status_path(ep, module)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False))
    os.replace(tmp, p)
    return st


def wake(ep: str, module: str, reason: str, brief: str, needs: dict | None, cfg: dict) -> str:
    """ONE wake per (ep, module, reason): runs/wakes.jsonl (+ the Hidden Systems
    AI queue when enabled). A repeated failure with the same reason is silent."""
    wid = f"hidden:{ep}:{module}:{hashlib.sha1(reason.encode()).hexdigest()[:10]}"
    log = RUNS / "wakes.jsonl"
    RUNS.mkdir(exist_ok=True)
    have = {json.loads(x).get("id") for x in log.read_text().splitlines() if x.strip()} if log.exists() else set()
    if wid in have:
        return wid
    item = {"id": wid, "bot": "hidden_systems", "channel": "hidden", "topic_id": ep, "step": f"pipeline_{module}",
            "reason": reason, "needs": needs, "brief": brief, "created_at": now(), "status": "pending",
            "done_marker": f"runs/{ep}/{module}.status.json state=done",
            "rerun": f"python3 -m hs_pipeline.run {ep}"}
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")
    q = (cfg.get("wake") or {})
    if q.get("ai_queue") and q.get("queue") and not os.environ.get("HS_PIPELINE_NO_AIQ"):
        qp = Path(q["queue"])
        qhave = set()
        if qp.exists():
            for x in qp.read_text().splitlines():
                try:
                    qhave.add(json.loads(x).get("id"))
                except ValueError:
                    pass
        if wid not in qhave:
            qp.parent.mkdir(parents=True, exist_ok=True)
            with open(qp, "a", encoding="utf-8") as f:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
    return wid


def box_free() -> tuple[bool, str]:
    """Shared load gate (read-only import of rz_loadgate). Never waits."""
    try:
        if str(ROUTINIZER) not in sys.path:
            sys.path.insert(0, str(ROUTINIZER))
        import rz_loadgate as g
    except ImportError:
        return True, "rz_loadgate not found"
    return g.check()


def mirror(paths, cfg: dict, sub: str = "pipeline") -> list[str]:
    """Copy gitignored generated assets to the backups store (box restarts wipe them)."""
    store = Path((cfg.get("opening") or {}).get("backup_store") or "")
    out = []
    if not store.is_dir():
        return out
    for p in paths:
        p = Path(p)
        if p.is_file():
            flat = sub == "real" or ROOT not in p.parents
            dst = store / sub / (p.name if flat else p.relative_to(ROOT))
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists() or dst.stat().st_size != p.stat().st_size or dst.stat().st_mtime < p.stat().st_mtime:
                shutil.copyfile(p, dst)        # contents only: the store refuses metadata (copystat)
            out.append(str(dst))
    return out


def restore(path: Path, cfg: dict, sub: str) -> bool:
    store = Path((cfg.get("opening") or {}).get("backup_store") or "")
    src = store / sub / path.name
    if not path.exists() and src.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)
    return path.exists()


class Module:
    """Subclass: name, version, inputs(ctx), outputs(ctx), run(ctx) -> dict(state, why, needs, outputs...)."""
    name = "module"
    version = 1

    def inputs(self, ctx) -> list[Path]:
        return []

    def outputs(self, ctx) -> list[Path]:
        return []

    def extra(self, ctx):
        return None

    def run(self, ctx) -> dict:
        raise NotImplementedError


def run_module(mod: Module, ctx: dict, force: bool = False) -> dict:
    ep, cfg = ctx["ep"], ctx["cfg"]
    ih = input_hash(mod.inputs(ctx), [mod.version, mod.extra(ctx)])
    prev = read_status(ep, mod.name) or {}
    outs = mod.outputs(ctx)
    if (not force and prev.get("state") == DONE and prev.get("input_hash") == ih
            and all(Path(o).exists() for o in outs)):
        return {**prev, "skipped": True}
    if not force and prev.get("state") in (FAILED, PAUSED) and prev.get("input_hash") == ih:
        return {**prev, "skipped": True}       # same inputs: still waiting on the one wake already sent
    attempts = (prev.get("attempts", 0) if prev.get("input_hash") == ih else 0) + 1
    # keep the previous info while running: other modules read it (render stage <- qc verdict)
    write_status(ep, mod.name, {"state": "running", "input_hash": ih, "attempts": attempts, "info": prev.get("info")})
    try:
        res = mod.run(ctx)
    except Exception as e:                      # a crash is a failure with a reason, not a silent retry
        res = {"state": RETRY, "why": [f"{type(e).__name__}: {e}"]}
    state = res.get("state", DONE)
    if state == RETRY and attempts >= int(cfg.get("max_attempts", 3)):
        state = FAILED
        res.setdefault("why", []).append(f"attempts exhausted ({attempts})")
    st = {"state": state, "input_hash": ih if state != DEFERRED else prev.get("input_hash"),
          "attempts": attempts if state != DEFERRED else prev.get("attempts", 0),
          "outputs": [str(Path(o).relative_to(ROOT)) if ROOT in Path(o).parents else str(o)
                      for o in res.get("outputs", outs)],
          "why": res.get("why", []), "needs": res.get("needs"), "info": res.get("info")}
    if state in (PAUSED, FAILED):
        reason = res.get("wake_reason") or "; ".join(st["why"])[:300] or state
        st["wake"] = wake(ep, mod.name, reason, res.get("brief") or reason, res.get("needs"), cfg)
    return write_status(ep, mod.name, st)


def rel(p) -> str:
    p = Path(p)
    return str(p.relative_to(ROOT)) if p.is_absolute() and ROOT in p.parents else str(p)
