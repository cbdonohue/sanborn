# Walk Asbury Park, 1890

`site/` is the whole page, all 21 sheets (35-51, 53-56) and 2,914 buildings: index.html, art.js (painted textures), town.js (raises the buildings), life.js (people, horses), main.js (walking, cards, maps), town.json (everything taken off the sheets), town.webp (all sheets joined), sheetNN.webp (one scan each, loaded only when needed), two 1892 photos. three.js 0.160.0 loads from jsdelivr. The earlier page with sheets 35 and 36 only is in this repository's history (commit 782b052).

## After corrections
From this folder (needs shapely, numpy, Pillow, and an OUT folder):

    python3 tools/prep.py ../browser-map/site OUT tools/blocks.json      # about 20 s, writes OUT/town.json
    python3 tools/images.py ../browser-map/site OUT                      # scans and joined picture; also adds "mosaic" to town.json, so always run it

Then copy OUT into site/ and republish the changed files. prep.py looks at the scans to find porches and writes proofNN.jpg to the temp folder.

## A new sheet (52, 57)
blocks.py traces the blocks between ink lines, join.py merges the pieces, assemble.py joins all sheets and holds the corners read by hand. These have /tmp/w paths. streets.py holds the street names and centre lines read off the joined sheets.

## How it stays light
Every block has one plain mesh (town.js plainBlock). Blocks within 300 m of the walker (170 m on phones) are raised in full a few milliseconds at a time and dropped again when far. In a test browser the phone version drew about 220,000 triangles, the desktop one 160,000 to 715,000.

## Models for game engines
`asbury_park_1890_whole_town.glb` is the whole town with plain buildings (234,000 triangles). `asbury_park_1890.glb` is downtown only (sheets 35 and 36) in full detail. Both in metres, checked only by loading them in three.js. tools/glb_whole_town.js makes the first. tools/glb.js made the second from the two-sheet page (commit 782b052), so run it there. tools/shot.js takes test pictures. All need `npm install playwright three@0.160.0`. Git keeps every version of these large files, so commit new ones only when it matters.

## What is read and what is invented
From the sheets: footprints, porches (997 buildings, dashed lines), story counts, brick or frame, words and numbers on signs, streets, tracks, the brook, Wesley Lake, and hydrants on sheets 35 and 36 only. On the 19 newer sheets signs hang in the middle of the widest street wall, not where the word is printed, and nobody has checked the readings; 782 buildings there are marked to check. 227 buildings had no story count, so their height is a guess (the card says so).
From today's map, not 1890: the ocean line, beach, Sunset Lake and Deal Lake. There is no boardwalk, because sheet 57 has no position.
Landmark details come from the 1892 and 1896 photos (PHOTO in town.js). The rest is invented.

To open it, run `python3 -m http.server -d web 8000` at the top of the repository and go to http://localhost:8000/walk-1890/site/.

Credits: the sheets are Princeton University Library's scans of the 1890 volume, such as [sheet 35](http://arks.princeton.edu/ark:/88435/bn9998323) and [sheet 36](http://arks.princeton.edu/ark:/88435/6q182m635). The two 1892 photos are from the book [asburyparkoceang00baco](https://archive.org/details/asburyparkoceang00baco) on archive.org (Cookman n11, Mattison n23). The sheets were placed using, and the ocean, Sunset Lake and Deal Lake come from, data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the ODbL.
