"""Edge clean-up for cut-out stickers: no white rims, no stray specks, no white pockets.

clean(a, kind) works on an RGBA uint8 array and returns a new one.
kind: "default", "silver" (light metal jewellery: only pure-white fringe is touched),
      "hair" (also drops skin-coloured patches and white gaps between strands).
"""
import numpy as np
from scipy import ndimage as ndi


def _chans(a):
    c = a[..., :3].astype(float)
    mn, mx = c.min(axis=2), c.max(axis=2)
    return c, mn, mx


def clean(a, kind="default"):
    a = a.copy()
    al = a[..., 3].astype(float) / 255
    c, mn, mx = _chans(a)
    sat = (mx - mn) / np.maximum(mx, 1)
    solid = al > 0.04

    # 1. white fringe connected to the outside, within a few px of the edge
    lt = 236 if kind == "silver" else 214
    light = solid & (mn > lt) & (mx - mn < 34)
    clear = ~solid
    near_edge = solid & (ndi.distance_transform_edt(solid) <= 4)
    seed = light & ndi.binary_dilation(clear, iterations=1)
    fringe = ndi.binary_propagation(seed, mask=light & near_edge)
    al[fringe] = 0

    if kind == "hair":
        r, g, b = c[..., 0], c[..., 1], c[..., 2]
        skinish = (r > 185) & (g > 135) & (b > 110) & (r - b > 18) & (r - g < 80) & (sat < 0.42) & (mn > 110)
        whiteish = (mn > 196) & (mx - mn < 40)
        kill = (skinish | whiteish) & (al > 0)
        lab, n = ndi.label(kill)
        if n:
            sizes = ndi.sum(kill, lab, range(1, n + 1))
            kill = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= 6])
        kill = ndi.binary_dilation(kill, iterations=1) & ((mn > 150) | kill)
        al[kill] = 0

    # 2. un-mix the remaining edge band from the white paper it was cut from
    solid = al > 0.04
    dist = ndi.distance_transform_edt(solid)
    band = solid & (dist <= 2.5)
    interior = solid & (dist > 2.5) & (al > 0.8)
    if interior.any() and band.any():
        _, (iy, ix) = ndi.distance_transform_edt(~interior, return_indices=True)
        F = c[iy, ix]
        den = 255 - F
        est = np.where(den > 45, (255 - c) / np.maximum(den, 1), np.nan)
        with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
            __import__("warnings").simplefilter("ignore")
            k = np.nanmax(est, axis=2)
        k = np.where(np.isnan(k), 1.0, np.clip(k, 0, 1))
        k = np.where(band, k, 1.0)
        if kind == "silver":
            k = np.where(band & (F.min(axis=2) > 150), np.maximum(k, 0.6), k)
        new_al = al * k
        unmixed = (c - (1 - k[..., None]) * 255) / np.maximum(k[..., None], 1e-3)
        col = np.where((k[..., None] > 0.3), unmixed, F)
        c = np.where(band[..., None], np.clip(col, 0, 255), c)
        al = new_al
        if kind == "hair":
            # hair edges that were blended with the face/skin: take the strand colour from just inside
            hband = solid & (dist <= 3.5)
            lum = c @ np.array([0.3, 0.59, 0.11])
            lumF = F @ np.array([0.3, 0.59, 0.11])
            brighter = hband & (lum > lumF + 18)
            c = np.where(brighter[..., None], F, c)
            al = np.where(brighter, al * np.clip(1 - (lum - lumF - 18) / 160, 0.45, 1), al)

    # 3. specks and dust
    solid = al > 0.1
    lab, n = ndi.label(solid)
    if n > 1:
        sizes = ndi.sum(solid, lab, range(1, n + 1))
        big = sizes.max()
        keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= max(14, big * 0.002)])
        al = np.where(keep | (al > 0.6) & ndi.binary_dilation(keep, iterations=2), al, 0)
    al[al < 0.05] = 0
    a[..., :3] = np.clip(c, 0, 255).astype(np.uint8)
    a[..., 3] = (al * 255).round().astype(np.uint8)
    return a
