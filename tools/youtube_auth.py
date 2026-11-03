"""Hidden Systems YouTube OAuth (channel UCVmFq5azypW651i7pZJdcUg, Google account daily25311@gmail.com) — separate from the shorts-studio token.
Uses its own Desktop OAuth client (GCP project hidden-shorts-513608, owned by the channel account) (client JSON path only; secret never printed).
  python3 tools/youtube_auth.py url        -> writes ~/.hiddensystems/pending.json (PKCE verifier, state) and prints the consent URL
  python3 tools/youtube_auth.py listen     -> loopback listener on 127.0.0.1:8765 (use when signing in from the box's own browser)
  python3 tools/youtube_auth.py exchange "<full redirected URL or code>"  -> saves token (600) + store backup, verifies channel
  python3 tools/youtube_auth.py status     -> what is configured + which channel the token belongs to (no secrets)
Scopes: youtube.upload + youtube.readonly only. Uploader use: YOUTUBE_CLIENT_SECRETS=<client> YOUTUBE_TOKEN=~/.hiddensystems/youtube_token.json"""
import base64, hashlib, http.server, json, os, secrets, shutil, sys, time, urllib.parse, urllib.request
CLIENT = os.environ.get("YOUTUBE_CLIENT_SECRETS", os.path.expanduser("~/.hiddensystems/client_secret.json"))
HOME = os.path.expanduser("~/.hiddensystems"); TOKEN = os.path.join(HOME, "youtube_token.json"); PENDING = os.path.join(HOME, "pending.json")
BACKUP = "/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/hiddensystems"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
REDIRECT = "http://127.0.0.1:8765"; EXPECT_CHANNEL_ID = "UCVmFq5azypW651i7pZJdcUg"   # upload target (owner, 2026-11-03 17:49 KST)

def client():
    j = json.load(open(CLIENT)); c = j.get("installed") or j.get("web") or j; return c["client_id"], c["client_secret"]

def secure_write(path, obj):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True); os.chmod(os.path.dirname(path), 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump(obj, f, indent=2)
    os.chmod(path, 0o600)

def url():
    cid, _ = client(); v = secrets.token_urlsafe(48); st = secrets.token_hex(16)
    ch = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    secure_write(PENDING, {"verifier": v, "state": st, "redirect": REDIRECT, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    q = {"client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": " ".join(SCOPES), "access_type": "offline",
         "prompt": "consent select_account", "state": st, "code_challenge": ch, "code_challenge_method": "S256", "include_granted_scopes": "false"}
    print("https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(q))

def _post(u, data):
    r = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode(), headers={"content-type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp: return json.load(resp)
    except urllib.error.HTTPError as e: return json.load(e)

def _channel(access):
    r = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"authorization": "Bearer " + access})
    with urllib.request.urlopen(r, timeout=30) as resp: items = json.load(resp).get("items", [])
    return [{"id": i["id"], "title": i["snippet"]["title"], "handle": i["snippet"].get("customUrl")} for i in items]

def exchange(arg):
    p = json.load(open(PENDING)); code = arg
    if arg.startswith("http"):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(arg).query)
        if qs.get("error"): sys.exit("consent error: " + qs["error"][0])
        if qs.get("state", [""])[0] != p["state"]: sys.exit("state mismatch - run `url` again and use the newest link")
        code = qs["code"][0]
    cid, sec = client()
    j = _post("https://oauth2.googleapis.com/token", {"client_id": cid, "client_secret": sec, "code": code, "code_verifier": p["verifier"],
                                                      "redirect_uri": p["redirect"], "grant_type": "authorization_code"})
    if "refresh_token" not in j: sys.exit(f"code exchange failed: {j.get('error')} {j.get('error_description', '')}")
    chans = _channel(j["access_token"])
    tok = {"refresh_token": j["refresh_token"], "scope": j.get("scope"), "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "refresh_token_expires_in": j.get("refresh_token_expires_in"), "channels": chans}
    secure_write(TOKEN, tok); os.makedirs(BACKUP, exist_ok=True); b = os.path.join(BACKUP, "youtube_token.json"); shutil.copyfile(TOKEN, b)
    try: os.chmod(b, 0o600)
    except OSError: pass  # store fs ignores chmod
    os.remove(PENDING)
    print("saved", TOKEN, "(600) + backup", b); print("scope:", tok["scope"]); print("channels on this account:", chans)
    if j.get("refresh_token_expires_in"): print(f"NOTE: refresh token expires in {int(j['refresh_token_expires_in'])//86400} days (OAuth app in Testing mode)")
    check(chans)

def check(chans):
    """Upload target guard: the token must belong to channel EXPECT_CHANNEL_ID. Returns True/False and prints the verdict."""
    ok = any(c.get("id") == EXPECT_CHANNEL_ID for c in chans)
    print(f"CHANNEL CHECK: {'OK' if ok else 'FAIL'} - expected {EXPECT_CHANNEL_ID}, token has {[c.get('id') for c in chans]}"
          + ("" if ok else " (wrong Google account / brand channel chosen - do not upload)"))
    return ok

def listen():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            full = REDIRECT + self.path; ok = "code=" in self.path
            self.send_response(200 if ok else 400); self.send_header("content-type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write("로그인 완료. 창을 닫아도 됩니다.".encode() if ok else b"login failed")
            if ok: exchange(full); raise SystemExit
        def log_message(self, *a): pass
    print("listening on", REDIRECT); http.server.HTTPServer(("127.0.0.1", 8765), H).serve_forever()

def status():
    print("client json:", CLIENT, "exists" if os.path.exists(CLIENT) else "MISSING")
    if not os.path.exists(TOKEN): print("token: missing (", TOKEN, ")"); return
    t = json.load(open(TOKEN)); cid, sec = client()
    j = _post("https://oauth2.googleapis.com/token", {"client_id": cid, "client_secret": sec, "refresh_token": t["refresh_token"], "grant_type": "refresh_token"})
    print("token:", TOKEN, "mode", oct(os.stat(TOKEN).st_mode & 0o777), "| refresh:", "ok" if "access_token" in j else j.get("error"))
    if "access_token" in j:
        chans = _channel(j["access_token"]); print("channels:", chans)
        if not check(chans): sys.exit(4)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"url": url, "listen": listen, "status": status}.get(cmd, lambda: exchange(sys.argv[2]))()
