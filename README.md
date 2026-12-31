# sanborn

Sanborn fire insurance maps drew nearly every building in a town: its outline, what it was built of, how
many stories it had and what it was used for. This tool turns those sheets into GIS data, using color, line
tracing and a vision model.

The example is Asbury Park, New Jersey, in two years, laid over today's streets: 2,895 buildings from 21 sheets of
1890, and about 4,500 from 26 sheets of 1905.

[![The 1890 buildings over today's streets](docs/map.jpg)](https://chrisdonohue.com/map/)

See it live: [the map](https://chrisdonohue.com/map/), [a walk through the town in 3D](https://chrisdonohue.com/walk/)
and [SimAsbury 1890](https://chrisdonohue.com/game/), a fire-chief game. To use the data, take
1890 from [results/checked/](results/checked/) and 1905 from [results/town-1905/](results/town-1905/), and see
[Saved results](#saved-results). The map and the walk both switch between the two years. The game is 1890 only.

**How far to trust it.** A computer read the maps. The tool was built and scored on sheet 35 of 1890. For 1890, every reading that
looked doubtful, 895 buildings in all, was then compared with the scan by Claude, not by a person, and 29 are
still open. The other readings were only spot-checked, so some are wrong. 1905 is rougher: it is mostly as the model read it, and about 1,180 buildings are
still marked to check. An empty value means that it was
unreadable or not there. It is a side project for one user, not a finished product.

## Running it

The stages are `segment`, `read`, `review`, `georef` and `export`. Only `read` costs money: it sends pictures of
the buildings to the Claude API, or to a local model. It needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

The full scans are not in this repository. Princeton University Library has
[sheet 35](http://arks.princeton.edu/ark:/88435/bn9998323),
[sheet 36](http://arks.princeton.edu/ark:/88435/6q182m635) and
[the other Asbury Park sheets](https://static-prod.lib.princeton.edu/sc/aids/sanborn/monmouth/asbury-park.html).

    uv sync
    # put the scan at data/raw/asbury_1890_s35.tif
    uv run sanborn segment  data/raw/asbury_1890_s35.tif   # polygons + overlay PNG, about 40 s
    uv run sanborn label    data/raw/asbury_1890_s35.tif   # page for correcting the labels
    uv run sanborn read     data/raw/asbury_1890_s35.tif --blocks 2 6         # cost estimate only
    uv run sanborn read     data/raw/asbury_1890_s35.tif --blocks 2 6 --yes   # run it
    uv run sanborn review   data/raw/asbury_1890_s35.tif   # correct it at http://localhost:8035
    uv run sanborn georef   data/raw/asbury_1890_s35.tif   # place it on the map; --page to check
    uv run sanborn export   data/raw/asbury_1890_s35.tif   # GeoJSON and GeoPackage
    uv run sanborn evaluate data/raw/asbury_1890_s35.tif   # score against the labels
    uv run pytest

| Path | What |
|---|---|
| config/codes.yaml | Colors, key meanings, tuning values |
| data/segment/ | Stage 1 output, reused until the sheet, config or code changes |
| config/reader.yaml | Vision models, prices, crop size and the prompt |
| data/crops/ | The image sent for each building |
| data/read/ | Stage 2 output, plus a cache so nothing is paid for twice |
| data/corrections/ | Your corrections. Nothing but the review page writes here: back it up |
| data/review/ | Stage 3 output: the machine's result with your corrections applied |
| config/georef.yaml | The area to fetch from OpenStreetMap, and tuning values |
| data/mapsnap/ | Where mapsnap put the sheet: the starting point for the fit |
| data/points/ | Your hand-set points. Nothing but the georef page writes here |
| data/georef/ | Stage 4 output: sheet pixels to longitude and latitude, with the errors |
| data/export/ | Stage 5 output: the GeoJSON and GeoPackage |
| data/overlay/ | The overlay PNG from the latest run |
| data/truth/ | Hand labels for blocks 2 and 6. `verified: false` means a draft |
| data/label/ | The label-correcting page |
| results/ | Saved results, see below |
| web/browser-map/ | Browser map of the whole town over today's streets, 1890 and 1905 |
| web/simasbury/ | SimAsbury 1890, a fire-chief game on sheet 35. It still has the addresses from before the corrections |
| web/walk-1890/ | Walk through the whole town in 3D, 1890 and 1905, with then and now photos, plus 1890 model files for Blender and game engines |

To open the map, the game or the walk, run `python3 -m http.server -d web 8000` and go to
http://localhost:8000/browser-map/site/, http://localhost:8000/simasbury/ or
http://localhost:8000/walk-1890/site/.

## Saved results

- `results/asbury_1890_s35.*` and `results/asbury_1890_s36.*`: these two sheets with corrections applied, 9 on
  sheet 35 and 31 on sheet 36. Claude entered them at the owner's request after comparing the readings
  with the scans, so here `human` and `checked` do not mean that a person looked. The other readings are
  uncorrected and some are wrong. Sheet 35 also has 27 street numbers from a second reading that were
  checked on the scan. They are not in `data/corrections/`, so a new export will not have them.
- `results/town-1890/`: the hands-off run of 2026-12-30 over the other 21 sheets. Start with `report.md`.
  `to_check.csv` lists the buildings with something to check. Sheets 52 and 57 have no place on the map.
  Its joined town file has an older sheet 35, without the 27 numbers.
- `results/checked/`: the newest data. All 21 placed sheets after every building marked to check was compared
  with its scan on 2026-12-30, by Claude and not by a person. `asbury_1890_town.*` is the whole town, and
  `to_check.csv` lists the 29 buildings the scans don't settle. `data/checks/marked.csv` has the outcome for each
  marked building, plus 115 others found on the way (mostly named hotels and cottages whose number the run
  missed), and `tools/apply_checks.py` lays it over `web/browser-map/site` as of commit bb2284f.
- `results/town-1905/`: the 1905 map of the same town, 26 sheets and three small corner maps, read on
  2026-12-31 for $49.51. Start with `report.md`. 4,501 outlines are on the map; the waterworks (33b) is not.
  Claude compared sheet 21 and about 200 other buildings with the scans; the rest is as the model read it.
  `asbury_1905_*.geojson` hold the corrections in `data/checks/asbury_1905.csv`.
- `results/model-test-s35.md`: how three models compared on sheet 35. `tools/compare_models.py` ran it.
- `results/asbury_1890_s35_read.json`: the model's first answer for sheet 35, without corrections.

`data/corrections/` and `data/points/` hold copies of the correction files for both sheets and the
hand-set points for sheet 36, and `data/georef/` holds the exact placements used for both sheets. They are a snapshot from 2026-12-29.

## Reading

`read` always prints an estimate and sends nothing until you add `--yes`. It stops at
the high estimate, or at `--max-cost`. Leave out `--blocks` for the full sheet.

    ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart

The key can also go in a `.env` file here, which git ignores: `uv run --env-file .env sanborn read ...`

House numbers often stand at the street, outside the usual crop. `--addresses` adds a second,
wider look for houses and shops with no number, and for numbers that do not fit their
neighbors. It costs extra, is part of the estimate, and leaves numbers you set alone. If the
two looks disagree, the second one is kept with confidence 0.5, so it shows up for review.
The first answer stays in data/read/ as `address_first_look`.

After `segment` runs again, run `read` again too. Buildings whose outline did not change
come from the cache for free.

For a local model, install Ollama, pull a vision model, name it in config/reader.yaml
and add `--reader local`.

## Reviewing

The page lists the buildings most likely to be wrong first: street numbers that do not
fit their neighbors, then values with confidence under 0.8, then missing story counts.
"Save and next" stores your values and marks the building as checked, also when you
changed nothing. Shift-click picks several buildings to merge. Splitting clears the
readings, because nothing says which piece they belong to. A value you typed gets the
model name `human` and confidence 1, and the machine's value stays in `<field>_machine`.

Corrections point at outlines, not building numbers, so they still apply after you rerun
`segment` or `read`. If a rerun changes a value you had checked, that building returns to
the list. A correction that no longer matches any building is kept and shown on the page.

## Placing the sheet

`georef` starts from a rough placement, then moves the sheet until the middle of each
street, measured between the block edges, lies on OpenStreetMap's center line. As an
independent test it reports how far today's building fronts are from the block edges.
Those buildings play no part in the fit.

The rough placement for sheet 35 came from [mapsnap](https://github.com/danvk/mapsnap) and
is included. For another sheet, add its area to config/georef.yaml, then either set two or
more points with `--page`, or run mapsnap (about 1.5 GB to install, a minute or two a sheet):

    git clone https://github.com/danvk/mapsnap ../mapsnap
    git -C ../mapsnap checkout 672c155a1289b41c9c246b8c74071b58c4e1db87   # the version tested
    uv run sanborn georef SHEET.tif --mapsnap ../mapsnap

Streets and buildings are © OpenStreetMap contributors, under the ODbL.

## Exporting

`export` applies your latest corrections, then writes `data/export/<sheet>.geojson` and
`.gpkg` (layer `buildings`), both in EPSG:4326 with the same columns. Rerun it after more
corrections or a new placement.

| Column | What |
|---|---|
| id, sheet | Building number and the scan it came from |
| px_left, px_top, px_right, px_bottom | Its box on the scan, in pixels |
| material, use, stories, name, address | The values. Empty means unreadable or not there |
| `<value>_confidence` | 0 to 1. A value you set has 1 |
| `<value>_model` | What produced it: `color-v1`, the vision model, or `human` |
| `<value>_machine` | What the machine had said, where you set the value |
| read_model | The vision model that looked at the building. Empty where none did, or where you drew or split it |
| read_error | Why the model gave no usable answer, if it did not |
| review | `checked` by you; `changed` if you edited it without checking it, or a rerun changed it since; or empty |

## A whole volume without a person

`town` takes every sheet listed in config/town.yaml from scan to map data:

    uv run sanborn town --mapsnap ../mapsnap                         # free: about half an hour the first time
    uv run --env-file .env sanborn town --yes --max-cost 35          # paid: reads everything
    uv run sanborn town --config config/town-1905.yaml               # another volume: 1905, free part
    uv run python tools/rehearse.py                                  # made-up answers, no cost

The free part fetches the scans from Princeton's public image service, traces them, places
them on the map, then prints the count and a cost range. The paid part goes through the Batch
API at half price. It first tests the number check on sheets 35 and 36, where the right
answers are known, and stops there if that goes badly.

mapsnap's rough placements of the 1890 sheets come with the tool in data/mapsnap/, so
`--mapsnap` is only needed for other sheets. The whole run needs about 10 GB of disk.

- **Cap.** `--max-cost` covers the whole run, restarts included. No more goes out than would
  still fit if every answer were as long as it can be.
- **Stopping.** The same command goes on where it left off. Answers are saved as they come,
  and a batch that was out is picked up, not sent again. A crop that fails is asked up to
  three times. A lost connection is waited out for up to about 1.7 hours.
- **Doubtful values.** A number that is missing, odd or outside the ranges printed in the
  map's own street index gets a second look, and so does any value under 0.8 confidence. Two
  readings that differ get a third. A value stays only if two agree. Otherwise it is empty.
- **Lot numbers.** The map calls consecutive numbers "arbitrary". They go to a `lot` column,
  not `address`.
- **Placement.** A sheet goes on the map if two crossing streets were measured, three match in
  all, they are within 3 ft on average, the scale is right, and it does not lie on top of its
  neighbors. Otherwise it is exported in sheet pixels as `<sheet>_not_placed`.

| Path | What |
|---|---|
| data/town/report.md | What was read, what is not on the map, what to check |
| data/town/to_check.csv | Every building to check, and why |
| data/town/batches.json | Every batch sent and its cost. Deleting it forgets what was spent |
| data/export/asbury_1890_town.* | All placed sheets together, sheets 35 and 36 included |
| data/finished/, data/known/ | Sheets 35 and 36 as corrected, and their right numbers. Only read |

Three more columns: `lot`, `to_check` (why to look at it) and `readings` (every reading of a
doubtful value). Corrections made later with `review` apply the next time `export` runs.

## Rules

What counts as one building: one fill material bounded by solid ink. A solid
line divides, a dashed line does not. Porches with a dashed edge join their
building. A stable's X does not divide it, and one X over
several rooms makes them one stable. Lettering never divides. Coordinates are sheet pixels, y down.

## Credits and rights

- **Maps:** Sanborn fire insurance maps of Asbury Park, New Jersey, 1890 and 1905. Scans from Princeton University Library, whose
  catalog lists them as "No Known Copyright", asks for a citation, and speaks of non-commercial, academic use.
  This repository has reduced copies of the sheets in `web/` and `results/town-1890/overlays/`. Check with the
  library before using them commercially.
- **Streets, water and placement:** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the
  [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). `web/browser-map/site/today.json` and the
  shorelines in `web/walk-1890/site/town.json` are taken from it, and the building positions were fitted to it.
  If you change and share that data, the same license applies.
- **Old photos** in `web/walk-1890/site/`, 1892 to about 1905: from books and prints in the Library of Congress, public
  domain or with no known restrictions. [The walk's README](web/walk-1890/README.md) lists each source.
- **Recent photos** (`now-*.webp` there), from Wikimedia Commons, made smaller. Three by Acroterion are under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/): the
  [Steinbach building](https://commons.wikimedia.org/wiki/File:Steinbach_building_Asbury_Park_NJ1.jpg),
  [Wonder Bar](https://commons.wikimedia.org/wiki/File:Wonder_Bar_NJ1.jpg) and
  [Asbury Lanes](https://commons.wikimedia.org/wiki/File:Asbury_Lanes_NJ1.jpg). The
  [boardwalk](https://commons.wikimedia.org/wiki/File:Asbury_Park_Boardwalk_New_Jersey_2024.jpg) by Euthman is under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Rough placement of the sheets:** [mapsnap](https://github.com/danvk/mapsnap).

The code is under the [MIT license](LICENSE). That covers the code only, not the scans, the photos or the
OpenStreetMap data above, which keep their own terms.
