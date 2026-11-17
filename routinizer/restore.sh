#!/usr/bin/env bash
# Routinizer restore after a box reset/rollback. Idempotent; contains NO secrets (paths only).
#   bash /cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/restore.sh
# Order matters: secrets -> code (git ff) -> root symlinks -> state (holds first) -> boot hook -> guardian + supervisor.
set -u
B=/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups
M=$B/routinizer/box
R=/home/box/routinizer
TS=$(date +%Y%m%d_%H%M%S)
mkdir -p $R/{logs,state,locks,approvals,ai_queue,uploads,flipcut,repos}
# 0) holds first (a supervisor started by the bashrc hook may already be running old state)
restore_data() {  # $1 = optional space-separated rel paths; restores only files listed in MANIFEST.files
python3 - "$@" <<'PY'
import json, os, shutil, sys, time
S = "/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer"; R = "/home/box/routinizer"
only = set(" ".join(sys.argv[1:]).split())
try:
    files = json.load(open(S + "/MANIFEST.json")).get("files") or {}
except Exception:
    files = {}
ts = time.strftime("%Y%m%d_%H%M%S"); pre = ("box" + R + "/")
for rel in sorted(files):
    if not rel.startswith(pre):
        continue
    sub = rel[len(pre):]
    if not sub.startswith(("approvals/", "ai_queue/", "state/", "uploads/", "flipcut/")) or (only and sub not in only):
        continue
    src, dst = os.path.join(S, rel), os.path.join(R, sub)
    if not os.path.isfile(src):
        continue
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst); print("restored", sub)
    elif os.path.getmtime(src) > os.path.getmtime(dst) + 1 and open(src, "rb").read() != open(dst, "rb").read():
        shutil.copy2(dst, dst + ".pre_restore_" + ts); shutil.copy2(src, dst); print("updated", sub)
PY
}
restore_data state/hidden_render_hold state/publish_hold.json state/upload_hold.json state/build_hold.json
# 1) secrets (store-only copies; box file kept unless the store copy is newer)
restore_secret() { local src=$1 dst=$2; [ -f "$src" ] || return 0
  if [ ! -f "$dst" ] || [ "$src" -nt "$dst" ]; then mkdir -p "$(dirname "$dst")"; [ -f "$dst" ] && cp -p "$dst" "$dst.pre_restore_$TS"; cp -p "$src" "$dst"; chmod 600 "$dst"; echo "restored $(basename "$(dirname "$dst")")/$(basename "$dst")"; fi; }
restore_secret $B/telegram/env ~/.telegram/env
for n in youtube_token.json client_secret.json; do
  restore_secret $B/hiddensystems/$n ~/.hiddensystems/$n
  restore_secret $B/shorts-labs/$n ~/.config/shorts-labs/$n
done
chmod 700 ~/.telegram ~/.hiddensystems 2>/dev/null
# 2) code: fast-forward git worktrees (stash nothing, never reset); else mirrored copies
for d in $R/repos/*/; do
  if [ -e $d/.git ]; then ( cd $d && if [ -z "$(git status --porcelain --untracked-files=no)" ]; then timeout 60 git fetch -q origin 2>/dev/null; git merge -q --ff-only @{u} 2>/dev/null && echo "git ff $(basename $d) -> $(git rev-parse --short HEAD)"; else echo "keep dirty worktree $(basename $d)"; fi ); fi
done
for d in $M$R/repos/*/; do repo=$(basename $d)
  [ -e $R/repos/$repo/.git ] || { mkdir -p $R/repos/$repo && cp -rn $d. $R/repos/$repo/ && echo "restored $repo from mirror (not a git checkout)"; }
done
# 3) root symlinks from MANIFEST (fallback: every rz_*.py etc. in the hidden repo)
python3 - <<'PY'
import json, os, glob
R = "/home/box/routinizer"; H = R + "/repos/hidden-shorts-routinizer/routinizer"
try:
    links = json.load(open("/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/MANIFEST.json")).get("symlinks") or {}
except Exception:
    links = {}
for p in glob.glob(H + "/rz_*.py") + [H + "/" + n for n in ("notify_telegram.py", "supervisor.py", "supervisor_config.json", "channels.json")]:
    if not os.path.basename(p).startswith("test_"):
        links.setdefault(os.path.basename(p), p)
for name, tgt in links.items():
    dst = os.path.join(R, name); real = tgt if os.path.isabs(tgt) else os.path.join(R, tgt)
    if not os.path.exists(real):
        continue
    if os.path.lexists(dst) and not os.path.islink(dst):
        os.rename(dst, dst + ".pre_restore_copy")
    if not (os.path.islink(dst) and os.readlink(dst) == tgt):
        if os.path.lexists(dst):
            os.unlink(dst)
        os.symlink(tgt, dst)
print("root symlinks:", len(links))
PY
# 4) data: approvals, ai_queue, state, uploads, publish queue (MANIFEST.files only; missing on box or store newer)
restore_data
# 5) GlobeFlip upload scripts (non-git next6): restore only where the episode dir exists
if [ -d /workspace/next6/eng_test ]; then
  (cd $M/workspace/next6 && find . -type f) | while read -r f; do
    dst=/workspace/next6/$f; [ -d "$(dirname "$dst")" ] || continue
    if [ -f "$dst" ] && ! cmp -s "$dst" "$M/workspace/next6/$f"; then cp -p "$dst" "$dst.pre_restore_$TS"; fi
    cp -p "$M/workspace/next6/$f" "$dst"; done; echo "next6 upload scripts restored"
fi
# 6) boot hook (guardian + supervisor) + start
grep -q "routinizer guardian" ~/.bashrc || { cp ~/.bashrc ~/.bashrc.pre_restore_$TS; grep -v "routinizer supervisor" $M$R/bashrc_hook.txt > /tmp/rz_hook_g.txt; [ -s /tmp/rz_hook_g.txt ] && sed -i "5r /tmp/rz_hook_g.txt" ~/.bashrc; }
grep -q "routinizer supervisor" ~/.bashrc || { grep "routinizer supervisor" $M$R/bashrc_hook.txt > /tmp/rz_hook_s.txt; sed -i "6r /tmp/rz_hook_s.txt" ~/.bashrc; echo "bashrc hook re-added"; }
# a supervisor already running old code is restarted so it picks up the restored tree
if [ -n "${RZ_RESTART:-}" ]; then pkill -f "routinizer/supervisor.py" 2>/dev/null; sleep 2; fi
/usr/bin/nice -n 10 /usr/bin/python3 $R/rz_guardian.py --ensure </dev/null >/dev/null 2>&1
/usr/bin/nice -n 10 /usr/bin/python3 $R/supervisor.py --ensure </dev/null >/dev/null 2>&1 &
sleep 5; python3 $R/supervisor.py --status
