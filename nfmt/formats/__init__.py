"""The @HiddenSystemsX formats, keyed by the id used on the command line.

    1  paper_diagram   MinutePhysics family — one page, one mechanism, pen and ink
    2  spot_ink        ink character (concept A) on cream paper, one job per episode
    3  minimal_icon    Sprouts/Tapakapa family — pure white, heavy ink icons
    4  doodle_story    Ice Cream Sandwich/Domics family — white page, thick-pen dog
    5  quiz_pe         Practical Engineering quiz family — real photo + 3 choices
    6  kurzgesagt      pastel flat vector family — rounded shapes, pillow labels
    H2 rank_reveal    the data ranking: ten entries counted down, one table at the end

Every format exposes the same duck-typed surface that `nfmt.build` drives:

    scenes          [{"text": narration, "hold": extra seconds}]
    pads            {"lead","gap","tail"}            (nfmt.engine.build_track)
    captions_cls    (words, total[, cuts]) -> .report()
    renderer(...)   -> .frames()  [.sfx(trk, words, windows, total)]
    encode          dict passed to nfmt.build.encode
    dur_range       QA duration window
    out_name        deliverable file name        voice/rate   optional per-format overrides
    style_gate      "paper" | "vec" | "spot" | None
"""
from .paper_diagram import PaperDiagram
from .minimal_icon import MinimalIcon
from .doodle_story import DoodleStory
from .kurzgesagt import Kurzgesagt
from .spot_ink import SpotInkFormat
from .rank_reveal import RankReveal

try:
    from q5.format_quiz import Quiz
except Exception as _e:                      # pragma: no cover — style 5 lives in ../q5
    Quiz = None
    _QUIZ_ERR = _e

FORMATS = {
    "paper_diagram": PaperDiagram,
    "spot_ink": SpotInkFormat,
    "minimal_icon": MinimalIcon,
    "doodle_story": DoodleStory,
    "kurzgesagt": Kurzgesagt,
    "rank_reveal": RankReveal,
}
if Quiz is not None:
    FORMATS["quiz_pe"] = Quiz
