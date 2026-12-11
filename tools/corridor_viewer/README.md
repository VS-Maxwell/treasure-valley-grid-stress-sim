# Weiser corridor 3D viewer

Open `docs/snake-unreal/preview/ecosystem/index.html` in a WebGL 2 browser. The HTML contains the same three binary glTF assets supplied to Unreal, including the aerial texture. It works offline after download. The basin navigation link expects the adjacent basin overview file.

**River view** opens above the Snake River bridge. Drag to orbit, scroll to change distance, or select **Low pass** or **Overhead**. In **Fly mode**, drag to look, use WASD or the arrows to move and Q/E to change altitude. Shift increases speed. **Modeled canopy** and **Water mask** can be toggled separately from the underlying imagery.

Terrain uses the 3 × 3 km Weiser reconstruction in UTM 11N at true vertical scale. The aerial photograph includes bridges, buildings and vegetation. Its ground surface comes from 10 m samples of USGS bare-earth elevation. The optional canopy and static water overlays derive from ESA WorldCover 2021 and are displayed on that surface. See the [terrain](../ecosystem_corridor/layers/receipt.json), [canopy](../ecosystem_vegetation/receipt.json) and [water](../ecosystem_water/layers/receipt.json) source receipts. The viewer displays no measured tree heights, submerged bed, water depth or velocity.

Rebuild the HTML using `python3 tools/corridor_viewer/build.py`. For an interactive regression and a 1366 × 768 screenshot, launch the page in a dedicated Chrome profile with loopback remote debugging, then run `node tools/corridor_viewer/check.mjs http://127.0.0.1:PORT /path/to/preview.png`. The checker exercises flight, camera presets and both overlays and ends on the initial river view. To repeat from a local file with the network disabled, set `CORRIDOR_FILE_URL` to the file URL of the same HTML before running the checker.
