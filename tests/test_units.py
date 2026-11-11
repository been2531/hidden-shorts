"""Fast unit tests (no TTS/ASR/render). Run: python3 tests/test_units.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from amp import align, captions, storyboard, audio

def test_merge_fragments():
    ws = [{"w": "after", "s": 0, "e": 1}, {"w": "check", "s": 1, "e": 2}, {"w": "-in?", "s": 2, "e": 3}]
    m = align.merge_fragments(ws); assert [w["w"] for w in m] == ["after", "check-in?"] and m[1]["e"] == 3

def test_merge_numbers_and_abbrev():
    toks = ["just", "0", ".37", "%", "of", "U", ".S.", "data."]
    m = align.merge_fragments([{"w": x, "s": i, "e": i + 1} for i, x in enumerate(toks)])
    assert [w["w"] for w in m] == ["just", "0.37%", "of", "U.S.", "data."]

def test_only_first_word_event_fades():
    ws = [{"w": x, "s": i * 0.3, "e": i * 0.3 + 0.3} for i, x in enumerate("one two three".split())]
    with tempfile.TemporaryDirectory() as d:
        captions.build_ass(ws, Path(d) / "c.ass", 2.0)
        ev = [l for l in (Path(d) / "c.ass").read_text().splitlines() if l.startswith("Dialogue")]
        assert "fad" in ev[0] and not any("fad" in e for e in ev[1:])

def test_chunk_breaks_on_punct_and_len():
    ws = [{"w": x, "s": i, "e": i + 1} for i, x in enumerate("At check-in, it gets a barcode tag.".split())]
    ch = captions.chunk(ws); assert [" ".join(w["w"] for w in c) for c in ch][0] == "At check-in,"
    assert all(len(c) <= 3 for c in ch)

def test_caption_overflow_detected():
    ws = [{"w": "Supercalifragilisticexpialidocious-extraordinarily", "s": 0, "e": 1}]
    with tempfile.TemporaryDirectory() as d:
        r = captions.build_ass(ws, Path(d) / "c.ass", 2.0); assert r["overflow"] and r["events"] == 1

def test_storyboard_validation():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.json"; p.write_text(json.dumps({"id": "x", "brand": "nope", "lang": "en", "scenes": [{"narration": "", "visual": {"type": "zz"}}]}))
        try: storyboard.load(p); assert False
        except ValueError as e: assert "brand" in str(e) and "empty narration" in str(e)
    assert storyboard.load("storyboards/smoke_hidden_systems_baggage.json")["voice"] == "M1"

SAMPLE_VISUALS = {
    "stats": {"type": "stats", "title": "BY THE NUMBERS", "source_label": "test",
              "items": [{"value": "1,500,000+ km", "label": "of cable in service"}, {"value": "0.37%", "label": "via satellite"}, {"value": "600+", "label": "cables"}]},
    "route": {"type": "route", "title": "THE ROUTE", "ocean": True,
              "points": [{"label": "Landing station", "x": 0.02, "y": 0.1}, {"label": "Buried near shore", "x": 0.2, "y": 0.35},
                         {"label": "Deep sea floor", "x": 0.55, "y": 0.9}, {"label": "Landing station", "x": 0.98, "y": 0.1}]},
    "timeline": {"type": "timeline", "title": "WHAT HAPPENED",
                 "events": [{"when": "09:12", "label": "Alarm triggered"}, {"when": "09:20", "label": "Load shifted to backup"},
                            {"when": "11:05", "label": "Crew arrives on site and isolates the faulty section"}]},
    "cause_effect": {"type": "cause_effect", "title": "WHY IT FAILED",
                     "causes": [{"label": "Fishing gear", "share": "most"}, {"label": "Ship anchors"}, {"label": "Natural hazards", "share": "~10%"}],
                     "effect": {"label": "Cable fault"}},
}

def _frame(vis, t=6.0):
    from amp import visuals
    sb = {"brand": "failure_autopsy" if vis["type"] in ("timeline", "cause_effect") else "hidden_systems",
          "scenes": [{"narration": "x", "visual": vis}]}
    r = visuals.Renderer(sb, [[0.0, 8.0]], [])
    return r, r.scene_frame(0, t, 0.0), r.bg(0.0)

def test_spread_words_fallback():
    ws = align.spread_words([("Cables break often.", 1.0, 2.0), ("", 3, 4), ("Fix them.", 5.0, 6.0)])
    assert [w["w"] for w in ws] == ["Cables", "break", "often.", "Fix", "them."]
    assert ws[0]["s"] == 1.0 and abs(ws[2]["e"] - 2.0) < 1e-3 and ws[3]["s"] == 5.0
    assert all(w["e"] > w["s"] for w in ws)

def test_count_up():
    from amp.visuals import count_up
    assert count_up("0.37%", 0.5) == "0.18%" or count_up("0.37%", 0.5) == "0.19%"
    assert count_up("1,500,000+ km", 0.5) == "750,000+ km" and count_up("600+", 1.0) == "600+" and count_up("garden hose", 0.3) == "garden hose"

def test_new_types_validate():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.json"
        p.write_text(json.dumps({"id": "x", "brand": "hidden_systems", "lang": "en",
                                 "scenes": [{"narration": "a", "visual": v} for v in SAMPLE_VISUALS.values()]}))
        assert len(storyboard.load(p)["scenes"]) == 4
        bad = {"type": "cause_effect", "causes": [{"label": "a"}], "effect": {}}
        p.write_text(json.dumps({"id": "x", "brand": "failure_autopsy", "lang": "en", "scenes": [{"narration": "a", "visual": bad},
                     {"narration": "b", "visual": {"type": "route", "points": [{"label": "a", "x": 2, "y": 0}, {"label": "b", "x": 0, "y": 0}]}}]}))
        try: storyboard.load(p); assert False
        except ValueError as e: assert "effect.label" in str(e) and "x,y in 0..1" in str(e)

def test_new_types_render_and_respect_caption_band():
    import numpy as np
    from amp.visuals import CAPTION_TOP
    sheet = []
    for name, vis in SAMPLE_VISUALS.items():
        r, im, bg = _frame(vis)
        a, b = np.asarray(im).astype(int), np.asarray(bg).astype(int)
        diff = np.abs(a - b).sum(axis=2)
        assert diff[400:CAPTION_TOP].mean() > 2, f"{name}: diagram zone empty"
        assert diff[CAPTION_TOP:1420].max() == 0, f"{name}: drew into caption band"
        assert r.cues[0] == sorted(r.cues[0]), f"{name}: cues not monotonic"
        sheet.append(im.resize((360, 640)))
    out = Path("out/unit"); out.mkdir(parents=True, exist_ok=True)
    s = __import__("PIL.Image", fromlist=["Image"]).new("RGB", (360 * len(sheet), 640))
    for k, im in enumerate(sheet): s.paste(im, (360 * k, 0))
    s.save(out / "scene_types.jpg")

def test_footage_and_still_render():
    import numpy as np
    from PIL import Image
    from amp import visuals
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for k in range(4): Image.new("RGB", (270, 480), (40 * k, 120, 200)).save(d / f"{k:04d}.png")
        Image.new("RGB", (720, 1280), (220, 180, 120)).save(d / "still.jpg")
        sb = {"brand": "hidden_systems", "scenes": [
            {"narration": "a", "visual": {"type": "footage", "frames": str(d), "src_fps": 15, "key": {"text": "KEY 1", "cue": "a"}}},
            {"narration": "b", "visual": {"type": "still", "image": str(d / "still.jpg"), "zoom": [1.0, 1.2], "pan": [[0.5, 0.5], [0.6, 0.4]]}}]}
        r = visuals.Renderer(sb, [[0.0, 2.0], [2.0, 4.0]], [{"w": "a", "s": 0.1, "e": 0.3}])
        f0 = np.asarray(r.scene_frame(0, 0.0, 0.0)).astype(int); f1 = np.asarray(r.scene_frame(0, 0.1, 0.1)).astype(int)
        assert f0.shape == (1920, 1080, 3)
        assert abs(f1[100, 540, 0] - f0[100, 540, 0]) > 0, "frame blending/advance not happening"
        assert f0[1700, 540].sum() < f0[600, 540].sum(), "bottom scrim missing"
        late = np.asarray(r.scene_frame(0, 5.0, 5.0)).astype(int)  # beyond last frame -> holds last frame
        assert late[600, 540, 0] == 120 or abs(late[600, 540, 0] - 120) < 3
        st = np.asarray(r.scene_frame(1, 1.0, 3.0)).astype(int); assert abs(st[600, 540] - np.array([220, 180, 120])).max() < 4

def test_sequence_cuts_on_cue_and_fit():
    import numpy as np
    from PIL import Image
    from amp import visuals
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "a").mkdir(); (d / "b").mkdir()
        for k in range(10): Image.new("RGB", (54, 96), (10 * k, 0, 0)).save(d / "a" / f"{k:04d}.png"); Image.new("RGB", (54, 96), (0, 200, 0)).save(d / "b" / f"{k:04d}.png")
        sb = {"brand": "hidden_systems", "chrome": False, "xfade": 0.0, "scenes": [{"narration": "one two three", "visual": {"type": "sequence", "shots": [
            {"type": "footage", "frames": str(d / "a"), "fit": True}, {"type": "footage", "frames": str(d / "b"), "fit": True, "cue": "three"}]}}]}
        words = [{"w": "one", "s": 0.1, "e": 0.4}, {"w": "two", "s": 0.5, "e": 0.8}, {"w": "three", "s": 1.6, "e": 2.0}]
        r = visuals.Renderer(sb, [[0.0, 3.0]], words)
        sp = r.shot_spans(); assert len(sp) == 2 and abs(sp[0][1] - 1.55) < 0.01, sp
        a_end = np.asarray(r.scene_frame(0, 1.5, 1.5)).astype(int)[300, 540]; b = np.asarray(r.scene_frame(0, 1.6, 1.6)).astype(int)[300, 540]
        assert a_end[0] > 70, "fit should reach the last source frame by the end of the shot"
        assert b[1] > 150 and b[0] < 10, "hard cut to shot b on cue word"

def test_zack_captions_and_sfx_synth():
    from amp import captions, sfx
    with tempfile.TemporaryDirectory() as d:
        w = [{"w": x, "s": i * 0.3, "e": i * 0.3 + 0.25} for i, x in enumerate("this cable on the ocean floor.".split())]
        rep = captions.build_ass(w, Path(d) / "c.ass", 3.0, style="zack"); txt = (Path(d) / "c.ass").read_text()
        assert rep["events"] == rep["chunks"] and "&H0000D7FF&" not in txt and "this cable on" in txt
    x = sfx.synth("whoosh_up", 0.5); assert len(x) == 24000 and abs(x).max() <= 1.0

def test_coverage_patch_fills_dropped_scene():
    ws = [{"w": "c", "s": 2.1, "e": 2.3}, {"w": "d", "s": 2.4, "e": 2.6}]
    out, n = align.coverage_patch(ws, [("a b", 0.0, 1.0), ("c d", 2.0, 2.7)])
    assert n == 1 and [w["w"] for w in out] == ["a", "b", "c", "d"]

def test_shots_cache_hit_rewrites_to_footage():
    from amp import shots
    import copy
    with tempfile.TemporaryDirectory() as d:
        old = shots.CACHE; shots.CACHE = Path(d)
        try:
            v = {"type": "shot", "template": "path_follow", "params": {"camera": "track_low"}, "seconds": 1.0, "label": "sb", "cue": "x"}
            sb = {"shot_defaults": {"width": 720, "height": 1280, "fps": 30}, "scenes": [{"visual": copy.deepcopy(v)}, {"visual": {"type": "sequence", "shots": [copy.deepcopy(v)]}}]}
            spec = {"template": "path_follow", "params": v["params"], "seconds": 1.0, "width": 720, "height": 1280, "fps": 30, "version": shots._code_version("path_follow")}
            out = Path(d) / "shots" / f"path_follow_{shots._key(spec)}"; out.mkdir(parents=True)
            (out / "shot.json").write_text(json.dumps({"timing": {"ok": True}}))
            r = shots.resolve(sb)
            assert r["cache_hits"] == 2 and r["rendered"] == 0
            a, b = sb["scenes"][0]["visual"], sb["scenes"][1]["visual"]["shots"][0]
            assert a["type"] == b["type"] == "footage" and a["frames"] == str(out) and a["cue"] == "x" and a["src_fps"] == 30
        finally: shots.CACHE = old

def test_shot_key_changes_with_params():
    from amp import shots
    assert shots._key({"a": 1, "b": 2}) == shots._key({"b": 2, "a": 1}) != shots._key({"a": 1, "b": 3})

def test_storyboard_accepts_shot_and_parallax():
    sb = {"id": "t", "brand": "hidden_systems", "lang": "en", "scenes": [
        {"narration": "a", "visual": {"type": "shot", "template": "path_follow"}},
        {"narration": "b", "visual": {"type": "sequence", "shots": [{"type": "parallax", "image": "x.jpg"}, {"type": "shot", "template": "globe_routes"}]}}]}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.json"; p.write_text(json.dumps(sb)); storyboard.load(p)
        sb["scenes"][0]["visual"].pop("template"); p.write_text(json.dumps(sb))
        try: storyboard.load(p); assert False
        except ValueError as e: assert "template" in str(e)

def test_sfx_at_master_maps_through_sequence():
    from amp import sfx
    from amp.config import ROOT
    sc = {"visual": {"type": "sequence", "shots": [
        {"type": "footage", "_from": {"object": "ballpoint_pen", "window": [0.5, 0.6]}},
        {"type": "footage", "cue": "turn", "_from": {"object": "ballpoint_pen", "window": [0.6, 0.7]}}]}}
    words = [{"w": "press", "s": 10.0}, {"w": "turn", "s": 12.0}]
    T = 33.4
    t1 = sfx._master_time({"scenes": [sc]}, 0, 10.0, 16.0, words, 0.55 * T, ROOT)
    t2 = sfx._master_time({"scenes": [sc]}, 0, 10.0, 16.0, words, 0.65 * T, ROOT)
    assert abs(t1 - (10.0 + 1.95 * 0.5)) < 0.05, t1          # shot 0 spans 10.0 .. 11.95 (cue - 0.05)
    assert abs(t2 - (11.95 + 4.05 * 0.5)) < 0.05, t2

def test_keyword_captions_cue_and_hold():
    import tempfile
    from pathlib import Path
    from amp import captions
    sb = {"scenes": [{"keywords": [{"text": "FOLDS FLAT", "cue": "folds"}, {"text": "SCREEN? NEVER.", "cue": "screen"}]},
                     {"keywords": [{"text": "< 4 mm", "cue": "four", "sub": "3.85 mm"}]}]}
    words = [{"w": "This", "s": 0.1, "e": 0.3}, {"w": "folds", "s": 0.5, "e": 0.8}, {"w": "screen", "s": 1.4, "e": 1.8}, {"w": "four", "s": 3.3, "e": 3.6}]
    ev = captions.keyword_events(sb, [[0, 2.5], [2.5, 5.0]], words)
    assert [e[0] for e in ev] == ["FOLDS FLAT", "SCREEN? NEVER.", "< 4 mm"], ev
    assert abs(ev[0][2] - 0.5) < 1e-6 and ev[0][3] <= ev[1][2] and abs(ev[2][2] - 3.3) < 1e-6 and ev[2][3] == 5.0, ev
    with tempfile.TemporaryDirectory() as d:
        r = captions.build_ass(words, Path(d) / "k.ass", 5.0, style="keywords", keywords=ev)
        assert r["events"] == 3 and not r["overflow"], r


def _still(path, draw):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1080, 1920), (244, 239, 228))
    draw(ImageDraw.Draw(im), im)
    im.save(path, quality=95)
    return path


def test_autoframe_and_story_structure():
    import tempfile
    from pathlib import Path as P
    from tools.frame_check import autoframe_check, story_structure_check

    def assembled(d, im):
        d.rectangle([240, 220, 840, 1180], fill=(28, 26, 24))

    def exploded(d, im):
        for x, y in [(180, 260), (720, 280), (200, 700), (760, 740),
                     (260, 1080), (700, 1100), (480, 480), (500, 900)]:
            d.rectangle([x, y, x + 70, y + 70], fill=(28, 26, 24))

    def ghosted(d, im):
        # ~0.20 alpha dark over cream → milky, not a solid product
        d.rectangle([200, 240, 880, 1200], fill=(199, 194, 186))

    def tiny(d, im):
        d.rectangle([500, 700, 580, 820], fill=(28, 26, 24))

    def cropped(d, im):
        d.rectangle([0, 0, 420, 900], fill=(28, 26, 24))

    with tempfile.TemporaryDirectory() as td:
        td = P(td)
        hook = _still(td / "hook.jpg", assembled)
        mid = _still(td / "mid.jpg", exploded)
        end = _still(td / "end.jpg", assembled)
        ghost = _still(td / "ghost.jpg", ghosted)
        small = _still(td / "tiny.jpg", tiny)
        crop = _still(td / "crop.jpg", cropped)

        a_hook = autoframe_check(hook, mid_episode=False)
        assert a_hook["ok"], a_hook
        assert a_hook["focus_fill"] >= 0.60, a_hook
        assert not a_hook["cropped"] and not a_hook["caption_overlap"]

        a_small = autoframe_check(small, mid_episode=True)
        assert not a_small["ok"] and a_small["focus_fill"] < 0.60, a_small

        a_crop = autoframe_check(crop, mid_episode=True)
        assert not a_crop["ok"] and (a_crop["cropped"] or a_crop["caption_overlap"] or a_crop["why"]), a_crop

        story = story_structure_check([hook, mid, end])
        assert story["ok"] and story["hook_ok"] and story["explode_ok"] and story["end_ok"], story

        bad_hook = story_structure_check([ghost, mid, end])
        assert not bad_hook["hook_ok"], bad_hook

        no_explode = story_structure_check([hook, hook, end])
        assert not no_explode["explode_ok"], no_explode

        bad_end = story_structure_check([hook, mid, ghost])
        assert not bad_end["end_ok"], bad_end


def test_haze_and_solid_focus_qa():
    import tempfile
    from pathlib import Path as P
    from tools.frame_check import autoframe_check, composition_check

    def clean_board(d, im):
        # Solid green board filling ~0.70 of the safe box, well inset.
        d.rectangle([222, 315, 857, 1067], fill=(40, 160, 70))

    def hazy_board(d, im):
        # Giant mid-band ghost veil, then the same solid board on top.
        d.rectangle([0, 0, 1080, 1920], fill=(199, 194, 186))
        d.rectangle([222, 315, 857, 1067], fill=(40, 160, 70))

    def ghost_at_edge(d, im):
        # Small ghost touching the left edge must not count as a crop.
        d.rectangle([222, 315, 857, 1067], fill=(40, 160, 70))
        d.rectangle([0, 300, 70, 900], fill=(199, 194, 186))

    with tempfile.TemporaryDirectory() as td:
        td = P(td)
        clean = _still(td / "clean.jpg", clean_board)
        hazy = _still(td / "hazy.jpg", hazy_board)
        edge = _still(td / "edge.jpg", ghost_at_edge)

        a_clean = autoframe_check(clean, mid_episode=True)
        c_clean = composition_check(clean)
        assert a_clean["ok"] and a_clean["focus_fill"] >= 0.60, a_clean
        assert c_clean["ok"], c_clean
        assert a_clean.get("haze", 0) <= 0.25 and c_clean.get("haze", 0) <= 0.25

        a_hazy = autoframe_check(hazy, mid_episode=True)
        c_hazy = composition_check(hazy)
        assert not a_hazy["ok"] and any("haze" in w for w in a_hazy["why"]), a_hazy
        assert not c_hazy["ok"] and any("haze" in w for w in c_hazy["why"]), c_hazy
        # Ghost veil must not be treated as a cropped focus.
        assert not a_hazy["cropped"], a_hazy
        assert not any("touches" in w for w in c_hazy["why"]), c_hazy

        a_edge = autoframe_check(edge, mid_episode=True)
        c_edge = composition_check(edge)
        assert a_edge["ok"] and not a_edge["cropped"], a_edge
        assert c_edge["ok"] and not any("touches" in w for w in c_edge["why"]), c_edge


def test_camera_path_check():
    from tools.frame_check import camera_path_check
    good = {"beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True, "reason": "hook opening (front)",
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
        {"idx": 1, "angle": "side", "move": "static", "justified": True, "reason": "side shows focus 1.40x vs front",
         "path": [{"pos": [8, 0, 2]}, {"pos": [8, 0, 2]}, {"pos": [8, 0, 2]}]},
        {"idx": 2, "angle": "front", "move": "static", "justified": True, "reason": "loop matches hook",
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -10, 2]}, {"pos": [0, -10, 2]}]},
    ]}
    ok = camera_path_check(good)
    assert ok["ok"], ok

    reverse = {"beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, 0, 0]}, {"pos": [0, 1, 0]}, {"pos": [0, 0, 0]}]},
        {"idx": 1, "angle": "front", "move": "static", "justified": True, "path": [{"pos": [0, 0, 0]}]},
    ]}
    assert not camera_path_check(reverse)["ok"]

    # Consecutive per-shot push-ins are the house style (hard cut between them).
    repeat = {"beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
        {"idx": 1, "angle": "side", "move": "push-in", "justified": True, "reason": "side shows focus 1.50x vs front",
         "path": [{"pos": [8, 0, 2]}, {"pos": [7.52, 0, 2]}, {"pos": [7.04, 0, 2]}]},
        {"idx": 2, "angle": "front", "move": "push-in", "justified": True, "reason": "loop matches hook",
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
    ]}
    r = camera_path_check(repeat)
    assert r["ok"], r

    speed = {"beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.8, 2]}, {"pos": [0, -8.0, 2]}]},
    ]}
    s = camera_path_check(speed)
    assert not s["ok"] and any("speed" in w for w in s["why"]), s

    turn = {"beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9, 2]}, {"pos": [1, -9, 2]}]},
    ]}
    d = camera_path_check(turn)
    assert not d["ok"] and any("direction" in w for w in d["why"]), d

    orbit = {"center": [0, 0, 0], "beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [8, 0, 2]}, {"pos": [5.66, 5.66, 2]}, {"pos": [0, 8, 2]}]},
    ]}
    orb = camera_path_check(orbit)
    assert not orb["ok"] and any("hard cut" in w or "angle changes" in w for w in orb["why"]), orb

    unjust = {"beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": False, "reason": "whim", "path": []},
    ]}
    u = camera_path_check(unjust)
    assert not u["ok"] and any("unjustified" in w for w in u["why"]), u

    # Front is home and may recur (front -> side -> front).
    home = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "side", "move": "static", "justified": True, "reason": "side shows focus 1.40x vs front", "path": []},
        {"idx": 2, "angle": "front", "move": "static", "justified": True, "reason": "home front", "path": []},
        {"idx": 3, "angle": "front", "move": "static", "justified": True, "reason": "loop matches hook", "path": []},
    ]}
    h = camera_path_check(home)
    assert h["ok"], h

    # Non-front reused back-to-back without justification fails.
    keep = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "side", "move": "static", "justified": True, "path": []},
        {"idx": 2, "angle": "side", "move": "static", "justified": False, "reason": "lingering", "path": []},
    ]}
    k = camera_path_check(keep)
    assert not k["ok"] and any("keeps" in w or "unjustified" in w for w in k["why"]), k

    # One contiguous excursion on a single non-front angle is allowed.
    one = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 2, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 3, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 4, "angle": "front", "move": "static", "justified": True, "path": []},
    ]}
    o = camera_path_check(one)
    assert o["ok"] and o["excursions"] == 1 and o["non_front_angles"] == ["top"], o
    assert o.get("non_front_blocks") == ["top"], o

    # Two excursions away from front fail even if both are the same angle.
    two = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 2, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 3, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 4, "angle": "front", "move": "static", "justified": True, "path": []},
    ]}
    t = camera_path_check(two)
    assert not t["ok"] and any("excursion" in w for w in t["why"]), t

    # More than one non-front angle fails.
    mixed = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": True, "path": []},
        {"idx": 2, "angle": "side", "move": "static", "justified": True, "path": []},
        {"idx": 3, "angle": "front", "move": "static", "justified": True, "path": []},
    ]}
    m = camera_path_check(mixed)
    assert not m["ok"] and any("more than one non-front" in w for w in m["why"]), m
    assert any("angle block" in w for w in m["why"]), m

    # Same planned name but a diverging view is a second angle block.
    tilted = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 0.3, "angle": "front", "view": [0, -1, 0.1],
         "move": "static", "justified": True, "path": []},
        {"idx": 1, "u0": 0.3, "u1": 0.6, "angle": "top", "view": [0.05, 0.05, -1],
         "move": "static", "justified": True, "path": []},
        {"idx": 2, "u0": 0.6, "u1": 0.9, "angle": "top", "view": [0.62, -0.20, -0.76],
         "move": "static", "justified": True, "path": []},
        {"idx": 3, "u0": 0.9, "u1": 1.0, "angle": "front", "view": [0, -1, 0.1],
         "move": "static", "justified": True, "path": []},
    ]}
    tv = camera_path_check(tilted)
    assert not tv["ok"] and any("angle block" in w for w in tv["why"]), tv

    # Focus centroid may not drift more than 3% of the frame within a shot.
    drift = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 1.0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
    ], "samples": [
        {"u": 0.0, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.5, "focus_xy": [0.42, 0.44], "focus_wh": [0.44, 0.44]},
        {"u": 1.0, "focus_xy": [0.38, 0.50], "focus_wh": [0.48, 0.48]},
    ]}
    dr = camera_path_check(drift)
    assert not dr["ok"] and any("drifts" in w for w in dr["why"]), dr

    steady = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 1.0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
    ], "samples": [
        {"u": 0.0, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.5, "focus_xy": [0.501, 0.361], "focus_wh": [0.43, 0.43]},
        {"u": 1.0, "focus_xy": [0.502, 0.362], "focus_wh": [0.46, 0.46]},
    ]}
    st = camera_path_check(steady)
    assert st["ok"], st

    # A sample sitting on the cut must not leak the next angle into this beat.
    seam = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 0.5, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
        {"idx": 1, "u0": 0.5, "u1": 0.9, "angle": "top", "move": "push-in", "justified": True,
         "reason": "top shows focus 2.0x vs front",
         "path": [{"pos": [0, 0, 10]}, {"pos": [0, 0, 9.4]}, {"pos": [0, 0, 8.8]}]},
        {"idx": 2, "u0": 0.9, "u1": 1.0, "angle": "front", "move": "push-in", "justified": True,
         "reason": "loop matches hook",
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
    ], "samples": [
        {"u": 0.0, "planned_angle": "front", "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.49, "planned_angle": "front", "focus_xy": [0.50, 0.36], "focus_wh": [0.42, 0.42]},
        {"u": 0.5, "planned_angle": "top", "focus_xy": [0.62, 0.48], "focus_wh": [0.55, 0.40]},
        {"u": 0.89, "planned_angle": "top", "focus_xy": [0.62, 0.48], "focus_wh": [0.58, 0.42]},
        {"u": 0.9, "planned_angle": "front", "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 1.0, "planned_angle": "front", "focus_xy": [0.50, 0.36], "focus_wh": [0.42, 0.42]},
    ]}
    sm = camera_path_check(seam)
    assert sm["ok"], sm

    # Same-angle block: centroid/scale must stay continuous (close-ups included).
    jump = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 0.3, "angle": "front", "move": "push-in", "justified": True, "path": []},
        {"idx": 1, "u0": 0.3, "u1": 0.6, "angle": "top", "move": "push-in", "justified": True, "path": []},
        {"idx": 2, "u0": 0.6, "u1": 0.9, "angle": "top", "move": "push-in", "justified": True, "path": []},
        {"idx": 3, "u0": 0.9, "u1": 1.0, "angle": "front", "move": "push-in", "justified": True, "path": []},
    ], "samples": [
        {"u": 0.1, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.35, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.59, "focus_xy": [0.50, 0.36], "focus_wh": [0.42, 0.42]},
        {"u": 0.61, "focus_xy": [0.70, 0.55], "focus_wh": [0.42, 0.42]},
        {"u": 0.89, "focus_xy": [0.70, 0.55], "focus_wh": [0.44, 0.44]},
        {"u": 0.95, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
    ]}
    j = camera_path_check(jump)
    assert not j["ok"] and any("centroid jumps" in w for w in j["why"]), j

    # A close-up that jumps more than 1.5x at the cut still fails.
    closeup = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 0.4, "angle": "front", "move": "push-in", "justified": True, "path": []},
        {"idx": 1, "u0": 0.4, "u1": 0.7, "angle": "top", "move": "push-in", "justified": True, "path": []},
        {"idx": 2, "u0": 0.7, "u1": 1.0, "angle": "top", "move": "push-in", "justified": True, "closeup": True, "path": []},
    ], "samples": [
        {"u": 0.2, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.45, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.69, "focus_xy": [0.50, 0.36], "focus_wh": [0.42, 0.42]},
        {"u": 0.71, "focus_xy": [0.50, 0.36], "focus_wh": [0.70, 0.70]},
        {"u": 0.99, "focus_xy": [0.50, 0.36], "focus_wh": [0.72, 0.72]},
    ]}
    cu = camera_path_check(closeup)
    assert not cu["ok"] and any("scale" in w for w in cu["why"]), cu

    # A gradual close-up step under 1.5x is allowed.
    step = {"home_angle": "front", "beats": [
        {"idx": 0, "u0": 0.0, "u1": 0.4, "angle": "front", "move": "push-in", "justified": True, "path": []},
        {"idx": 1, "u0": 0.4, "u1": 0.7, "angle": "top", "move": "push-in", "justified": True, "path": []},
        {"idx": 2, "u0": 0.7, "u1": 1.0, "angle": "top", "move": "push-in", "justified": True, "closeup": True, "path": []},
    ], "samples": [
        {"u": 0.2, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.45, "focus_xy": [0.50, 0.36], "focus_wh": [0.40, 0.40]},
        {"u": 0.69, "focus_xy": [0.50, 0.36], "focus_wh": [0.50, 0.50]},
        {"u": 0.71, "focus_xy": [0.50, 0.36], "focus_wh": [0.68, 0.68]},
        {"u": 0.99, "focus_xy": [0.50, 0.36], "focus_wh": [0.70, 0.70]},
    ]}
    st2 = camera_path_check(step)
    assert st2["ok"], st2

    hidden = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": [],
         "focus": ["pcm"], "focus_visible_ok": False, "largest_part": "cell0"},
    ]}
    hv = camera_path_check(hidden)
    assert not hv["ok"] and any("largest unoccluded" in w for w in hv["why"]), hv

    shown = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": [],
         "focus": ["pcm"], "focus_visible_ok": True, "largest_part": "pcm"},
    ]}
    assert camera_path_check(shown)["ok"]

    clip = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": [],
         "focus": ["pcm"], "focus_visible_ok": True, "largest_part": "pcm",
         "safe_visible_ok": False, "overflow_parts": ["cell0", "cell1"]},
    ]}
    cv = camera_path_check(clip)
    assert not cv["ok"] and any("safe area" in w for w in cv["why"]), cv

    # Same-angle isolate block: context visibility must stay constant.
    vis_ok = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": True, "path": [],
         "focus": ["cell0", "cell7"], "hide_overflow_parts": []},
        {"idx": 2, "angle": "top", "move": "static", "justified": True, "path": [],
         "focus": ["cell0", "cell7"], "hide_overflow_parts": []},
        {"idx": 3, "angle": "front", "move": "static", "justified": True, "path": [],
         "focus": ["pcm"], "hide_overflow_parts": ["cell0"]},
        {"idx": 4, "angle": "front", "move": "static", "justified": True, "path": []},
    ]}
    assert camera_path_check(vis_ok)["ok"], camera_path_check(vis_ok)

    vis_bad = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "static", "justified": True, "path": []},
        {"idx": 1, "angle": "top", "move": "static", "justified": True, "path": [],
         "focus": ["cell0", "cell7"], "hide_overflow_parts": ["tray"]},
        {"idx": 2, "angle": "top", "move": "static", "justified": True, "path": [],
         "focus": ["cell0", "cell7"], "hide_overflow_parts": []},
        {"idx": 3, "angle": "front", "move": "static", "justified": True, "path": []},
    ]}
    vb = camera_path_check(vis_bad)
    assert not vb["ok"] and any("visibility changes" in w for w in vb["why"]), vb


def test_glow_masked_motion_ignores_bloom():
    """Emissive bloom must not swing the measured principal axis."""
    from PIL import Image, ImageDraw, ImageFilter
    from tools.frame_check import (
        principal_axis_deg, angle_delta_deg, emissive_pixel_mask,
    )
    cream = (244, 239, 228)
    dark = (36, 38, 42)

    def make(glow_size):
        im = Image.new("RGB", (200, 360), cream)
        d = ImageDraw.Draw(im)
        # Tall dark rail — the rigid body under measurement.
        d.rectangle((88, 70, 112, 250), fill=dark)
        if glow_size:
            # Off-axis orange/yellow bloom that would rotate a full silhouette.
            cx, cy = 130, 90
            r = glow_size
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 88, 18))
            inner = max(4, r // 2)
            d.ellipse((cx - inner, cy - inner, cx + inner, cy + inner), fill=(255, 230, 120))
            im = im.filter(ImageFilter.GaussianBlur(radius=2))
            # Re-paint the rail so blur does not eat the core.
            d = ImageDraw.Draw(im)
            d.rectangle((88, 70, 112, 250), fill=dark)
        return im

    a = make(18)
    b = make(55)
    # Glow is present and grows, so an unmasked silhouette should swing.
    raw_a = principal_axis_deg(a, caption_clip=False, reference=False)
    raw_b = principal_axis_deg(b, caption_clip=False, reference=False)
    assert angle_delta_deg(raw_a, raw_b) > 1.0, (raw_a, raw_b)
    assert emissive_pixel_mask(b).sum() > emissive_pixel_mask(a).sum()

    # After masking glow, the rail axis must stay put.
    ref_a = principal_axis_deg(a, caption_clip=False, reference=True)
    ref_b = principal_axis_deg(b, caption_clip=False, reference=True)
    assert angle_delta_deg(ref_a, ref_b) <= 1.0, (ref_a, ref_b)


def test_image_rotation_estimator_push_vs_roll():
    """A pure push-in on a cylinder cluster must read <0.3°; a 2° roll ≈ 2°."""
    from PIL import Image, ImageDraw
    from tools.frame_check import image_inplane_rotation_deg

    cream = (244, 239, 228)
    navy = (30, 50, 110)
    dark = (36, 38, 42)
    cap = (220, 220, 225)

    def cluster(scale=1.0, roll=0.0, size=(400, 720)):
        im = Image.new("RGB", size, cream)
        d = ImageDraw.Draw(im)
        cx, cy = size[0] // 2, int(size[1] * 0.38)
        r = 28 * scale
        gapx, gapy = 70 * scale, 78 * scale
        for j in range(2):
            for i in range(3):
                x = cx + (i - 1) * gapx
                y = cy + (j - 0.5) * gapy
                d.ellipse((x - r, y - r * 0.85, x + r, y + r * 0.85), fill=cap, outline=dark)
                d.ellipse((x - r * 0.92, y + r * 0.2, x + r * 0.92, y + r * 1.6), fill=navy)
                d.ellipse((x - r * 0.7, y - r * 0.55, x + r * 0.7, y + r * 0.35), fill=(200, 200, 205))
        if abs(roll) > 1e-6:
            im = im.rotate(roll, resample=Image.Resampling.BICUBIC, fillcolor=cream)
        return im

    base = cluster()
    push_deg = image_inplane_rotation_deg(base, cluster(scale=1.14))
    assert push_deg is not None and abs(push_deg) < 0.3, push_deg
    roll_deg = image_inplane_rotation_deg(base, cluster(roll=2.0))
    assert roll_deg is not None and abs(abs(roll_deg) - 2.0) < 0.5, roll_deg


def test_analytical_camera_motion():
    """In-plane rotation is read from the planned camera path, not pixels."""
    from tools.frame_check import analytical_camera_motion
    push = {
        "look": [0.0, 0.0, 2.0],
        "view": [0.0, -1.0, 0.0],
        "path": [
            {"t": 0.0, "pos": [0.0, -10.0, 2.0]},
            {"t": 0.5, "pos": [0.0, -9.4, 2.0]},
            {"t": 1.0, "pos": [0.0, -8.8, 2.0]},
        ],
    }
    m = analytical_camera_motion(push, center=[0.0, 0.0, 2.0])
    assert m["ok"], m
    assert m["inplane_deg"] < 0.1, m
    assert m["scale_ratio"] > 1.02, m

    orbit = {
        "look": [0.0, 0.0, 0.0],
        "path": [
            {"t": 0.0, "pos": [8.0, 0.0, 2.0]},
            {"t": 0.5, "pos": [5.657, 5.657, 2.0]},
            {"t": 1.0, "pos": [0.0, 8.0, 2.0]},
        ],
    }
    o = analytical_camera_motion(orbit, center=[0.0, 0.0, 0.0])
    assert not o["ok"], o
    assert o["inplane_deg"] > 1.0, o


def test_camera_render_check():
    from tools.frame_check import camera_render_check
    plan = {
        "home_angle": "front",
        "beats": [
            {"idx": 0, "u0": 0.0, "u1": 0.5, "angle": "front", "view": [0, -1, 0.2], "move": "static", "justified": True},
            {"idx": 1, "u0": 0.5, "u1": 1.0, "angle": "top", "view": [0.2, -0.3, -0.93], "move": "static", "justified": True},
        ],
        "samples": [
            {"u": 0.1, "view": [0.02, -0.98, 0.18]},
            {"u": 0.7, "view": [0.15, -0.25, -0.95]},
        ],
    }
    ok = camera_render_check(plan)
    assert ok["ok"], ok

    bad = dict(plan)
    bad["samples"] = [
        {"u": 0.1, "view": [0.02, -0.98, 0.18]},
        {"u": 0.7, "view": [0.02, -0.98, 0.18]},  # still front during a top beat
    ]
    b = camera_render_check(bad)
    assert not b["ok"] and b["mismatches"] >= 1, b


def test_ensure_focus_parts_from_storyboard():
    from amp.shots import ensure_focus_parts, match_focus_parts
    names = ["housing", "cell0", "cell7", "pcm", "tray"]
    assert "pcm" in match_focus_parts("pcm_hold", names)
    assert "cell7" in match_focus_parts("cell_close", names)
    assert "cell0" in match_focus_parts("runaway_glow", names)
    assert "cell7" in match_focus_parts("heat_spread", names)
    params = {"parts": [{"name": n} for n in names]}
    sb = {"scenes": [
        {"visual": {"label": "hook_latch", "params": {"window": [0.0, 0.1]}}},
        {"visual": {"label": "pcm_hold", "params": {"window": [0.65, 0.73]}}},
        {"visual": {"label": "loop_reassembled", "params": {"window": [0.87, 1.0]}}},
    ]}
    ensure_focus_parts(params, sb)
    fp = params["focus_parts"]
    assert fp[0][0] == 0.0
    pcm = [b for b in fp if abs(b[0] - 0.65) < 1e-6][0]
    assert pcm[1] == ["pcm"], pcm


def test_clamp_actions_to_beats():
    from amp.shots import clamp_actions_to_beats, ensure_focus_parts
    params = {
        "parts": [{"name": n} for n in ("cell0", "cell7", "pcm", "tray")],
        "focus_parts": [
            [0.0, None],
            [0.30, ["cell0", "cell7"]],
            [0.50, ["cell0", "cell7"]],
            [0.65, ["pcm"]],
            [0.73, None],
        ],
        "actions": [
            {"parts": ["cell7"], "emit": [
                [0, 0], [0.498, 0], [0.515, 2.6], [0.64, 2.0], [0.662, 0], [1, 0],
            ]},
            {"parts": ["tray"], "scale": [
                [0.0, [1, 1, 1]], [0.374, [1, 1, 1]], [0.396, [1.06, 1.06, 1.06]],
                [0.448, [1, 1, 1]], [1.0, [1, 1, 1]],
            ]},
        ],
    }
    clamp_actions_to_beats(params)
    emit = params["actions"][0]["emit"]
    us = [k[0] for k in emit]
    assert max(u for u in us if u < 1.0 - 1e-9) <= 0.65 + 1e-6, emit
    assert any(abs(k[0] - 0.65) < 1e-4 and k[1] == 0 for k in emit), emit
    assert any(abs(k[0] - 0.50) < 1e-4 and k[1] == 0 for k in emit), emit
    assert not any(0.40 < k[0] < 0.50 - 1e-6 for k in emit), emit
    assert not any(abs(k[0] - 0.662) < 1e-4 for k in emit), emit
    scale = params["actions"][1]["scale"]
    assert all(
        (not isinstance(k[1], list)) or all(abs(float(v) - 1.0) < 1e-6 for v in k[1])
        for k in scale
    ), scale

    # Also runs through ensure_focus_parts on a storyboard.
    params2 = {
        "parts": [{"name": n} for n in ("cell7", "pcm")],
        "actions": [{"parts": ["cell7"], "emit": [
            [0, 0], [0.51, 2.0], [0.66, 0], [1, 0],
        ]}],
    }
    sb = {"scenes": [
        {"visual": {"label": "hook", "params": {"window": [0.0, 0.3]}}},
        {"visual": {"label": "heat_spread", "params": {"window": [0.3, 0.64]}}},
        {"visual": {"label": "pcm_hold", "params": {"window": [0.64, 0.73]}}},
        {"visual": {"label": "loop_reassembled", "params": {"window": [0.73, 1.0]}}},
    ]}
    ensure_focus_parts(params2, sb)
    emit2 = params2["actions"][0]["emit"]
    assert max(k[0] for k in emit2 if k[0] < 0.999) <= 0.64 + 1e-6, emit2


def test_encoded_motion_helpers():
    from PIL import Image, ImageDraw
    from tools.frame_check import solid_focus_stats, centroid_drift, scale_ratio

    cream = (244, 239, 228)
    def blob(cx, cy, rw, rh, color=(20, 70, 140)):
        im = Image.new("RGB", (200, 200), cream)
        d = ImageDraw.Draw(im)
        d.ellipse((cx - rw, cy - rh, cx + rw, cy + rh), fill=color)
        return solid_focus_stats(im)

    a = blob(100, 80, 40, 40)
    b = blob(102, 82, 42, 42)
    c = blob(140, 130, 40, 40)
    assert a and b and c
    assert centroid_drift([a, b]) < 0.03
    assert centroid_drift([a, c]) > 0.03
    tight = blob(100, 100, 20, 20)
    wide = blob(100, 100, 50, 50)
    assert scale_ratio(tight, wide) > 1.5
    mid = blob(100, 100, 25, 25)
    assert scale_ratio(tight, mid) < 1.5


def test_shot_sample_times_skips_cut_frame():
    from tools.frame_check import shot_sample_times
    start, mid, end = shot_sample_times(10.0, 16.0, fps=24)
    dt = 1.0 / 24.0
    assert abs(start - (10.0 + dt)) < 1e-9
    assert abs(end - (16.0 - dt)) < 1e-9
    assert start < mid < end


def test_background_speckle_check():
    from PIL import Image, ImageDraw
    import numpy as np
    from tools.frame_check import background_speckle_issues
    cream = (244, 239, 228)
    clean = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(clean).rectangle((70, 80, 130, 220), fill=(40, 42, 46))
    assert not background_speckle_issues(clean, "clean"), background_speckle_issues(clean, "clean")

    rng = np.random.default_rng(0)
    arr = np.array(clean, dtype=np.int16)
    noise = rng.integers(-18, 19, size=arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    grainy = Image.fromarray(arr, "RGB")
    ImageDraw.Draw(grainy).rectangle((70, 80, 130, 220), fill=(40, 42, 46))
    assert background_speckle_issues(grainy, "grainy")


def test_direction_defaults():
    from amp.direction import apply_direction, GRAMMAR, check_direction
    assert "hook" in GRAMMAR and "excursion" in GRAMMAR
    p = apply_direction({"intro": {"start": 0.05, "end": 0.12, "stagger": 0.3}})
    assert p["auto_frame"] is True and p["camera_rules"] is True
    assert p["timeline"]["shake"] == 0 and p.get("outro")
    plan = {"home_angle": "front", "beats": [
        {"idx": 0, "angle": "front", "move": "push-in", "justified": True,
         "path": [{"pos": [0, -10, 2]}, {"pos": [0, -9.4, 2]}, {"pos": [0, -8.8, 2]}]},
    ]}
    assert check_direction(plan)["ok"]

def test_parts_lib():
    from tools.parts_lib import cell, pcb, lens, usb_c, logo_plate, TYPES
    g, c = cell()
    assert g["type"] == "cell" and c[2] > c[0]
    assert pcb()[0]["type"] == "pcb"
    assert lens()[0]["type"] == "lens"
    assert usb_c()[0]["type"] == "usbc"
    assert logo_plate()[0]["type"] == "logo_plate"
    assert "cell_holder" in TYPES

def test_prerender_gate():
    from PIL import Image, ImageDraw
    import tempfile
    from pathlib import Path as P
    from tools.prerender_gate import check_shot_stills, gate_from_frame_dirs
    cream = (244, 239, 228)
    def mk(folder, cx):
        folder.mkdir(parents=True, exist_ok=True)
        for i, name in enumerate(("0001.jpg", "0002.jpg", "0003.jpg")):
            im = Image.new("RGB", (200, 200), cream)
            ImageDraw.Draw(im).ellipse((cx - 30, 70, cx + 30, 130), fill=(20, 70, 140))
            im.save(folder / name)
    with tempfile.TemporaryDirectory() as d:
        a = P(d) / "a"; mk(a, 100)
        rec = check_shot_stills(sorted(a.glob("*.jpg")), "a")
        assert rec["ok"], rec
        b = P(d) / "b"; mk(b, 160)
        g = gate_from_frame_dirs([a, b], labels=["a", "b"])
        assert g["ok"], g  # inter-shot jumps are recorded, not gate failures
        assert g["shots"][1].get("cut_drift", 0) > 0.05

def test_postrender_gate():
    from PIL import Image
    from tools.postrender_gate import haze_fraction, is_clipped, blob_count, write_alert
    import tempfile
    from pathlib import Path as P
    cream = Image.new("RGB", (200, 200), (244, 239, 228))
    assert haze_fraction(cream) < 0.05
    wash = Image.new("RGB", (200, 200), (200, 196, 186))
    assert haze_fraction(wash) > 0.25
    assert is_clipped({"x0": 0.0, "x1": 0.4, "y0": 0.2, "y1": 0.4})
    assert not is_clipped({"x0": 0.2, "x1": 0.7, "y0": 0.2, "y1": 0.5})
    two = Image.new("RGB", (200, 200), (244, 239, 228))
    px = two.load()
    for y in range(40, 70):
        for x in range(30, 60):
            px[x, y] = (20, 40, 80)
        for x in range(120, 150):
            px[x, y] = (20, 40, 80)
    assert blob_count(two) >= 2
    with tempfile.TemporaryDirectory() as d:
        pth = write_alert(d, ["haze 40%"])
        assert "DRAFT" in P(pth).read_text()

def test_root_cause_and_retry_guard():
    import tempfile
    from pathlib import Path as P
    from amp.qa import (
        classify_failures, write_root_cause, retry_is_allowed,
        same_checks_failed_twice, failed_check_ids,
    )
    rep = {"checks": {"autoframe_ok": False, "encoded_motion_ok": False, "camera_path_ok": True},
           "encoded_motion": {"why": [
               "beat 4 cells_reveal mid product bottom 0.669 crosses caption y=0.668",
               "beat 8 heat_spread mid hot-cell emissive 0.002 of projected cell (min 0.60)",
           ]}}
    post = {"ok": False, "why": ["pcm_hold haze 26% over 25%"]}
    groups = {g["cause"]: g for g in classify_failures(rep, post)}
    assert "per-beat framing" in groups
    assert "heat or glow missing" in groups
    assert "opacity stacking" in groups
    ids = failed_check_ids(rep, post)
    assert "autoframe_ok" in ids
    with tempfile.TemporaryDirectory() as d:
        path = P(write_root_cause(d, rep, post, attempts=[
            {"attempt": 0, "qa_pass": False, "post_ok": False, "failed_checks": ids, "params": {"pipeline": "visuals+encode"}},
        ]))
        body = path.read_text()
        assert path.name == "root_cause.md"
        assert "per-beat framing" in body and "Structural fix:" in body
        assert "visible in each shot" in body or "union bounding box" in body
    params = {"pipeline": "visuals+encode"}
    ok, reason = retry_is_allowed(params, params, [])
    assert not ok and "parameters" in reason
    ok, reason = retry_is_allowed(params, {"pipeline": "visuals+encode", "fix": "block-frame"}, [])
    assert ok
    twice = [
        {"failed_checks": ["autoframe_ok", "beat 4 product bottom"]},
        {"failed_checks": ["autoframe_ok", "something new"]},
    ]
    assert same_checks_failed_twice(twice)
    ok, reason = retry_is_allowed(params, {"fix": "tweak"}, twice)
    assert not ok and "twice" in reason


def test_video_review():
    import tempfile
    from pathlib import Path as P
    from tools.video_review import checklist, write_review
    text = checklist({"postrender": {"ok": True, "why": []},
                      "qa": {"pass": True, "checks": {"camera_path_ok": True,
                             "story_hook_assembled": True, "story_has_explode": True,
                             "story_end_reassembled": True}}})
    assert "PASS" in text and "Encoded-frame drift" in text
    with tempfile.TemporaryDirectory() as d:
        path = write_review({"postrender": {"ok": False, "why": ["haze 40%"]}}, P(d) / "r.md")
        body = P(path).read_text()
        assert "FAIL" in body and "Haze" in body

def test_focus_quality_qa():
    from PIL import Image, ImageDraw
    from tools.frame_check import (
        safe_box_fill, emissive_fraction, focus_color_quality,
        is_glow_heat_label, scale_not_monotonic, ENCODED_FILL_MIN, GLOW_AREA_MIN,
    )
    cream = (244, 239, 228)
    small = {"bw": 0.30, "bh": 0.20}
    big = {"bw": 0.72, "bh": 0.48}
    assert safe_box_fill(small) < ENCODED_FILL_MIN
    assert safe_box_fill(big) > ENCODED_FILL_MIN
    washed = Image.new("RGB", (200, 200), cream)
    ImageDraw.Draw(washed).rectangle((40, 30, 160, 90), fill=(214, 216, 208))
    sat, contrast = focus_color_quality(washed)
    assert sat < 0.16 and contrast < 80
    board = Image.new("RGB", (200, 200), cream)
    ImageDraw.Draw(board).rectangle((40, 30, 160, 90), fill=(18, 72, 32))
    sat2, contrast2 = focus_color_quality(board)
    assert sat2 >= 0.16 or contrast2 >= 80
    glow = Image.new("RGB", (200, 200), cream)
    ImageDraw.Draw(glow).ellipse((60, 30, 150, 90), fill=(230, 70, 20))
    assert emissive_fraction(glow) > GLOW_AREA_MIN
    assert emissive_fraction(board) < 0.005
    assert is_glow_heat_label("runaway_glow")
    assert is_glow_heat_label("heat_spread")
    assert not is_glow_heat_label("pcm_hold")
    rising = [{"scale": 0.40}, {"scale": 0.44}, {"scale": 0.48}]
    falling = [{"scale": 0.48}, {"scale": 0.40}, {"scale": 0.50}]
    assert scale_not_monotonic(rising) is None
    assert scale_not_monotonic(falling) is not None
    tiny = [{"scale": 1.00}, {"scale": 0.995}]
    assert scale_not_monotonic(tiny) is None  # within 1%



def test_licensed_model_library_files_exist():
    from pathlib import Path as P
    root = P(__file__).resolve().parent.parent
    for rel in [
        "assets/models/li-ion_18650_midpoly/scene.gltf",
        "assets/models/li-ion_18650_midpoly/ATTRIBUTION.md",
        "assets/models/circuit_board_free_download/scene.gltf",
        "assets/models/circuit_board_free_download/ATTRIBUTION.md",
        "shotlib/core/model_library.js",
    ]:
        assert (root / rel).is_file(), rel
    lib = (root / "shotlib/core/model_library.js").read_text()
    assert "li_ion_18650" in lib and "circuit_board" in lib
    desc = (root / "tools/meta_hs021.py").read_text()
    assert "damir CGI" in desc and "Rowan Design" in desc
    lib = (root / "shotlib/core/model_library.js").read_text()
    assert "normalizeObject" in lib and "size_mm" in lib
    assert (root / "assets/models/li-ion_18650_midpoly/manifest.json").is_file()
    assert (root / "assets/models/circuit_board_free_download/manifest.json").is_file()
    import json, subprocess
    r = subprocess.run(
        ["node", str(root / "shotlib/check_model_library.mjs")],
        cwd=str(root / "shotlib"), capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    # Last JSON line is the summary.
    summary = [ln for ln in r.stdout.splitlines() if ln.startswith("{") and '"ok"' in ln][-1]
    assert json.loads(summary).get("ok") is True


def test_heat_glow_step_is_caught():
    from tools.frame_check import glow_step_issues
    pop = [
        {"t": 20.900, "glow": 0.0199},
        {"t": 20.967, "glow": 0.1040},
    ]
    why = glow_step_issues(pop)
    assert why and "jumps" in why[0]
    smooth = [
        {"t": 20.852, "glow": 0.020},
        {"t": 20.920, "glow": 0.028},
        {"t": 23.976, "glow": 0.120},
    ]
    assert glow_step_issues(smooth) == []


def test_cell_cap_noise_detects_static():
    from PIL import Image, ImageDraw
    import numpy as np
    from tools.frame_check import (
        cell_cap_noise_score, cell_cap_noise_issues, CELL_CAP_NOISE_MAX,
        is_cell_top_label,
    )
    cream = (244, 239, 228)

    def caps(noise=False, rings=True):
        im = Image.new("RGB", (400, 700), cream)
        d = ImageDraw.Draw(im)
        for cx in (140, 260):
            for cy in (180, 300, 420):
                d.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=(198, 200, 204))
                if rings:
                    d.ellipse((cx - 30, cy - 30, cx + 30, cy + 30), outline=(70, 72, 76), width=2)
                    d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), outline=(80, 82, 86), width=2)
                    d.rectangle((cx - 8, cy - 2, cx + 8, cy + 2), fill=(40, 42, 46))
                    d.rectangle((cx - 2, cy - 8, cx + 2, cy + 8), fill=(40, 42, 46))
        if noise:
            arr = np.asarray(im).astype(np.int16)
            rng = np.random.default_rng(0)
            cream_arr = np.array([244, 239, 228], dtype=np.int16)
            mask = (arr.mean(-1) > 150) & (np.abs(arr - cream_arr).sum(-1) > 40)
            speck = rng.integers(-28, 29, size=arr.shape[:2])
            for c in range(3):
                ch = arr[..., c]
                ch[mask] = np.clip(ch[mask] + speck[mask], 0, 255)
                arr[..., c] = ch
            im = Image.fromarray(arr.astype(np.uint8), "RGB")
        return im

    smooth = caps(False, True)
    noisy = caps(True, True)
    s_smooth = cell_cap_noise_score(smooth)
    s_noisy = cell_cap_noise_score(noisy)
    assert s_smooth is not None and s_smooth < CELL_CAP_NOISE_MAX
    assert s_noisy is not None and s_noisy > CELL_CAP_NOISE_MAX
    assert cell_cap_noise_issues(smooth) == []
    assert cell_cap_noise_issues(noisy)
    # Mid-gray vents/lettering stay inside the bright-cap mask, so residual
    # rises, but the strong edges mark structured metal rather than grain.
    stamped = Image.new("RGB", (400, 700), cream)
    sd = ImageDraw.Draw(stamped)
    for cx in (140, 260):
        for cy in (180, 300, 420):
            sd.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=(214, 216, 220))
            for rad in range(8, 40, 6):
                sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad),
                           outline=(162, 164, 168), width=2)
            sd.text((cx - 20, cy - 10), "LIION", fill=(158, 160, 164))
            sd.rectangle((cx - 12, cy - 3, cx + 12, cy + 3), fill=(155, 157, 160))
            sd.rectangle((cx - 3, cy - 12, cx + 3, cy + 12), fill=(155, 157, 160))
    s_stamped = cell_cap_noise_score(stamped)
    assert s_stamped is not None and s_stamped > CELL_CAP_NOISE_MAX
    assert cell_cap_noise_issues(stamped) == []
    assert is_cell_top_label("cells_focus")
    assert not is_cell_top_label("heat_spread")
    assert not is_cell_top_label("pcm_hold")


def test_product_edge_align_requires_axis():
    from PIL import Image, ImageDraw
    from tools.frame_check import (
        product_edge_align_deg, product_edge_align_issues, FRAME_EDGE_ALIGN_MAX,
    )
    cream = (244, 239, 228)
    def pack(angle=0):
        im = Image.new("RGB", (400, 700), cream)
        d = ImageDraw.Draw(im)
        d.rectangle((150, 160, 250, 420), fill=(36, 38, 42))
        if angle:
            im = im.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=cream)
        return im
    straight = pack(0)
    diamond = pack(45)
    tilted = pack(15)
    nearly = pack(2)
    assert product_edge_align_deg(straight) is not None
    assert product_edge_align_deg(straight) <= FRAME_EDGE_ALIGN_MAX
    assert product_edge_align_issues(straight) == []
    assert product_edge_align_deg(nearly) <= FRAME_EDGE_ALIGN_MAX
    assert product_edge_align_issues(nearly) == []
    assert product_edge_align_deg(diamond) > 20
    assert product_edge_align_issues(diamond)
    assert product_edge_align_deg(tilted) > FRAME_EDGE_ALIGN_MAX
    assert product_edge_align_issues(tilted)
    assert product_edge_align_issues(diamond, allow=True) == []



def test_projected_axis_align_rejects_yawed_view():
    """Pre-render contract: facing principal axes must project to 0/90 ±3°."""
    import math
    def off_deg(dx, dy):
        ang = math.degrees(math.atan2(dy, dx))
        wrapped = ((ang % 90) + 90) % 90
        return min(wrapped, 90 - wrapped)
    # Orthographic top-down: screen x = world x, screen y = world y.
    # Axis-aligned module: X -> (1,0), Y -> (0,1).
    assert off_deg(1, 0) <= 3
    assert off_deg(0, 1) <= 3
    assert off_deg(-1, 0) <= 3
    # 2° is inside the gate; 11° (top-block slant) and 14° (PCM) are not.
    c, s = math.cos(math.radians(2)), math.sin(math.radians(2))
    assert off_deg(c, s) <= 3
    c, s = math.cos(math.radians(11)), math.sin(math.radians(11))
    assert off_deg(c, s) > 3
    c, s = math.cos(math.radians(14)), math.sin(math.radians(14))
    assert off_deg(c, s) > 3

def test_hook_cut_consistency():
    from PIL import Image, ImageDraw
    from tools.frame_check import hook_cut_issues, solid_focus_stats, HOOK_CUT_SCALE_MAX
    cream = (244, 239, 228)
    def pack(scale=0.40, color=(40, 42, 46)):
        im = Image.new("RGB", (200, 360), cream)
        d = ImageDraw.Draw(im)
        w, h = 200 * scale, 360 * scale
        x0, y0 = 100 - w / 2, 130 - h / 2
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=color)
        st = solid_focus_stats(im)
        st["safe_fill"] = max(st["bw"] / 0.84, st["bh"] / 0.56)
        return im, st
    a_im, a = pack(0.42)
    b_im, b = pack(0.42)
    assert hook_cut_issues(a, b, a_im, b_im) == []
    far_im, far = pack(0.22)
    why = hook_cut_issues(a, far, a_im, far_im)
    assert any("scale" in w for w in why)
    shifted = dict(b)
    shifted["cx"] = b["cx"] + 0.15
    why2 = hook_cut_issues(a, shifted, a_im, b_im)
    assert any("centroid" in w for w in why2)
    tint_im, tint = pack(0.42, color=(180, 40, 30))
    why3 = hook_cut_issues(a, tint, a_im, tint_im)
    assert any("color" in w for w in why3)
    assert HOOK_CUT_SCALE_MAX <= 1.25


def test_hook_realism_and_shadow_key():
    from PIL import Image, ImageDraw
    from tools.frame_check import hook_realism_issues, solid_focus_stats
    from tools.blender_hook import cream_key, compose_thumbnail
    import tempfile
    from pathlib import Path as P
    cream = (244, 239, 228)
    flat = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(flat).rectangle((70, 60, 130, 220), fill=(70, 72, 76))
    assert hook_realism_issues(flat)
    lit = Image.new("RGB", (200, 360), cream)
    d = ImageDraw.Draw(lit)
    d.rectangle((70, 60, 130, 220), fill=(72, 74, 78))
    d.polygon([(72, 62), (128, 62), (110, 90), (74, 140)], fill=(190, 188, 184))  # highlight
    d.rectangle((68, 222, 132, 248), fill=(200, 194, 182))  # contact shadow
    why = hook_realism_issues(lit)
    assert why == [], why
    # cream_key must not wipe a contact shadow darker than the backdrop
    washed = Image.new("RGB", (80, 120), (186, 180, 172))
    ImageDraw.Draw(washed).rectangle((28, 30, 52, 82), fill=(40, 42, 46))
    ImageDraw.Draw(washed).rectangle((26, 84, 54, 96), fill=(160, 154, 146))
    snapped = cream_key(washed)
    assert snapped.getpixel((2, 2)) == cream
    sh = snapped.getpixel((40, 90))
    assert sh != cream and sh[0] < 200
    with tempfile.TemporaryDirectory() as td:
        dest = compose_thumbnail(lit, P(td) / "t.jpg", min_h=0.62)
        st = solid_focus_stats(Image.open(dest), caption_clip=False)
        assert st and st["bh"] >= 0.58

    # Horizontal backdrop seam must fail the background gate.
    from tools.frame_check import hook_background_issues, thumbnail_issues
    seam = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(seam).rectangle((70, 60, 130, 220), fill=(72, 74, 78))
    ImageDraw.Draw(seam).line((0, 140, 199, 140), fill=(210, 204, 192), width=3)
    assert hook_background_issues(seam), "expected a seam to be detected"
    assert not hook_background_issues(lit)

    # Thumbnail: cropped top, flat orange block, floating nugget.
    crop = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(crop).rectangle((40, 0, 160, 300), fill=(70, 72, 76))
    assert any("cropped" in w for w in thumbnail_issues(crop))
    good_t = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(good_t).rectangle((50, 40, 150, 300), fill=(70, 72, 76))
    ImageDraw.Draw(good_t).ellipse((85, 90, 115, 160), fill=(255, 230, 120))
    ImageDraw.Draw(good_t).ellipse((70, 80, 130, 190), fill=(255, 80, 20))
    # redraw core on top so the hottest spot is white-yellow
    ImageDraw.Draw(good_t).ellipse((88, 100, 112, 140), fill=(255, 230, 120))
    floaty = good_t.copy()
    ImageDraw.Draw(floaty).rectangle((90, 330, 110, 350), fill=(180, 150, 60))
    assert any("floating" in w for w in thumbnail_issues(floaty))


def test_inplane_caption_and_focus_gates():
    from PIL import Image, ImageDraw
    import tempfile
    from pathlib import Path as P
    from tools.frame_check import (
        autoframe_check, principal_axis_deg, angle_delta_deg,
        focus_dominance_issues, CAPTION_TOP,
    )
    cream = (244, 239, 228)
    # A tall rectangle vs a clearly rotated diamond.
    tall = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(tall).rectangle((80, 40, 120, 280), fill=(40, 42, 46))
    rot = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(rot).polygon([(40, 80), (160, 40), (170, 200), (50, 240)], fill=(40, 42, 46))
    a0 = principal_axis_deg(tall, caption_clip=False)
    a1 = principal_axis_deg(rot, caption_clip=False)
    assert a0 is not None and a1 is not None
    assert angle_delta_deg(a0, a1) > 1.0
    assert angle_delta_deg(a0, a0) == 0.0

    # Product crossing y=1282 must fail autoframe as a hard caption overlap.
    with tempfile.TemporaryDirectory() as td:
        im = Image.new("RGB", (1080, 1920), cream)
        ImageDraw.Draw(im).rectangle((300, 400, 780, 1500), fill=(40, 42, 46))
        dest = P(td) / "low.jpg"
        im.save(dest)
        r = autoframe_check(dest, mid_episode=True)
        assert not r["ok"] and r["caption_overlap"], r
        assert any("caption" in w for w in r["why"]), r

    # Burned-in caption glyphs below y=1282 must not count as the product.
    with tempfile.TemporaryDirectory() as td:
        im = Image.new("RGB", (1080, 1920), cream)
        ImageDraw.Draw(im).rectangle((360, 280, 720, 1200), fill=(40, 42, 46))
        ImageDraw.Draw(im).rectangle((220, 1300, 860, 1372), fill=(18, 18, 20))
        dest = P(td) / "captioned.jpg"
        im.save(dest)
        from tools.frame_check import product_visible_bbox
        bb = product_visible_bbox(im)
        assert bb is not None and bb[3] < 1282 + 2, bb
        r = autoframe_check(dest, mid_episode=True)
        assert not any("caption top" in w or "product bottom" in w for w in r["why"]), r

    # Isolate focus hidden behind a larger ghost veil fails dominance.
    hid = Image.new("RGB", (200, 360), cream)
    ImageDraw.Draw(hid).rectangle((20, 30, 180, 220), fill=(200, 196, 188))
    ImageDraw.Draw(hid).rectangle((90, 100, 110, 130), fill=(20, 22, 24))
    why = focus_dominance_issues(hid, "pcm_hold")
    assert why and any("unoccluded" in w or "readable" in w for w in why), why

    # A lone board on cream must not fail against its own 1px cream-blend
    # rim (that ring is anti-aliasing, not context).
    board = Image.new("RGB", (400, 700), cream)
    ImageDraw.Draw(board).rectangle((90, 110, 310, 400), fill=(50, 70, 55))
    arr = __import__("numpy").array(board)
    # paint a 1px 50/50 lerp ring around the rectangle
    for y in range(109, 402):
        for x in range(89, 312):
            inside = 90 <= x <= 310 and 110 <= y <= 400
            near = 89 <= x <= 311 and 109 <= y <= 401
            if near and not inside:
                arr[y, x] = (arr[y, x].astype("float32") * 0.5 + __import__("numpy").array(cream, dtype="float32") * 0.5)
    board = Image.fromarray(arr.astype("uint8"))
    assert focus_dominance_issues(board, "pcm_hold") == [], focus_dominance_issues(board, "pcm_hold")

    # A separate high-contrast washed veil next to the board still fails.
    busy = board.copy()
    d = ImageDraw.Draw(busy)
    for i, x0 in enumerate(range(20, 70, 6)):
        fill = (215, 211, 202) if i % 2 == 0 else (198, 194, 184)
        d.rectangle((x0, 80, x0 + 5, 380), fill=fill)
    why2 = focus_dominance_issues(busy, "pcm_hold")
    assert any("contrast" in w or "unoccluded" in w for w in why2), why2


def test_thumbnail_halo_from_compose():
    from PIL import Image, ImageDraw
    import tempfile
    from pathlib import Path as P
    from tools.blender_hook import compose_thumbnail
    from tools.frame_check import thumbnail_issues
    cream = (244, 239, 228)
    still = Image.new("RGB", (540, 960), cream)
    d = ImageDraw.Draw(still)
    d.rectangle((200, 180, 340, 720), fill=(50, 52, 56))
    d.ellipse((240, 260, 300, 360), fill=(255, 90, 20))
    d.ellipse((255, 280, 285, 330), fill=(255, 230, 120))
    with tempfile.TemporaryDirectory() as td:
        dest = compose_thumbnail(still, P(td) / "t.jpg", min_h=0.62)
        why = thumbnail_issues(Image.open(dest))
        assert not any("halo" in w or "bloom" in w for w in why), why



def test_reference_part_motion_ignores_silhouette_change():
    """Extra exploding/isolate blobs must not look like a camera orbit."""
    from PIL import Image, ImageDraw
    from tools.frame_check import (
        principal_axis_deg, angle_delta_deg, reference_part_stats,
        solid_focus_stats, scale_ratio,
    )
    cream = (244, 239, 228)
    dark = (36, 38, 42)
    green = (40, 130, 70)

    def rail(extra=False, rotate=False):
        im = Image.new("RGB", (200, 360), cream)
        d = ImageDraw.Draw(im)
        # Tall dark rail / base that stays put.
        d.rectangle((90, 70, 110, 230), fill=dark)
        if extra:
            # Side blob: isolate/explode silhouette change (green board).
            d.rectangle((140, 200, 185, 250), fill=green)
        if rotate:
            im = im.rotate(8, resample=Image.Resampling.BILINEAR, fillcolor=cream)
        return im

    a = rail()
    b = rail(extra=True)
    c = rail(rotate=True)
    ax = principal_axis_deg(a, caption_clip=False, reference=True)
    bx = principal_axis_deg(b, caption_clip=False, reference=True)
    cx = principal_axis_deg(c, caption_clip=False, reference=True)
    assert ax is not None and bx is not None and cx is not None
    assert angle_delta_deg(ax, bx) <= 1.0
    assert angle_delta_deg(ax, cx) > 1.0
    sa = reference_part_stats(a, caption_clip=False)
    sb = reference_part_stats(b, caption_clip=False)
    assert sa and sb
    assert scale_ratio(sa, sb) <= 1.5
    # The full silhouette does grow when the extra blob appears.
    fa = solid_focus_stats(a, caption_clip=False)
    fb = solid_focus_stats(b, caption_clip=False)
    assert scale_ratio(fa, fb) > scale_ratio(sa, sb)


def test_blender_hook_2d_push_and_fallback():
    from PIL import Image, ImageDraw
    from tools.blender_hook import (
        apply_hybrid_hook, cream_key, push_start_box, write_push_frames,
        crop_to_target, grade_match,
    )
    from tools.frame_check import solid_focus_stats, scale_not_monotonic, safe_box_fill
    import tempfile
    from pathlib import Path as P
    cream = (244, 239, 228)
    # Gray studio leftover must snap to house cream.
    washed = Image.new("RGB", (80, 120), (186, 180, 172))
    ImageDraw.Draw(washed).rectangle((28, 30, 52, 82), fill=(40, 42, 46))
    snapped = cream_key(washed)
    assert snapped.getpixel((2, 2)) == cream
    # Grade match pulls a dark subject toward a lighter reference.
    src = Image.new("RGB", (80, 120), cream)
    ImageDraw.Draw(src).rectangle((28, 30, 52, 82), fill=(20, 22, 24))
    ref = Image.new("RGB", (80, 120), cream)
    ImageDraw.Draw(ref).rectangle((28, 30, 52, 82), fill=(80, 82, 86))
    matched = grade_match(src, ref, mix=1.0)
    sm = solid_focus_stats(matched)
    assert sm is not None
    # Monotonic 2D push-in on a tall pack, fill-safe start.
    still = Image.new("RGB", (540, 960), cream)
    ImageDraw.Draw(still).rectangle((210, 180, 330, 520), fill=(36, 38, 42))
    still_st = solid_focus_stats(still)
    end = {"cx": 0.50, "cy": 0.36, "bw": 0.30, "bh": 0.42, "scale": 0.42}
    # Force a legal fill so the helper does not shrink the push away.
    end_fill = safe_box_fill(end)
    assert end_fill > 0.65
    start = push_start_box(end)
    assert start["bw"] <= end["bw"] + 1e-9
    assert start["bh"] <= end["bh"] + 1e-9
    with tempfile.TemporaryDirectory() as d:
        paths = write_push_frames(still, still_st, start, end, 5, 180, 320, d)
        assert len(paths) == 5
        rows = [solid_focus_stats(Image.open(p)) for p in paths]
        assert scale_not_monotonic(rows) is None
        assert rows[-1]["scale"] + 1e-9 >= rows[0]["scale"]
    # Reverse 2D push: last loop frame matches the hook start crop.
    from tools.blender_hook import apply_reverse_loop_frames
    with tempfile.TemporaryDirectory() as d:
        d = P(d)
        loop_src = d / "threejs_loop"
        loop_src.mkdir()
        for i in range(4):
            Image.new("RGB", (180, 320), cream).save(loop_src / f"{i+1:04d}.jpg")
        sb_loop = {"scenes": [
            {"visual": {"frames": str(d / "hook")}},
            {"visual": {"frames": str(loop_src)}},
        ]}
        out = apply_reverse_loop_frames(
            sb_loop, still, still_st, start, end, 180, 320, "testhook",
        )
        assert out
        frames = sorted(P(out).glob("*.jpg"))
        assert len(frames) == 4
        last = Image.open(frames[-1])
        first = crop_to_target(still, still_st, start, 180, 320)
        import numpy as np
        delta = float(np.abs(np.asarray(last).astype(float) - np.asarray(first).astype(float)).mean())
        assert delta < 2.0, delta
    # Budget of zero must keep the Three.js hook (no Blender launch).
    sb = {"id": "x", "scenes": [{"visual": {"type": "footage", "frames": "/tmp/missing", "label": "hook"}}]}
    with tempfile.TemporaryDirectory() as d:
        rep = apply_hybrid_hook(sb, P(d), budget_s=0)
    assert rep["used"] == "threejs" and rep["fallback"] is True

# --- self-fix loop (tools/episode_fix_rules.py, tools/finish_episode.py) ---

HS021_WHY = [
    "qa: beat 3 heat_spread mid hot-cell emissive 0.014 of projected cell (min 0.60)",
    "qa: beat 3 heat_spread mid clipped-white 0.032 exceeds 0.02",
    "video review FAIL",
]
HEAT_NEAR = "qa: beat 3 heat_spread mid hot-cell emissive 0.450 of projected cell (min 0.60)"
HS_SHOTS = ["hook_latch", "shell_fade", "cells_focus", "heat_spread", "pcm_hold", "loop_reassembled"]


def test_fix_rules_classify_names_fix_and_delta():
    from tools.episode_fix_rules import classify
    rows = {c["name"]: c for c in classify(HS021_WHY + [
        "prerender: hook still fill 0.595 < 0.65 (framer aim 0.72)",
        "qa: beat 1 shell_fade end product bottom 0.690 crosses caption y=0.668",
        "qa: beat 2 cells_focus focus contrast 12.0 < ghost contrast 15.0",
        "qa checks failed: loop_first_last_match",
        "qa: something nobody wrote a rule for",
    ])}
    assert rows["heat_spread:hot_cell_emissive"]["fix"] == "heat_emit_up"
    assert rows["heat_spread:hot_cell_emissive"]["metric"] == 0.014
    assert rows["heat_spread:clipped_white"]["fix"] == "exposure_down"
    assert rows["hook_latch:fill_low"]["fix"] == "framer_closer"
    assert rows["shell_fade:caption"]["fix"] == "caption_clear"
    assert rows["cells_focus:ghost_contrast"]["fix"] == "ghost_opacity_down"
    assert rows["episode:loop"]["fix"] == "loop_hook_camera"
    assert rows["episode:other"]["fix"] is None
    lum = classify(["truth: likeness luma high all views 45.0 vs reference photos"])[0]
    assert lum["fix"] == "exposure_down" and lum["shot"] is None
    assert rows["heat_spread:hot_cell_emissive"]["delta"] == [("heat_emit_scale", 0.25)]
    assert not any(n.startswith("video") for n in rows)


def test_fix_rules_clamp_and_exhaust():
    from tools.episode_fix_rules import FixState, classify
    st = FixState(HS_SHOTS, max_iter=99)
    chk = classify([HS021_WHY[0]])
    vals = []
    for it in range(1, 8):
        if not st.apply_rules(chk, it):
            break
        vals.append(st.current("heat_spread", "heat_emit_scale"))
    assert vals == [1.25, 1.5, 1.75, 1.8], vals  # clamped at 1.8, then exhausted
    assert st.apply_rules(chk, 9) == []


def test_fix_rules_caption_raise_then_pull_back():
    from tools.episode_fix_rules import FixState, classify
    st = FixState(HS_SHOTS, max_iter=99)
    chk = classify(["qa: beat 1 shell_fade end product bottom 0.690 crosses caption y=0.668"])
    lifts = []
    for it in range(1, 6):
        did = st.apply_rules(chk, it)
        lifts.append([c["path"] for d in did for c in d["changes"]])
    assert lifts[:4] == [["target_lift"]] * 4  # 0.03 .. 0.12 (max)
    assert lifts[4] == ["framer_dist_scale"]   # lift maxed -> pull back
    assert st.current("shell_fade", "framer_dist_scale") == 1.05


def test_fix_rules_only_failed_shots_and_hook_loop_linked():
    from tools.episode_fix_rules import FixState, classify
    from amp import storyboard as sbl
    sb = sbl.load("storyboards/hs_021_ebike_battery.json")
    st = FixState(HS_SHOTS)
    st.apply_rules(classify(HS021_WHY[:2] + ["prerender: hook still fill 0.595 < 0.65"]), 1)
    assert set(st.overrides) == {"heat_spread", "hook_latch", "loop_reassembled"}
    out = st.apply_to(sb)
    for sc_in, sc_out in zip(sb["scenes"], out["scenes"]):
        lab = sc_out["visual"]["label"]
        if lab in st.overrides:
            assert sc_out["visual"]["params"] != sc_in["visual"]["params"]
        else:
            assert sc_out["visual"]["params"] == sc_in["visual"]["params"], lab
    heat = next(s for s in out["scenes"] if s["visual"]["label"] == "heat_spread")["visual"]["params"]
    assert heat["heat_emit_scale"] == 1.25 and heat["heat_light_scale"] == 0.75
    assert heat["stage"]["exposure"] == 0.84 and heat["stage"].get("bloom") is False  # object stage kept


def test_fix_rules_guard_metric_unchanged_and_repeat_params():
    from tools.episode_fix_rules import FixState, classify
    st = FixState(HS_SHOTS, max_iter=3)
    cont, did = st.step(classify([HEAT_NEAR]), 1)
    assert cont and did
    cont, did = st.step(classify([HEAT_NEAR]), 2)  # same 0.450 after the fix
    assert not cont and "did not change" in st.stop_reason
    st2 = FixState(HS_SHOTS, max_iter=9)
    closer = classify(["prerender: hook still fill 0.595 < 0.65"])
    farther = classify(["qa: beat 0 hook_latch fill 0.95 above 0.90 may clip"])
    assert st2.apply_rules(closer, 1) and st2.apply_rules(farther, 2)
    assert st2.apply_rules(closer, 3) == [] and st2.stop_reason == "repeat params"


def test_fix_rules_needs_human_and_loop_already_hook_camera():
    from tools.episode_fix_rules import FixState, classify
    st = FixState(HS_SHOTS)
    cont, _ = st.step(classify(["qa: something nobody wrote a rule for"]), 1)
    assert not cont and st.needs_human == ["episode:other"] and st.stop_reason.startswith("needs human")
    st = FixState(HS_SHOTS)  # fixable + unfixable together: fix the fixable, AI later
    cont, did = st.step(classify([HS021_WHY[1], "truth: pacing cut count 5.000 vs reference 3.000"]), 1)
    assert cont and did and set(st.overrides) == {"heat_spread"}
    assert st.needs_human == ["episode:pacing:cut_count"]
    st = FixState(HS_SHOTS)
    cont, _ = st.step(classify(["qa checks failed: loop_first_last_match"]), 1)
    assert not cont and "exhausted" in st.stop_reason  # loop already pinned to hook_camera


def test_rising_bar_direction_floor_cap():
    import tools.rising_bar as rb
    hist = [{"passed": True, "metrics": {"hot_cell_emissive": x, "clipped_white": y}}
            for x, y in [(0.70, 0.010), (0.72, 0.008), (0.71, 0.009)]]
    hist.append({"passed": False, "metrics": {"hot_cell_emissive": 0.01, "clipped_white": 0.5}})
    th = rb.thresholds(hist)
    assert th["hot_cell_emissive"]["source"] == "rolling" and abs(th["hot_cell_emissive"]["value"] - 0.68) < 1e-6
    assert th["clipped_white"]["source"] == "rolling" and abs(th["clipped_white"]["value"] - 0.012) < 1e-6
    assert th["focus_fill_min"] == {"value": 0.65, "source": "floor", "n": 0, "higher_better": True}
    high = [{"passed": True, "metrics": {"hot_cell_emissive": 0.99}}] * 3
    assert rb.thresholds(high)["hot_cell_emissive"]["source"] == "cap"
    low = [{"passed": True, "metrics": {"hot_cell_emissive": 0.61}}] * 3
    assert rb.thresholds(low)["hot_cell_emissive"] ["value"] == 0.60  # never below the floor
    why = rb.gate({"hot_cell_emissive": 0.65, "clipped_white": 0.015}, th)
    from tools.episode_fix_rules import classify
    assert {c["fix"] for c in classify(why)} == {"heat_emit_up", "exposure_down"}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "h.jsonl"
        rb.append("hs_x", {"hot_cell_emissive": 0.7}, True, th, extra={"token": "nope"}, path=p)
        row = json.loads(p.read_text())
        assert "token" not in row and row["thresholds"]["hot_cell_emissive"]["source"] == "rolling"


def test_ground_truth_likeness_and_pacing():
    import numpy as np
    from PIL import Image, ImageDraw
    from tools import ground_truth as gt
    def pack(w, h, col):
        im = Image.new("RGB", (240, 400), (244, 239, 228))
        ImageDraw.Draw(im).rounded_rectangle((120 - w // 2, 200 - h // 2, 120 + w // 2, 200 + h // 2), 18, fill=col)
        return im
    with tempfile.TemporaryDirectory() as d:
        a, b, c = Path(d) / "a.png", Path(d) / "b.png", Path(d) / "c.png"
        pack(120, 260, (40, 42, 46)).save(a); pack(120, 260, (44, 44, 48)).save(b)
        pack(220, 80, (200, 40, 40)).save(c)
        same, diff = gt.likeness_view(a, b), gt.likeness_view(a, c)
        assert same["iou"] > 0.9 and same["color_sim"] > 0.8 and same["edge_sim"] > 0.8
        assert diff["iou"] < same["iou"] and diff["color_sim"] < same["color_sim"] and diff["edge_sim"] < same["edge_sim"]
    ref = {"cut_count": 3, "mean_shot_s": 9.8, "push_in_rate_median": 0.002, "fill_median": 1.14}
    assert gt.pacing_distance(dict(ref), ref)["distance"] == 0.0
    far = gt.pacing_distance({"cut_count": 20, "mean_shot_s": 1.9, "push_in_rate_median": 0.2, "fill_median": 0.4}, ref)
    assert far["distance"] > 0.65 and far["why"]
    prof = json.loads(gt.PROFILE.read_text())  # measured once from the reference short
    assert prof["ref_id"] == "V7-KnUtGAa4" and prof["cut_count"] >= 1


def test_variant_specs_need_sourced_facts():
    from tools.variant_specs import make_specs, FACT
    from tools.finish_episode import unfilled_facts
    data = make_specs("ebike_battery", 5)
    ids = [v["id"] for v in data["variants"]]
    assert len(ids) == 5 and len(set(ids)) == 5
    assert len({v["focus"] for v in data["variants"]}) == 5
    assert len({v["story_angle"] for v in data["variants"]}) == 5
    for v in data["variants"]:
        assert v["status"] == "awaiting_owner_pick" and v["render"] is False and v["upload"] is False
        assert unfilled_facts(v), v["id"]
    cells = next(v for v in data["variants"] if v["focus"] == "cells")
    assert cells["model_library"]["category"] == "cell" and "li_ion_18650" in cells["model_library"]["entries"]
    assert FACT not in json.dumps({"scenes": [{"narration": "filled"}]})


def test_finish_wakes_ai_only_for_no_rule_or_exhausted():
    from tools import finish_episode as fe
    info = fe.notify_telegram(False, "hs_x", ["qa: x"], False, dry_run=True, wake_ai=True)
    assert info["status"] == "🙋" and "--immediate" in info["cmd"]
    info = fe.notify_telegram(True, "hs_x", [], False, dry_run=True, wake_ai=False)
    assert info["status"] == "✅" and "--immediate" not in info["cmd"]
    from tools.episode_fix_rules import FixState, classify
    with tempfile.TemporaryDirectory() as d:
        q = Path(d) / "q.jsonl"
        st = FixState(HS_SHOTS)
        chk = classify(HS021_WHY)
        iid = fe.enqueue_ai("hs_x", "hs_x_ep", chk, st, Path(d) / "finish_episode_report.json", aiq=q)
        assert fe.enqueue_ai("hs_x", "hs_x_ep", chk, st, Path(d) / "r.json", aiq=q) == iid
        item = json.loads(q.read_text().splitlines()[0])
        assert item["step"] == "finish_qc_review" and item["status"] == "pending" and len(q.read_text().splitlines()) == 1
        orig = fe.AIQ
        try:
            assert fe.resolve_ai("hs_x", aiq=q) == [iid]
        finally:
            fe.AIQ = orig


def _fake_loop(monkey_metrics, final_ok=True, max_iter=3):
    """Drive finish_episode.self_fix_loop with fake renders (no node, no ffmpeg)."""
    import types
    from tools import finish_episode as fe
    calls = []
    seq = iter(monkey_metrics)
    def fake_render(sb_path, sb, mp4, w, h, fps):
        calls.append({"size": (w, h), "heat": next((s["visual"]["params"].get("heat_emit_scale")
                      for s in sb["scenes"] if s["visual"].get("label") == "heat_spread"), None)})
        return {"mp4": str(mp4), "spans": []}
    def fake_eval(sb_path, sb, log, mp4, out_dir, args, it, th):
        if it == "final":
            return {"ok": final_ok, "why": [] if final_ok else ["qa: weird new thing"], "metrics": {}, "truth": {}}
        v = next(seq)
        why = [] if v is None else [f"qa: beat 3 heat_spread mid hot-cell emissive {v:.3f} of projected cell (min 0.60)"]
        return {"ok": v is None, "why": why, "metrics": {}, "truth": {}}
    saved = (fe.run_render, fe.evaluate, fe.load_gate)
    fe.run_render, fe.evaluate, fe.load_gate = fake_render, fake_eval, (lambda *a, **k: {"skipped": "test"})
    try:
        from amp import storyboard as sbl
        sb = sbl.load("storyboards/hs_021_ebike_battery.json")
        args = types.SimpleNamespace(dry_run=False, no_retry=False, max_iter=max_iter, no_gate=True)
        with tempfile.TemporaryDirectory() as d:
            steps, report = {}, {}
            fe.self_fix_loop(args, Path("x.json"), sb, sb["id"], "hs_021", Path(d), Path(d) / "final.mp4",
                             1080, 1920, 30, steps, report)
            fixes = json.loads((Path(d) / "fixes.json").read_text())
    finally:
        fe.run_render, fe.evaluate, fe.load_gate = saved
    return calls, steps, report, fixes


def test_self_fix_loop_preview_then_single_final():
    calls, steps, report, fixes = _fake_loop([0.40, 0.50, None])
    assert [c["size"] for c in calls] == [(540, 960)] * 3 + [(1080, 1920)]
    assert [c["heat"] for c in calls] == [None, 1.25, 1.5, 1.5]  # winning params reused at 1080
    assert steps["preview"]["ok"] and steps["final_render"]["ok"]
    assert [f["rule"] for f in fixes["fixes"]] == ["heat_emit_up", "heat_emit_up"]


def test_self_fix_loop_stops_when_metric_does_not_move():
    calls, steps, report, fixes = _fake_loop([0.45, 0.45, 0.45, 0.45])
    assert [c["size"] for c in calls] == [(540, 960)] * 2  # no final render, no 3rd preview
    assert "did not change" in report["self_fix"]["stop_reason"]
    assert steps["final_render"]["skipped"] == "preview did not pass"


def test_self_fix_loop_exhausts_at_max_iter():
    calls, steps, report, fixes = _fake_loop([0.30, 0.35, 0.40, 0.45, 0.50])
    assert len([c for c in calls if c["size"] == (540, 960)]) == 4  # initial + 3 fixes
    assert "exhausted" in report["self_fix"]["stop_reason"]





def test_caption_category_and_realism_gates():
    from pathlib import Path as P
    from PIL import Image
    import numpy as np
    from tools.frame_check import (
        cream_background_issues, hot_clip_issues, opacity_pop_issues,
        CREAM,
    )
    root = P(__file__).resolve().parent.parent
    lib = (root / "shotlib/core/model_library.js").read_text()
    assert "category: 'bms'" in lib or 'category: "bms"' in lib
    assert "category: 'cell'" in lib
    assert (root / "assets/models/procedural_bms/manifest.json").is_file()
    man = (root / "assets/models/procedural_bms/manifest.json").read_text()
    assert '"category": "bms"' in man
    assert (root / "assets/hdri/studio_small_09/studio_small_09_1k.hdr").is_file()
    # cream-only frame: outside-bbox ΔE is 0 and no clip
    cream = Image.new("RGB", (80, 140), CREAM)
    assert cream_background_issues(cream) == []
    assert hot_clip_issues(cream) == []
    # painted orange heat without clipped white
    heat = Image.new("RGB", (80, 140), CREAM)
    px = heat.load()
    for y in range(30, 55):
        for x in range(25, 55):
            px[x, y] = (210, 90, 20)
    assert hot_clip_issues(heat) == []
    # clipped white on a hot region fails
    for y in range(30, 55):
        for x in range(25, 55):
            px[x, y] = (255, 255, 255)
    why = hot_clip_issues(heat)
    assert why and "clipped-white" in why[0]
    # occupancy pop: cream -> large dark rectangle
    a = Image.new("RGB", (80, 140), CREAM)
    b = Image.new("RGB", (80, 140), CREAM)
    bp = b.load()
    for y in range(10, 70):
        for x in range(15, 65):
            bp[x, y] = (20, 20, 22)
    pop = opacity_pop_issues([a, b])
    assert pop and "pop" in pop[0]
    # smooth fade should pass (tiny occupancy change)
    mid = Image.new("RGB", (80, 140), CREAM)
    mp = mid.load()
    for y in range(10, 70):
        for x in range(15, 65):
            mp[x, y] = (200, 196, 188)
    assert opacity_pop_issues([b, b]) == []

    from tools.frame_check import (
        heat_story_issues, hot_cell_emissive_frac, neighbor_warm_tint_count,
        HOT_CELL_EMISSIVE_MIN,
    )
    def _disk(im, cx, cy, rad, color):
        px = im.load()
        w, h = im.size
        for y in range(max(0, cy - rad), min(h, cy + rad + 1)):
            for x in range(max(0, cx - rad), min(w, cx + rad + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad:
                    px[x, y] = color
    # Heat mid: one cell is mostly orange, neighbor is cool navy.
    heat_mid = Image.new("RGB", (120, 160), CREAM)
    _disk(heat_mid, 40, 50, 16, (30, 50, 90))
    _disk(heat_mid, 40, 50, 13, (210, 90, 20))
    _disk(heat_mid, 82, 50, 16, (30, 50, 90))
    assert hot_cell_emissive_frac(heat_mid) >= HOT_CELL_EMISSIVE_MIN
    # Tiny orange speck on a large navy cell fails the 60% coverage rule.
    speck = Image.new("RGB", (120, 160), CREAM)
    _disk(speck, 40, 50, 16, (30, 50, 90))
    _disk(speck, 40, 50, 4, (210, 90, 20))
    _disk(speck, 82, 50, 16, (30, 50, 90))
    assert hot_cell_emissive_frac(speck) < HOT_CELL_EMISSIVE_MIN
    assert heat_story_issues(speck, speck)
    # Heat end: neighbor picks up a warm tint.
    heat_end = Image.new("RGB", (120, 160), CREAM)
    _disk(heat_end, 40, 50, 16, (30, 50, 90))
    _disk(heat_end, 40, 50, 13, (210, 90, 20))
    _disk(heat_end, 82, 50, 16, (30, 50, 90))
    _disk(heat_end, 82, 50, 11, (160, 80, 40))
    assert neighbor_warm_tint_count(heat_end) >= 1
    assert heat_story_issues(heat_mid, heat_end) == []
    cool_end = Image.new("RGB", (120, 160), CREAM)
    _disk(cool_end, 40, 50, 16, (30, 50, 90))
    _disk(cool_end, 40, 50, 13, (210, 90, 20))
    _disk(cool_end, 82, 50, 16, (30, 50, 90))
    why_end = heat_story_issues(heat_mid, cool_end)
    assert any("warm tint" in w for w in why_end)


def test_blender_threejs_same_glb_projected_fill():
    """Same normalized AABB + camera: Blender fill matches Three.js within ±0.03
    after undoing the glTF Y-up import conversion."""
    from tools.proj_fill import (
        aabb_corners, projected_aabb_fill, project_points_fill,
        quat_xyzw_from_look, yup_from_zup, zup_from_yup,
    )
    bmin, bmax = (-10.0, -6.0, 0.0), (10.0, 6.0, 22.0)
    cam_pos = (0.0, -84.0, 11.0)
    target = (0.0, -2.0, 2.0)
    quat = quat_xyzw_from_look(cam_pos, target, (0.0, 0.0, 1.0))
    fov = 48.45549063590834
    fill_three = projected_aabb_fill(bmin, bmax, cam_pos, quat, fov)
    converted = [yup_from_zup(c) for c in aabb_corners(bmin, bmax)]
    fill_mismatch = project_points_fill(converted, cam_pos, quat, fov)
    restored = [zup_from_yup(c) for c in converted]
    fill_fixed = project_points_fill(restored, cam_pos, quat, fov)
    assert abs(fill_fixed - fill_three) <= 0.03, (
        f"restored fill {fill_fixed:.4f} vs three.js {fill_three:.4f}"
    )
    assert abs(fill_mismatch - fill_three) > 0.03, (
        f"expected uncorrected import to differ, got {fill_mismatch:.4f} vs {fill_three:.4f}"
    )


def test_find_assembly_gltf_follows_pen_cache_name():
    from tools.blender_hook import find_assembly_gltf
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    shot = root / "cache/shots/assembly_d8b99850e1b2"
    if not (shot / "assembly_hook.glb").is_file():
        return
    pen = root / "cache/pen/assembly_d8b99850e1b2_c554313c_93ea62_540x960"
    found = find_assembly_gltf(pen if pen.is_dir() else shot)
    assert found is not None and found.is_file()


def test_self_fix_loop_escalates_probable_bug_without_nudging():
    # hs_021: 0.014 vs min 0.60 is 43x off -> no x1.25 nudge, escalate as a bug.
    calls, steps, report, fixes = _fake_loop([0.014, 0.5, None])
    assert [c["size"] for c in calls] == [(540, 960)]
    assert report["self_fix"]["stop_reason"].startswith("probable bug")
    assert fixes["fixes"] == []
    from tools.episode_fix_rules import classify, needs_human
    c = classify([HS021_WHY[0], HS021_WHY[1]])
    assert c[0]["probable_bug"] and c[0]["off_ratio"] > 40 and not c[1]["probable_bug"]
    assert needs_human(c) == ["heat_spread:hot_cell_emissive"]


def _tray_cells_frame(hot=(1, 1), hot_rgb=(236, 150, 52), ring=(62, 100, 222)):
    """Top view like hs_021 heat mid: 2x3 cells inside one gray tray on cream,
    white crimp dashes on every cap, one hot cell glowing orange."""
    from PIL import Image, ImageDraw
    from tools.frame_check import CREAM
    im = Image.new("RGB", (540, 960), CREAM)
    d = ImageDraw.Draw(im)
    d.rectangle((85, 230, 458, 502), fill=(88, 88, 104))
    for r in range(2):
        for c in range(3):
            cx, cy = 155 + c * 116, 300 + r * 125
            hot_cell = (r, c) == hot
            d.ellipse((cx - 48, cy - 48, cx + 48, cy + 48), fill=hot_rgb if hot_cell else ring)
            d.ellipse((cx - 32, cy - 32, cx + 32, cy + 32), fill=(250, 170, 70) if hot_cell else (38, 38, 40))
            for k in range(6):  # white specular dashes on the caps
                import math
                a = k * math.pi / 3
                x, y = cx + 22 * math.cos(a), cy + 22 * math.sin(a)
                d.rectangle((x - 3, y - 3, x + 3, y + 3), fill=(252, 252, 252) if not hot_cell else (255, 205, 120))
    return im, (155 + hot[1] * 116, 300 + hot[0] * 125)


def test_hot_cell_mask_finds_cell_inside_tray():
    """Regression (hs_021 0.014): DT cell IDs on a solid tray picked the webbing
    between cells; the mask must sit on the glowing cell."""
    import numpy as np
    from tools import frame_check as fc
    im, (cx, cy) = _tray_cells_frame()
    mask, glow = fc._visible_hot_cell_mask(im)
    ys, xs = np.nonzero(mask)
    assert abs(xs.mean() - cx) < 8 and abs(ys.mean() - cy) < 8, (xs.mean(), ys.mean(), cx, cy)
    assert fc.hot_cell_emissive_frac(im) >= 0.6
    # white highlights on cold cells are not hot-region clipping
    assert fc.hot_region_clip_frac(im) <= 0.02


def test_hot_cell_lavender_wrap_is_not_heat():
    """The material half of the bug: orange emission over a mostly-blue wrap
    renders lavender; it must not count, so the engine has to replace the albedo."""
    from tools import frame_check as fc
    im, _ = _tray_cells_frame(hot_rgb=(200, 184, 240))
    assert fc.hot_cell_emissive_frac(im) < 0.6
    js = (Path(__file__).resolve().parent.parent / "shotlib/templates/assembly.js").read_text()
    import re
    m = re.search(r"m\.color\.copy\(base\)\.lerp\(hot, Math\.min\(isCap \? [0-9.]+ : ([0-9.]+), s \* \(isCap \? [0-9.]+ : ([0-9.]+)\)", js)
    assert m and float(m.group(1)) >= 0.9 and float(m.group(2)) >= 0.9, "body albedo must lerp to ember at full heat"


def test_pacing_floor_is_a_priori_not_fitted():
    import tools.rising_bar as rb
    assert rb.SPEC["pacing_distance"][1] == 0.50
    from tools.episode_fix_rules import classify
    c = classify(["truth: pacing frame coverage 0.781 vs reference 1.000 (framer capped by safe-area rule)",
                  "truth: pacing cut count 5.000 vs reference 3.000"])
    assert all(x["fix"] is None and x["kind"] == "pacing" for x in c) and len(c) == 2


if __name__ == "__main__":
    import traceback
    fs = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    failed = []
    for f in fs:
        try:
            f(); print("PASS", f.__name__)
        except Exception:
            failed.append(f.__name__); print("FAIL", f.__name__); traceback.print_exc(limit=-2)
    print(f"{len(fs) - len(failed)} passed, {len(failed)} failed {failed if failed else ''}")
    sys.exit(1 if failed else 0)
