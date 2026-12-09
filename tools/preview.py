"""Tile RGBA pngs on a coloured background to inspect cut-outs. Usage: preview.py out.png bg_hex files..."""
import sys
from PIL import Image, ImageDraw

out, bg = sys.argv[1], sys.argv[2]
files = sys.argv[3:]
cell = 230
cols = 8
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGBA", (cols * cell, rows * cell), "#" + bg)
d = ImageDraw.Draw(sheet)
for k, f in enumerate(files):
    im = Image.open(f).convert("RGBA")
    im.thumbnail((cell - 20, cell - 30))
    x, y = (k % cols) * cell, (k // cols) * cell
    sheet.alpha_composite(im, (x + (cell - im.width) // 2, y + 22 + (cell - 30 - im.height) // 2))
    d.text((x + 4, y + 2), f.replace("\\", "/").split("/")[-1], fill="yellow", font_size=14)
sheet.save(out)
