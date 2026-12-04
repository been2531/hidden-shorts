"""The house colour law in one place (owner 2026-11-19, the OBJECT X-RAY sheet).

    paper   #F6F3EB     the sheet
    matte   #DEDED6     anything that is only the comparison / the background of a picture
    mid     #8A8A86     a comparison's line and its label
    ink     #141414     the element the sentence is about — the one line that matters
    red     #E63946     ONE point per screen, never a field of it

`morph_rail` defined these first; they live here so a second format (H2 `rank_reveal`) can share
them without importing the 3 700-line morph_rail module — and without a circular import, because
`nfmt.formats` is imported *by* morph_rail.
"""

PAPER = (246, 243, 235)   # #F6F3EB  cream drafting paper
INK = (20, 20, 20)        # #141414  the subject of the sentence
MATTE = (222, 222, 214)   # #DEDED6  the comparison / a flat silhouette
MID = (138, 138, 134)     # #8A8A86  a comparison's line and its label
RED = (230, 57, 70)       # #E63946  one point per screen
TRACK = (240, 237, 230)   # the empty part of a comparison bar — the sheet, one shade down
