"""Style 2 (spot ink) as one of the six registered formats.

`nfmt.spot.scene.SpotInk` is the episode: it owns the eight scenes and the drawing life of
each beat, and it hangs both the SFX map and the frame generator on the renderer it returns.
This module only names it for `nfmt.build` (id, deliverable, duration window, style gate) so
the shared build command can drive it like the other five.
"""
from ..spot import captions as spot_captions
from ..spot.scene import SpotInk


class SpotInkFormat(SpotInk):
    key = "spot_ink"
    captions_cls = spot_captions.Captions
    dur_range = (15.0, 22.5)
    out_name = "hs_style2_spot_ink.mp4"
    style_gate = "spot"
    style_frames = 15
    voice = None          # channel default (en-US-AndrewMultilingualNeural)
    rate = "+8%"

    def renderer(self, words, windows, total, caps):
        return SpotInk.renderer(self, words, windows, total, caps)
