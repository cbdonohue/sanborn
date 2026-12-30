# SimAsbury 1890

A browser game on sheet 35 of the 1890 Sanborn map of Asbury Park. Play it at https://chrisdonohue.com/game/. `sim.js` is the rules (plain, runs in node; balance numbers in `T`), `words.js` the jokes and
friendly building names, `art.js` the figures (SVG), `game.js` the page. `buildings.json` is made by `tools/prep.py` from the exported
GeoJSON, turned back into feet on the sheet; `sheet.webp` is the scan, scaled down.
After a new export: copy it to `tools/source/asbury_1890_s35.geojson`, rerun `uv run web/simasbury/tools/prep.py`. `node tools/rules.js press` plays 72 test games.
`tools/play.js` (mouse) and `tools/touch.js` (four phone sizes) play the real page and need Playwright.
Fires, values and treasures are invented; footprints, materials, uses, hydrants and the lake are from the sheet.
The game still uses the sheet 35 export from before the address corrections.
