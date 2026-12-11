# Snake River basin world

Open `Basin.uproject` in Unreal Engine 5.8.2. The packaged project opens the Snake River basin map. Play activates the overhead camera for player zero. The World Outliner contains a terrain actor, a separate mainstem actor, a directional light, a camera, and a player start. Toggle the eye for **Snake River mainstem | NHDPlus centerline** to compare the river with the underlying terrain.

## Geography and scale

The terrain uses NAD83 / Conus Albers (EPSG:5070), centered at easting −1,456,903.784 m, northing 2,557,445.878 m. The native map uses an archived 385 × 273 USGS 3DEP Float32 raster in NAD83 at 0.025° spacing (SHA-256 `5b1809b6f78fa1562630e634233b5a44b82569e53a523a13aad5f64a0f87f330`). The web preview and landscape import use a separate 940 × 660 raster. The native source elevation raster is resampled onto a 201 × 161 grid, clipped to USGS WBD HUC4 1704, 1705 and 1706. The native mesh contains 17,426 valid vertices and 33,863 triangles. Projected sampling intervals are 3.53 km and 4.55 km. Elevations of retained vertices span 138.42–3,235.90 m. These are grid samples rather than basin extrema.

Terrain and elevation share a 1:1000 physical scale. One Unreal centimetre represents ten ground metres. A 100-m rise therefore spans 10 Unreal cm. Coarse ridgelines, tributary valleys and channel beds require higher-resolution regional tiles. The elevation colors come from vertex heights. The water overlay represents cartographic network geometry, symbolized by a 1.8-km ribbon draped 30 ground metres above the surface for readability. The symbol clips when a triangle is unavailable, including at the edge of the rasterized mask. It depicts channel position only. Velocity, stage and depth require hydrological inputs.

## Rebuild

Use the `SourceInputs` directory from the project archive. Obtain the public WBD and NHDPlus layers with the repository's `tools/basin/acquire_foundation.py` when refreshing sources. Preserve input hashes for exact comparisons.

1. Run `python3 prepare_basin.py SourceInputs/elevation.tif SourceInputs/wbd-huc4.geojson BUILD` with GDAL's Python bindings available.
2. Run `python3 prepare_river.py BUILD SourceInputs/snake-mainstem.geojson`.
3. Copy `Basin.uproject` and `Config/DefaultEngine.ini` into an empty project folder with a `Content` directory. Point `SNAKE_BASIN_BUILD` at the absolute path to BUILD.
4. Run `build_map.py`, `add_river.py`, then `verify_map.py` with the Unreal Python commandlet. Give each invocation an absolute project and script path. For example, run `UnrealEditor-Cmd /path/Basin.uproject -run=pythonscript -script=/path/build_map.py -NullRHI -NoSound -unattended -NoP4 -DDC=NoZenLocalFallback -LocalDataCachePath=/path/to/writable/DDC`.
5. Check for `SNAKE_WORLD_VERIFIED` in the final log and read `BUILD/verified.json`. It records the actors actually loaded by the editor, mesh bounds, material path and camera settings. `terrain.json` and `river.json` describe the geometry before import.

Open `/Game/SnakeBasin/Sequences/SnakeRiverTour` to inspect the 23-second, 24 fps camera tour. Three editable camera cuts use three sequence-owned cameras. The shipped map includes one permanent overview camera.

To check terrain collision, run `check_ground.py` via the full editor with `-ExecutePythonScript=/path/check_ground.py -NullRHI -RenderOffscreen`. The Python commandlet omits the active collision scene. Six test rays hit the saved terrain and one outside its extent missed. The test checks collision availability at those positions. It does not establish elevation residuals or hydraulic accuracy.

The scene can render offline from its native assets without contacting a map service. No API key is embedded.
