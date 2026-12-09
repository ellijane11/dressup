"""Cut stickers out of the magenta sheets, strip the white sticker border.

Usage: python extract.py <raw_dir> <out_dir>
Writes out_dir/<sheet>_<n>.png (RGBA, tight crop) and a labelled contact sheet.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


def magenta_mask(a):
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    return (r - g > 70) & (b - g > 70) & (abs(r - b) < 90)


def whiteish(a):
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    mn = np.minimum(np.minimum(r, g), b)
    mx = np.maximum(np.maximum(r, g), b)
    # pure white / light grey, or white blended toward magenta (g lowest, r~b)
    plain = (mn > 205) & (mx - mn < 30)
    pinkw = (r > 200) & (b > 200) & (abs(r - b) < 35) & (g < r) & (g > 60)
    return plain | pinkw


def strip_border(rgb, bg, max_band=26):
    """Remove the white sticker band: whitish pixels connected to bg and within max_band px of it."""
    dist = ndi.distance_transform_edt(~bg)
    cand = whiteish(rgb) & (dist <= max_band)
    seeds = bg.copy()
    # grow bg through candidate pixels (geodesic flood fill)
    grown = ndi.binary_propagation(seeds, mask=seeds | cand)
    keep = ~grown
    # drop tiny specks
    lab, n = ndi.label(keep)
    if n:
        sizes = ndi.sum(keep, lab, range(1, n + 1))
        for i, s in enumerate(sizes, 1):
            if s < 60:
                keep[lab == i] = False
    alpha = keep.astype(float)
    # soften the 1-2px rim: unmix residual white
    rim = keep & ~ndi.binary_erosion(keep, iterations=2)
    mn = rgb[..., :3].min(axis=2).astype(float)
    soft = np.clip((250 - mn) / 70.0, 0.15, 1.0)
    alpha[rim] = np.minimum(alpha[rim], soft[rim])
    return alpha


def process_sheet(name):
    im = Image.open(RAW / name).convert("RGB")
    a = np.asarray(im)
    bg = magenta_mask(a)
    fg = ndi.binary_opening(~bg, iterations=2)
    lab, n = ndi.label(fg)
    objs = ndi.find_objects(lab)
    items = []
    stem = Path(name).stem
    for i, sl in enumerate(objs, 1):
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        area = (lab[sl] == i).sum()
        if area < 900:
            continue
        pad = 4
        y0, y1 = max(ys.start - pad, 0), min(ys.stop + pad, a.shape[0])
        x0, x1 = max(xs.start - pad, 0), min(xs.stop + pad, a.shape[1])
        crop = a[y0:y1, x0:x1]
        own = lab[y0:y1, x0:x1] == i
        cbg = ~own | bg[y0:y1, x0:x1]
        alpha = strip_border(crop, cbg)
        alpha[~own] = 0
        if alpha.max() == 0:
            continue
        nz = np.argwhere(alpha > 0.05)
        (ty0, tx0), (ty1, tx1) = nz.min(0), nz.max(0) + 1
        rgba = np.dstack([crop, (alpha * 255).astype(np.uint8)])[ty0:ty1, tx0:tx1]
        idx = len(items)
        fn = f"{stem}_{idx:02d}.png"
        Image.fromarray(rgba, "RGBA").save(OUT / fn)
        items.append({"file": fn, "sheet": stem, "x": int(x0 + tx0), "y": int(y0 + ty0), "w": int(tx1 - tx0), "h": int(ty1 - ty0)})
    # contact sheet
    cs = im.copy()
    d = ImageDraw.Draw(cs)
    for k, it in enumerate(items):
        d.rectangle([it["x"], it["y"], it["x"] + it["w"], it["y"] + it["h"]], outline=(0, 255, 0), width=3)
        d.rectangle([it["x"], it["y"], it["x"] + 44, it["y"] + 30], fill=(0, 0, 0))
        d.text((it["x"] + 6, it["y"] + 6), str(k), fill=(255, 255, 0), font_size=22)
    cs.save(OUT / f"_contact_{stem}.png")
    return items


all_items = []
for sheet in ["4.png", "5.png", "6.png"]:
    all_items += process_sheet(sheet)
(OUT / "_stickers.json").write_text(json.dumps(all_items, indent=1))
print(len(all_items), "stickers")
