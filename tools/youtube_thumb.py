"""Set a custom thumbnail on a Hidden Systems video (channel UCVmFq5azypW651i7pZJdcUg ONLY).
Reuses tools/youtube_upload.py auth (token file in HS_YT_HOME, default ~/.hiddensystems, never printed).
Guards: channels.list(mine) must be the Hidden Systems channel AND videos.list must show the video on that channel.
Usage: python3 tools/youtube_thumb.py VIDEO_ID path.jpg [--dry-run]   (jpg/png, <= 2 MB)
Exit: 0 ok · 2 bad file · 3 token · 4 wrong channel/video · 5 API error (error printed verbatim)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import youtube_upload as U

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; dry = '--dry-run' in sys.argv
    if len(a) != 2: print(__doc__); return 2
    vid, path = a
    if not os.path.exists(path) or os.path.getsize(path) > 2 * 1024 * 1024: print('bad file (missing or > 2 MB):', path); return 2
    try:
        at, scopes, _ = U.access_token(); ch = U.check_channel(at)
    except U.Fail as e: print(e); return e.code
    U.log('channel OK:', ch, '| scopes:', [s.rsplit('/', 1)[-1] for s in scopes])
    st, _, r = U._http('GET', f'{U.API}/videos', {'part': 'snippet,status', 'id': vid}, headers={'authorization': 'Bearer ' + at})
    it = (r.get('items') or [None])[0] if st == 200 else None
    if not it or it['snippet']['channelId'] != U.EXPECT_CHANNEL_ID:
        print('VIDEO CHECK FAIL:', st, (it or {}).get('snippet', {}).get('channelId'), str(r)[:200]); return 4
    U.log('video OK:', vid, '|', it['snippet']['title'], '|', it['status'].get('privacyStatus'))
    if dry: U.log('dry-run: thumbnail not set'); return 0
    ct = 'image/png' if path.lower().endswith('.png') else 'image/jpeg'
    st, _, r = U._http('POST', 'https://www.googleapis.com/upload/youtube/v3/thumbnails/set', {'videoId': vid, 'uploadType': 'media'},
                       raw=open(path, 'rb').read(), headers={'authorization': 'Bearer ' + at, 'content-type': ct})
    if st != 200: print('thumbnails.set FAILED:', st, json.dumps(r)[:600]); return 5
    U.log('thumbnails.set OK:', json.dumps(r.get('items', r))[:400]); return 0

if __name__ == '__main__': sys.exit(main())
