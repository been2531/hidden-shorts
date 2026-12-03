#!/usr/bin/env python3
"""One Telegram message per CI run (@jh_bots_alert_bot), with the comparison sheet attached.

env: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   (repo secrets; never printed)
     OUT_DIR (default ci_out), EPISODES (space separated), RUN_URL
     JOB_STATUS (success|failure|cancelled|skipped), RUN_EVENT (workflow_dispatch|pull_request)
     UPLOAD_ENABLED (true|false)

The message is built from the same verdicts the job's exit code used (tools/ci_common), plus
publish/upload_results.json. It is sent even when the render failed, the upload failed or the
channel guard tripped: those are exactly the runs the owner must hear about. A Telegram outage
prints a warning and exits 0, so the alert step never turns a successful render into a red run.
"""
from __future__ import annotations

import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_common as C  # noqa: E402

CAPTION_LIMIT = 1024


def _load(path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _is_longform(out: str, eps: list[str]) -> bool:
    """True when the sidecars this message describes are longform.qa/1.0."""
    for e in eps:
        doc = _load(os.path.join(out, f"{e}{C.SIDECAR_SUFFIX}"))
        if str(doc.get("schema") or "").startswith(C.LONGFORM_SCHEMA_PREFIX):
            return True
    return False


def build_text(out: str, eps: list[str], env=os.environ) -> tuple[str, bool]:
    """(message, ok). ok is False when the job, the QC or the upload is not clean."""
    up = _load(os.path.join(out, "upload_results.json"))
    job_ok = env.get("JOB_STATUS", "failure") == "success"
    ok = job_ok
    lines = []
    for e in eps:
        v = C.verdict(out, e)
        ok = ok and v["status"] != "FAIL"
        tally = f"{v['qa_pass']}/{v['qa_total']}" if v["qa_total"] else "-"
        dur = f"{round(v['duration'])}s" if v.get("duration") else "-"
        row = f"{e}: {v['status']} ({dur}, QA {tally}, style {v['style']})"
        if v["fails"]:
            row += " - " + ", ".join(v["fails"])
        u = (up.get("videos") or {}).get(e)
        if u:
            row += f"\n  {u.get('state')}" + (f": {u.get('studio')}" if u.get("studio") else "")
            for cap in u.get("captions") or []:
                row += f"\n  caption {cap.get('lang')}: {cap.get('state')}"
            th = u.get("thumbnail")
            if th:
                row += f"\n  thumbnail {th.get('file')}: {th.get('state')}"
        elif e in (up.get("blocked") or []):
            row += "\n  blocked: protected episode id (hs_f1-hs_f6 never auto-upload)"
        elif v["status"] == "FAIL":
            row += "\n  upload skipped (QC fail)"
        elif env.get("UPLOAD_ENABLED") != "true":
            row += "\n  not uploaded (" + ("pull_request run" if env.get("RUN_EVENT") == "pull_request"
                                           else "upload off") + ")"
        lines.append(row)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST")
    form = "longform" if (env.get("RUN_FORMAT") == "longform" or _is_longform(out, eps)) else "nfmt"
    label = ("Hidden Systems longform (16:9)" if form == "longform"
             else "Hidden Systems nfmt re-render")
    head = f"✅ {label} done" if ok else f"❌ {label} failed"
    misses = [w for w, k in (("caption", "caption_warnings"), ("thumbnail", "thumbnail_warnings"))
              if ok and up.get(k)]
    if misses:
        head += " (" + " & ".join(f"{w} warning" for w in misses) + ")"
    if up.get("publish_at") and ok and up.get("videos"):
        nxt = ("next: it publishes itself at " + str((up.get("publish_at") or {}).get("kst"))
               + " - check the scheduled video in Studio")
    elif ok and up.get("videos"):
        nxt = "next: check the private video in Studio and make it public yourself"
    elif ok:
        nxt = "next: review the mp4s from the run artifacts"
    else:
        nxt = "next: check the failing items in the run and fix them"
    extra = []
    if up.get("error"):
        extra.append(f"upload problem: {up['error']}")
    if up.get("caption_errors"):
        extra.append("caption problem: " + "; ".join(up["caption_errors"])[:600])
    if up.get("caption_warnings"):
        # the run is green: only the caption track was skipped (token scope), the film is fine
        extra.append("caption warning (not fatal): " + "; ".join(up["caption_warnings"])[:600])
    if up.get("thumbnail_errors"):
        extra.append("thumbnail problem: " + "; ".join(up["thumbnail_errors"])[:600])
    if up.get("thumbnail_warnings"):
        # the run is green: only the still was skipped (channel permission), the film is fine
        extra.append("thumbnail warning (not fatal): " + "; ".join(up["thumbnail_warnings"])[:600])
    if up.get("skipped"):
        extra.append("already on the channel (same title, not uploaded again): " + ", ".join(up["skipped"]))
    task = ("longform 16:9 pipeline" if form == "longform" else "Hidden Systems nfmt shorts CI")
    text = "\n".join([head, "bot: @jh_bots_alert_bot", f"task: {task}",
                      f"time: {now}", *lines, *extra, nxt,
                      "mp4s: downloadable from the run page", env.get("RUN_URL", "")]).strip()
    return text, ok


def post(api: str, method: str, fields: dict, files: dict | None = None, tries: int = 2) -> int:
    """One Telegram API call; retries once on a network error, never prints the token."""
    last = None
    for i in range(tries):
        try:
            if files:
                b = "----hidden" + uuid.uuid4().hex
                body = b""
                for k, v in fields.items():
                    body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                for k, (name, blob) in files.items():
                    body += (f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\n'
                             f"Content-Type: image/jpeg\r\n\r\n").encode() + blob + b"\r\n"
                body += f"--{b}--\r\n".encode()
                req = urllib.request.Request(f"{api}/{method}", body,
                                             {"Content-Type": f"multipart/form-data; boundary={b}"})
            else:
                req = urllib.request.Request(f"{api}/{method}", urllib.parse.urlencode(fields).encode())
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status
        except Exception as e:  # noqa: BLE001 - the alert step must not fail the run
            last = e
            if i < tries - 1:
                time.sleep(2)
    raise last


def main() -> int:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    out = os.environ.get("OUT_DIR") or "ci_out"
    eps = (os.environ.get("EPISODES") or "").split()
    if not eps:
        eps = sorted({p.name[: -len(C.SIDECAR_SUFFIX)] for p in Path(out).glob(f"*{C.SIDECAR_SUFFIX}")})
    text, ok = build_text(out, eps)
    print(text)
    if not (token and chat):
        print("::warning::TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID are not set on this repo; no message sent")
        return 0
    api = f"https://api.telegram.org/bot{token}"
    sheet = os.path.join(out, "ci_sheet.jpg")
    try:
        if os.path.isfile(sheet):
            blob = open(sheet, "rb").read()
            if len(text) <= CAPTION_LIMIT:
                print("telegram sendPhoto", post(api, "sendPhoto", {"chat_id": chat, "caption": text},
                                                 {"photo": ("sheet.jpg", blob)}))
            else:
                print("telegram sendMessage", post(api, "sendMessage",
                                                   {"chat_id": chat, "text": text[:4000],
                                                    "disable_web_page_preview": "true"}))
                print("telegram sendPhoto", post(api, "sendPhoto", {"chat_id": chat},
                                                 {"photo": ("sheet.jpg", blob)}))
        else:
            print("telegram sendMessage", post(api, "sendMessage",
                                               {"chat_id": chat, "text": text[:4000],
                                                "disable_web_page_preview": "true"}))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::Telegram send failed ({type(e).__name__}); the run result is in the job log",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
