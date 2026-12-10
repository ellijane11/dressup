"""Halter tops from the clean product image (raw/halter-src.png), fitted to the doll.

The garment is cut from its white background, scaled so the neck band sits on the doll's neck,
then each row is stretched about the doll's centre line so the sides run smoothly down to a hem
that covers the hips. A second colourway is made by recolouring the fabric and keeping the gold print.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

NECK_Y = 316          # doll row where the top of the neck band sits
SCALE = 0.43          # uniform scale from the product image (chest width ~ doll chest)
MARGIN = 7            # how far the fabric reaches past the body edge at the waist and hips


def cutout(path):
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(float)
    mn, mx = rgb.min(2), rgb.max(2)
    bg = (mn > 215) & (mx - mn < 28)
    fg = ~bg
    lab, n = ndi.label(fg)
    sizes = ndi.sum(fg, lab, range(1, n + 1))
    fg = lab == (1 + int(np.argmax(sizes)))
    # small light specks inside the fabric (print highlights) are fabric; big white areas (keyhole) are not
    holes = ndi.binary_fill_holes(fg) & ~fg
    hl, hn = ndi.label(holes)
    hs = ndi.sum(holes, hl, range(1, hn + 1))
    fg |= np.isin(hl, [i + 1 for i, s in enumerate(hs) if s < 400])
    # soft edge: whiteness near the border becomes transparency, then un-mix the white
    edge = ndi.binary_dilation(fg, iterations=2) & ~ndi.binary_erosion(fg, iterations=2)
    white = np.clip((mn - 150) / 90, 0, 1) * (1 - np.clip((mx - mn - 20) / 60, 0, 1))
    a = fg.astype(float)
    a[edge] = np.clip(1 - white[edge] * 1.15, 0, 1) * ndi.binary_dilation(fg, iterations=1)[edge]
    a = np.clip(ndi.gaussian_filter(a, 0.7) * 1.08, 0, 1)
    a[ndi.binary_erosion(fg, iterations=3)] = 1
    col = (rgb - 255 * (1 - a[..., None])) / np.maximum(a[..., None], 1e-3)
    # near the edge, take colour from the solid fabric just inside so no white fringe survives
    solid = a > 0.97
    near = ndi.distance_transform_edt(~solid, return_indices=True)[1]
    fill = rgb[near[0], near[1]]
    w = np.clip((0.97 - a) / 0.5, 0, 1)[..., None]
    col = np.clip(col * (1 - w) + fill * w, 0, 255)
    return np.dstack([col, a * 255])


def recolor(arr, target):
    """Move the red fabric to `target` (RGB), keep the gold print and the shading."""
    rgb = arr[..., :3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # fabric: red dominates and green is low; print: warm gold (g well above b)
    fab = np.clip((0.46 - g / np.maximum(r, 1)) / 0.14, 0, 1) * np.clip((r - b) / 25, 0, 1)
    fab = ndi.gaussian_filter(fab, 0.6)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    ref = 0.3 * 108 + 0.59 * 18 + 0.11 * 35
    t = np.array(target, float)
    new = t[None, None] * (lum / ref)[..., None]
    out = arr.copy()
    out[..., :3] = np.clip(rgb * (1 - fab[..., None]) + new * fab[..., None], 0, 255)
    return out


def _sample_row(row, xs):
    i = np.arange(row.shape[0])
    return np.stack([np.interp(xs, i, row[:, c], left=0, right=0) for c in range(4)], -1)


def fit(arr, body):
    """Place `arr` (RGBA float, product px) on the doll. Returns (RGBA uint8, x0, y0) in doll px."""
    A = arr[..., 3] > 128
    ys, xs = np.nonzero(A)
    t0, t1 = ys.min(), ys.max() + 1
    s = SCALE
    H = round((t1 - t0) * s)
    y0 = NECK_Y
    # product row for each doll row
    v = t0 + (np.arange(H) + 0.5) / s - 0.5
    pm = arr.copy()
    pm[..., :3] *= pm[..., 3:4] / 255
    src_c = (xs.min() + xs.max()) / 2

    def torso(y):
        """(left, right, room_left, room_right): torso edges and free space before the arms."""
        x = np.nonzero(body[y])[0]
        runs = np.split(x, np.nonzero(np.diff(x) > 1)[0] + 1)
        mid = [r for r in runs if r[0] <= 400 <= r[-1]] or [r for r in runs if r[-1] >= 290 and r[0] <= 470]
        L = min(r[0] for r in mid); R = max(r[-1] for r in mid)
        left = [r[-1] for r in runs if r[-1] < L]; right = [r[0] for r in runs if r[0] > R]
        return L, R, (L - max(left) if left else 99), (min(right) - R if right else 99)

    Y_ARM, Y_LEG = 458, 690    # torso stands free of the arms below Y_ARM; legs part below Y_LEG
    # garment half-width per doll row (outer extent of the drawing)
    have = np.zeros(H)
    for k in range(H):
        c = np.nonzero(A[int(round(min(max(v[k], 0), arr.shape[0] - 1)))])[0]
        have[k] = (c.max() - c.min()) / 2 * s if len(c) else 0
    # below the widest point of the hem only the button placket continues: keep the hem's width
    lower = np.arange(H) > H // 2
    hw = int(np.argmax(np.where(lower, have, 0)))
    have[hw:] = have[hw]
    # target: the body's torso plus a margin (into the gap before the arm, never onto it)
    cen = np.full(H, np.nan)
    k_row = np.full(H, np.nan)
    for k in range(H):
        y = y0 + k
        if not (Y_ARM <= y <= Y_LEG):
            continue
        L, R, gl, gr = torso(y)
        cen[k] = (L + R) / 2
        m = min(MARGIN + 5, max(2, min(gl, gr) - 4)) if y < 560 else MARGIN
        k_row[k] = ((R - L) / 2 + m) / max(have[k], 1)
    rows = np.arange(H)
    ok = ~np.isnan(k_row)
    first, last = np.nonzero(ok)[0][[0, -1]]
    k_row = np.interp(rows, rows[ok], k_row[ok])
    # above the armpits ease back to the drawing's own width by the neck band
    ease = np.clip((first - rows) / max(first - 50, 1), 0, 1)
    k_row = k_row * (1 - ease) + ease
    k_row = np.clip(ndi.gaussian_filter1d(k_row, 6, mode="nearest"), 0.7, 1.5)
    # centre line: neck centre at the top, torso centre lower down
    xs_n = np.nonzero(body[y0 + 4])[0]
    cen[0] = (xs_n.min() + xs_n.max()) / 2
    okc = ~np.isnan(cen)
    cen = ndi.gaussian_filter1d(np.interp(rows, rows[okc], cen[okc]), 8, mode="nearest")
    W = 560
    xd = np.arange(W) - W / 2 + 0.5
    out = np.zeros((H, W, 4))
    for k in range(H):
        sx = s * k_row[k]
        xsrc = src_c + xd / sx
        vv = v[k]
        a0 = int(np.floor(vv)); f = vv - a0
        r0 = pm[min(max(a0, 0), arr.shape[0] - 1)]
        r1 = pm[min(max(a0 + 1, 0), arr.shape[0] - 1)]
        # area-average along x when shrinking (box of 1/sx source px)
        rowp = r0 * (1 - f) + r1 * f
        box = max(1, int(round(1 / sx)))
        rowp = ndi.uniform_filter1d(rowp, box, axis=0)
        out[k] = _sample_row(rowp, xsrc)
    # vertical shrink also needs averaging: blur a little across rows to avoid aliasing in the print
    out = ndi.gaussian_filter(out, (0.35, 0, 0))
    a = out[..., 3:4]
    out[..., :3] = np.where(a > 0, out[..., :3] / np.maximum(a, 1e-3) * 255, 0)
    out = np.clip(out, 0, 255).astype(np.uint8)
    # place: column W/2 of `out` goes to the doll centre line of each row -> shift rows
    xc = cen.mean()
    final = np.zeros_like(out)
    for k in range(H):
        sh = cen[k] - xc
        i = np.arange(W)
        final[k] = np.stack([np.interp(i - sh, i, out[k, :, c], left=0, right=0) for c in range(4)], -1)
    nz = np.nonzero(final[..., 3].max(0) > 0)[0]
    c0, c1 = nz[0], nz[-1] + 1
    x0 = round(xc - W / 2) + c0
    return final[:, c0:c1].copy(), x0, y0


def build(src_path, body, target=None):
    arr = cutout(src_path)
    if target is not None:
        arr = recolor(arr, target)
    return fit(arr, body)
