"""Offline tests for rz_notify_mail + rz_gmail_auth (no network, nothing sent)."""
import io, json, os, sys, tempfile, urllib.parse
T = tempfile.mkdtemp(); os.environ["RZ_MAIL_SENDS"] = "1"  # exercise the kept Gmail implementation
os.environ.update(RZ_NOTIFY_CFG=f"{T}/notify.json", RZ_GMAIL_TOKEN=f"{T}/gmail_token.json", RZ_ALERTS=f"{T}/alerts.jsonl",
                                          GYMFORM_DIR=f"{T}/gym", GYMFORM_BACKUP=f"{T}/bk")
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import rz_notify_mail as M, rz_gmail_auth as A
from PIL import Image
json.dump({"smtp_user": "a@example.com", "notify_to": "a@example.com"}, open(f"{T}/notify.json", "w"))

# 1) token missing -> no network, one alert, deduped per day
r = M.send("s", "b", []); assert r["sent"] is False and r["error"] == "gmail_token_missing" and r["alerted"], r
r2 = M.send("s", "b", []); assert r2["alerted"] is False
assert len(open(f"{T}/alerts.jsonl").read().strip().splitlines()) == 1

# 2) attachment fitting: big noisy PNG gets downscaled under limit; non-image over budget dropped
big = f"{T}/sheet.png"; Image.frombytes("RGB", (1600, 1600), os.urandom(1600 * 1600 * 3)).save(big)
blob = f"{T}/clip.mp4"; open(blob, "wb").write(os.urandom(300_000))
files, notes = M.fit_attachments([big], limit=2_000_000)
assert sum(len(f[2]) for f in files) <= 2_000_000 and any("downscaled" in n for n in notes), notes
files, notes = M.fit_attachments([big, blob], limit=os.path.getsize(big) + 1000)
assert [f[0] for f in files] == ["sheet.png"] and any("clip.mp4 dropped" in n for n in notes), notes

# 3) recipient is ALWAYS notify_to; dry run touches no network
m, files, _ = M.build_message("subj", "body", [big], M.load_cfg()); assert m["To"] == "a@example.com"
assert M.send("subj", "body", [big], dry_run=True)["dry_run"]

# 4) mocked send path: refresh -> upload send; invalid_grant -> expired alert
calls = []
def fake(req, timeout=60):
    calls.append(req.full_url)
    if "oauth2" in req.full_url: return (200, {"access_token": "AT"}) if fake.ok else (400, {"error": "invalid_grant"})
    assert req.headers["Content-type"] == "message/rfc822" and b"To: a@example.com" in req.data
    return 200, {"id": "m1"}
json.dump({"client_id": "c", "client_secret": "s", "refresh_token": "r", "scope": M.SCOPE}, open(M.TOKEN, "w"))
M._http = fake; fake.ok = True
r = M.send("subj", "body", [big]); assert r["sent"] and r["id"] == "m1" and calls[-1] == M.SEND_URL, r
fake.ok = False; r = M.send("subj", "body", []); assert r["error"] == "gmail_token_expired" and r["alerted"], r

# 5) auth helper: URL has gmail.send only + PKCE, pending saved 0600, redirected-URL parsing
cs = f"{T}/cs.json"; json.dump({"installed": {"client_id": "cid", "client_secret": "sec", "project_id": "p"}}, open(cs, "w"))
A.URLFILE = f"{T}/url.txt"; u = A.make_url(cs); q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
assert q["scope"] == [M.SCOPE] and q["code_challenge_method"] == ["S256"] and q["access_type"] == ["offline"] and "sec" not in u
assert oct(os.stat(A.PENDING).st_mode & 0o777) == "0o600"
st = json.load(open(A.PENDING))["state"]
assert A.parse_code(f"http://localhost:8766/?state={st}&code=4/abc&scope=x") == ("4/abc", st, None)
assert A.parse_code("4/abc") == ("4/abc", None, None)
print("test_notify_mail OK")
