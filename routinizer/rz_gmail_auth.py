#!/usr/bin/env python3
"""Gmail API (gmail.send ONLY) auth for the gymform result mail, same PKCE + localhost pattern as oauth/hidden_reauth.py.
Stdlib only. Never prints secrets. Stores /home/box/.gymform/gmail_token.json (0600) + backup in the persistent store.
  url    [--client shortslabs|hidden|PATH]  make a consent URL (pending state saved 0600) -> oauth/gymform_gmail_auth_url.txt
  listen [--timeout S]                      wait on http://localhost:8766 for the redirect (works when approved in the box browser)
  finish "<redirected URL or code>"          phone flow: 중현 님 approves, the phone shows 'localhost refused' -> he copies that
                                            address-bar URL and it is passed here
After saving it runs rz_notify_mail.check() (no-send probe)."""
import argparse, base64, hashlib, http.server, json, os, secrets, shutil, sys, time, urllib.error, urllib.parse, urllib.request
D = os.environ.get("GYMFORM_DIR", "/home/box/.gymform")
TOKEN = os.path.join(D, "gmail_token.json"); PENDING = os.path.join(D, "gmail_auth_pending.json")
BACKUP = os.environ.get("GYMFORM_BACKUP", "/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/gymform")
URLFILE = "/home/box/routinizer/oauth/gymform_gmail_auth_url.txt"
CLIENTS = {"shortslabs": "/home/box/.config/shorts-labs/client_secret.json", "hidden": "/home/box/.hiddensystems/client_secret.json"}
PORT = 8766; REDIR = f"http://localhost:{PORT}"; SCOPE = "https://www.googleapis.com/auth/gmail.send"


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(fd, json.dumps(obj).encode()); os.close(fd)
    os.replace(path + ".new", path); os.chmod(path, 0o600)


def make_url(client="shortslabs"):
    cs_path = CLIENTS.get(client, client); raw = json.load(open(cs_path)); cs = raw.get("installed") or raw["web"]
    ver = secrets.token_urlsafe(64); chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(dict(
        client_id=cs["client_id"], redirect_uri=REDIR, response_type="code", scope=SCOPE, access_type="offline", prompt="consent",
        state=state, code_challenge=chal, code_challenge_method="S256", login_hint="daily25310@gmail.com"))
    wjson(PENDING, dict(client_id=cs["client_id"], client_secret=cs["client_secret"], token_uri=cs.get("token_uri", "https://oauth2.googleapis.com/token"),
                        project_id=cs.get("project_id"), client_src=cs_path, verifier=ver, state=state, redirect=REDIR, created=time.time()))
    try: open(URLFILE, "w").write(url)
    except OSError: pass
    return url


def parse_code(s):
    s = s.strip()
    if "://" in s or s.startswith("/?") or "code=" in s:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(s if "://" in s else "http://x" + (s if s.startswith("/") else "/?" + s)).query)
        return q.get("code", [None])[0], q.get("state", [None])[0], q.get("error", [None])[0]
    return s, None, None


def exchange(code, state=None):
    p = json.load(open(PENDING))
    if state is not None and state != p["state"]: raise SystemExit("ERROR state mismatch (URL from an older consent link?) - run `url` again")
    body = urllib.parse.urlencode(dict(code=code, client_id=p["client_id"], client_secret=p["client_secret"], redirect_uri=p["redirect"],
                                       grant_type="authorization_code", code_verifier=p["verifier"])).encode()
    try: tok = json.load(urllib.request.urlopen(urllib.request.Request(p["token_uri"], data=body), timeout=30))
    except urllib.error.HTTPError as e: raise SystemExit(f"ERROR token exchange {e.code} {json.loads(e.read() or b'{}').get('error')}")
    if "refresh_token" not in tok: raise SystemExit("ERROR no refresh_token")
    if SCOPE not in tok.get("scope", ""): raise SystemExit(f"ERROR gmail.send not granted (got: {tok.get('scope')}) - tick the checkbox on the consent page")
    if os.path.exists(TOKEN): shutil.copy2(TOKEN, TOKEN + time.strftime(".bak_%Y%m%d_%H%M%S"))
    rec = dict(client_id=p["client_id"], client_secret=p["client_secret"], token_uri=p["token_uri"], project_id=p.get("project_id"),
               refresh_token=tok["refresh_token"], scope=tok.get("scope"), account="daily25310@gmail.com",
               savedAt=time.strftime("%Y-%m-%dT%H:%M:%S%z"), refresh_token_expires_in=tok.get("refresh_token_expires_in"))
    wjson(TOKEN, rec)
    try: wjson(os.path.join(BACKUP, "gmail_token.json"), rec)
    except OSError as e: print("WARN backup failed:", e)
    os.remove(PENDING)
    print("SAVED", TOKEN, "scope:", rec["scope"], "| refresh_token_expires_in:", rec["refresh_token_expires_in"] or "none (no 7-day limit)")
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import rz_notify_mail
    print("probe:", json.dumps(rz_notify_mail.check(), ensure_ascii=False))


def listen(timeout):
    p = json.load(open(PENDING)); res = {}
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query)
            if q.get("state", [None])[0] != p["state"]: s.send_response(400); s.end_headers(); return
            res.update(q); s.send_response(200); s.end_headers(); s.wfile.write(b"OK - you can close this tab.")
        def log_message(s, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", PORT), H); srv.timeout = 5; end = time.time() + timeout
    while not res and time.time() < end and os.path.exists(PENDING): srv.handle_request()
    if not res: raise SystemExit("no redirect received (timeout or finished elsewhere)")
    if "code" not in res: raise SystemExit(f"ERROR {res.get('error')}")
    exchange(res["code"][0], res["state"][0])


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("url"); u.add_argument("--client", default="shortslabs")
    l = sp.add_parser("listen"); l.add_argument("--timeout", type=int, default=86400)
    f = sp.add_parser("finish"); f.add_argument("redirected")
    a = ap.parse_args()
    if a.cmd == "url": print(make_url(a.client))
    elif a.cmd == "listen": listen(a.timeout)
    else:
        code, state, err = parse_code(a.redirected)
        if err or not code: raise SystemExit(f"ERROR consent returned {err or 'no code'}")
        exchange(code, state)


if __name__ == "__main__":
    main()
