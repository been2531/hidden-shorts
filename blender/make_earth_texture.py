"""Rasterize Natural Earth 110m land (public domain) into the stylized equirectangular textures used by
shot_globe_cables.py.  Run: python3 blender/make_earth_texture.py"""
import json, os
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); T = os.path.join(ROOT, "assets/textures")
W, H = 2048, 1024
import sys
BRIGHT = "bright" in sys.argv[1:]
OCEAN, LAND, GRID = ((18, 80, 190), (80, 196, 110), None) if BRIGHT else ((6, 18, 36), (38, 52, 70), (14, 32, 56))
d = json.load(open(os.path.join(T, "ne_110m_land.geojson")))
im = Image.new("RGB", (W, H), OCEAN); em = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
def P(lon, lat): return ((lon + 180) / 360 * W, (90 - lat) / 180 * H)
for f in d["features"]:
    g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    for poly in polys:
        ring = [P(*c) for c in poly[0]]; dr.polygon(ring, fill=LAND); de.line(ring + [ring[0]], fill=255, width=3)
for lon in (range(-180, 181, 30) if GRID else []): x = P(lon, 0)[0]; dr.line([(x, 0), (x, H)], fill=GRID, width=1)
for lat in (range(-60, 61, 30) if GRID else []): y = P(0, lat)[1]; dr.line([(0, y), (W, y)], fill=GRID, width=1)
sfx = "_bright" if BRIGHT else ""
im.save(os.path.join(T, f"earth_stylized{sfx}_2048.png")); em.filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(T, f"earth_coast_emission{sfx}_2048.png"))
