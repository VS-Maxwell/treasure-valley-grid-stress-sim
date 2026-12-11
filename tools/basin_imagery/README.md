# Basin-scale aerial imagery

`layers/SnakeBasinNAIP.tif` is a true-color, internally masked GeoTIFF for ArcGIS or QGIS. It covers the Upper, Middle and Lower Snake River WBD subregions, including the basin mouth at the Columbia. The projected grid is EPSG:5070. Each output pixel samples approximately 231 × 239 ground metres from the USGS NAIP imagery overview. Use the higher-resolution Weiser confluence asset for close inspection of streets, riverbanks and fields.

`layers/SnakeBasinAerial.glb` adds map-registered texture coordinates and one embedded 3072 × 3072 RGB JPEG to the existing basin mesh. The terrain is clipped to the WBD footprint by its original 33,863 triangles. A surrounding band of imagery in the texture prevents edge artifacts. The GeoTIFF uses the more detailed dissolved boundary. Native Unreal materials can switch between the original elevation colors and the aerial RGB. For aerial display connect the texture RGB directly to Base Color. In a standard glTF viewer the original COLOR_0 multiplies the texture. The optional builder flag `--standard-gltf` unbinds that color attribute to display pure photographic colors in a generic glTF renderer.

| Catalog source footprints intersecting the basin | NAIP acquisition year |
| --- | --- |
| Washington | 2017 |
| Idaho, Montana, Utah | 2021 |
| Nevada, Oregon, Wyoming | 2022 |

The dates describe source tile footprints. The USGS overview combines different flight dates, so individual locations have no single basin-wide timestamp. Differences in season and color can remain visible at mosaic seams. Of 5,065,965 pixel centers inside the dissolved basin mask, one had pure black or pure white source RGB. The released GeoTIFF masks this candidate and the basin exterior. This check detects fill candidates; it does not classify clouds, shadows or seasonal surface conditions. The image supplies appearance. The separate 3DEP terrain supplies elevation.

## Rebuild

Use Python 3.11+ with GDAL Python bindings and NumPy. Supply the original `SnakeBasinTerrain.glb` matching the SHA-256 in `docs/snake-unreal/world/terrain.json`. Each UV derives from the corresponding projected position in metres. The builder verifies the mesh identity, checks projected extents, queries source catalog dates, measures pixel coverage in each HUC4 and records source and output hashes.

```sh
python3 tools/basin_imagery/build.py --terrain /path/to/SnakeBasinTerrain.glb --cache /tmp/snake-basin-imagery-cache --output tools/basin_imagery/layers
```

The [USGS NAIP Imagery service](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer) distributes public-domain USDA NAIP imagery. The export uses this federal service without an API key. Provider revisions may change future acquisition hashes.
