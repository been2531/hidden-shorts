#!/usr/bin/env python3
"""GlobeFlip GGT template pin + holds + release (no AI; never uploads itself; never thumbnails.set).

Template pin (GlobeFlip 11/04 18:35: "build from the latest branch commit at run time"):
  /workspace/next6/eng_test/ggt_template is a plain copy (not a git checkout); episodes' scenes.py import engine.py from that exact
  path, so the build must run from there. Before every build the routinizer resolves the head of been2531/flipcut-archive
  box/ggt-template-v2 and verifies every file the branch has under next6/eng_test/ggt_template/ is byte-identical (git blob sha)
  in the /workspace copy. Mismatch -> no build + ONE alert per (head, drift). Nothing in /workspace/next6 is ever written.
  head source, in order: `git ls-remote origin` (needs repo read access for the box gh token; 403 today) -> the local clone's
  remote-tracking ref origin/box/ggt-template-v2 (/workspace/flipcut-archive, updated whenever GlobeFlip pushes/fetches on the
  box) -> local branch box/ggt-template-v2. All read-only git plumbing (rev-parse, ls-tree, show, hash-object without -w).
  The commit goes into the render input hash (new commit -> rebuild) and into <mp4>.qc.json (template_commit).

Holds (state/*.json {"globeflip": {"until": epoch_s, "reason": ...}}; expire by themselves):
  state/build_hold.json   globeflip_render_watch builds nothing for GlobeFlip
  state/upload_hold.json  rz_auto_upload uploads nothing for GlobeFlip

  rz_ggt.py status
  rz_ggt.py hold [--days 7] [--reason R]
  rz_ggt.py release [--slugs a,b] [--dry-run]
     1. template check (refuses on drift)
     2. supersede every current GlobeFlip upload of those slugs: gate queue item -> state "superseded" (never flipped; video
        stays private, NOT deleted), upload record -> state superseded + moved to <sha>.superseded_<videoId>.json (so the topic
        can upload again), its cover queue item -> superseded. Refuses for a video the gate already scheduled/published.
     3. state/ggt_release.json force_after[slug] = now  -> rebuild even on the same inputs; an older QC pass never uploads
     4. clears build + upload holds (until -> past)
"""
import argparse, glob, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_common as rz  # noqa: E402

GIT_DIR = os.environ.get("GGT_GIT_DIR", "/workspace/flipcut-archive")
BRANCH = os.environ.get("GGT_BRANCH", "box/ggt-template-v2")
TPL_PREFIX = "next6/eng_test/ggt_template/"
TPL_DIR = os.environ.get("GGT_TPL_DIR", "/workspace/next6/eng_test/ggt_template")
HOLDS = {"build": "build_hold.json", "upload": "upload_hold.json"}
RELEASE = "ggt_release.json"
GATE_Q = lambda: os.path.join(rz.ROOT, "flipcut", "publish_queue.json")  # noqa: E731
FLIPPED = ("scheduled", "published", "done_external", "flip_uncertain", "flipping")


def _sp(p):
    return os.path.join(rz.ROOT, "state", p)


def _j(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def git(*a, timeout=20):
    r = subprocess.run(["git", "-C", GIT_DIR] + list(a), capture_output=True, text=True, timeout=timeout,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    return r.returncode, r.stdout.strip()


def branch_head():
    """-> (sha|None, source)."""
    try:
        c, out = git("ls-remote", "origin", f"refs/heads/{BRANCH}", timeout=25)
        if c == 0 and out:
            return out.split()[0], "ls-remote origin"
    except (OSError, subprocess.TimeoutExpired):
        pass
    for ref, src in ((f"refs/remotes/origin/{BRANCH}", f"local remote-tracking origin/{BRANCH} ({GIT_DIR})"),
                     (f"refs/heads/{BRANCH}", f"local branch {BRANCH} ({GIT_DIR})")):
        try:
            c, out = git("rev-parse", "--verify", "-q", ref)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if c == 0 and out:
            return out, src
    return None, "branch head unresolvable"


def drift(sha):
    """Files under the branch's ggt_template that differ in (or are missing from) the /workspace copy. [] = identical."""
    c, out = git("ls-tree", "-r", sha, TPL_PREFIX)
    if c != 0:
        return [f"ls-tree failed for {sha[:12]}"]
    bad = []
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        blob = meta.split()[2]; rel = path[len(TPL_PREFIX):]
        if "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        local = os.path.join(TPL_DIR, rel)
        if not os.path.isfile(local):
            bad.append(f"{rel}: missing in {TPL_DIR}"); continue
        r = subprocess.run(["git", "hash-object", "--no-filters", local], capture_output=True, text=True)
        if r.stdout.strip() != blob:
            bad.append(f"{rel}: /workspace copy != {sha[:7]}")
    return bad


def template_state():
    """{ok, commit, source, drift[], reason}. ok = head known and the /workspace copy equals it file by file."""
    sha, src = branch_head()
    if not sha:
        return dict(ok=False, commit=None, source=src, drift=[], reason=f"cannot resolve {BRANCH} head ({src})")
    d = drift(sha)
    return dict(ok=not d, commit=sha, source=src, drift=d,
                reason=None if not d else f"{TPL_DIR} does not match {BRANCH}@{sha[:7]}: {d[:4]}")


def held(kind, ch="globeflip", now=None):
    h = (_j(_sp(HOLDS[kind])) or {}).get(ch) or {}
    try:
        return float(h.get("until") or 0) > (now or time.time()), h.get("reason")
    except (TypeError, ValueError):
        return False, None


def set_hold(kind, until, reason, ch="globeflip"):
    p = _sp(HOLDS[kind]); d = _j(p) or {}
    d[ch] = dict(until=until, reason=reason, set_at=rz.iso())
    rz.atomic_write_json(p, d)


def force_after(tid):
    return float(((_j(_sp(RELEASE)) or {}).get("force_after") or {}).get(tid) or 0)


def current_records(tid, ch="globeflip"):
    out = []
    for p in glob.glob(os.path.join(rz.ROOT, "uploads", ch, "*.json")):
        r = _j(p) or {}
        if r.get("topic_id") == tid and r.get("video_id") and r.get("state") != "superseded":
            out.append((p, r))
    return out


def approved_slugs():
    return sorted((_j(p) or {}).get("topic_id") for p in glob.glob(os.path.join(rz.ROOT, "approvals", "globeflip", "*.approved.json"))
                  if (_j(p) or {}).get("approved_by"))


def gate_update(vid, **kw):
    """Locked update of one publish-gate queue item (fc_publish_queue.Locked from the gate repo)."""
    lib = os.environ.get("RZ_GATE_LIB", "/home/box/routinizer/repos/flipcut-archive-routinizer/routinizer")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import fc_publish_queue as pq
    with pq.Locked() as q:
        if vid in q["items"]:
            q["items"][vid].update(kw)


def supersede(tid, dry=False, reason="rebuilt on the upgraded GGT template (rz_ggt release)"):
    import rz_ai_queue as aiq
    done = []
    q = (_j(GATE_Q()) or {}).get("items", {})
    for p, r in current_records(tid):
        vid = r["video_id"]; gs = (q.get(vid) or {}).get("state")
        if gs in FLIPPED:
            raise SystemExit(f"REFUSED: {tid} {vid} gate state {gs} (already scheduled/public) - not superseding; handle by hand")
        done.append(vid)
        if dry:
            continue
        gate_update(vid, state="superseded", prev_state=gs, superseded_at=rz.iso(), superseded_reason=reason)
        r.update(state="superseded", superseded_at=rz.iso(), superseded_reason=reason, prev_state=r.get("state"))
        new = os.path.join(os.path.dirname(p), f"{r['video_sha256']}.superseded_{vid}.json")
        os.replace(p, new)            # move (never delete): the topic/sha can upload again
        rz.atomic_write_json(new, r)
        items = aiq.load("shorts_studio")
        for it in items.values():
            if it.get("step") == "cover" and it.get("videoId") == vid and it.get("status") != "superseded":
                it.update(status="superseded", superseded_at=rz.iso(), prev_status=it.get("status"))
        aiq.save("shorts_studio", items)
    return done


def release(slugs, dry=False):
    t = template_state()
    if not t["ok"]:
        raise SystemExit(f"REFUSED: template check failed - {t['reason']}")
    out = dict(template=t["commit"], source=t["source"], superseded={})
    for s in slugs:
        out["superseded"][s] = supersede(s, dry)
    if not dry:
        p = _sp(RELEASE); d = _j(p) or {}
        fa = d.setdefault("force_after", {}); now = time.time()
        for s in slugs:
            fa[s] = now
        d.setdefault("history", []).append(dict(at=rz.iso(), slugs=slugs, template=t["commit"], superseded=out["superseded"]))
        rz.atomic_write_json(p, d)
        for k in HOLDS:
            set_hold(k, time.time() - 1, f"released by rz_ggt release ({rz.iso()}, template {t['commit'][:7]})")
    return out


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    h = sub.add_parser("hold"); h.add_argument("--days", type=float, default=7); h.add_argument("--reason", default="awaiting GGT template upgrade")
    r = sub.add_parser("release"); r.add_argument("--slugs"); r.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "status":
        t = template_state()
        print(json.dumps(dict(template=t, build_hold=held("build"), upload_hold=held("upload"),
                              episodes={s: dict(uploads=[r["video_id"] for _, r in current_records(s)], force_after=force_after(s))
                                        for s in approved_slugs()}), ensure_ascii=False, indent=1))
    elif a.cmd == "hold":
        for k in HOLDS:
            set_hold(k, time.time() + a.days * 86400, a.reason)
        print("held build+upload for globeflip:", a.reason)
    else:
        slugs = a.slugs.split(",") if a.slugs else approved_slugs()
        print(json.dumps(release(slugs, a.dry_run), ensure_ascii=False, indent=1))
        print("DRY RUN (nothing changed)" if a.dry_run else "released: holds cleared; the watchers rebuild, QC and upload private on their normal cycles")


if __name__ == "__main__":
    main()
