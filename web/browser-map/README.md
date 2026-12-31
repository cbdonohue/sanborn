# Browser map, several sheets

`site/` is the whole page. `add_sheet.py` is the only thing to run; the page needs no edits.

Add a sheet, from its stage 5 export and its scan (about 20 s, fetches OpenStreetMap):

    python3 add_sheet.py asbury_1890_s36.geojson --tif asbury_1890_s36.tif --label 36 \
        --link https://... --note "What the checks found on this sheet."

New readings for a sheet already there: `python3 add_sheet.py asbury_1890_s35.geojson`.
If the sheet was placed again (stage 4), give `--tif` too; the script stops if you forget.
`--site DIR` works on a copy, for tests. Needs numpy and Pillow.

To look at it, serve `site/` with any web server. There is a copy at https://chrisdonohue.com/map/.

A building drawn on two sheets is shown once, from the lower-numbered sheet, when each outline's middle
lies inside the other and their sizes are within a factor of two. Nothing is deleted: a checkbox shows the
second copies, and the building's card gives the other sheet's readings.

## The whole town (2026-12-30)

`add_town.py` puts every placed sheet of a hands-off run on the map in one go (about 90 s):

    python3 add_town.py RESULTS_DIR scans.json --site site --notes town-notes.json --missing town-missing.json

RESULTS_DIR is `../../results/town-1890`. Sheets 35 and 36 are not in it and stay as they are.
It keeps the scans it fetched in /tmp/sanborn-scans. Streets now come from `streets.py`, which add_sheet.py uses too.
A sheet that has no place on the map is an entry `{"label", "missing"}` in sheets.json; the page says why.
The two-sheet version of the page is in this repository's history (commit 9729745).

## Checked readings (2026-12-30)

The buildings come from `../../results/checked/`: the readings after every building marked as doubtful was compared
with its scan by Claude. Refresh a sheet from there with `python3 add_sheet.py ../../results/checked/asbury_1890_sNN.geojson`.
Don't run `add_town.py` on `results/town-1890/`, because that would undo the check.

## Two years (2026-12-31)

The page has a switch between 1890 and 1905. 1890 is `sheets.json`, 1905 is `sheets-1905.json`; both use the same `today.json` and `<key>/` folders.
A 1905 sheet: `python3 add_sheet.py asbury_1905_s22.geojson --tif asbury_1905_s22.tif --label 22 --list sheets-1905.json --note "..."`.
Sheets 20, 33 and 39 hold a second map in a corner (20b, 33b, 39b): give both halves `--inset` with the polygon in `config/town-1905.yaml` of the tool.
1905 data: `results/town-1905/` in cbdonohue/sanborn.
