# sanborn

Turns a Sanborn fire insurance sheet into GIS data, one stage at a time.
The stages are `segment`, `read`, `review`, `georef` and `export`.
Built and tested on sheet 35 of the 1890 Asbury Park, New Jersey volume (335 buildings).

The scan is not in this repository. Get sheet 35 from
[Princeton University Library](http://arks.princeton.edu/ark:/88435/bn9998323)
([all Asbury Park sheets](https://static-prod.lib.princeton.edu/sc/aids/sanborn/monmouth/asbury-park.html)).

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
| results/ | A saved run on sheet 35: the readings, and the exported GeoJSON and GeoPackage. No hand corrections yet |
| web/browser-map/ | Browser map of the results over today's streets |
| web/simasbury/ | SimAsbury 1890, a fire-chief game on the same buildings |

To open the map or the game, run `python3 -m http.server -d web 8000` and go to
http://localhost:8000/browser-map/ or http://localhost:8000/simasbury/.

## Reading

`read` always prints an estimate and sends nothing until you add `--yes`. It stops at
the high estimate, or at `--max-cost`. Leave out `--blocks` for the full sheet.

    ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart

The key can also go in a `.env` file here, which git ignores: `uv run --env-file .env sanborn read ...`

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

## Rules

What counts as one building: one fill material bounded by solid ink. A solid
line divides, a dashed line does not. Porches with a dashed edge join their
building. A stable's X does not divide it. Coordinates are sheet pixels, y down.
