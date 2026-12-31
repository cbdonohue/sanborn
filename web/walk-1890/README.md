# Walk Asbury Park, 1890 and 1905

`site/` is the whole page, all 21 sheets (35-51, 53-56) and 2,895 buildings: index.html, art.js (painted textures), town.js (raises the buildings), life.js (people, horses), main.js (walking, cards, maps), town.json (everything taken off the sheets), town.webp (all sheets joined), sheetNN.webp (one scan each, loaded only when needed), photos.js (the then and now list), 14 old photos and 4 recent ones. three.js 0.160.0 loads from jsdelivr. The earlier page with sheets 35 and 36 only is in this repository's history (commit 782b052).

The page has two years. 1890 is town.json, town.webp and sheetNN.webp. 1905 is 1905-town.json, 1905-town.webp and 28 files 1905-sheetNN.webp (20-45, 20b, 39b), loaded only when someone switches. The Y key or the 1890 / 1905 buttons switch in place, also under an old photo.

## 1905
From tools/ (needs shapely, numpy, Pillow, and an OUT folder):

    python3 prep1905.py ../../browser-map/site OUT blocks.json     # writes OUT/1905-town.json and proof pictures
    python3 images.py ../../browser-map/site OUT 1905              # 1905-town.webp, 1905-sheet*.webp, and "mosaic" in the json; always run it

Copy OUT/1905-* (not the proofs) into site/. lines1905.py holds what was read off the joined 1905 sheets by hand: changed blocks, shoreline, lakes, islands, footbridges, boardwalk, piers, brooks, railroad, renamed streets. comps1905.json holds the paper outlines of the sheets.

4,487 buildings: the browser map's outlines without 13 second copies and one painted boardwalk stripe (stripes were also cut off 35 others). 1,789 have porches, 118 have no story count (the height is a guess, and the card says so), 494 have signs.
**1905 is rougher than 1890**: 1,175 buildings are still marked to check, and the page says so. The high school, 1905-22-0116, is one of them here. It was settled later as 3 stories, which is how it stands here too, so the browser map counts 1,174.
From the 1905 map: ocean shoreline, Deal, Sunset and Wesley Lakes, islands, footbridges, boardwalk, fishing pier, the Casino and Arcade platforms, brooks, railroad, the place and 67 ft width of the Ferris wheel at the Palace, and the Ocean Grove tent area.
Not from the map: Wesley Lake's far west end and gaps in its south shore (off the sheets), short pieces of Sunset Lake's shore between sheets, and how the wheel and tents look. No hydrants in 1905. The waterworks (33b, 10 outlines) is left out because nothing places it. Sheets 26, 45, 20b and 39b were placed by crossings Claude picked.

## After corrections (1890)
From this folder (needs shapely, numpy, Pillow, and an OUT folder):

    python3 tools/prep.py ../browser-map/site OUT tools/blocks.json      # about 20 s, writes OUT/town.json
    python3 tools/images.py ../browser-map/site OUT                      # scans and joined picture; also adds "mosaic" to town.json, so always run it

Then copy OUT into site/. prep.py looks at the scans to find porches and writes proofNN.jpg to the temp folder.

## Then and now photos
photos.js holds one entry a photo: `s` file, `c` camera x, z and eye height in metres, `yaw`, `fov` (across the photo), `rise` (how far the horizon sits from the middle), `ar` width over height, `n` name, `y` year, `t` text (`t5` the text over the 1905 town, where it differs), `by` credit, `u` source, and `now` when there is a recent photo free to reuse. Places without one get a Street View link.
To add one: note where building corners fall in the photo, fit the camera with tools/photos/fit3.py, look at the 50% overlay from tools/photos/tune.py, and leave the photo out if the lines don't meet. final.py wrote the current set. These have /tmp/w paths. First and Second Avenue (1892) and the railroad station were left out because they could not be matched.

Sources, all with credit on the page:
- 1892 (Cookman, Mattison, school, library, Asbury, Third, Fourth and Seventh Avenues): George F. Bacon, *Asbury Park and Ocean Grove with Their Points of Interest*, Library of Congress copy, archive.org asburyparkoceang00baco. Public domain.
- 1902 (Main Street, post office, Kingsley Street): *Glimpses of New Jersey Coast Resorts*, M. W. & C. Pennypacker, archive.org glimpsesofnewjer00asbu. Public domain.
- Coleman House 1901 (loc.gov/item/2016808781), Hotel Brunswick 1900 (2016808780), The Lafayette about 1905 (2016811662): Detroit Photographic / Publishing Co., Library of Congress. No known restrictions.
- Recent: Steinbach building and Wonder Bar (29 March 2016) and Asbury Lanes (7 July 2016) by Acroterion, CC BY-SA 4.0; Boardwalk at Asbury Avenue (24 June 2024) by Euthman, CC BY 4.0. Wikimedia Commons, made smaller. The credit and licence must stay visible.

## A new sheet (52, 57)
blocks.py traces the blocks between ink lines, join.py merges the pieces, assemble.py joins all sheets and holds the corners read by hand. These have /tmp/w paths. streets.py holds the street names and centre lines read off the joined sheets.

## How it stays light
Every block has one plain mesh (town.js plainBlock). Blocks within 300 m of the walker (170 m on phones) are raised in full a few milliseconds at a time and dropped again when far. In a test browser the phone version drew about 220,000 triangles, the desktop one 160,000 to 715,000.

## Models for game engines
1890 only; there is no 1905 model yet. `asbury_park_1890_whole_town.glb` is the whole town with plain buildings (233,000 triangles, made from the checked readings). `asbury_park_1890.glb` is downtown only (sheets 35 and 36) in full detail, made before the readings were checked. Both in metres, checked only by loading them in three.js. tools/glb_whole_town.js makes the first. tools/glb.js made the second from the two-sheet page (commit 782b052), so run it there. tools/shot.js takes test pictures. All need `npm install playwright three@0.160.0`. Git keeps every version of these large files, so commit new ones only when it matters.

## What is read and what is invented (1890)
From the sheets: footprints, porches (997 buildings, dashed lines), story counts, brick or frame, words and numbers on signs, streets, tracks, the brook, Wesley Lake, and hydrants on sheets 35 and 36 only. On the 19 newer sheets signs hang in the middle of the widest street wall, not where the word is printed, and Claude checked the doubtful readings against the scans (1,002 buildings here, `k` in town.json). No person has checked them all, and 29 buildings are still marked to check. 207 buildings had no story count, so their height is a guess (the card says so).
From today's map, not 1890: the ocean line, beach, Sunset Lake and Deal Lake, from OpenStreetMap (© OpenStreetMap contributors; keep the credit on the page). There is no boardwalk, because sheet 57 has no position.
Trees are invented, so they are hidden while an old photo is open. Landmark details come from the 1892 and 1896 photos (PHOTO in town.js). The rest is invented.

To open it, run `python3 -m http.server -d web 8000` at the top of the repository and go to http://localhost:8000/walk-1890/site/.

Credits: the sheets are Princeton University Library's scans of the 1890 and 1905 volumes, such as (1890) [sheet 35](http://arks.princeton.edu/ark:/88435/bn9998323) and [sheet 36](http://arks.princeton.edu/ark:/88435/6q182m635). The photos are listed under "Then and now photos" above. The sheets were placed using, and the 1890 ocean, Sunset Lake and Deal Lake come from, data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the ODbL.
