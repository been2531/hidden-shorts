#!/usr/bin/env python3
"""Mirror routinizer code + configs + live state to the persistent store (survives a box rollback).

  rz_backup.py --once            # sync now
  rz_backup.py --interval 3600   # supervisor watcher (hourly; only changed files are written)

Mirror: /cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/
  OPERATIONS.md, restore.sh, MANIFEST.json (files + sha256 + mtime, root symlink map, store-only secret names)
  box/home/box/routinizer/...     *.py, *.json (root), approvals/**, ai_queue/* (jsonl/relayed/txt),
                                  state/* (holds, digest, cursors, watcher state; no heartbeats/logs),
                                  uploads/**/*.json (upload records), flipcut/publish_queue.json,
                                  repos/<repo>/routinizer/** (*.py|*.json|*.md|*.srt|*.sh), bashrc_hook.txt
  box/workspace/next6/...         GlobeFlip upload scripts changed by routinizer (non-git)
Rollback guard: a store copy is only replaced when the box file is at least as new (mtime). A box that was
rolled back to an older snapshot therefore cannot clobber the newer backup; such files are listed as
store_newer in MANIFEST and restore.sh brings them back.
Secrets never go to git or to the box/ mirror. They are copied (same mtime guard) only to the store-only dirs
backups/telegram, backups/hiddensystems, backups/shorts-labs. Their contents are never logged.
Any mirrored file that looks like a credential is skipped and reported."""
import argparse, glob, hashlib, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402

NAME = "rz_backup"
STORE = os.environ.get("RZ_BACKUP_DIR", "/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer")
R = os.environ.get("RZ_BACKUP_ROOT", "/home/box/routinizer")
HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
MAX_BYTES = 5 * 1024 * 1024
SECRET = re.compile(r'"(refresh_token|access_token|client_secret|private_key)"\s*:\s*"[^"]{8,}|ya29\.[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\b\d{8,10}:[A-Za-z0-9_-]{30,}')
SKIP_NAMES = re.compile(r"(token|secret|credential|cookie|\.bak|status_latest|heartbeat|\.pyc$|\.lock$)", re.I)
STATE_EXT = (".json", ".jsonl", ".relayed", ".txt", ".flag")
STATE_FLAGS = ("hidden_render_hold",)


def secret_pairs():
    """(box path, store-only path) for secrets. Never mirrored under box/, never committed."""
    b = os.path.dirname(STORE)
    out = [(f"{HOME}/.telegram/env", f"{b}/telegram/env")]
    for n in ("youtube_token.json", "client_secret.json"):
        out.append((f"{HOME}/.hiddensystems/{n}", f"{b}/hiddensystems/{n}"))
        out.append((f"{HOME}/.config/shorts-labs/{n}", f"{b}/shorts-labs/{n}"))
    return out


def files():
    out = []
    out += [p for p in glob.glob(f"{R}/*.py") + glob.glob(f"{R}/*.json")]
    out += [p for p in glob.glob(f"{R}/approvals/**/*", recursive=True)]
    out += [p for p in glob.glob(f"{R}/ai_queue/*") if p.endswith((".jsonl", ".relayed", ".txt"))]
    out += [p for p in glob.glob(f"{R}/state/*") if p.endswith(STATE_EXT) or os.path.basename(p) in STATE_FLAGS]
    out += glob.glob(f"{R}/uploads/**/*.json", recursive=True) + [f"{R}/flipcut/publish_queue.json"]
    for repo in glob.glob(f"{R}/repos/*/routinizer"):
        out += [p for p in glob.glob(f"{repo}/**/*", recursive=True)
                if p.endswith((".py", ".json", ".md", ".srt", ".sh")) and "__pycache__" not in p]
    n = "/workspace/next6/eng_test"
    out += glob.glob(f"{n}/country/upload/*.py") + [f"{n}/remake/upload_remake.py", f"{n}/upload_ab.py"]
    out += glob.glob(f"{n}/country/*/upload_scheduled.py") + [f"{n}/country/midterm-2022-map/RUNBOOK.md"]
    return sorted({os.path.realpath(p) if os.path.islink(p) and p.startswith(f"{R}/repos/") else p
                   for p in out if os.path.isfile(p) and not os.path.islink(p) and "/geo_template/" not in p})


def root_symlinks():
    m = {}
    for p in sorted(glob.glob(f"{R}/*")):
        if os.path.islink(p):
            m[os.path.basename(p)] = os.readlink(p)
    return m


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def copy_guarded(src, dst, dry=False):
    """Copy src->dst unless dst exists with the same content or is newer (rollback guard).
    Returns 'same' | 'copied' | 'store_newer'."""
    if os.path.exists(dst):
        if _sha(src) == _sha(dst):
            return "same"
        if os.path.getmtime(dst) > os.path.getmtime(src) + 1:
            return "store_newer"
    if not dry:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            try:
                shutil.copyfile(dst, dst + ".prev")
            except OSError:
                pass
        shutil.copyfile(src, dst)   # store FS refuses utime/chmod; store mtime = backup write time
    return "copied"


def sync_secrets(dry=False):
    res = {}
    for src, dst in secret_pairs():
        if not os.path.isfile(src):
            res[dst] = "missing_on_box" if os.path.isfile(dst) else "absent"
            continue
        try:
            res[dst] = copy_guarded(src, dst, dry)
        except OSError as e:
            res[dst] = f"error {type(e).__name__}"
    return res


def sync(dry=False):
    copied, skipped, man, newer = 0, [], {}, {}
    old = {}
    try:
        old = json.load(open(f"{STORE}/MANIFEST.json")).get("files") or {}
    except (OSError, ValueError):
        pass
    for src in files():
        rel = "box" + src
        base = os.path.basename(src)
        if SKIP_NAMES.search(base) and not src.endswith(("rz_backup.py",)):
            skipped.append((src, "name")); continue
        if os.path.getsize(src) > MAX_BYTES:
            skipped.append((src, "too big")); continue
        data = open(src, "rb").read()
        if SECRET.search(data.decode("utf-8", "ignore")):
            skipped.append((src, "looks like a credential")); continue
        dst = os.path.join(STORE, rel)
        r = copy_guarded(src, dst, dry)
        if r == "store_newer":
            newer[rel] = _sha(dst)
            man[rel] = newer[rel]
            continue
        man[rel] = hashlib.sha256(data).hexdigest()
        copied += r == "copied"
    # keep entries for files the box lost (rollback/move) so restore can still find them
    gone = {k: v for k, v in old.items() if k not in man and os.path.isfile(os.path.join(STORE, k))}
    hook = [l for l in open(f"{HOME}/.bashrc", encoding="utf-8", errors="ignore")
            if "routinizer supervisor" in l or "routinizer guardian" in l or "routinizer restore" in l]
    sec = sync_secrets(dry)
    if not dry:
        os.makedirs(f"{STORE}/box{R}", exist_ok=True)
        open(f"{STORE}/box{R}/bashrc_hook.txt", "w").write("".join(hook))
        for f in ("OPERATIONS.md", "restore.sh"):
            if os.path.exists(f"{HERE}/{f}"):
                shutil.copyfile(f"{HERE}/{f}", f"{STORE}/{f}")
        try:
            os.chmod(f"{STORE}/restore.sh", 0o755)
        except OSError:
            pass   # store FS may refuse chmod; run it with `bash restore.sh`
        tmp = f"{STORE}/MANIFEST.json.tmp"
        json.dump(dict(synced_at=rz.iso(), files=man, store_newer=sorted(newer), not_on_box=gone,
                       symlinks=root_symlinks(), secrets={os.path.relpath(d, os.path.dirname(STORE)): s for d, s in sec.items()},
                       skipped=skipped), open(tmp, "w"), indent=1)
        os.replace(tmp, f"{STORE}/MANIFEST.json")
    return copied, len(man), skipped


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=3600)
    a = ap.parse_args(); st = rz.State(NAME)
    while True:
        try:
            c, n, sk = sync(a.dry_run)
            rz.log(NAME, f"mirror {STORE}: {n} files, {c} updated, {len(sk)} skipped {[os.path.basename(s) for s, _ in sk][:5]}")
            if any(r == "looks like a credential" for _, r in sk):
                rz.alert(st, "backup_secret_skipped", "files", f"skipped credential-looking files: {[os.path.basename(s) for s, r in sk if r != 'name'][:5]}", repeat_hours=24 * 7)
            st.heartbeat(result="synced", files=n, updated=c); st.save()
        except Exception as e:  # noqa: BLE001
            rz.log(NAME, f"error {type(e).__name__}: {rz.scrub(str(e))[:200]}"); st.heartbeat(result="error")
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
