# Weiser woodland canopy

The 3 × 3 km Weiser corridor includes a separately switchable canopy mesh. Its woodland mask comes from ESA WorldCover 2021 v200, class 10 (tree cover). The crop contains 18,819 tree-cover cells at 10 m spacing. The 857 modeled crowns provide height cues along wooded floodplain and upland patches. Their locations within a patch, heights, crown breadth, limb shape and colors are illustrative. The source classification represents a single year and does not identify individual trees or species.

The generator crops the original categorical raster with nearest-neighbor resampling into UTM zone 11N. Each trunk center and its eight adjacent 10 m cells must all be class 10. It samples one candidate per 30 × 30 m block with a fixed seed. The 5–9 m crown radii stay inside that supported neighborhood. The two overlapping foliage lobes are matte and opaque. Every root is aligned with the triangulated USGS 3DEP surface. No collision or hydrologic resistance is inferred from these proxies. The file `weiser-worldcover-water-2021.geojson` contains eight connected patches of mapped open water (class 80) in WGS84 longitude and latitude; its 5,987 cells (0.5987 km² at export resolution) express the land-cover classification for 2021 rather than a contemporary shoreline.

Both the terrain and canopy GLBs use meters, X east, Z south and Y elevation above the 600 m reference plane. Their shared UTM origin is (501680, 4899310). Use a material that reads vertex colors. For native Unreal, apply the same glTF-to-Unreal transform as the terrain.

To reproduce the input cache and geometry, from the repository root use GDAL and Python 3.9 or later.

```sh
python3 tools/ecosystem_corridor/build_weiser.py tools/ecosystem_corridor/layers --source-cache /tmp/weiser-sources
python3 tools/ecosystem_vegetation/build_canopy.py /tmp/weiser-sources/elevation.tif --fetch-cover
python3 tools/ecosystem_vegetation/check_canopy.py
```

**Attribution.** Land cover derived from ESA WorldCover 2021 v200, Zanaga et al. (2022), under CC BY 4.0. Changes comprise cropping, reprojection, woodland filtering, and illustrative geometric reconstruction. The accompanying receipt records the source tile, hashes, counts and placement rules. [Dataset](https://doi.org/10.5281/zenodo.7254221) · [License](https://creativecommons.org/licenses/by/4.0/)
