# Walk Asbury Park, 1890

`site/` is the whole page: index.html, art.js (painted textures), town.js (raises the buildings), life.js (people, horses), main.js (walking, cards, maps), town.json (everything taken off the sheets), sheet35/36.webp, two 1892 photos. three.js 0.160.0 loads from jsdelivr.

After corrections or a new sheet: `python3 tools/prep.py ../browser-map/site site` rewrites town.json (needs shapely, numpy, Pillow), then run `node tools/glb.js` if the model file should follow. prep.py also holds the hand-read street block corners, shoreline, hydrants and sign positions, and finds porches from the dashed lines. A new sheet needs its blocks, signs and scan added there. It writes proof35.jpg and proof36.jpg to the temp folder to check by eye.

`asbury_park_1890.glb` is the same town (no people) for Blender, Godot, Unity or Unreal, in metres. tools/glb.js makes it and tools/shot.js takes test pictures; both need `npm install playwright three@0.160.0`.

What is read and what is invented: footprints, porches, story counts, brick or frame, words and numbers on signs, streets, lake and hydrants are from the sheets. 66 buildings had no story count read, so their height is a guess (the card says so). Landmark details come from the 1892 and 1896 photos (PHOTO in town.js). The rest is invented.

To open it, run `python3 -m http.server -d web 8000` at the top of the repository and go to http://localhost:8000/walk-1890/site/.

The model file is 52 MB, and git keeps every version of it, so commit a new one only when it matters.

Credits: the sheets are Princeton University Library's scans of [sheet 35](http://arks.princeton.edu/ark:/88435/bn9998323) and [sheet 36](http://arks.princeton.edu/ark:/88435/6q182m635). The two 1892 photos are from the book [asburyparkoceang00baco](https://archive.org/details/asburyparkoceang00baco) on archive.org (Cookman n11, Mattison n23). The sheets were placed, and street names matched, using data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the ODbL.
