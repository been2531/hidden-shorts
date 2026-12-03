#!/usr/bin/env python3
"""net - one HTTP policy for everything the film downloads.

The render box's modules each grew their own `urlopen`: a tile fetched once, a
Commons search, an Overpass query.  On a desk that is fine; on a CI runner a
single 503 used to end a plate with a truncated file, or - worse - a scene fell
back to something that looked finished.

So every download in the engine goes through here:

  retry     up to LONGFORM_NET_TRIES (4) attempts for a transient failure -
            408/425/429/5xx, a reset connection, a DNS blip, a timeout - with
            exponential backoff (LONGFORM_NET_BACKOFF, 1.5 s base).
  loud      a permanent failure (404 and the rest of 4xx except the two above)
            raises at once: asking again cannot help, and the plate must be
            reported as missing instead of quietly becoming something else.
  named     NetError carries the URL and every attempt's reason, so `engine.plates`
            can print the list of plates/URLs that could not be built.

No retry loop anywhere else in the engine.
"""
from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

UA = os.environ.get("LONGFORM_UA") or (
    "HiddenSystemsX-longform/3.0 (render; +https://github.com/been2531/hidden-shorts)")
DEFAULT_TRIES = int(os.environ.get("LONGFORM_NET_TRIES", "4"))
DEFAULT_BACKOFF = float(os.environ.get("LONGFORM_NET_BACKOFF", "1.5"))
DEFAULT_TIMEOUT = float(os.environ.get("LONGFORM_NET_TIMEOUT", "60"))
RETRY_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


class NetError(RuntimeError):
    """A download that did not happen.  Says which URL and why, every attempt."""

    def __init__(self, url: str, attempts: list[str]):
        self.url = url
        self.attempts = list(attempts)
        super().__init__(f"{url}: " + " | ".join(self.attempts))


def _sleep(i: int, backoff: float) -> None:
    # deterministic: a test can set LONGFORM_NET_BACKOFF=0 and run instantly
    if backoff > 0:
        time.sleep(min(30.0, backoff ** i))


def request(url: str, *, data: bytes | None = None, headers: dict | None = None,
            timeout: float | None = None, tries: int | None = None,
            backoff: float | None = None, accept: tuple = (200,)) -> tuple[int, bytes]:
    """One URL, retried while the failure is worth retrying.  Returns (status, body)."""
    hdr = {"User-Agent": UA, "Accept": "*/*"}
    hdr.update(headers or {})
    tries = DEFAULT_TRIES if tries is None else max(1, int(tries))
    backoff = DEFAULT_BACKOFF if backoff is None else float(backoff)
    timeout = DEFAULT_TIMEOUT if timeout is None else float(timeout)
    reasons: list[str] = []
    for i in range(tries):
        if i:
            _sleep(i, backoff)
        try:
            req = urllib.request.Request(url, data=data, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                if r.status in accept:
                    return r.status, body
                reasons.append(f"HTTP {r.status}")
        except urllib.error.HTTPError as e:
            reasons.append(f"HTTP {e.code}")
            if e.code not in RETRY_STATUS:
                raise NetError(url, reasons) from None
        except (urllib.error.URLError, socket.timeout, ConnectionError, TimeoutError) as e:
            reason = getattr(e, "reason", e)
            reasons.append(f"{type(e).__name__}: {str(reason)[:120]}")
    raise NetError(url, reasons)


def get(url: str, **kw) -> int:
    """GET a URL, return its status; the body is dropped unless `keep` is set."""
    return request(url, **kw)[0]


def get_bytes(url: str, **kw) -> bytes:
    return request(url, **kw)[1]


def get_json(url: str, params: dict | None = None, **kw) -> dict:
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    status, body = request(url, **kw)
    try:
        return json.loads(body.decode("utf-8"))
    except Exception as e:
        raise NetError(url, [f"status {status}", f"not JSON: {type(e).__name__}"]) from None


def post(url: str, data: bytes, *, headers: dict | None = None, **kw) -> tuple[int, bytes]:
    hdr = {"Content-Type": "application/x-www-form-urlencoded"}
    hdr.update(headers or {})
    return request(url, data=data, headers=hdr, **kw)


def owns(url: str) -> bool:
    """True when a URL is one this engine is allowed to fetch (http/https)."""
    return url.startswith("https://") or url.startswith("http://")
