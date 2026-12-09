# Leaf Studio Dress-Up

A paper-doll dress-up web app built from the sticker sheets in `raw/`. It is styled as a white and leaf-green pixel game window, with the doll standing on a white podium in a sunny arch among monstera leaves.

- **Tabs:** Tops, Bottoms, Accessories (glasses, earrings, necklaces, bangles, body jewellery, hair flowers, bags, shoes, fun), Hair, Skin (12 tones from very light to very deep) and Sets.
- **Wearing items:** tap an item to put it on, and tap it again to take it off. Each item snaps to its fitted position. Drag it on the doll to adjust; resize with the scroll wheel or + / −; rotate with ⟲ ⟳; ◎ snaps it back. Arrow keys nudge the selected item, Delete takes it off, and Ctrl+Z / Ctrl+Y (or the < > buttons) undo and redo.
- **Item cards:** the main pieces she's wearing float beside her in small windows, joined to her by dotted lines. Tap a card to select that piece, or ✕ to take it off.
- **Clothes fit:** the tops are cut from the fitted reference in `raw/9.png` and widened at the sides where her waist and hips are, so no skin shows between the top and the bottoms. Tops and bottoms fully cover the plain underclothes, and bottoms sit under the tops.
- **Footwear:** six pairs drawn on her own feet: Tan Leather Chappals, Braided Kolhapuris, Embroidered Juttis, White Sneakers, Gold Strappy Sandals and Blush Ballet Flats. Soles sit under the feet and the straps and uppers sit over them.
- **Fun:** a Mango Soda and a Classic Cola bottle to hold.
- **Glasses:** sit over the eyes with see-through lenses, so the eyes still show through tinted lenses.
- **Hair:** the hair on her head sits in front, and the rest falls behind her whole body. A toggle in the Hair tab brings it over her shoulders. The portrait's ← → arrows also cycle through hairstyles.
- **Bangles:** drawn as real rings round her forearms. The near half sits over the arm and the far half passes behind the wrist.
- **Skin:** the mannequin's skin is one smooth shading layer with a clean outline, so every tone looks drawn-in rather than painted on.
- **Profile:** a live portrait, Style (the look's main theme), Charisma (how complete and coherent the look is), skin tone, and Name and Group fields.
- **Sets:** six styled outfits, plus your own looks saved with the heart button.
- **Save look:** makes a downloadable look card showing the scene, the doll and her name, group, style and charisma.
- **Style challenge:** pick a theme, dress her within 90 seconds and get a score and star rating. Your best score for each theme is kept in your browser.

## Run it

```bash
cd app
python -m http.server 8000
# open http://localhost:8000
```

Opening `app/index.html` directly from disk also works, except for the look card, which needs the app served from a web address.

## Rebuild the assets

`tools/` contains the Python scripts (numpy, scipy, Pillow) that turn the raw sheets into the app's assets:

1. `extract.py raw <stickers>`: cuts each sticker off the magenta sheets and removes the white sticker border.
2. `doll.py raw <doll>`: removes the doll's white background and turns her into a clean mannequin. It builds a smooth skin-shading map for recolouring (even skin where the drawn clothes were, a uniform outline, and eye opacity so deep tones get no white rims). It also saves the plain underclothes as separate layers (`under_top`, `under_bottom`).
3. `build_assets.py <stickers> raw <doll> app`: cuts the fitted tops out of `raw/9.png`, and fits the bottoms at hip level. It also removes leftover white patches and makes glasses lenses see-through. It takes the drawn ears out of the hairstyles, splits each hairstyle into a head layer and a behind-the-body layer, draws the bangles, splits earring pairs and cuts out the flowers. Finally it works out where each item sits, turns `raw/11.jpg` into the scene, and writes `app/assets/` and `app/items.js`.
4. `compose.py app out.png "id,id,..."`: renders outfits to a PNG to check placement (`@N` picks a skin tone, `bare` hides the underclothes, `CROP=x0,y0,x1,y1` zooms).

Helpers: `shoes.py` draws the footwear on the doll's feet, `cola.py` draws the cola bottle, `clean.py` cleans every cutout's edges (removes white fringe, un-mixes the edge band from the white paper, drops specks, and strips skin patches and white gaps from hair). `bangles.py` renders the worn bangle stacks and their thumbnails.
