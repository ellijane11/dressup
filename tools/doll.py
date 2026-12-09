"""Doll: remove white background, split into line/detail layer + skin ratio map for recolouring.

Usage: python doll.py <raw_dir> <out_dir>
Outputs:
  doll.png       full doll RGBA (original colours, background removed)
  skin.png       RGBA: RGB = per-channel ratio pixel/base_skin * 200 (clipped), A = skin mask * doll alpha
  doll_meta.json landmark coordinates (pixels in doll.png)
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

a = np.asarray(Image.open(RAW / "7.png").convert("RGB")).astype(int)
H, W = a.shape[:2]
r, g, b = a[..., 0], a[..., 1], a[..., 2]
mn = np.minimum(np.minimum(r, g), b)
mx = np.maximum(np.maximum(r, g), b)

# ---- background: flood from image border through near-white
white = (mn > 236) & (mx - mn < 20)
seed = np.zeros_like(white)
seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
seed &= white
bg = ndi.binary_propagation(seed, mask=white)
fg = ~bg
# keep largest component only
lab, n = ndi.label(fg)
sizes = ndi.sum(fg, lab, range(1, n + 1))
fg = lab == (np.argmax(sizes) + 1)
fg = ndi.binary_fill_holes(fg)
alpha = fg.astype(float)
rim = fg & ~ndi.binary_erosion(fg, iterations=2)
soft = np.clip((252 - mn) / 45.0, 0.2, 1.0)
alpha[rim] = np.minimum(alpha[rim], soft[rim])

# ---- skin mask: warm hue with some saturation (white clothes are near-neutral)
sat = (mx - mn) / np.maximum(mx, 1)
warm = (r >= g) & (g >= b - 6) & (r - b > 14)
skin = fg & warm & (sat > 0.075)

# exclude the eyes (irises / lashes / eye whites) by finding dark blobs in the face
face_band = np.zeros_like(skin)
face_band[int(H * 0.10):int(H * 0.22), :] = True
dark = (mx < 150) & face_band & fg
dlab, dn = ndi.label(ndi.binary_closing(dark, iterations=2))
eyes = []
for i, sl in enumerate(ndi.find_objects(dlab), 1):
    area = (dlab[sl] == i).sum()
    if area > 250:
        ys, xs = sl
        eyes.append((xs.start, ys.start, xs.stop, ys.stop, int(area)))
eyes = sorted(eyes, key=lambda e: -e[4])[:2]
eyes = sorted(eyes, key=lambda e: e[0])
eye_mask = np.zeros_like(skin)
for x0, y0, x1, y1, _ in eyes:
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2 + 3, (y1 - y0) / 2 + 3
    yy, xx = np.ogrid[:H, :W]
    eye_mask |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
# eye blob = lashes + iris + sclera as one solid shape; everything else around it is skin
eye_parts = eye_mask & ((mx < 165) | ((sat < 0.09) & (mn > 195)))
from scipy.spatial import ConvexHull
from PIL import ImageDraw

hull_img = Image.new("L", (W, H), 0)
hd = ImageDraw.Draw(hull_img)
elab, en = ndi.label(eye_mask)
for i in range(1, en + 1):
    pts = np.argwhere(eye_parts & (elab == i))
    if len(pts) < 10:
        continue
    hull = ConvexHull(pts[:, ::-1])
    hd.polygon([tuple(p) for p in pts[:, ::-1][hull.vertices]], fill=255)
eye_blob = np.asarray(hull_img) > 0
skin &= ~eye_blob

# white clothes (top + leggings): large neutral regions, hole-filled, never recoloured
neutral = fg & (sat < 0.06) & (mn > 200)
nlab, nn = ndi.label(neutral)
nsz = ndi.sum(neutral, nlab, range(1, nn + 1))
clothes = np.isin(nlab, [i + 1 for i, s in enumerate(nsz) if s > 3000])
clothes = ndi.binary_fill_holes(clothes)
core_skin = (sat > 0.1) & (mn > 165)
# clothing outlines (the band right around the white clothes) keep their original colour
clothes |= ndi.binary_dilation(clothes, iterations=6) & ~core_skin
skin &= ~clothes

# base skin colour = median of clearly-skin pixels
core = skin & (sat > 0.1) & (mn > 170)
base = np.median(a[core], axis=0)
ratio = np.clip(a / base * 200.0, 0, 255).astype(np.uint8)
w = ndi.gaussian_filter(skin.astype(float), 0.6)
w = np.where(skin, np.maximum(w, 0.6), w * 0.6)
skin_a = (np.clip(w, 0, 1) * alpha * 255).astype(np.uint8)
Image.fromarray(np.dstack([ratio, skin_a]), "RGBA").save(OUT / "skin.png")
Image.fromarray(np.dstack([a.astype(np.uint8), (alpha * 255).astype(np.uint8)]), "RGBA").save(OUT / "doll.png")

# ---- landmarks
ys, xs = np.nonzero(fg)
top = int(ys.min())
# head: rows above the neck; find narrowest row between head and shoulders
widths = fg.sum(axis=1)
head_rows = range(top + 40, int(H * 0.30))
neck_y = min(head_rows, key=lambda y: widths[y] if widths[y] > 0 else 9999)
head_h = neck_y - top
row_w = [(y, widths[y]) for y in range(top, neck_y)]
# face width measured at eye level excluding ears: use skin span at eye centre row
eye_cy = int(np.mean([(e[1] + e[3]) / 2 for e in eyes]))
eye_cx = [int((e[0] + e[2]) / 2) for e in eyes]
row = fg[eye_cy]
xs_row = np.nonzero(row)[0]
meta = {
    "W": W, "H": H, "base_skin": [round(float(v), 1) for v in base],
    "top": top, "neck_y": int(neck_y), "head_h": int(head_h),
    "eyes": [{"x": eye_cx[k], "y": eye_cy, "box": list(map(int, eyes[k][:4]))} for k in range(len(eyes))],
    "eye_row_span": [int(xs_row.min()), int(xs_row.max())],
    "bbox": [int(xs.min()), top, int(xs.max()), int(ys.max())],
}
(OUT / "doll_meta.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta))
