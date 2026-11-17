"""Piecewise-linear time remap for story tracks / pings / sfx (used when an
opening shot is prepended or beats are re-budgeted)."""
from __future__ import annotations


def remap(t, pts):
    """pts: [(t_old, t_new), ...] sorted by t_old; linear between, clamped."""
    if t <= pts[0][0]:
        return pts[0][1] + (t - pts[0][0])
    for (a, A), (b, B) in zip(pts, pts[1:]):
        if a <= t <= b:
            return A + (B - A) * (t - a) / (b - a) if b > a else A
    return pts[-1][1] + (t - pts[-1][0])


def remap_tracks(tracks, pts):
    return {k: [[round(remap(kk[0], pts), 4)] + list(kk[1:]) for kk in v] for k, v in tracks.items()}
