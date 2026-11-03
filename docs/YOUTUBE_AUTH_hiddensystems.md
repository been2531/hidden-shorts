# YouTube auth — Hidden Systems

**Upload target (owner, 2026-11-03 17:49 KST): channel `UCVmFq5azypW651i7pZJdcUg` — https://www.youtube.com/channel/UCVmFq5azypW651i7pZJdcUg — Google account `daily25311@gmail.com`.** Not @hiddensystemsx (superseded). `tools/youtube_auth.py` (`exchange`/`status`) verifies the token's channel id equals `UCVmFq5azypW651i7pZJdcUg`; `status` exits 4 on mismatch.
Status: **PREPARED, waiting on owner consent** (no token yet; nothing uploaded).

- OAuth client: existing Desktop ("installed") client in GCP project `ai-workspace-configurator`, file `~/.config/shorts-labs/client_secret.json` (reused, not copied; secret never printed). Redirect: loopback only (`http://127.0.0.1:8765`), PKCE S256.
- Publishing status: **almost certainly "Testing"** — the shorts-studio refresh token saved 2026-10-15 was dead by 2026-10-22 (`youtube_token.expired_1022.json`), exactly Google's 7-day Testing-mode limit. Can't be read without Cloud Console access.
- Scopes: `youtube.upload`, `youtube.readonly` only.
- Token: `/home/box/.hiddensystems/youtube_token.json` (dir 700, file 600) + backup `/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/hiddensystems/youtube_token.json`. The shorts-studio token in `~/.config/shorts-labs/` is untouched and never used.
- Tool: `tools/youtube_auth.py url | listen | exchange "<redirect URL>" | status`.
- Uploader reuse: `YOUTUBE_CLIENT_SECRETS=~/.config/shorts-labs/client_secret.json YOUTUBE_TOKEN=/home/box/.hiddensystems/youtube_token.json npm run upload -- <bundle>` (in /workspace/wt-upload). Do not run its `login` subcommand for this channel (it requests 4 scopes and writes the default path unless YOUTUBE_TOKEN is set).

## Owner steps
1. Google Cloud Console (signed in as the account that owns project `ai-workspace-configurator`, i.e. the shorts-studio side) → APIs & Services → **OAuth consent screen / Google Auth Platform → Audience** → **Test users → Add users** → add `daily25311@gmail.com` → Save. (Alternative: "Publish app" to In production → tokens stop expiring after 7 days; Google shows an "unverified app" warning for sensitive YouTube scopes, the user clicks Advanced → continue.)
2. Open the consent URL (consent_url.txt) in any browser, choose **daily25311@gmail.com** (if it has several channels/brand accounts, pick channel `UCVmFq5azypW651i7pZJdcUg`), allow both permissions. "Google hasn't verified this app" → Advanced → Go to … (unsafe) is expected for a Testing app.
3. The browser then lands on `http://127.0.0.1:8765/?state=…&code=…` and shows "This site can't be reached" — that is expected. Copy the **whole address-bar URL** and send it in chat (within ~10 min; the code is single-use). The bot runs `exchange`. (Or do step 2 inside the box desktop browser while `listen` runs — then it completes automatically.)
4. Bot verifies with `status` that the token's channel id is `UCVmFq5azypW651i7pZJdcUg` (CHANNEL CHECK: OK), and reports scope + whether it expires in 7 days (Testing).
