"""6. publish: READY mp4 + metadata -> YouTube private + scheduled (publishAt).

DISABLED by config (publish.enabled=false) until the owner verifies quality:
the module then only reports 'disabled' and touches nothing (no token read,
no network).  When enabled it calls the existing uploader
(tools/youtube_upload.py: token /home/box/.hiddensystems/youtube_token.json,
channel check UCVmFq5azypW651i7pZJdcUg, private + publishAt, refuses to upload
twice) and records the result.  Thumbnails are never set here."""
from __future__ import annotations

import json
import subprocess
import sys

from ..common import DONE, FAILED, ROOT, Module

EXPECT_CHANNEL = "UCVmFq5azypW651i7pZJdcUg"


class Publish(Module):
    name = "publish"
    version = 1

    def inputs(self, ctx):
        return [ROOT / "out" / ctx["ep"] / "READY.json", ROOT / "publish" / f"{ctx['ep']}.json"]

    def extra(self, ctx):
        return {"enabled": bool(ctx["cfg"]["publish"].get("enabled"))}

    def outputs(self, ctx):
        return []

    def run(self, ctx):
        pc = ctx["cfg"]["publish"]
        if not pc.get("enabled"):
            return {"state": "disabled", "why": ["publish.enabled=false (owner has not verified quality)"]}
        if pc.get("channel_id") != EXPECT_CHANNEL:
            return {"state": FAILED, "why": [f"config channel {pc.get('channel_id')} != Hidden Systems"],
                    "wake_reason": "publish wrong channel"}
        ready = ROOT / "out" / ctx["ep"] / "READY.json"
        if not ready.exists() or not json.loads(ready.read_text()).get("qa_pass"):
            return {"state": FAILED, "why": ["no READY (qa_pass) for this episode"], "wake_reason": "publish without READY"}
        meta = ROOT / "publish" / f"{ctx['ep']}.json"
        order = list(pc.get("order") or [])
        if ctx["ep"] in order:
            before = order[:order.index(ctx["ep"])]
            waiting = [e for e in before if not list((ROOT / "publish").glob(f"{e}.*.upload.json"))]
            if waiting:     # owner's upload order: earlier episodes go first
                return {"state": "deferred", "why": [f"upload order: waiting for {', '.join(waiting)}"]}
        cmd = [sys.executable, str(ROOT / pc.get("uploader", "tools/youtube_upload.py")), str(meta), "--confirm-upload"]
        pa = json.loads(meta.read_text()).get("publish_at_kst")
        if pa:
            cmd += ["--publish-at-kst", pa]
        else:
            cmd += ["--no-schedule"]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        tail = "\n".join((p.stdout or "").splitlines()[-6:])
        if p.returncode != 0:
            # uploader exit codes: 2 refused/validation, 3 auth, 4 wrong channel, 5 API
            return {"state": FAILED, "why": [f"uploader exit {p.returncode}"], "info": {"tail": tail},
                    "wake_reason": f"upload failed exit {p.returncode}"}
        return {"state": DONE, "info": {"tail": tail}}
