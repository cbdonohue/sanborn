# Browser map, several sheets

`site/` is the whole page. `add_sheet.py` is the only thing to run; the page needs no edits.

Add a sheet, from its stage 5 export and its scan (about 20 s, fetches OpenStreetMap):

    python3 add_sheet.py asbury_1890_s36.geojson --tif asbury_1890_s36.tif --label 36 \
        --link https://... --note "What the checks found on this sheet."

New readings for a sheet already there: `python3 add_sheet.py asbury_1890_s35.geojson`.
If the sheet was placed again (stage 4), give `--tif` too; the script stops if you forget.
`--site DIR` works on a copy, for tests. Needs numpy and Pillow.

Then publish everything in `site/` to the live page, slug ed90ec4d-150e-44c0-9494-c4bba2417bfd,
as index.html, sheets.json, today.json and `<key>/buildings.json`, `<key>/scan.webp`, `<key>/scan-small.webp`.
The first time, also remove `buildings.json` and `sheet.webp`, which the one-sheet page used.

A building drawn on two sheets is shown once, from the lower-numbered sheet, when each outline's middle
lies inside the other and their sizes are within a factor of two. Nothing is deleted: a checkbox shows the
second copies, and the building's card gives the other sheet's readings.
