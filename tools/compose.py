"""Preview outfits with the generated fits. Usage: compose.py <app_dir> <out.png> "id,id,..." ["id,..." ...]
Each argument after out.png is one outfit; outfits are tiled side by side."""
import json
import re
import sys
from pathlib import Path

from PIL import Image

APP = Path(sys.argv[1])
txt = (APP / "items.js").read_text(encoding="utf-8")
items = {i["id"]: i for i in json.loads(re.search(r"window\.ITEMS = (\[.*\]);", txt, re.S).group(1))}
doll = Image.open(APP / "assets" / "doll.webp").convert("RGBA")
W, H = doll.size


def place(canvas, src, fit):
    im = Image.open(APP / "assets" / f"{src}.webp").convert("RGBA")
    w = fit["w"]
    h = w * im.height / im.width
    im = im.resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)
    if fit.get("rot"):
        im = im.rotate(-fit["rot"], expand=True, resample=Image.BICUBIC)
    canvas.alpha_composite(im, (round(fit["cx"] - im.width / 2) + 200, round(fit["cy"] - im.height / 2) + 100))


tiles = []
for outfit in sys.argv[3:]:
    c = Image.new("RGBA", (W + 400, H + 200), "#3a3f4b")
    c.alpha_composite(doll, (200, 100))
    chosen = [items[i] for i in outfit.split(",") if i]
    worn = {i["slot"] for i in chosen}
    for slot, layer in (("bottom", "under_bottom"), ("top", "under_top")):
        if slot not in worn:
            c.alpha_composite(Image.open(APP / "assets" / f"{layer}.webp").convert("RGBA"), (200, 100))
    for it in sorted(chosen, key=lambda i: i["z"]):
        place(c, it.get("back", it["src"]), it["fit"])
        if "pair" in it:
            place(c, it["pair"]["src"], it["pair"]["fit"])
    tiles.append(c)
sheet = Image.new("RGBA", (sum(t.width for t in tiles), tiles[0].height))
x = 0
for t in tiles:
    sheet.alpha_composite(t, (x, 0))
    x += t.width
sheet.thumbnail((2400, 1100))
sheet.save(sys.argv[2])
