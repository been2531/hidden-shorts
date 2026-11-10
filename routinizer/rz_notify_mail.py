#!/usr/bin/env python3
"""Script-only e-mail to 중현 님 via the Gmail API (HTTPS; SMTP 465/587 is blocked on the box). No bot turn, no SMTP.
- Recipient is ALWAYS notify_to from /home/box/.gymform/notify.json (never a caller-supplied address).
- Token: /home/box/.gymform/gmail_token.json (made by rz_gmail_auth.py; scope gmail.send only). Refreshed over HTTPS per send.
- Attachments: total <= 20 MB; PNG/JPEG are downscaled to fit, anything else that does not fit is dropped (noted in the body).
- Token missing / expired / revoked / API error -> ONE alert line per (kind, day) in state/alerts_for_routinizer.jsonl, no exception.
- Never prints tokens.
CLI:  rz_notify_mail.py send --subject S --body B [--attach FILE ...] [--dry-run]
      rz_notify_mail.py check      # token present + refresh + NO-SEND probe (message without recipient -> 400 = API ok)"""
import argparse, base64, datetime as dt, io, json, mimetypes, os, sys, urllib.error, urllib.parse, urllib.request
from email.message import EmailMessage

CFG = os.environ.get("RZ_NOTIFY_CFG", "/home/box/.gymform/notify.json")
TOKEN = os.environ.get("RZ_GMAIL_TOKEN", "/home/box/.gymform/gmail_token.json")
ALERTS = os.environ.get("RZ_ALERTS", "/home/box/routinizer/state/alerts_for_routinizer.jsonl")
SCOPE = "https://www.googleapis.com/auth/gmail.send"
SEND_URL = "https://gmail.googleapis.com/upload/gmail/v1/users/me/messages/send?uploadType=media"
MAX_ATTACH = 20 * 1024 * 1024
KST = dt.timezone(dt.timedelta(hours=9))
REAUTH = "python3 /home/box/routinizer/oauth/gymform_gmail_auth.py url  (then 중현 님 approves on his phone)"


def _now(): return dt.datetime.now(KST)


def alert(kind, message, **extra):
    """Append one alert line; dedup per (kind, KST day) so a failing pipeline cannot spam the queue."""
    key = f"gymform_mail:{kind}:{_now():%Y%m%d}"
    try:
        with open(ALERTS, encoding="utf-8") as f:
            if any(json.loads(l).get("key") == key for l in f if l.strip()): return False
    except FileNotFoundError: pass
    os.makedirs(os.path.dirname(ALERTS), exist_ok=True)
    rec = {"at": _now().isoformat(timespec="seconds"), "watcher": "rz_notify_mail", "kind": kind, "key": key,
           "severity": "error", "message": message, **extra}
    with open(ALERTS, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return True


def load_cfg():
    c = json.load(open(CFG)); to = c.get("notify_to")
    if not to or "@" not in to: raise ValueError(f"notify_to missing in {CFG}")
    return c


def _http(req, timeout=60):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: body = json.loads(e.read() or b"{}")
        except ValueError: body = {}
        return e.code, body


def access_token():
    """-> (token, None) or (None, (kind, message)). Never raises for auth problems."""
    if not os.path.exists(TOKEN): return None, ("gmail_token_missing", f"Gmail API token missing ({TOKEN}). Re-auth: {REAUTH}")
    t = json.load(open(TOKEN))
    if SCOPE not in (t.get("scope") or ""): return None, ("gmail_token_scope", f"token lacks {SCOPE}. Re-auth: {REAUTH}")
    body = urllib.parse.urlencode(dict(client_id=t["client_id"], client_secret=t["client_secret"], refresh_token=t["refresh_token"],
                                       grant_type="refresh_token")).encode()
    code, r = _http(urllib.request.Request(t.get("token_uri", "https://oauth2.googleapis.com/token"), data=body), 30)
    if code == 200 and r.get("access_token"): return r["access_token"], None
    err = r.get("error") if isinstance(r, dict) else None
    kind = "gmail_token_expired" if err in ("invalid_grant", "unauthorized_client") else "gmail_token_refresh_failed"
    return None, (kind, f"Gmail token refresh failed ({code} {err}). Re-auth: {REAUTH}")


def _shrink_image(data, ctype, budget):
    """Downscale PNG/JPEG until it fits budget bytes; returns (bytes, ctype) or None."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)); im.load()
    fmt = "PNG" if ctype == "image/png" else "JPEG"
    for _ in range(12):
        im = im.resize((max(1, int(im.width * 0.75)), max(1, int(im.height * 0.75))), Image.LANCZOS)
        b = io.BytesIO(); (im.save(b, "PNG", optimize=True) if fmt == "PNG" else im.convert("RGB").save(b, "JPEG", quality=85))
        if b.tell() <= budget: return b.getvalue(), ctype
    if fmt == "PNG":  # last resort: JPEG of the smallest size
        b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=80)
        if b.tell() <= budget: return b.getvalue(), "image/jpeg"
    return None


def fit_attachments(paths, limit=MAX_ATTACH):
    """-> (list of (filename, ctype, bytes), notes). Over budget: non-images dropped first, then PNG/JPEG downscaled."""
    items, notes = [], []
    for p in paths:
        if not p or not os.path.isfile(p): notes.append(f"missing attachment: {os.path.basename(str(p))}"); continue
        ct = mimetypes.guess_type(p)[0] or "application/octet-stream"
        items.append([os.path.basename(p), ct, open(p, "rb").read()])
    def total(): return sum(len(i[2]) for i in items)
    # 1) drop non-image extras (e.g. a preview mp4) largest first; 2) downscale images; 3) drop whatever still does not fit
    for it in sorted([i for i in items if i[1] not in ("image/png", "image/jpeg")], key=lambda i: -len(i[2])):
        if total() <= limit: break
        items.remove(it); notes.append(f"{it[0]} dropped ({len(it[2])//1024} KB, over the 20 MB limit)")
    for it in sorted([i for i in items if i[1] in ("image/png", "image/jpeg")], key=lambda i: -len(i[2])):
        if total() <= limit: break
        budget = len(it[2]) - (total() - limit)
        r = _shrink_image(it[2], it[1], max(budget, 1)) if budget > 0 else None
        if r: notes.append(f"{it[0]} downscaled {len(it[2])//1024} KB -> {len(r[0])//1024} KB"); it[2], it[1] = r[0], r[1]
        if r and r[1] == "image/jpeg" and it[0].lower().endswith(".png"): it[0] = it[0][:-4] + ".jpg"
    for it in sorted(items, key=lambda i: -len(i[2])):
        if total() <= limit: break
        items.remove(it); notes.append(f"{it[0]} dropped ({len(it[2])//1024} KB, over the 20 MB limit)")
    return [tuple(i) for i in items], notes


def build_message(subject, body, attachments, cfg):
    files, notes = fit_attachments(attachments)
    m = EmailMessage(); m["To"] = cfg["notify_to"]; m["From"] = cfg.get("smtp_user") or cfg["notify_to"]; m["Subject"] = subject
    m.set_content(body + ("\n\n" + "\n".join(notes) if notes else ""))
    for name, ct, data in files:
        mt, _, st = ct.partition("/"); m.add_attachment(data, maintype=mt, subtype=st or "octet-stream", filename=name)
    return m, files, notes


def send(subject, body, attachments=(), dry_run=False):
    """Send to notify_to only. Returns a dict; never raises for auth/API problems (writes an alert instead).

    Owner reports moved to Telegram (2026-11-10). Live Gmail sends stay disabled unless
    RZ_MAIL_SENDS=1 (kept for unit tests and emergency). dry_run still builds the message.
    """
    if os.environ.get("RZ_MAIL_SENDS") != "1" and not dry_run:
        return {"backend": "gmail_api", "sent": False, "disabled": "replaced_by_telegram"}
    cfg = load_cfg(); m, files, notes = build_message(subject, body, list(attachments or ()), cfg)
    raw = m.as_bytes(); res = {"backend": "gmail_api", "to": cfg["notify_to"], "bytes": len(raw), "attachments": [f[0] for f in files], "notes": notes}
    if dry_run: return {**res, "dry_run": True}
    at, err = access_token()
    if err: return {**res, "sent": False, "error": err[0], "alerted": alert(err[0], err[1])}
    code, r = _http(urllib.request.Request(SEND_URL, data=raw, method="POST",
                                           headers={"Authorization": "Bearer " + at, "Content-Type": "message/rfc822"}), 120)
    if code == 200 and r.get("id"): return {**res, "sent": True, "id": r["id"]}
    e = (r or {}).get("error", {}) if isinstance(r, dict) else {}
    reasons = [d.get("reason") for d in e.get("details", []) if isinstance(d, dict)] if isinstance(e, dict) else []
    msg = e.get("message", "") if isinstance(e, dict) else str(e)
    kind = "gmail_api_disabled" if "SERVICE_DISABLED" in reasons or "has not been used" in msg else "gmail_send_failed"
    return {**res, "sent": False, "error": kind, "alerted": alert(kind, f"Gmail send {code}: {msg[:300]}")}


def check():
    """No-send probe: token refresh + POST a message with NO recipient (Gmail answers 400 'Recipient address required')."""
    at, err = access_token()
    if err: return {"ok": False, "error": err[0], "message": err[1]}
    m = EmailMessage(); m["Subject"] = "probe (no recipient, never delivered)"; m.set_content("probe")
    code, r = _http(urllib.request.Request(SEND_URL, data=m.as_bytes(), method="POST",
                                           headers={"Authorization": "Bearer " + at, "Content-Type": "message/rfc822"}), 30)
    msg = ((r or {}).get("error") or {}).get("message", "") if isinstance(r, dict) else ""
    if code == 400 and ("ecipient" in msg or "To header" in msg): return {"ok": True, "probe": "token valid, Gmail API enabled, gmail.send granted (nothing sent)"}
    if code == 200: return {"ok": True, "warning": "unexpected 200 on recipient-less probe"}
    return {"ok": False, "code": code, "message": msg[:300]}


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("send"); s.add_argument("--subject", required=True); s.add_argument("--body", default="")
    s.add_argument("--attach", action="append", default=[]); s.add_argument("--dry-run", action="store_true")
    sp.add_parser("check")
    a = ap.parse_args()
    out = send(a.subject, a.body, a.attach, a.dry_run) if a.cmd == "send" else check()
    print(json.dumps(out, ensure_ascii=False)); sys.exit(0 if out.get("sent") or out.get("ok") or out.get("dry_run") else 1)


if __name__ == "__main__":
    main()
