"""SFX for SPOT INK: paper, pen and one drawer. Additions on top of nfmt.snd.

Everything is synthesised; the mix still goes through the repo's -14 LUFS master.
"""
import numpy as np

from ..snd import (SR, Track, master, _fft_filter, _norm, _noise, _t, fade, thump,  # noqa: F401
                   tick, slam, tinkle, whoosh_down, bell)
TWO_PI = 2 * np.pi


def step():
    """A foot on a wooden floor: very short, no tail."""
    a = thump(96, 0.16, click=0.16, seed=41)
    return fade(_norm(a), 0.002, 0.05)


def pop():
    """Thought-bubble pop: fast upward blip."""
    dur = 0.09
    t = _t(dur)
    f = 380 * (1 + 2.4 * (t / dur))
    y = np.sin(TWO_PI * np.cumsum(f) / SR) * np.exp(-t / 0.022)
    y += 0.25 * _fft_filter(_noise(dur, 12), 2400, "band") * np.exp(-t / 0.008)
    return fade(_norm(y), 0.001, 0.02)


def reset():
    """Two dry tones falling: the sound of a device forgetting."""
    dur = 0.42
    t = _t(dur)
    f = np.where(t < 0.16, 720.0, 480.0)
    y = np.sin(TWO_PI * np.cumsum(f) / SR) * np.exp(-t / 0.12)
    y *= np.minimum(1.0, np.minimum(t / 0.004, (dur - t) / 0.05))
    return _norm(y) * 0.8


def scratch():
    """Pen scratching out a word: band-passed noise chopped at 36 Hz."""
    dur = 0.3
    t = _t(dur)
    n = _fft_filter(_noise(dur, 27), 3200, "band")
    chop = 0.55 + 0.45 * np.sin(TWO_PI * 36 * t)
    env = np.minimum(1.0, np.minimum(t / 0.01, (dur - t) / 0.05))
    return fade(_norm(n * chop * env), 0.002, 0.03)


def paper():
    """A sheet being set down: dull, short, mostly below 1.5 kHz."""
    dur = 0.16
    t = _t(dur)
    n = _fft_filter(_noise(dur, 33), 900, "band")
    return fade(_norm(n * np.exp(-t / 0.05)), 0.004, 0.04)
