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
keep = [i + 1 for i, s in enumerate(nsz) if s > 3000]
# thin shoulder straps of the crop top are small separate white pieces above it
for i, sl in enumerate(ndi.find_objects(nlab), 1):
    if nsz[i - 1] > 30 and sl[0].start > 300 and sl[0].stop < 430 and 290 < sl[1].start and sl[1].stop < 510:
        keep.append(i)
clothes = np.isin(nlab, keep)
# the 3px straps are warm-white with grey edges: take whatever is not skin inside their two vertical runs
straps = np.zeros_like(clothes)
for sx0, sx1 in ((324, 345), (442, 465)):
    box = np.zeros_like(clothes)
    box[316:406, sx0:sx1] = True
    straps |= box & fg & (((r - g) < 19) | (mn < 205))
clothes |= ndi.binary_dilation(straps, iterations=1) & fg
clothes = ndi.binary_fill_holes(clothes)
core_skin = (sat > 0.1) & (mn > 165)
# the visible fabric = white cloth + its own grey outline (never the pale skin around it)
fabric = clothes | (ndi.binary_dilation(clothes, iterations=2) & fg & ~core_skin & ~((sat > 0.07) & (mn > 150)))
# clothing outlines (the band right around the white clothes) keep their original colour
clothes |= ndi.binary_dilation(clothes, iterations=6) & ~core_skin
skin &= ~clothes

# base skin colour = median of clearly-skin pixels
core = skin & (sat > 0.1) & (mn > 170)
base = np.median(a[core], axis=0)

# ---- split the white underclothes into their own layers; the body underneath gets a plain skin fill
rows = np.arange(H)[:, None]
fill = clothes & fg
under_top = fabric & (rows < 530)
under_bot = fabric & (rows >= 530)
# nearest clean skin colour for every clothes pixel, then smoothed so it reads as plain skin
# plain base skin, a touch darker toward the region's edges, with a thin outline against the background
din = ndi.distance_transform_edt(fill)
shade = 0.95 + 0.05 * np.clip(din / 14, 0, 1)
near = base[None, None, :] * shade[..., None]
edge_bg = fill & ndi.binary_dilation(alpha < 0.5, iterations=2)
near[edge_bg] = [196, 156, 138]
for c in range(3):
    near[..., c] = np.where(fill, ndi.gaussian_filter(near[..., c], 0.8), near[..., c])
body = a.astype(float).copy()
body[fill] = near[fill]
for name, m in (("under_top", under_top), ("under_bottom", under_bot)):
    soft = np.clip(ndi.gaussian_filter(m.astype(float), 0.6) * 1.25, 0, 1) * m
    la = (soft * alpha * 255).astype(np.uint8)
    Image.fromarray(np.dstack([a.astype(np.uint8), la]), "RGBA").save(OUT / f"{name}.png")

# ---- clean skin shading for the whole body (everything except the eyes)
# ratio = L (smooth brightness relative to the base skin) x chroma (soft blush / lip tint)
def lum_of(c):
    return 0.3 * c[..., 0] + 0.59 * c[..., 1] + 0.11 * c[..., 2]


def masked_blur(v, m, sigma):
    m = m.astype(float)
    num = ndi.gaussian_filter(v * m, sigma)
    den = ndi.gaussian_filter(m, sigma)
    return np.where(den > 1e-3, num / np.maximum(den, 1e-3), 0), den


# eye opacity E: lashes, iris and pure eye-white keep their drawn colours (E=1); the pale skin-coloured
# anti-alias around them fades to recoloured skin, so deep tones get no white rims
hull = eye_blob
light_n = np.clip((0.11 - sat) / 0.05, 0, 1) * np.clip((mn - 168) / 45, 0, 1)
lum0 = 0.3 * r + 0.59 * g + 0.11 * b
iris = (sat > 0.3) & (r - b > 60) & (mn < 110)
E_dark = np.clip((200 - lum0) / 115, 0, 1)
E = np.where(iris, 1.0, np.maximum(E_dark, light_n)) * hull
eye_blob = hull & (E > 0.5)
skin_all = fg & ~(E > 0.98)
# the old clothes' seam lines sit a little outside the white cloth: treat anything non-skin near it as covered too
fill = fill | (ndi.binary_dilation(clothes, iterations=13) & fg & ~core_skin)
fill = ndi.binary_opening(fill, iterations=1) | (fill & ndi.binary_dilation(clothes, iterations=6))
af = a.astype(float)
lb = float(lum_of(base[None, None, :])[0, 0])
L = lum_of(af) / lb
# faint hem / waistband seam lines of the old clothes (below the collarbones) are not part of the body
near = ndi.binary_dilation(clothes, iterations=15) & fg
seam = near & (L < 0.975) & (rows > 350)
fill = fill | (ndi.binary_dilation(seam, iterations=1) & near)
true_skin = skin & ~fill
# skin under the old underclothes: a plain mannequin tone that blends from the neighbouring real skin
src = true_skin & (L > 0.86) & (L < 1.08)
Lconst = float(np.median(L[src]))
_, (iy, ix) = ndi.distance_transform_edt(~src, return_indices=True)
Lnear = ndi.gaussian_filter(L[iy, ix], 3)
t = np.clip(ndi.distance_transform_edt(fill) / 14, 0, 1)
Lf = (1 - t) * Lnear + t * Lconst
dist_bg = ndi.distance_transform_edt(fg)
Lf = Lf * (0.9 + 0.1 * np.clip(dist_bg / 9, 0, 1))
L = np.where(fill, Lf, L)
# remove the paper / JPEG grain in flat skin; keep drawn lines (big local differences) crisp
Ls, _ = masked_blur(L, skin_all, 1.3)
flat = np.abs(L - Ls) < 0.045
L = np.where(flat & skin_all, Ls, L)
# no light halos around the eyes on deep tones
eye_ring = ndi.binary_dilation(hull, iterations=4) & ~hull
L = np.where(eye_ring, np.minimum(L, 1.0), L)
chroma = af / base[None, None, :] / np.maximum(L, 0.05)[..., None]
chroma_skin = np.median(chroma[src], axis=0)
chroma = np.where(fill[..., None], chroma_skin[None, None, :], chroma)
for c in range(3):
    chroma[..., c], _ = masked_blur(np.clip(chroma[..., c], 0.6, 1.5), skin_all, 2.2)
# the outer silhouette is a clean drawn line (no white fringe from the old background)
LINE = np.array([186, 142, 124], float)
l_line = float(lum_of(LINE[None, None, :])[0, 0]) / lb
rim2 = fg & ~ndi.binary_erosion(fg, iterations=2)
band5 = fg & ~ndi.binary_erosion(fg, iterations=6) & ~rim2 & (rows > 300) & (rows < 1300)
cols = np.arange(W)[None, :]
hands = (rows > 640) & (rows < 730) & ((cols < 215) | (cols > 545))
interior = fg & ndi.binary_erosion(fg, iterations=6) & (L > 0.85)
_, (jy, jx) = ndi.distance_transform_edt(~interior, return_indices=True)
# the doll's own outline (dark) and the pale paper line inside it on the shins: both become plain skin
inner_line = band5 & ~hands & ((L < l_line + 0.2) | (np.abs(L - L[jy, jx]) > 0.032))
L = np.where(inner_line, L[jy, jx], L)
chroma = np.where(inner_line[..., None], chroma[jy, jx], chroma)
L = np.where(rim2, np.minimum(L, l_line), L)
chroma = np.where(rim2[..., None], (LINE / base / l_line)[None, None, :], chroma)
ratio = np.clip(L[..., None] * chroma * 200.0, 0, 255).astype(np.uint8)
w = 1 - E
skin_a = (np.clip(w, 0, 1) * alpha * 255).astype(np.uint8)
Image.fromarray(np.dstack([ratio, skin_a]), "RGBA").save(OUT / "skin.png")
body = np.where(skin_all[..., None], np.clip(L[..., None] * chroma * base, 0, 255), body)
body[rim2] = LINE
Image.fromarray(np.dstack([body.astype(np.uint8), (alpha * 255).astype(np.uint8)]), "RGBA").save(OUT / "doll.png")
Image.fromarray(np.dstack([a.astype(np.uint8), (alpha * 255).astype(np.uint8)]), "RGBA").save(OUT / "doll_dressed.png")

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
