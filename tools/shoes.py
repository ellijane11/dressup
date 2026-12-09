"""Footwear drawn onto the doll's own feet, so every pair sits exactly where her feet are.

render(kind, body_alpha) -> (front, back) RGBA arrays in doll px (H x W).
front is drawn over the feet; back (soles seen around the foot) is drawn behind the doll's body.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SS = 3
Y_TOP = 1180  # feet live below this row

STYLES = {
    "chappal-tan": "Tan Leather Chappals",
    "kolhapuri-drawn": "Braided Kolhapuris",
    "jutti-maroon": "Embroidered Juttis",
    "sneaker-white": "White Sneakers",
    "sandal-gold": "Gold Strappy Sandals",
    "flats-blush": "Blush Ballet Flats",
}


def _feet(body_alpha):
    """Supersampled foot masks (list of bool arrays at SS res) for the two feet, left to right on screen."""
    H, W = body_alpha.shape
    up = np.asarray(Image.fromarray((body_alpha * 255).astype(np.uint8)).resize((W * SS, H * SS), Image.BILINEAR)) > 127
    rows = np.arange(H * SS)[:, None]
    low = up & (rows >= Y_TOP * SS)
    lab, n = ndi.label(low)
    sizes = ndi.sum(low, lab, range(1, n + 1))
    idx = np.argsort(sizes)[::-1][:2] + 1
    feet = [lab == i for i in idx]
    feet.sort(key=lambda m: np.nonzero(m)[1].mean())
    return feet


def _frame(F, oy=0, ox=0):
    """Per-pixel coordinates for one foot (cropped at SS offset oy, ox): u across (0 left .. 1 right),
    y and x in doll px, foot edges per local row in doll px."""
    h, w = F.shape
    yy, xx = np.mgrid[0:h, 0:w]
    rows_any = F.any(axis=1)
    left = np.where(rows_any, F.argmax(axis=1), 0).astype(float)
    right = np.where(rows_any, w - 1 - F[:, ::-1].argmax(axis=1), 0).astype(float)
    # carry the last foot row's edges below the foot so dilated shapes still get coordinates
    last = np.nonzero(rows_any)[0][-1]
    left[last:], right[last:] = left[last], right[last]
    first = np.nonzero(rows_any)[0][0]
    left[:first], right[:first] = left[first], right[first]
    u = (xx - left[:, None]) / np.maximum(right - left, 1)[:, None]
    return u, (yy + oy) / SS, (xx + ox) / SS, (left + ox) / SS, (right + ox) / SS


def _dil(m, px):
    return ndi.binary_dilation(m, iterations=max(1, int(round(px * SS)))) if px > 0 else m


def _seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / max(vx * vx + vy * vy, 1e-6), 0, 1)
    return np.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _paint(rgb, alpha, mask, col):
    m = mask.astype(float)
    rgb[:] = rgb * (1 - m[..., None]) + np.asarray(col, float) * m[..., None]
    alpha[:] = np.maximum(alpha, m)


def _outline(mask, px=1.2):
    return mask & ~ndi.binary_erosion(mask, iterations=max(1, int(round(px * SS))))


def _shade(base, u, y, y0, y1, lift=0.0):
    """Rounded-foot shading: lighter in the middle of the foot and toward the top-left light."""
    b = np.asarray(base, float)
    round_ = 0.80 + 0.22 * np.sin(np.pi * np.clip(u, 0, 1))
    vert = 1.04 - 0.12 * np.clip((y - y0) / max(y1 - y0, 1), 0, 1)
    k = (round_ * vert + lift)[..., None]
    return np.clip(b * k, 0, 255)


def _sole_back(F, u, y, col, edge):
    """Sole seen around the foot: the foot shape grown a little, with thickness below the toes."""
    grown = _dil(F, 3.2)
    shifted = np.zeros_like(grown)
    k = int(4 * SS)
    shifted[k:] = grown[:-k]
    sole = (grown | shifted) & (y >= 1262 + 6 * np.clip(np.abs(u - 0.5) * 2, 0, 1))
    rgb = np.zeros(F.shape + (3,))
    al = np.zeros(F.shape)
    _paint(rgb, al, sole, col)
    # lower band = sole thickness (darker), thin dark outline
    thick = sole & ~grown
    _paint(rgb, al, thick, np.asarray(col) * 0.72)
    _paint(rgb, al, _outline(sole), edge)
    return rgb, al


def _render_foot(kind, F, inner_right, oy=0, ox=0):
    u, y, x, left, right = _frame(F, oy, ox)
    ui = u if inner_right else 1 - u  # 1 = big-toe side
    ys = np.nonzero(F.any(axis=1))[0]
    ytop, ybot = (ys[0] + oy) / SS, (ys[-1] + oy) / SS
    front = np.zeros(F.shape + (3,))
    fa = np.zeros(F.shape)
    back = np.zeros(F.shape + (3,))
    ba = np.zeros(F.shape)

    def row_x(yv, side):  # foot edge x (doll px) on a given row (yv in doll px)
        r = int(round(yv * SS)) - oy
        r = min(max(r, ys[0]), ys[-1])
        return left[r] if side == 0 else right[r]

    def inner_x(frac, yv):
        lx, rx = row_x(yv, 0), row_x(yv, 1)
        f = frac if inner_right else 1 - frac
        return lx + f * (rx - lx)

    if kind in ("chappal-tan", "kolhapuri-drawn", "sandal-gold"):
        sole_col = {"chappal-tan": (176, 112, 62), "kolhapuri-drawn": (190, 124, 60), "sandal-gold": (212, 168, 82)}[kind]
        b_rgb, b_al = _sole_back(F, u, y, sole_col, (92, 52, 24))
        back, ba = b_rgb, b_al
        hug = _dil(F, 1.0)
        if kind == "chappal-tan":
            post = (inner_x(0.74, 1301), 1301)
            sides = [(row_x(1266, 0) - 1, 1266), (row_x(1266, 1) + 1, 1266)]
            strap = np.zeros_like(F)
            for sp in sides:
                strap |= _seg_dist(x, y, post, sp) < 3.3
            strap &= hug
            col = _shade((150, 88, 44), u, y, 1262, 1300, 0.05)
            _paint(front, fa, strap, (0, 0, 0))
            front[strap] = col[strap]
            _paint(front, fa, _outline(strap, 0.8), (84, 44, 18))
            knot = np.hypot(x - post[0], y - post[1]) < 3.4
            _paint(front, fa, knot, (120, 66, 30))
            _paint(front, fa, np.hypot(x - post[0] + 0.8, y - post[1] + 0.8) < 1.3, (214, 160, 110))
        elif kind == "kolhapuri-drawn":
            band = hug & (y >= 1259) & (y <= 1281)
            col = _shade((182, 110, 46), u, y, 1259, 1281, 0.02)
            braid = ((np.floor((x + y) * 0.55) % 2) == 0) & (np.abs(y - 1270) < 4.5)
            _paint(front, fa, band, (0, 0, 0))
            front[band] = col[band]
            front[band & braid] = np.clip(col[band & braid] * 1.18, 0, 255)
            _paint(front, fa, band & (np.abs(np.abs(y - 1270) - 5.5) < 0.7), (120, 64, 24))
            _paint(front, fa, _outline(band, 0.9), (88, 46, 16))
            ring_c = (inner_x(0.8, 1302), 1302)
            ring = np.abs(np.hypot((x - ring_c[0]) * 1.0, (y - ring_c[1]) * 1.25) - 5.5) < 1.9
            _paint(front, fa, ring & _dil(F, 1.5), (150, 86, 34))
        else:  # gold strappy sandal
            gold = lambda m: _shade((222, 176, 74), u, y, ytop, ybot, 0.08)
            strap = np.zeros_like(F)
            strap |= (np.abs(y - 1294) < 1.6)  # toe strap
            strap |= (np.abs(y - 1214) < 1.7)  # ankle strap
            mid = (inner_x(0.5, 1240), 1240)
            for sp in [(row_x(1262, 0), 1262), (row_x(1262, 1), 1262)]:
                strap |= _seg_dist(x, y, mid, sp) < 1.5
            strap |= _seg_dist(x, y, (inner_x(0.5, 1214), 1214), mid) < 1.4
            strap &= _dil(F, 0.8)
            col = gold(strap)
            _paint(front, fa, strap, (0, 0, 0))
            front[strap] = col[strap]
            _paint(front, fa, _outline(strap, 0.6), (140, 98, 30))
            bx = row_x(1214, 1 if inner_right else 0)
            buckle = np.hypot(x - (bx + (-3 if inner_right else 3)), y - 1214) < 2.6
            _paint(front, fa, buckle, (250, 226, 150))
    else:
        if kind == "sneaker-white":
            up = _dil(F, 3.2) & (y >= 1206)
            base, edge = (247, 246, 242), (120, 126, 120)
        elif kind == "jutti-maroon":
            y_open = 1252 + 16 * np.sin(np.pi * np.clip(u, 0, 1))
            up = _dil(F, 1.8) & (y >= y_open)
            base, edge = (128, 18, 40), (64, 6, 18)
        else:  # ballet flats
            y_open = 1268 + 7 * np.sin(np.pi * np.clip(u, 0, 1))
            up = _dil(F, 1.6) & (y >= y_open)
            base, edge = (236, 176, 176), (150, 92, 98)
        # sole band along the bottom of the shoe
        bottom = up & ~np.roll(up, -int(3.5 * SS), axis=0)
        col = _shade(base, u, y, 1206, ybot)
        _paint(front, fa, up, (0, 0, 0))
        front[up] = col[up]
        if kind == "sneaker-white":
            soleband = up & ~np.roll(up, -int(6 * SS), axis=0)
            front[soleband] = np.clip(_shade((228, 226, 220), u, y, 1206, ybot)[soleband], 0, 255)
            _paint(front, fa, _outline(soleband | (up & np.roll(soleband, -SS, axis=0)), 0.5) & soleband & ~np.roll(soleband, SS, axis=0), (170, 170, 164))
            # side stripe in leaf green on the outer side, laces up the middle, padded collar
            outer = 1 - ui
            stripe_y = 1258 + 22 * outer
            stripe = up & (np.abs(y - stripe_y) < 2.4) & (outer > 0.12) & (outer < 0.9)
            _paint(front, fa, stripe, (63, 138, 75))
            lace_zone = up & (np.abs(u - 0.5) < 0.2) & (y > 1218) & (y < 1262)
            lace = lace_zone & ((np.abs(((y - 1218) % 7) - 3.5 - (u - 0.5) * 14) < 0.9) | (np.abs(((y - 1218) % 7) - 3.5 + (u - 0.5) * 14) < 0.9))
            _paint(front, fa, lace, (176, 180, 174))
            toecap = up & (np.abs(y - (ybot - 13 + 5 * np.cos(np.pi * (np.clip(u, 0, 1) - 0.5)))) < 0.7)
            _paint(front, fa, toecap, (196, 198, 192))
            collar = up & (y < 1213)
            front[collar] = np.clip(front[collar] * 0.9, 0, 255)
            _paint(front, fa, up & (y < 1213) & (np.abs(u - 0.5) < 0.12), (63, 138, 75))
        elif kind == "jutti-maroon":
            edge_open = up & ~np.roll(up, int(2.2 * SS), axis=0)
            dots = up & ~edge_open & ((np.hypot(((x * 1.0) % 6) - 3, ((y + (np.floor(x / 6) % 2) * 3) % 6) - 3)) < 1.1)
            vine = up & (np.abs(np.sin((x * 0.5)) * 2.5 + 1272 + 10 * np.sin(np.pi * np.clip(u, 0, 1)) - y) < 0.9)
            _paint(front, fa, dots | vine, (232, 190, 90))
            _paint(front, fa, edge_open, (226, 182, 86))
            front[bottom] = (214, 170, 80)
            tip = up & (y > ybot - 6) & (np.abs(ui - 0.55) < 0.18)
            front[tip] = np.clip(front[tip] * 1.12, 0, 255)
        else:  # flats with a little bow
            front[bottom] = (196, 136, 136)
            edge_open = up & ~np.roll(up, int(1.6 * SS), axis=0)
            _paint(front, fa, edge_open, (206, 140, 146))
            bc = (inner_x(0.5, 1271 + 7), 1271 + 7)
            bow = (np.hypot((x - bc[0]) * 0.8, (y - bc[1]) * 1.6) < 4.2) & (np.abs(x - bc[0]) > 0.9)
            _paint(front, fa, bow, (214, 124, 138))
            _paint(front, fa, np.hypot(x - bc[0], y - bc[1]) < 1.6, (180, 90, 104))
        _paint(front, fa, _outline(up, 1.0), edge)
    return front, fa, back, ba


def _down(rgb, al, H, W):
    pm = np.dstack([rgb * al[..., None], al])
    pm = pm.reshape(H, SS, W, SS, 4).mean(axis=(1, 3))
    a = pm[..., 3]
    col = np.where(a[..., None] > 1e-4, pm[..., :3] / np.maximum(a[..., None], 1e-4), 0)
    return np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8)


def render(kind, body_alpha):
    H, W = body_alpha.shape
    feet = _feet(body_alpha)
    fr = np.zeros((H * SS, W * SS, 3))
    fa = np.zeros((H * SS, W * SS))
    br = np.zeros((H * SS, W * SS, 3))
    ba = np.zeros((H * SS, W * SS))
    for k, F in enumerate(feet):
        # crop to the foot's neighbourhood for speed
        ys, xs = np.nonzero(F)
        y0, y1 = max(0, ys.min() - 12 * SS), min(H * SS, ys.max() + 14 * SS)
        x0, x1 = max(0, xs.min() - 12 * SS), min(W * SS, xs.max() + 12 * SS)
        y0 -= y0 % SS
        x0 -= x0 % SS
        sub = F[y0:y1, x0:x1]
        f_rgb, f_al, b_rgb, b_al = _render_foot(kind, sub, inner_right=(k == 0), oy=y0, ox=x0)
        for dst_rgb, dst_a, s_rgb, s_a in ((fr, fa, f_rgb, f_al), (br, ba, b_rgb, b_al)):
            dr = dst_rgb[y0:y1, x0:x1]
            da = dst_a[y0:y1, x0:x1]
            dr[:] = dr * (1 - s_a[..., None]) + s_rgb * s_a[..., None]
            da[:] = np.maximum(da, s_a)
    return _down(fr, fa, H, W), _down(br, ba, H, W)


def thumb(kind, body_alpha, pad=10):
    """The pair on its own (soles + uppers), cropped round the feet."""
    f, b = render(kind, body_alpha)
    af, ab = f[..., 3:4] / 255.0, b[..., 3:4] / 255.0
    rgb = f[..., :3] * af + b[..., :3] * ab * (1 - af)
    al = af + ab * (1 - af)
    rgb = np.where(al > 1e-4, rgb / np.maximum(al, 1e-4), 0)
    out = np.dstack([rgb, al * 255]).astype(np.uint8)
    ys, xs = np.nonzero(out[..., 3] > 8)
    return out[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]
