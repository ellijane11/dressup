"""Draw bangles that are actually worn: rings wrapped round the doll's forearms.

Each bangle is a short cylinder band of radius R round the arm axis, seen from slightly above,
so it projects to a thin ellipse. The near half is drawn over the arm; the far half goes in a
separate layer that the app puts behind the doll's body, so it disappears behind the wrist.
"""
import numpy as np
from scipy import ndimage as ndi

SS = 4  # supersampling

# wrist frames in doll px: point on the wrist, unit axis pointing toward the hand, half wrist width
WRISTS = [
    {"o": (185.0, 634.0), "d": (-0.48, 0.877), "r": 18.0},
    {"o": (572.0, 641.0), "d": (0.395, 0.919), "r": 18.5},
]

PALETTE = {
    "gold": ((214, 164, 62), (255, 236, 170), (120, 78, 20)),
    "gold_dark": ((176, 124, 40), (250, 214, 140), (96, 60, 14)),
    "silver": ((178, 182, 190), (250, 252, 255), (92, 96, 106)),
    "silver_dark": ((132, 136, 146), (235, 238, 244), (64, 66, 74)),
    "navy": ((34, 46, 104), (150, 170, 235), (12, 16, 44)),
    "indigo": ((52, 58, 140), (170, 176, 245), (20, 22, 66)),
    "red": ((178, 26, 40), (255, 150, 150), (90, 8, 16)),
    "green": ((22, 128, 74), (150, 240, 180), (6, 60, 32)),
    "pink": ((222, 86, 140), (255, 196, 220), (120, 30, 70)),
    "white": ((236, 230, 220), (255, 255, 255), (150, 140, 128)),
}

# stacks: list of (height px, palette, style); listed from the wrist toward the elbow
STACKS = {
    "bangles-gold": [(3.2, "gold", "round"), (2.4, "gold_dark", "round"), (3.2, "gold", "round"), (2.4, "gold_dark", "round"),
                     (3.2, "gold", "round"), (5.5, "gold", "kada")],
    "bangles-silver": [(6.5, "silver", "kada"), (2.6, "silver_dark", "round"), (2.6, "silver", "round"),
                       (2.6, "silver_dark", "round"), (2.6, "silver", "round")],
    "bangles-glass": [(3.6, "gold", "kada"), (2.6, "red", "glass"), (2.6, "green", "glass"), (2.6, "red", "glass"),
                      (2.6, "green", "glass"), (2.6, "red", "glass"), (3.6, "gold", "kada")],
    "bangles-navy": [(2.8, "navy", "glass"), (2.8, "silver", "round"), (2.8, "navy", "glass"), (2.8, "indigo", "glass"),
                     (2.8, "silver", "round"), (2.8, "navy", "glass")],
}

TILT = np.deg2rad(32)  # how far we look down onto the ring
LIGHT = np.array([-0.45, -0.55, 0.70])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def _ring(u, v, R, h, s, pal, style, front):
    """Coverage, colour for one ring band. u: across the arm, v: along the arm (toward hand).
    s: start offset of this ring along the arm axis (negative = toward elbow)."""
    base, hi, lo = (np.array(x, float) for x in PALETTE[pal])
    cth = u / R
    ok = np.abs(cth) <= 1
    sth = np.sqrt(np.clip(1 - cth ** 2, 0, 1)) * (1 if front else -1)
    y = (v - s - R * sth * np.sin(TILT)) / np.cos(TILT)  # height on the band, 0..h
    cov = ok & (y >= 0) & (y <= h)
    t = np.clip(y / h, 0, 1)
    # rounded band profile: normal tilts along the arm near the band edges
    prof = (t - 0.5) * (2.2 if style == "round" else 1.4 if style == "glass" else 0.9)
    nx, nz = cth, sth if front else -sth
    nv = prof
    nrm = np.sqrt(nx ** 2 + nv ** 2 + nz ** 2) + 1e-6
    n = np.stack([nx / nrm, nv / nrm, nz / nrm], -1)
    diff = np.clip(n @ LIGHT, 0, 1)
    hvec = LIGHT + np.array([0, 0, 1.0])
    hvec /= np.linalg.norm(hvec)
    spec = np.clip(n @ hvec, 0, 1) ** (60 if style == "glass" else 26)
    col = lo + (base - lo) * (0.25 + 0.95 * diff[..., None])
    col = col + (hi - col) * (spec[..., None] * (0.95 if style == "glass" else 0.8))
    if style == "kada":  # engraved metal: little notches all the way round, a bead line in the middle
        ang = np.arctan2(sth, cth)
        notch = (np.sin(ang * 26) > 0.55) & (np.abs(t - 0.5) < 0.3)
        col = np.where(notch[..., None], col * 0.68, col)
        bead = np.abs(t - 0.5) < 0.1
        col = np.where(bead[..., None], col * 1.08 + 8, col)
    if not front:  # inside surface of the far side is in shadow
        col = col * 0.62
    # dark edge at band rims reads as the bangle's outline
    edge = (t < 0.12) | (t > 0.88)
    col = np.where(edge[..., None], col * 0.72, col)
    return cov, np.clip(col, 0, 255)


def render(stack, W, H, wrists=WRISTS, scale=1.0, offset=(0.0, 0.0)):
    """Return (front_rgba, back_rgba), each H x W uint8, for the given stack on every wrist."""
    out = []
    for front in (True, False):
        acc = np.zeros((H * SS, W * SS, 4), float)
        for wr in wrists:
            ox, oy = wr["o"][0] * scale + offset[0], wr["o"][1] * scale + offset[1]
            d = np.array(wr["d"], float)
            d /= np.linalg.norm(d)
            e = np.array([d[1], -d[0]])
            R0 = (wr["r"] + 3.5) * scale
            span = sum(hh for hh, _, _ in stack) * scale + 6 * scale
            pad = R0 + span + 6 * scale
            x0, x1 = int(max(0, ox - pad)), int(min(W, ox + pad))
            y0, y1 = int(max(0, oy - pad)), int(min(H, oy + pad))
            ys, xs = np.mgrid[y0 * SS:y1 * SS, x0 * SS:x1 * SS]
            px = (xs + 0.5) / SS - ox
            py = (ys + 0.5) / SS - oy
            u = px * e[0] + py * e[1]
            v = px * d[0] + py * d[1]
            pos = 1.5 * scale  # first ring sits just above the wrist bone
            # draw rings from elbow side to hand side so nearer rings paint over
            rings = []
            for hh, pal, style in stack:
                hh = hh * scale
                s = -(pos + hh)
                R = R0 + 0.07 * (pos + hh / 2)  # forearm widens toward the elbow
                rings.append((R, hh, s, pal, style))
                pos += hh + 0.35 * scale
            tile = acc[y0 * SS:y1 * SS, x0 * SS:x1 * SS]
            order = rings[::-1] if front else rings
            for R, hh, s, pal, style in order:
                cov, col = _ring(u, v, R, hh, s, pal, style, front)
                a = cov.astype(float) * (0.93 if style == "glass" else 1.0)
                tile[..., :3] = tile[..., :3] * (1 - a[..., None]) + col * a[..., None]
                tile[..., 3] = tile[..., 3] * (1 - a) + a
        # downsample (premultiplied)
        acc = acc.reshape(H, SS, W, SS, 4).mean(axis=(1, 3))
        al = acc[..., 3]
        rgb = np.where(al[..., None] > 1e-4, acc[..., :3] / np.maximum(al[..., None], 1e-4), 0)
        out.append(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8))
    return out


def thumb(stack, size=220):
    """One bangle stack seen on its own, drawn large for the wardrobe tile."""
    k = 4.0
    wr = [{"o": (size / 2 / k, size * 0.62 / k), "d": (0.0, 1.0), "r": 18.0}]
    f, b = render(stack, size, size, wrists=wr, scale=k)
    al_f = f[..., 3:4] / 255.0
    al_b = b[..., 3:4] / 255.0
    rgb = f[..., :3] * al_f + b[..., :3] * al_b * (1 - al_f)
    al = al_f + al_b * (1 - al_f)
    rgb = np.where(al > 1e-4, rgb / np.maximum(al, 1e-4), 0)
    return np.dstack([rgb, al * 255]).astype(np.uint8)
