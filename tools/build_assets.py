"""Build web-app assets from extracted stickers + raw sheets.

Usage: python build_assets.py <stickers_dir> <raw_dir> <doll_dir> <app_dir>
Writes <app_dir>/assets/*.webp|png and <app_dir>/items.js (window.ITEMS, window.DOLL).
Placement is in doll pixel space (doll.png, 756x1344): cx, cy = centre, w = width, rot = degrees.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean import clean  # noqa: E402
import bangles  # noqa: E402
import halter  # noqa: E402
import cola  # noqa: E402
import shoes  # noqa: E402

STK, RAW, DOLLD, APP = map(Path, sys.argv[1:5])
ASSETS = APP / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- doll landmarks (doll.png px)
D = {
    "W": 756, "H": 1344,
    "face_cx": 403, "eyes": [(333, 191), (468, 191)],
    "ears": [(284, 205), (522, 205)], "lobes": [(287, 240), (521, 240)],
    "nose": (402, 243), "neck_top": 300, "collar": 345,
    "waist_y": 535, "feet_y": 1336, "wrists": [(176, 628), (590, 636)], "hands": [(118, 684), (630, 694)],
}


def load(fn):
    return np.asarray(Image.open(STK / fn).convert("RGBA")).copy()


def save(arr, name, quality=90, kind="default"):
    arr = clean(arr, kind)
    im = Image.fromarray(arr, "RGBA")
    a = arr[..., 3]
    nz = np.argwhere(a > 8)
    (y0, x0), (y1, x1) = nz.min(0), nz.max(0) + 1
    im = im.crop((x0, y0, x1, y1))
    im.save(ASSETS / f"{name}.webp", "WEBP", quality=quality, method=6)
    return im.size


def chans(a):
    r, g, b = (a[..., i].astype(int) for i in range(3))
    mn = np.minimum(np.minimum(r, g), b)
    mx = np.maximum(np.maximum(r, g), b)
    return r, g, b, mn, mx


# ---------------------------------------------------------------- fixes
def remove_enclosed_white(a, min_area=120, thresh=228):
    r, g, b, mn, mx = chans(a)
    w = (a[..., 3] > 0) & (mn > thresh) & (mx - mn < 22)
    lab, n = ndi.label(w)
    sizes = ndi.sum(w, lab, range(1, n + 1))
    kill = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= min_area])
    kill = ndi.binary_dilation(kill, iterations=1) & (mn > 200) & (mx - mn < 40)
    a[..., 3][kill] = 0
    return a


def skin_like(a):
    r, g, b, mn, mx = chans(a)
    return (a[..., 3] > 0) & (r > 205) & (g > 150) & (b > 130) & (r - b > 22) & (r - g > 8) & (r - g < 75)


def hair_ears(a):
    """Return list of ear components (cx, cy, area) and a removal mask."""
    sk = skin_like(a)
    sk = ndi.binary_opening(sk, iterations=1)
    lab, n = ndi.label(sk)
    h, w = sk.shape
    comps = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        area = int((lab[sl] == i).sum())
        if area < 40:
            continue
        cy, cx = ndi.center_of_mass(lab == i)
        if cy > h * 0.75:
            continue
        comps.append((cx, cy, area, i))
    left = [c for c in comps if c[0] < w * 0.45]
    right = [c for c in comps if c[0] > w * 0.55]
    ears = []
    if left and right:
        L = max(left, key=lambda c: c[2])
        R = max(right, key=lambda c: c[2])
        if abs(L[1] - R[1]) < h * 0.12:
            ears = [L, R]
    mask = np.isin(lab, [c[3] for c in comps])
    mask = ndi.binary_dilation(mask, iterations=1) & (chans(a)[0] > 150)
    return ears, mask


def face_hole(a):
    """Max horizontal transparent gap around the centre column in the upper part of the hair."""
    A = a[..., 3] > 100
    h, w = A.shape
    cx = w // 2
    rows = np.nonzero(A[:, cx])[0]
    if len(rows) == 0:
        return None
    y = rows[0]
    while y < h and A[y, cx]:
        y += 1
    top = y
    best = (0, top)
    for yy in range(top, min(h, top + int(w * 0.75))):
        if A[yy, cx]:
            continue
        L = np.nonzero(A[yy, :cx])[0]
        R = np.nonzero(A[yy, cx:])[0]
        if len(L) == 0 or len(R) == 0:
            continue
        gap = (cx + R[0]) - L[-1]
        if gap > best[0]:
            best = (gap, yy, (cx + R[0] + L[-1]) / 2)
    return {"top": top, "gap": best[0], "row": best[1], "cx": best[2] if len(best) > 2 else cx}


def lens_alpha(a, seeds_frac=((0.27, 0.52), (0.73, 0.52))):
    """Make lenses translucent. Region-grow from lens centres over low-gradient pixels."""
    r, g, b, mn, mx = chans(a)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    sm = ndi.gaussian_filter(lum, 1.0)
    grad = np.hypot(ndi.sobel(sm, 0), ndi.sobel(sm, 1))
    A = a[..., 3] > 100
    h, w = A.shape
    flat = A & (grad < 55)
    lab, n = ndi.label(flat)
    lens = np.zeros_like(A)
    total = A.sum()
    xs_grid = np.arange(w)[None, :].repeat(h, 0)
    for side, (fx, fy) in enumerate(seeds_frac):
        half = (xs_grid < w / 2) if side == 0 else (xs_grid >= w / 2)
        # several seeds around the expected lens centre; keep every sizeable flat region hit
        for ox in (-0.07, -0.035, 0, 0.035, 0.07):
            for oy in (-0.18, -0.09, 0, 0.09, 0.18):
                sx, sy = int(w * (fx + ox)), int(h * (fy + oy))
                if not (0 <= sx < w and 0 <= sy < h):
                    continue
                i = lab[sy, sx]
                if i == 0:
                    continue
                comp = lab == i
                if comp.sum() < 0.012 * total or comp.sum() > 0.85 * total:
                    continue
                lens |= comp & half
    # leftover enclosed sticker-white (e.g. between double bridges) becomes clear lens too
    _, _, _, mn_, mx_ = chans(a)
    wh = A & (mn_ > 225) & (mx_ - mn_ < 20)
    wl, wn = ndi.label(wh)
    for i, sz in enumerate(ndi.sum(wh, wl, range(1, wn + 1)), 1):
        if sz > 25:
            lens |= wl == i
    # lens streaks / highlights split regions: close + fill holes, then grow to the frame edge
    lens = ndi.binary_fill_holes(ndi.binary_closing(lens, iterations=3))
    lens = ndi.binary_dilation(lens, iterations=2) & A & (grad < 120)
    lens = ndi.binary_fill_holes(lens)
    if lens.sum() == 0:
        return a, lens
    L = lum[lens]
    med = np.median(L)
    # darker tint -> more opaque, but always see-through; highlights stay brighter
    base_alpha = np.clip(0.16 + (255 - lum) / 255 * 0.42, 0.14, 0.58)
    highlight = lum > med + 18
    alpha = np.where(highlight, np.clip(base_alpha + 0.25, 0, 0.8), base_alpha)
    a[..., 3] = np.where(lens, (alpha * a[..., 3]).astype(np.uint8), a[..., 3])
    return a, lens


def split_pair(a):
    A = a[..., 3] > 60
    lab, n = ndi.label(ndi.binary_closing(A, iterations=2))
    sizes = ndi.sum(A, lab, range(1, n + 1))
    order = np.argsort(sizes)[::-1][:2] + 1
    parts = []
    for i in order:
        m = ndi.binary_dilation(lab == i, iterations=2)
        p = a.copy()
        p[..., 3] = np.where(m, p[..., 3], 0)
        cx = ndi.center_of_mass(lab == i)[1]
        parts.append((cx, p))
    parts.sort(key=lambda t: t[0])
    return parts[0][1], parts[1][1]


# ---------------------------------------------------------------- catalogue
ITEMS = []


def add(id_, name, cat, sub, slot, src, fit, tags, z, **extra):
    ITEMS.append({"id": id_, "name": name, "cat": cat, "sub": sub, "slot": slot, "src": src, "fit": fit, "tags": tags, "z": z, **extra})


def box_fit(size, cx, top, w):
    iw, ih = size
    h = w * ih / iw
    return {"cx": cx, "cy": top + h / 2, "w": w, "rot": 0}


Z = {"shoes": 8, "bottom": 10, "top": 20, "waist": 24, "bangles": 26, "necklace": 30, "choker": 31, "hair": 16,
     "earrings": 45, "nose": 46, "glasses": 50, "hairacc": 55, "bag": 60, "prop": 62}

# ---- tops: cut from 9.png, where the same doll wears each top, then registered onto our doll
def eye_centroids(rgb, x0, x1, y0, y1):
    mx = rgb.max(axis=2)
    band = np.zeros(mx.shape, bool)
    band[y0:y1, x0:x1] = True
    lab, n = ndi.label(ndi.binary_closing((mx < 150) & band, iterations=2))
    blobs = sorted(((int((lab == i).sum()), ndi.center_of_mass(lab == i)) for i in range(1, n + 1)), reverse=True)[:2]
    return sorted((c[1], c[0]) for _, c in blobs)


BODY_A = np.asarray(Image.open(DOLLD / "doll.png").convert("RGBA"))[..., 3] > 128


def torso_edges(y):
    """Left/right edge of the doll's torso (or hips/thighs) on row y, arms excluded."""
    row = BODY_A[y]
    xs = np.nonzero(row)[0]
    if not len(xs):
        return None
    runs = np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1)
    keep = [r for r in runs if r[-1] >= 290 and r[0] <= 470]
    if not keep:
        return None
    return min(r[0] for r in keep), max(r[-1] for r in keep)


def widen_top(arr, x0, y0, y_in=(522, 542), y_out=(596, 616), margin=4):
    """Stretch the outer part of each row of a top so it covers the waist/hips between ramp-in and ramp-out.
    arr: RGBA top in doll px placed at (x0, y0). Returns (new_arr, new_x0)."""
    pad = 40
    h, w = arr.shape[:2]
    src = np.zeros((h, w + 2 * pad, 4), float)
    src[:, pad:pad + w] = arr
    out = src.copy()
    al = src[..., 3]
    tl, tr = np.full(h, np.nan), np.full(h, np.nan)
    for v in range(h):
        y = y0 + v
        cols = np.nonzero(al[v] > 100)[0]
        e = torso_edges(y) if y_in[0] - 6 <= y <= y_out[1] + 6 else None
        if not len(cols) or e is None:
            continue
        L, R = cols[0], cols[-1]
        t = np.clip((y - y_in[0]) / (y_in[1] - y_in[0]), 0, 1) * np.clip((y_out[1] - y) / (y_out[1] - y_out[0]), 0, 1)
        TL, TR = e[0] - x0 + pad - margin, e[1] - x0 + pad + margin
        tl[v] = L + t * min(0, TL - L)
        tr[v] = R + t * max(0, TR - R)
    ok = ~np.isnan(tl)
    if not ok.any():
        return arr, x0
    # smooth the new outline vertically so the side seam stays a clean curve
    for e in (tl, tr):
        f = np.where(ok, e, 0)
        e[ok] = (ndi.gaussian_filter1d(f, 3) / np.maximum(ndi.gaussian_filter1d(ok.astype(float), 3), 1e-3))[ok]
    pm = src.copy()
    pm[..., :3] *= pm[..., 3:4] / 255
    for v in np.nonzero(ok)[0]:
        cols = np.nonzero(al[v] > 100)[0]
        L, R = cols[0], cols[-1]
        nL, nR = tl[v], tr[v]
        if nL >= L - 0.5 and nR <= R + 0.5:
            continue
        q = 0.3 * (R - L)
        # piecewise-linear map: outer 30% of each side stretched to the new edge, the middle untouched
        xs_new = np.arange(w + 2 * pad, dtype=float)
        xsrc = np.interp(xs_new, [nL - 1.5, nL, L + q, R - q, nR, nR + 1.5], [L - 1.5, L, L + q, R - q, R, R + 1.5])
        row = np.stack([np.interp(xsrc, np.arange(w + 2 * pad), pm[v, :, c]) for c in range(4)], -1)
        span = (xs_new >= nL - 1.5) & (xs_new <= nR + 1.5)
        out[v, span] = row[span]
        a = out[v, span, 3:4]
        out[v, span, :3] = np.where(a > 0, out[v, span, :3] / np.maximum(a, 1e-3) * 255, 0)
    a = out.astype(np.uint8)
    nz = np.nonzero(a[..., 3].max(axis=0) > 0)[0]
    c0, c1 = nz[0], nz[-1] + 1
    return a[:, c0:c1].copy(), x0 - pad + c0


dd = np.asarray(Image.open(DOLLD / "doll_dressed.png").convert("RGBA")).astype(float)
dd_rgb = (dd[..., :3] * (dd[..., 3:] / 255) + 255 * (1 - dd[..., 3:] / 255)).astype(int)
dd_fg = dd[..., 3] > 128
d_top, d_bot = np.nonzero(dd_fg.any(axis=1))[0][[0, -1]]
d_eyes = eye_centroids(dd_rgb, 0, D["W"], 120, 260)
nine = np.asarray(Image.open(RAW / "9.png").convert("RGB")).astype(int)
n_mn, n_mx = nine.min(axis=2), nine.max(axis=2)
n_fg = ~((n_mn > 232) & (n_mx - n_mn < 20))
TOPS9 = [((0, 384), "kurti-indigo", "Indigo Kurti", ["festive", "temple", "college", "brunch"])]
for (cx0, cx1), id_, name, tags in TOPS9:
    col = n_fg[:, cx0:cx1]
    rows9 = np.nonzero(col.any(axis=1))[0]
    t9, b9 = rows9[0], rows9[-1]
    e9 = eye_centroids(nine, cx0, cx1, 100, 200)
    sy = (d_bot - d_top) / (b9 - t9)
    sx = (d_eyes[1][0] - d_eyes[0][0]) / (e9[1][0] - e9[0][0])
    s = (sx + sy) / 2  # the two agree closely; one uniform scale keeps the print undistorted
    mid9 = (e9[0][0] + e9[1][0]) / 2
    midd = (d_eyes[0][0] + d_eyes[1][0]) / 2
    r, g, b = nine[..., 0], nine[..., 1], nine[..., 2]
    sat = (n_mx - n_mn) / np.maximum(n_mx, 1)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    region = np.zeros(n_fg.shape, bool)
    region[190:560, cx0:cx1] = True
    garment = region & (((b > r + 10) & (sat > 0.25)) | ((r - g > 60) & (b >= g - 5) & (sat > 0.5)))
    garment = ndi.binary_closing(garment, iterations=2)
    lab, n = ndi.label(garment)
    sizes = ndi.sum(garment, lab, range(1, n + 1))
    garment = np.isin(lab, [i + 1 for i, sz in enumerate(sizes) if sz > 3000])
    holes = ndi.binary_fill_holes(garment) & ~garment
    hl, hn = ndi.label(holes)
    hs = ndi.sum(holes, hl, range(1, hn + 1))
    garment |= np.isin(hl, [i + 1 for i, sz in enumerate(hs) if sz < 600])  # print motifs, sequins
    outline = ndi.binary_dilation(garment, iterations=2) & (lum < 125) & region & ~((r > g) & (g > b) & (r - b < 70) & (lum > 95))
    garment |= outline
    if id_ != "kurti-indigo":
        # gold motifs cut by the garment edge are not enclosed holes: add motif-coloured pixels next to the fabric
        motif = (r > 150) & ((g - b) > 32) & (sat > 0.28) & (sat < 0.62)
        garment |= ndi.binary_dilation(garment, iterations=5) & motif & region
        garment = ndi.binary_closing(garment, iterations=1)
        # white seen through the halter (lining in the keyhole, leggings at the hem) is not fabric
        garment &= ~((n_mn > 200) & (n_mx - n_mn < 34))
        garment = ndi.binary_closing(garment, iterations=4)  # heal small notches along the fabric edge
    alpha9 = np.clip(ndi.gaussian_filter(garment.astype(float), 0.6) * 1.3, 0, 1)
    ys, xs = np.nonzero(alpha9 > 0.02)
    by0, by1, bx0, bx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = np.dstack([nine[by0:by1, bx0:bx1].astype(np.uint8), (alpha9[by0:by1, bx0:bx1] * 255).astype(np.uint8)])
    tw, th = round((bx1 - bx0) * s), round((by1 - by0) * s)
    im = Image.fromarray(crop, "RGBA").resize((tw, th), Image.LANCZOS)
    rgb_s = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=2, percent=70, threshold=2))
    im = Image.merge("RGBA", (*rgb_s.split(), im.getchannel("A")))
    cx_d = midd + ((bx0 + bx1) / 2 - mid9) * s
    cy_d = d_top + ((by0 + by1) / 2 - t9) * s
    # cover the waist and hips: widen the sides where the doll's body is wider than the drawn top
    arr = clean(np.asarray(im).copy())
    x0d, y0d = round(cx_d - arr.shape[1] / 2), round(cy_d - arr.shape[0] / 2)
    arr, x0d = widen_top(arr, x0d, y0d)
    im = Image.fromarray(arr, "RGBA")
    tw, th = im.size
    cx_d, cy_d = x0d + tw / 2, y0d + th / 2
    im.save(ASSETS / f"{id_}.webp", "WEBP", quality=92, method=6)
    print(f"  top {id_}: sx={sx:.3f} sy={sy:.3f} -> {tw}x{th} at ({cx_d:.0f},{cy_d:.0f})")
    add(id_, name, "dresses", "Tops", "top", id_, {"cx": cx_d, "cy": cy_d, "w": tw, "rot": 0}, tags, Z["top"])

# halters: from the clean product picture (raw/halter-src.png), fitted to the doll; indigo is a recolour
for id_, name, tags, target in (
        ("halter-blue", "Indigo Halter", ["party", "brunch", "college", "street"], (35, 44, 91)),
        ("halter-red", "Maroon Halter", ["party", "festive", "brunch", "garden"], None)):
    arr, hx0, hy0 = halter.build(RAW / "halter-src.png", BODY_A, target)
    Image.fromarray(arr, "RGBA").save(ASSETS / f"{id_}.webp", "WEBP", quality=92, method=6)
    th, tw = arr.shape[:2]
    print(f"  top {id_}: {tw}x{th} at ({hx0},{hy0})")
    add(id_, name, "dresses", "Tops", "top", id_, {"cx": hx0 + tw / 2, "cy": hy0 + th / 2, "w": tw, "rot": 0}, tags, Z["top"])

# ---- bottoms: waistband scaled to the doll's waist, hem to the ankles (separate x / y scale)
def fit_bottom(fn, id_, name, tags, waist_w, top_y, hem_y, cx=380):
    a = load(fn)
    A = a[..., 3] > 128
    ys, xs = np.nonzero(A)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    band = A[y0 + 3:y0 + 3 + max(4, (y1 - y0) // 40), x0:x1]
    cols = np.nonzero(band.any(axis=0))[0]
    wb = cols.max() - cols.min() + 1
    sx = waist_w / wb
    sy = (hem_y - top_y) / (y1 - y0)
    im = Image.fromarray(clean(a[y0:y1, x0:x1]), "RGBA").resize((round((x1 - x0) * sx), round((y1 - y0) * sy)), Image.LANCZOS)
    im.save(ASSETS / f"{id_}.webp", "WEBP", quality=90, method=6)
    print(f"  bottom {id_}: waistband {wb}px -> sx={sx:.2f} sy={sy:.2f} size {im.size}")
    add(id_, name, "dresses", "Bottoms", "bottom", id_, {"cx": cx, "cy": top_y + im.height / 2, "w": im.width, "rot": 0}, tags, Z["bottom"])


# waistband sits at the hips (y~590, hips centred at x~382) so it always tucks under the fitted tops
fit_bottom("4_15.png", "jeans-wide", "Wide-leg Jeans", ["college", "street", "beach", "brunch"], 226, 588, 1300, cx=382)
fit_bottom("4_16.png", "skirt-cream", "Cream Palazzo", ["festive", "temple", "garden", "beach"], 230, 586, 1296, cx=382)

DOLL_IMG = Image.open(DOLLD / "doll.png").convert("RGBA")
# ---- footwear: drawn on the doll's own feet (uppers over the feet, soles behind them)
SHOE_TAGS = {
    "chappal-tan": ["beach", "college", "brunch", "street", "garden"],
    "kolhapuri-drawn": ["festive", "temple", "college", "brunch"],
    "jutti-maroon": ["festive", "temple", "party"],
    "sneaker-white": ["college", "street", "brunch"],
    "sandal-gold": ["party", "festive", "garden"],
    "flats-blush": ["brunch", "garden", "party", "college"],
}
for id_, name in shoes.STYLES.items():
    fr, bk = shoes.render(id_, BODY_A)
    both = (fr[..., 3] > 4) | (bk[..., 3] > 4)
    ys, xs = np.nonzero(both)
    y0, y1, x0, x1 = ys.min() - 1, ys.max() + 2, xs.min() - 1, xs.max() + 2
    Image.fromarray(fr[y0:y1, x0:x1], "RGBA").save(ASSETS / f"{id_}.webp", "WEBP", lossless=True, method=6)
    extra = {}
    if bk[..., 3].max() > 0:
        Image.fromarray(bk[y0:y1, x0:x1], "RGBA").save(ASSETS / f"{id_}-under.webp", "WEBP", lossless=True, method=6)
        extra["under"] = f"{id_}-under"
    # thumbnail: the pair worn on the doll's own feet (sole behind, foot, upper in front)
    feet = Image.new("RGBA", (D["W"], D["H"]), (0, 0, 0, 0))
    feet.alpha_composite(Image.fromarray(bk, "RGBA"))
    feet.alpha_composite(DOLL_IMG)
    feet.alpha_composite(Image.fromarray(fr, "RGBA"))
    th = feet.crop((x0 - 10, 1150, x1 + 10, min(D["H"], y1 + 6)))
    th = th.resize((th.width * 2, th.height * 2), Image.LANCZOS)
    th.save(ASSETS / f"{id_}-thumb.webp", "WEBP", quality=92, method=6)
    add(id_, name, "accessories", "Shoes", "shoes", id_, {"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "w": x1 - x0, "rot": 0},
        SHOE_TAGS[id_], Z["shoes"], thumb=f"{id_}-thumb", **extra)

# ---- earrings (pairs -> left/right images)
def add_earrings(id_, name, left, right, w, tags):
    sl = save(left, id_ + "-l", kind="silver")
    sr = save(right, id_ + "-r", kind="silver")
    hl = w * sl[1] / sl[0]
    hr = w * sr[1] / sr[0]
    (lx, ly), (rx, ry) = D["lobes"]
    add(id_, name, "accessories", "Earrings", "earrings", id_ + "-l",
        {"cx": lx, "cy": ly + hl / 2 - 6, "w": w, "rot": 0}, tags, Z["earrings"],
        pair={"src": id_ + "-r", "fit": {"cx": rx, "cy": ry + hr / 2 - 6, "w": w, "rot": 0}})


l, r = split_pair(load("4_03.png"))
add_earrings("jhumka-temple", "Temple Jhumkas", l, r, 44, ["festive", "temple"])
l, r = split_pair(load("4_09.png"))
add_earrings("jhumka-hoop", "Hoop Jhumkas", l, r, 40, ["festive", "temple", "street"])
add_earrings("jhumka-silver", "Silver Jhumkas", load("4_19.png"), load("4_20.png"), 40, ["festive", "temple", "garden"])

# ---- neck / body jewellery
size = save(load("4_08.png"), "necklace-layered", kind="silver")
add("necklace-layered", "Layered Necklace", "accessories", "Necklaces", "necklace", "necklace-layered",
    box_fit(size, 404, 306, 180), ["festive", "temple"], Z["necklace"])
size = save(load("4_10.png"), "choker-silver", kind="silver")
add("choker-silver", "Silver Choker", "accessories", "Necklaces", "choker", "choker-silver",
    box_fit(size, 401, 318, 96), ["festive", "temple", "party"], Z["choker"])
a = remove_enclosed_white(load("4_22.png"), min_area=40, thresh=226)
size = save(a, "waist-chain", kind="silver")
add("waist-chain", "Waist Chain", "accessories", "Body jewellery", "waist", "waist-chain",
    box_fit(size, 392, 520, 196), ["festive", "beach", "party"], Z["waist"])
size = save(load("4_18.png"), "nose-ring", kind="silver")
add("nose-ring", "Nose Ring", "accessories", "Body jewellery", "nose", "nose-ring",
    {"cx": 393, "cy": 249, "w": 13, "rot": 0}, ["festive", "temple"], Z["nose"])

# ---- bangles: drawn round both forearms (front half over the arm, back half behind the body)
BANGLES = [("bangles-gold", "Gold Bangles", ["festive", "temple", "party"]),
           ("bangles-glass", "Red & Green Glass Churis", ["festive", "temple", "garden"]),
           ("bangles-silver", "Silver Kada Stack", ["temple", "street", "festive"]),
           ("bangles-navy", "Navy & Silver Bangles", ["party", "college", "street", "brunch"])]
for id_, name, tags in BANGLES:
    fr, bk = bangles.render(bangles.STACKS[id_], D["W"], D["H"])
    both = (fr[..., 3] > 4) | (bk[..., 3] > 4)
    ys, xs = np.nonzero(both)
    y0, y1, x0, x1 = ys.min() - 1, ys.max() + 2, xs.min() - 1, xs.max() + 2
    Image.fromarray(fr[y0:y1, x0:x1], "RGBA").save(ASSETS / f"{id_}.webp", "WEBP", lossless=True, method=6)
    Image.fromarray(bk[y0:y1, x0:x1], "RGBA").save(ASSETS / f"{id_}-under.webp", "WEBP", lossless=True, method=6)
    Image.fromarray(bangles.thumb(bangles.STACKS[id_]), "RGBA").save(ASSETS / f"{id_}-thumb.webp", "WEBP", quality=92, method=6)
    add(id_, name, "accessories", "Bangles", "bangles", id_, {"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "w": x1 - x0, "rot": 0},
        tags, Z["bangles"], under=f"{id_}-under", thumb=f"{id_}-thumb")

# ---- classic cola bottle (drawn), held in the hand like the soda
cb = cola.render(150)
Image.fromarray(cb, "RGBA").save(ASSETS / "cola-bottle.webp", "WEBP", quality=92, method=6)
add("cola-bottle", "Classic Cola", "accessories", "Fun", "prop", "cola-bottle", {"cx": 122, "cy": 650, "w": 34, "rot": -8},
    ["beach", "college", "street", "brunch", "party"], Z["prop"])

# ---- bag / prop / hair accessories
size = save(load("4_13.png"), "bag-mirror")
add("bag-mirror", "Mirror-work Bag", "accessories", "Bags", "bag", "bag-mirror", {"cx": 612, "cy": 690, "w": 150, "rot": 0},
    ["festive", "college", "street", "brunch"], Z["bag"])
size = save(load("4_23.png"), "soda")
add("soda", "Mango Soda", "accessories", "Fun", "prop", "soda", {"cx": 122, "cy": 662, "w": 40, "rot": -8},
    ["beach", "college", "street", "brunch"], Z["prop"])
size = save(load("4_04.png"), "clip-flower")
add("clip-flower", "Navy Flower Clip", "accessories", "Hair flowers", "hairacc", "clip-flower",
    {"cx": 318, "cy": 82, "w": 80, "rot": -18}, ["college", "brunch", "garden", "party"], Z["hairacc"])

# ---- flowers from 8.jpg
fl = np.asarray(Image.open(RAW / "8.jpg").convert("RGB")).astype(int)
r, g, b = fl[..., 0], fl[..., 1], fl[..., 2]
mn = np.minimum(np.minimum(r, g), b)
mx = np.maximum(np.maximum(r, g), b)
wh = (mn > 228) & (mx - mn < 26)
seed = np.zeros_like(wh)
seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
bgm = ndi.binary_propagation(seed & wh, mask=wh)
fg = ndi.binary_opening(~bgm, iterations=1)
lab, n = ndi.label(fg)
comps = []
for i, sl in enumerate(ndi.find_objects(lab), 1):
    area = (lab[sl] == i).sum()
    if area > 3000:
        comps.append((sl, i))
comps.sort(key=lambda c: ((c[0][0].start + c[0][0].stop) // 2 // 200, c[0][1].start))
FLOWER_NAMES = ["Crimson Lily", "Wine Lily", "Scarlet Lily", "Red Hibiscus", "Coral Lily", "Pink Hibiscus",
                "Rose Lily", "Blush Hibiscus", "Stargazer Lily", "Sunny Plumeria", "Tiger Lily", "Cream Plumeria",
                "Blue Lily", "Periwinkle Bloom", "Twilight Lily"]
for k, (sl, i) in enumerate(comps[:15]):
    m = ndi.binary_fill_holes(lab == i)[sl]
    crop = fl[sl].astype(np.uint8)
    al = m.astype(float)
    rim = m & ~ndi.binary_erosion(m, iterations=2)
    cmn = crop.min(axis=2).astype(float)
    al[rim] = np.minimum(al[rim], np.clip((250 - cmn) / 50, 0.2, 1)[rim])
    arr = np.dstack([crop, (al * 255).astype(np.uint8)])
    id_ = f"flower-{k + 1:02d}"
    save(arr, id_)
    add(id_, FLOWER_NAMES[k] if k < len(FLOWER_NAMES) else f"Flower {k+1}", "accessories", "Hair flowers", "hairacc", id_,
        {"cx": 316, "cy": 86, "w": 92, "rot": -12}, ["garden", "beach", "festive", "temple"], Z["hairacc"])

# ---- glasses
GLASSES = [("5_00.png", "Round Noir", ["street", "beach"]), ("5_01.png", "Gold Round Specs", ["college", "brunch"]),
           ("5_03.png", "Tortoise Cat-eye", ["beach", "brunch", "garden"]), ("5_04.png", "Smoke Ovals", ["street", "party"]),
           ("5_05.png", "Heart Shades", ["party", "beach", "garden"]), ("5_06.png", "Tortoise Squares", ["college"]),
           ("5_07.png", "Aviators", ["street", "beach"]), ("5_08.png", "Teal Rounds", ["beach", "party"]),
           ("5_09.png", "Hexagon Specs", ["college", "brunch"]), ("5_10.png", "Ruby Cat-eye", ["party", "garden", "college"]),
           ("5_11.png", "Honey Rounds", ["beach", "brunch"]), ("5_12.png", "Lilac Ovals", ["party", "beach", "street"]),
           ("4_06.png", "Slim Noir Ovals", ["street", "beach"]), ("4_07.png", "Mini Smoke Shades", ["street", "party"]),
           ("4_25.png", "Rimless Shades", ["street", "beach"])]
lens_debug = []
for k, (fn, name, tags) in enumerate(GLASSES):
    a = load(fn)
    a, lens = lens_alpha(a)
    lens_debug.append((fn, lens))
    id_ = f"glasses-{k + 1:02d}"
    # lens centres -> eye alignment
    h, w = lens.shape
    nz = np.argwhere(a[..., 3] > 8)
    (y0, x0), (y1, x1) = nz.min(0), nz.max(0) + 1
    cents = []
    halves = [lens.copy(), lens.copy()]
    halves[0][:, w // 2:] = False
    halves[1][:, :w // 2] = False
    if halves[0].sum() > 50 and halves[1].sum() > 50:
        cents = [ndi.center_of_mass(hm) for hm in halves]
    print(f"  {fn}: lens px L/R = {halves[0].sum()}/{halves[1].sum()}, spacing/width = "
          f"{(abs(cents[1][1]-cents[0][1])/(x1-x0)) if cents else 'n/a'}")
    if len(cents) == 2:
        (cy1, cx1), (cy2, cx2) = cents
        spacing = abs(cx2 - cx1)
        lcy = (cy1 + cy2) / 2
        if not 0.47 < spacing / (x1 - x0) < 0.57:  # partial lens detection: use the typical ratio
            spacing = 0.52 * (x1 - x0)
            cents = [(lcy, (x0 + x1) / 2 - spacing / 2), (lcy, (x0 + x1) / 2 + spacing / 2)]
    else:
        spacing = (x1 - x0) * 0.5
        lcy = (y0 + y1) / 2
    eye_sp = D["eyes"][1][0] - D["eyes"][0][0]
    scale = eye_sp / spacing
    W2 = (x1 - x0) * scale
    H2 = (y1 - y0) * scale
    cx_img = ((x0 + x1) / 2)
    cy_img = ((y0 + y1) / 2)
    ex = (D["eyes"][0][0] + D["eyes"][1][0]) / 2
    ey = D["eyes"][0][1]
    tune = {"4_25.png": 0.84}.get(fn, 1.0)
    scale *= tune
    W2, H2 = W2 * tune, H2 * tune
    fit = {"cx": ex + (cx_img - (cents[0][1] + cents[1][1]) / 2 if len(cents) == 2 else 0) * scale,
           "cy": ey + (cy_img - lcy) * scale, "w": W2, "rot": 0}
    save(a, id_)
    add(id_, name, "accessories", "Glasses", "glasses", id_, fit, tags, Z["glasses"])
np.save(APP / "_lens_debug.npy", np.array([0]))

# ---- hair
HAIR = [("6_00.png", "Midnight Bangs", ["party", "college"]), ("6_01.png", "Sleek Midnight", ["party", "festive", "college"]),
        ("6_02.png", "Cocoa Curls", ["beach", "garden", "brunch"]), ("6_03.png", "Long Ringlets", ["garden", "festive", "beach"]),
        ("6_04.png", "Ribbon Braids", ["festive", "garden", "college"]), ("6_05.png", "Bouncy Coils", ["party", "street", "beach"]),
        ("6_06.png", "Blue-tie Braids", ["festive", "temple", "college"]), ("6_07.png", "Curly Shag", ["street", "party"]),
        ("6_08.png", "Midnight Bob", ["college", "street", "brunch"]), ("6_09.png", "Shoulder Waves", ["brunch", "garden", "college"]),
        ("6_10.png", "Tousled Crop", ["street", "beach"]), ("6_11.png", "Curly Fringe", ["brunch", "garden"]),
        ("6_12.png", "Space Buns", ["party", "beach", "street"]), ("4_00.png", "Side Braid", ["temple", "festive", "garden"])]
HAIR_TUNE = {  # manual nudges after visual check: (dx, dy, scale multiplier) in doll px
}
# the doll's head (above the chin): hair over it is drawn in front, the rest of the hair goes behind the body
_da = np.asarray(Image.open(DOLLD / "doll.png").convert("RGBA"))[..., 3] > 128
HEAD = ndi.binary_dilation(_da & (np.arange(D["H"])[:, None] < 297), iterations=4)
hair_debug = {}
prepared = []
for k, (fn, name, tags) in enumerate(HAIR):
    a = load(fn)
    ears, ear_mask = hair_ears(a)
    hole = face_hole(a)
    a[..., 3][ear_mask] = 0
    a = clean(a, "hair")
    nz = np.argwhere(a[..., 3] > 8)
    (y0, x0), (y1, x1) = nz.min(0), nz.max(0) + 1
    prepared.append((k, fn, name, tags, a, ears, hole, (x0, y0, x1, y1)))

# all hair stickers share one drawing scale: take the median of the ear-based fits
ear_scales, crown_offsets = [], []
for k, fn, name, tags, a, ears, hole, (x0, y0, x1, y1) in prepared:
    if len(ears) == 2:
        (lx, ly, _, _), (rx, ry, _, _) = ears
        s = (D["ears"][1][0] - D["ears"][0][0]) / (rx - lx)
        ear_scales.append(s)
        crown_offsets.append(D["ears"][0][1] + (y0 - (ly + ry) / 2) * s)  # crown y in doll space
SCALE = float(np.median(ear_scales))
CROWN = float(np.median(crown_offsets))
for k, fn, name, tags, a, ears, hole, (x0, y0, x1, y1) in prepared:
    cxi, cyi = (x0 + x1) / 2, (y0 + y1) / 2
    scale = SCALE
    if len(ears) == 2:
        (lx, ly, _, _), (rx, ry, _, _) = ears
        ax, ay = (lx + rx) / 2, (ly + ry) / 2
        tx, ty = (D["ears"][0][0] + D["ears"][1][0]) / 2, D["ears"][0][1]
        how = "ears"
    else:
        ax, ay = hole["cx"], y0
        tx, ty = D["face_cx"], CROWN
        how = "crown"
    dx, dy, sm = HAIR_TUNE.get(name, (0, 0, 1.0))
    scale *= sm
    fit = {"cx": tx + (cxi - ax) * scale + dx, "cy": ty + (cyi - ay) * scale + dy, "w": (x1 - x0) * scale, "rot": 0}
    hair_debug[name] = {"how": how, "scale": round(scale, 3)}
    id_ = f"hair-{k + 1:02d}"
    crop = a[y0:y1, x0:x1].copy()
    Image.fromarray(crop, "RGBA").save(ASSETS / f"{id_}.webp", "WEBP", quality=90, method=6)
    # "front" version: only the hair lying on the head; the full image is drawn behind the body
    hh, hw = crop.shape[:2]
    vv, uu = np.mgrid[0:hh, 0:hw]
    dx = np.round(fit["cx"] - fit["w"] / 2 + uu * scale).astype(int)
    dy = np.round(fit["cy"] - hh * scale / 2 + vv * scale).astype(int)
    inside = (dx >= 0) & (dx < D["W"]) & (dy >= 0) & (dy < D["H"])
    on_head = np.zeros((hh, hw), bool)
    on_head[inside] = HEAD[dy[inside], dx[inside]]
    soft = np.clip(ndi.gaussian_filter(on_head.astype(float), 1.0) * 1.6, 0, 1)
    front = crop.copy()
    front[..., 3] = (front[..., 3] * soft).astype(np.uint8)
    Image.fromarray(front, "RGBA").save(ASSETS / f"{id_}-front.webp", "WEBP", quality=90, method=6)
    add(id_, name, "hair", "Hair", "hair", id_, fit, tags, Z["hair"], back=id_, front=f"{id_}-front")

# ---- doll
Image.open(DOLLD / "doll.png").save(ASSETS / "doll.webp", "WEBP", lossless=True, method=6)
for name in ("under_top", "under_bottom"):
    Image.open(DOLLD / f"{name}.png").save(ASSETS / f"{name}.webp", "WEBP", lossless=True, method=6)
# podium scene background
Image.open(RAW / "11.jpg").convert("RGB").save(ASSETS / "scene.webp", "WEBP", quality=88, method=6)
# skin ratio map must stay lossless; also embedded as a data URI so pixel reads work even from file://
import base64, io
buf = io.BytesIO()
Image.open(DOLLD / "skin.png").save(buf, "PNG", optimize=True)
(ASSETS / "skin.js").write_text('window.SKIN_URI="data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode() + '";\n')

for it in ITEMS:
    for f in [it["fit"]] + ([it["pair"]["fit"]] if "pair" in it else []):
        for k in ("cx", "cy", "w", "rot"):
            f[k] = round(float(f[k]), 1)
(APP / "items.js").write_text(
    "// generated by tools/build_assets.py\nwindow.DOLL = " + json.dumps({"W": D["W"], "H": D["H"]}) +
    ";\nwindow.ITEMS = " + json.dumps(ITEMS, indent=1) + ";\n", encoding="utf-8")
(APP / "_lens_debug.npy").unlink()
print(len(ITEMS), "items")
print(json.dumps(hair_debug, indent=0, default=str))
