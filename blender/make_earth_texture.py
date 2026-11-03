"""Rasterize Natural Earth 110m land (public domain) into the stylized equirectangular textures used by
shot_globe_cables.py.  Run: python3 blender/make_earth_texture.py"""
import json, os
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); T = os.path.join(ROOT, "assets/textures")
W, H = 2048, 1024
d = json.load(open(os.path.join(T, "ne_110m_land.geojson")))
im = Image.new("RGB", (W, H), (6, 18, 36)); em = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
def P(lon, lat): return ((lon + 180) / 360 * W, (90 - lat) / 180 * H)
for f in d["features"]:
    g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    for poly in polys:
        ring = [P(*c) for c in poly[0]]; dr.polygon(ring, fill=(38, 52, 70)); de.line(ring + [ring[0]], fill=255, width=3)
for lon in range(-180, 181, 30): x = P(lon, 0)[0]; dr.line([(x, 0), (x, H)], fill=(14, 32, 56), width=1)
for lat in range(-60, 61, 30): y = P(0, lat)[1]; dr.line([(0, y), (W, y)], fill=(14, 32, 56), width=1)
im.save(os.path.join(T, "earth_stylized_2048.png")); em.filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(T, "earth_coast_emission_2048.png"))
