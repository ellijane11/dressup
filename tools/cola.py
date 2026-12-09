"""A classic contoured glass cola bottle, drawn from scratch.

render(width=150) -> RGBA uint8 array. Dark cola behind ridged glass, a red wrap label with a white wave
and 'Cola' lettering, an empty glass neck and a red crown cap.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 3
# (height fraction from the bottom, radius fraction) along the classic contour
PROFILE = [(0.0, 0.86), (0.02, 0.96), (0.08, 1.0), (0.2, 0.93), (0.32, 0.80), (0.42, 0.84), (0.53, 0.96),
           (0.6, 0.95), (0.7, 0.72), (0.8, 0.44), (0.9, 0.36), (0.935, 0.37), (0.945, 0.42), (0.97, 0.42),
           (0.975, 0.45), (1.0, 0.45)]
LIGHT = np.array([-0.55, 0.0, 0.83])


def _font(size):
    for name in ("segoesc.ttf", "segoeprb.ttf", "georgiaz.ttf", "ariblk.ttf"):
        p = Path("C:/Windows/Fonts") / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def render(width=150):
    W = width * SS
    H = int(width * 3.0) * SS
    R = W * 0.46
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    t = 1 - yy / (H - 1)  # 0 bottom .. 1 top
    r = np.interp(t, [p[0] for p in PROFILE], [p[1] for p in PROFILE]) * R
    cx = W / 2
    nx = (xx - cx) / np.maximum(r, 1)
    inside = np.abs(nx) <= 1
    nz = np.sqrt(np.clip(1 - nx ** 2, 0, 1))
    diff = np.clip(nx * LIGHT[0] + nz * LIGHT[2], 0, 1)
    rgb = np.zeros((H, W, 3))
    al = np.zeros((H, W))

    liquid = inside & (t < 0.84)
    cola = np.array([58, 24, 12]) * (0.55 + 0.6 * diff[..., None])
    # fluted ridges on the lower bulge
    flutes = (t > 0.04) & (t < 0.3)
    ridge = 0.85 + 0.15 * np.cos(nx * 9 * np.pi)
    cola = np.where(flutes[..., None], cola * ridge[..., None], cola)
    rgb[liquid] = cola[liquid]
    al[liquid] = 1.0

    glass = inside & (t >= 0.84) & (t < 0.965)
    gcol = np.array([200, 226, 210]) * (0.7 + 0.35 * diff[..., None])
    rgb[glass] = gcol[glass]
    al[glass] = 0.55

    # label band: red, wrapped (shaded by the curve), white wave ribbon
    lab = inside & (t > 0.39) & (t < 0.53)
    red = np.array([206, 18, 32]) * (0.6 + 0.5 * diff[..., None])
    rgb[lab] = red[lab]
    wave_t = 0.415 + 0.012 * np.sin(nx * 3.2 + 0.6)
    wave = lab & (np.abs(t - wave_t) < 0.006)
    rgb[wave] = np.array([255, 255, 255]) * (0.75 + 0.25 * diff[wave][..., None])

    cap = inside & (t >= 0.965)
    capc = np.array([196, 20, 30]) * (0.65 + 0.45 * diff[..., None])
    teeth = (np.cos(nx * 14 * np.pi) > 0.3) & (t < 0.985)
    capc = np.where(teeth[..., None], capc * 0.8, capc)
    rgb[cap] = capc[cap]
    al[cap] = 1.0

    # glass highlights: a long streak and a rim glint
    streak = inside & (np.abs(nx + 0.55) < 0.09) & (t > 0.05) & (t < 0.95) & ~lab
    rgb[streak] = rgb[streak] * 0.35 + 255 * 0.65
    al[streak] = np.maximum(al[streak], 0.9)
    glint = inside & (np.abs(nx - 0.62) < 0.05) & (t > 0.1) & (t < 0.3)
    rgb[glint] = rgb[glint] * 0.6 + 255 * 0.4

    # outline
    from scipy import ndimage as ndi
    solid = al > 0.2
    edge = solid & ~ndi.binary_erosion(solid, iterations=SS * 2)
    rgb[edge] = rgb[edge] * 0.45
    al[edge] = np.maximum(al[edge], 0.95)

    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8), "RGBA")
    # lettering on the label
    txt = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    f = _font(int(W * 0.25))
    y_mid = (1 - 0.47) * (H - 1)
    d.text((cx, y_mid), "Cola", font=f, fill=(255, 255, 255, 255), anchor="mm")
    img.alpha_composite(txt)
    return np.asarray(img.resize((width, H // SS), Image.LANCZOS))
