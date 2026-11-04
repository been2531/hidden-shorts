"""Offline test of the read-only thumb-check matcher (no network).
  live 1280x720 pillarboxed copy of our vertical thumb -> match (d <= THUMB_MATCH_MAX)
  a real video frame / another design                  -> no match"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from PIL import Image
import rz_youtube_upload as U
T = "/workspace/autonomous-media-pipeline/out/thumbs"
fs = sorted(glob.glob(T + "/hs_0*_final.jpg"))
if len(fs) < 2:
    print("SKIP: no local thumbs"); sys.exit(0)
def pillar(img):
    v = img.convert("RGB").resize((405, 720)); bg = Image.new("RGB", (1280, 720), (70, 70, 70)); bg.paste(v, ((1280 - 405) // 2, 0)); return bg
a, b = Image.open(fs[0]), Image.open(fs[1])
assert U.thumb_distance(pillar(a), a) <= U.THUMB_MATCH_MAX, "same thumb must match"
assert U.thumb_distance(pillar(a), b) > U.THUMB_MATCH_MAX, "different thumb must not match"
assert U._pillar_crop(a).size == a.size   # vertical input untouched
print("test_thumb_check OK")
