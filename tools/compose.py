"""Preview outfits with the generated fits, the way the app draws them.

Usage: compose.py <app_dir> <out.png> "id,id,..." ["id,..." ...]
Each argument after out.png is one outfit; outfits are tiled side by side.
Inside an outfit, "@N" picks skin tone N (0-11, default 3), "front" puts the hair over the shoulders,
and "bg=#rrggbb" sets the background. Set CROP=x0,y0,x1,y1 (doll px) to zoom into a region.
"""
import base64
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

APP = Path(sys.argv[1])
txt = (APP / "items.js").read_text(encoding="utf-8")
items = {i["id"]: i for i in json.loads(re.search(r"window\.ITEMS = (\[.*\]);", txt, re.S).group(1))}
doll = Image.open(APP / "assets" / "doll.webp").convert("RGBA")
W, H = doll.size
TONES = ['#fde7d8', '#f6d6bf', '#ecc3a2', '#dfaa80', '#d0966a', '#ba7f55', '#a46b43', '#8b5735',
         '#73452a', '#5b3520', '#472918', '#361f12']
sk = re.search(r'base64,([^"\']+)', (APP / "assets" / "skin.js").read_text(encoding="utf-8")).group(1)
ratio = np.asarray(Image.open(io.BytesIO(base64.b64decode(sk))).convert("RGBA")).astype(float)
PAD = 40


def skin_layer(tone):
    c = np.array([int(TONES[tone][k:k + 2], 16) for k in (1, 3, 5)], float)
    rgb = np.clip(ratio[..., :3] * c / 200, 0, 255)
    return Image.fromarray(np.dstack([rgb, ratio[..., 3]]).astype(np.uint8), "RGBA")


def place(canvas, src, fit):
    im = Image.open(APP / "assets" / f"{src}.webp").convert("RGBA")
    w = fit["w"]
    h = w * im.height / im.width
    im = im.resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)
    if fit.get("rot"):
        im = im.rotate(-fit["rot"], expand=True, resample=Image.BICUBIC)
    canvas.alpha_composite(im, (round(fit["cx"] - im.width / 2) + PAD, round(fit["cy"] - im.height / 2) + PAD))


def parts(it, front):
    """(src, fit, z) layers for one item, mirroring app.js."""
    if it["slot"] == "hair":
        if front:
            return [(it["src"], it["fit"], 42)]
        out = [(it["back"], it["fit"], -10)] if it.get("back") else []
        if it.get("front"):
            out.append((it["front"], it["fit"], 16))
        return out or [(it["src"], it["fit"], 16)]
    out = [(it["src"], it["fit"], it["z"])]
    if "pair" in it:
        out.append((it["pair"]["src"], it["pair"]["fit"], it["z"]))
    if it.get("under"):
        out.append((it["under"], it["fit"], -5))
    return out


tiles = []
for outfit in sys.argv[3:]:
    toks = [t for t in outfit.split(",") if t]
    tone = next((int(t[1:]) for t in toks if t.startswith("@")), 3)
    front = "front" in toks
    bg = next((t[3:] for t in toks if t.startswith("bg=")), "#3a3f4b")
    chosen = [items[t] for t in toks if t in items]
    worn = {i["slot"] for i in chosen}
    layers = [(None, None, 0)]
    for slot, layer, z in (("bottom", "under_bottom", 2), ("top", "under_top", 3)):
        if slot not in worn and "bare" not in toks:
            layers.append((layer, "full", z))
    for it in chosen:
        layers += parts(it, front)
    layers.sort(key=lambda l: l[2])
    c = Image.new("RGBA", (W + 2 * PAD, H + 2 * PAD), bg)
    for src, fit, z in layers:
        if src is None:
            c.alpha_composite(doll, (PAD, PAD))
            c.alpha_composite(skin_layer(tone), (PAD, PAD))
        elif fit == "full":
            c.alpha_composite(Image.open(APP / "assets" / f"{src}.webp").convert("RGBA"), (PAD, PAD))
        else:
            place(c, src, fit)
    if os.environ.get("CROP"):
        x0, y0, x1, y1 = map(int, os.environ["CROP"].split(","))
        c = c.crop((x0 + PAD, y0 + PAD, x1 + PAD, y1 + PAD))
    tiles.append(c)
sheet = Image.new("RGBA", (sum(t.width for t in tiles), max(t.height for t in tiles)))
x = 0
for t in tiles:
    sheet.alpha_composite(t, (x, 0))
    x += t.width
sheet.thumbnail((2400, 1400))
sheet.save(sys.argv[2])
