#!/usr/bin/env python3
"""Daily mirror of routinizer CODE + configs (no secrets, no logs/state) to the persistent store.

  rz_backup.py --once            # sync now
  rz_backup.py --interval 86400  # supervisor watcher (daily)

Mirror: /cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/
  OPERATIONS.md, restore.sh, MANIFEST.json
  box/home/box/routinizer/...     *.py, channels.json, supervisor_config.json, *_config.json, approvals/**, ai_queue/*.jsonl,
                                  repos/<repo>/routinizer/*.py|*.json|*.md (both worktrees), bashrc_hook.txt
  box/workspace/next6/...         GlobeFlip upload scripts changed by routinizer (non-git): country/upload/*.py, remake/upload_remake.py,
                                  upload_ab.py, country/*/upload_scheduled.py, country/midterm-2022-map/RUNBOOK.md
Secrets are NOT copied here (tokens are backed up separately: backups/hiddensystems/, backups/shorts-labs/, backups/tokens/).
Any file that looks like a credential is skipped and reported."""
import argparse, glob, hashlib, json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402

NAME = "rz_backup"
STORE = os.environ.get("RZ_BACKUP_DIR", "/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer")
R = "/home/box/routinizer"
HERE = os.path.dirname(os.path.realpath(__file__))
SECRET = re.compile(r'"(refresh_token|access_token|client_secret|private_key)"\s*:\s*"[^"]{8,}|ya29\.[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}')
SKIP_NAMES = re.compile(r"(token|secret|credential|cookie|\.bak|status_latest|heartbeat|\.pyc$)", re.I)


def files():
    out = []
    out += [p for p in glob.glob(f"{R}/*.py") + glob.glob(f"{R}/*.json")]
    out += glob.glob(f"{R}/approvals/**/*.json", recursive=True) + glob.glob(f"{R}/ai_queue/*.jsonl")
    for repo in glob.glob(f"{R}/repos/*/routinizer"):
        out += [p for p in glob.glob(f"{repo}/**/*", recursive=True) if p.endswith((".py", ".json", ".md", ".srt")) and "__pycache__" not in p]
    n = "/workspace/next6/eng_test"
    out += glob.glob(f"{n}/country/upload/*.py") + [f"{n}/remake/upload_remake.py", f"{n}/upload_ab.py"]
    out += glob.glob(f"{n}/country/*/upload_scheduled.py") + [f"{n}/country/midterm-2022-map/RUNBOOK.md"]
    return sorted({p for p in out if os.path.isfile(p) and "/geo_template/" not in p})


def sync(dry=False):
    copied, skipped, man = 0, [], {}
    for src in files():
        rel = "box" + src
        if SKIP_NAMES.search(os.path.basename(src)) and not src.endswith(("rz_backup.py",)):
            skipped.append((src, "name")); continue
        data = open(src, "rb").read()
        if SECRET.search(data.decode("utf-8", "ignore")):
            skipped.append((src, "looks like a credential")); continue
        h = hashlib.sha256(data).hexdigest(); man[rel] = h
        dst = os.path.join(STORE, rel)
        if os.path.exists(dst) and hashlib.sha256(open(dst, "rb").read()).hexdigest() == h:
            continue
        if not dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, "wb").write(data)
        copied += 1
    hook = [l for l in open("/home/box/.bashrc", encoding="utf-8", errors="ignore") if "routinizer supervisor" in l]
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
        json.dump(dict(synced_at=rz.iso(), files=man, skipped=skipped), open(f"{STORE}/MANIFEST.json", "w"), indent=1)
    return copied, len(man), skipped


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=86400)
    a = ap.parse_args(); st = rz.State(NAME)
    while True:
        try:
            c, n, sk = sync(a.dry_run)
            rz.log(NAME, f"mirror {STORE}: {n} files, {c} updated, {len(sk)} skipped {sk[:5]}")
            if any(r == "looks like a credential" for _, r in sk):
                rz.alert(st, "backup_secret_skipped", "files", f"skipped credential-looking files: {[s for s, r in sk if r != 'name'][:5]}", repeat_hours=24 * 7)
            st.heartbeat(result="synced", files=n, updated=c); st.save()
        except Exception as e:  # noqa: BLE001
            rz.log(NAME, f"error {type(e).__name__}: {rz.scrub(str(e))[:200]}"); st.heartbeat(result="error")
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
