# Weiser confluence terrain

Use `layers/weiser.glb` in an engine with a glTF 2.0 importer. It contains a 3 × 3 km bare-earth terrain patch, surface normals and an embedded natural-color JPEG. The river crossing, fields, streets and riparian corridor come from aerial photography. Their appearance reflects the acquisition dates. Channel depths, canopy heights, submerged terrain and building heights are outside this layer.

The center is UTM zone 11N (EPSG:32611), 501680 m east and 4899310 m north. Local glTF coordinates are metres. X increases east, Z increases south and Y is the USGS elevation minus 600 m. Both the mesh and texture cover the same footprint. A 10 m grid gives 90,601 vertices and 180,000 triangles. Vertical exaggeration is 1×. Individual NAIP source pixels were 0.3 or 0.6 m across. The composited 2,048-pixel-wide texture has a ground sample distance of approximately 1.465 m.

The camera preview uses the same GLB as the engine. Roads and riverbanks can be checked visually against the natural-color imagery. For scientific evaluation of flow or stage, use separate time-indexed observations and bathymetry.

## Rebuild and check

The builder uses Python 3.11+ and the GDAL command-line tools. It keeps original provider responses in the source cache. Use an empty cache for a fresh acquisition. Check the receipt hashes when comparing builds from different dates.

```sh
python3 tools/ecosystem_corridor/build_weiser.py tools/ecosystem_corridor/layers --source-cache /tmp/weiser-source
blender -b -t 4 --python tools/ecosystem_corridor/preview_blender.py -- tools/ecosystem_corridor/layers
```

USDA NAIP acquisitions were May 13 and June 26, 2021 in Idaho and July 22, 2022 in Oregon. The builder locks all six overlapping scenes to keep the state border covered. Sources, dimensions and content hashes are recorded in `layers/receipt.json`. The November 2026 elevation service publication date describes the composite service, not a local survey date.

[USGS NAIP imagery and public-domain source description](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer) · [USGS 3DEP bare-earth elevation](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer)
