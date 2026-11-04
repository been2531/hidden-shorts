#!/usr/bin/env bash
# Routinizer restore after a box reset. Idempotent; never overwrites newer git worktrees; contains NO secrets (paths only).
#   bash /cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/restore.sh
set -u
B=/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups
M=$B/routinizer/box
R=/home/box/routinizer
TS=$(date +%Y%m%d_%H%M%S)
mkdir -p $R/{logs,state,locks,approvals,ai_queue,uploads,flipcut,repos}
# 1) secrets (only if missing on the box): YouTube tokens/clients from the store backups
[ -f ~/.hiddensystems/youtube_token.json ] || { mkdir -p ~/.hiddensystems && chmod 700 ~/.hiddensystems && cp -n $B/hiddensystems/* ~/.hiddensystems/ 2>/dev/null; chmod 600 ~/.hiddensystems/* 2>/dev/null; echo "restored ~/.hiddensystems from store"; }
[ -f ~/.config/shorts-labs/youtube_token.json ] || { mkdir -p ~/.config/shorts-labs && cp -rn $B/shorts-labs/* ~/.config/shorts-labs/ 2>/dev/null; chmod 600 ~/.config/shorts-labs/* 2>/dev/null; echo "restored ~/.config/shorts-labs from store"; }
# 2) code: git worktrees if the repos exist, else the mirrored copies
for repo in hidden-shorts-routinizer flipcut-archive-routinizer; do
  if [ -d $R/repos/$repo/.git ] || [ -f $R/repos/$repo/.git ]; then echo "keep git worktree $repo"; else
    mkdir -p $R/repos/$repo && cp -rn $M$R/repos/$repo/. $R/repos/$repo/ && echo "restored $repo from mirror (not a git checkout; re-clone branch routinizer/watchers when possible)"; fi
done
H=repos/hidden-shorts-routinizer/routinizer
cd $R && for f in supervisor.py rz_loadgate.py rz_youtube_upload.py rz_srt_from_render.py rz_ai_queue.py rz_auto_upload.py rz_backup.py channels.json supervisor_config.json; do
  [ -e $R/$H/$f ] && ln -sfn $H/$f $R/$f; done
cp -rn $M$R/approvals/. $R/approvals/ 2>/dev/null; cp -rn $M$R/ai_queue/. $R/ai_queue/ 2>/dev/null
# 3) GlobeFlip upload scripts (non-git next6): restore only where the episode dir exists; keep a copy of what was there
if [ -d /workspace/next6/eng_test ]; then
  (cd $M/workspace/next6 && find . -type f) | while read -r f; do
    dst=/workspace/next6/$f; [ -d "$(dirname "$dst")" ] || continue
    if [ -f "$dst" ] && ! cmp -s "$dst" "$M/workspace/next6/$f"; then cp -p "$dst" "$dst.pre_restore_$TS"; fi
    cp -p "$M/workspace/next6/$f" "$dst"; done; echo "next6 upload scripts restored"
fi
# 4) boot hook + supervisor
grep -q "routinizer supervisor" ~/.bashrc || { cp ~/.bashrc ~/.bashrc.pre_restore_$TS; sed -i "5r $M$R/bashrc_hook.txt" ~/.bashrc; echo "bashrc hook re-added"; }
/usr/bin/nice -n 10 /usr/bin/python3 $R/supervisor.py --ensure </dev/null >/dev/null 2>&1 &
sleep 5; python3 $R/supervisor.py --status
