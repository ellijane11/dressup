# Doll Dress-Up

A paper-doll dress-up web app built from the sticker sheets in `raw/`.

- **Wardrobe:** Dresses (tops and bottoms), Accessories (glasses, earrings, necklaces, bangles, body jewellery, hair flowers, bags, shoes, fun), Hair, and Skin (12 tones from very light to very deep).
- **Wearing items:** tap an item to put it on, and tap it again to take it off. Each item snaps to its default position on the doll. Drag it to adjust; resize with the scroll wheel or + / −; rotate with ⟲ ⟳; ◎ snaps it back. Arrow keys nudge the selected item, and Delete takes it off.
- **Glasses:** sit over the eyes with see-through lenses, so the eyes still show through tinted lenses.
- **Hair:** shows behind the clothes or in front of them (toggle in the top bar).
- **Style challenge:** pick a theme, dress the doll within 90 seconds and get a score and star rating. Your best score for each theme is kept in your browser.
- **Snapshot:** shows the current look as a picture you can save.

## Run it

```bash
cd app
python -m http.server 8000
# open http://localhost:8000
```

Opening `app/index.html` directly from disk also works, except for snapshots, which need it served from a web address.

## Rebuild the assets

`tools/` contains the Python scripts (numpy, scipy, Pillow) that turn the raw sheets into the app's assets:

1. `extract.py raw <stickers>`: cuts each sticker off the magenta sheets and removes the white sticker border.
2. `doll.py raw <doll>`: removes the doll's white background and builds the skin-recolouring map, keeping the eyes and the white clothes untouched.
3. `build_assets.py <stickers> raw <doll> app`: removes leftover white patches, makes glasses lenses see-through, takes the drawn ears out of the hairstyles, splits earring pairs, cuts out the flowers, works out where each item sits on the doll, and writes `app/assets/` and `app/items.js`.
4. `compose.py app out.png "id,id,..."`: renders outfits to a PNG to check placement.
