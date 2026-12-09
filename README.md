# Leaf Studio Dress-Up

A paper-doll dress-up web app built from the sticker sheets in `raw/`. It is styled as a white and leaf-green pixel game window, with the doll standing on a white podium in a sunny arch among monstera leaves.

- **Tabs:** Tops, Bottoms, Accessories (glasses, earrings, necklaces, bangles, body jewellery, hair flowers, bags, shoes, fun), Hair, Skin (12 tones from very light to very deep) and Sets.
- **Wearing items:** tap an item to put it on, and tap it again to take it off. Each item snaps to its fitted position. Drag it on the doll to adjust; resize with the scroll wheel or + / −; rotate with ⟲ ⟳; ◎ snaps it back. Arrow keys nudge the selected item, Delete takes it off, and Ctrl+Z / Ctrl+Y (or the < > buttons) undo and redo.
- **Item cards:** the main pieces she's wearing float beside her in small windows, joined to her by dotted lines. Tap a card to select that piece, or ✕ to take it off.
- **Clothes fit:** the tops are cut from the fitted reference in `raw/9.png`. Tops and bottoms fully cover the plain underclothes, and bottoms sit under the tops.
- **Glasses:** sit over the eyes with see-through lenses, so the eyes still show through tinted lenses.
- **Hair:** falls behind her shoulders by default, or over them (toggle in the Hair tab). The portrait's ← → arrows also cycle through hairstyles.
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
2. `doll.py raw <doll>`: removes the doll's white background, fills the drawn clothes with skin, and saves the plain underclothes as separate layers (`under_top`, `under_bottom`). It also builds the skin-recolouring map.
3. `build_assets.py <stickers> raw <doll> app`: cuts the fitted tops out of `raw/9.png`, and fits the bottoms at hip level. It also removes leftover white patches and makes glasses lenses see-through. It takes the drawn ears out of the hairstyles, builds the behind-the-shoulders hair versions, splits earring pairs and cuts out the flowers. Finally it works out where each item sits, turns `raw/11.jpg` into the scene, and writes `app/assets/` and `app/items.js`.
4. `compose.py app out.png "id,id,..."`: renders outfits to a PNG to check placement.
