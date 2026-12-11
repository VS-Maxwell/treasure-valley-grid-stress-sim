# Snake River Landscape bases

Open [the offline basin preview](../../docs/snake-unreal/preview/index.html) locally to inspect the relief, watersheds, river, hydropower records and dam locations. The browser runs without external calls. A [Palimpsest browser capture](../../docs/snake-unreal/preview/overview.png) records the initial view.

Two import packs are ready in `generated/`. Use `snake-basin/landscape.png` for the entire watershed overview. It has 946 × 694 Unreal vertices from a 940 × 660 USGS 3DEP source. The `snake-plain-v4/` pack reproduces the smaller existing regional asset. Each pack has its own registration and R16 data. Both use the same fixed coordinate frame. Use matching frame transforms when switching bases; these overlapping landscapes can otherwise occupy the same space.

To rebuild the full-basin export, install GDAL and run `python3 -B tools/terrain/build_basin.py /tmp/snake-basin-landscape --sha256 2ae484f403515e5b95514c1ac6c27981a9673d7739322658cb358e5fa562ebdc` from the repository root. The 0.01° geographic raster has WGS84 pixel centers, with 3DEP elevations in meters. Its footprint encloses WBD subregions 1704, 1705 and 1706. To regenerate the standalone map, run `python3 -B tools/terrain/build_preview.py tools/basin/layers docs/snake-unreal/preview/index.html`.

For the earlier plain overview, run `python3 tools/terrain/build_landscape.py /tmp/snake-plain-landscape` with a new output directory. The standard-library exporter verifies the v4 source checksum and writes a 16-bit grayscale PNG, a little-endian R16 equivalent and geographic registration metadata.

In Unreal's Landscape import dialog select `landscape.png`, leave Flip Y off, and use 63 quads per section, one section per component, and the component counts and XYZ scales in `registration.json`. Set landscape Z location to `z_location_cm`. Register the northwesternmost vertex at `northwest_vertex_xy_cm`. Component section offsets can affect actor origin, so verify the actual NW and SE vertex locations in the editor. No material or collision parameters are modified by the exporter.

Coordinates use a fixed spherical equirectangular overview centered at 115°W, 44°N. Positive X is east, positive Y is south, and height is NAVD88 meters converted to centimeters. Reproject overlay coordinates to this same frame before registration. The height code reconstructs as `(code - 32768) * scale_z / 128 + z_location_cm` in centimeters. Quantization error relative to the interpolated source is at most 0.125 m. The original browser view used 2.2× vertical exaggeration. This export uses physical height. Horizontal distances are approximate away from the standard parallel.

## Snake River Plain coverage and extending with finer tiles

The included 401 × 201 grid covers 119–111°W and 42–46°N. It is a sampled overview and omits portions of the watershed. Enlarging it or interpolating additional vertices cannot recover those areas. To extend the base:

1. Obtain the hydrologically delineated full Snake watershed and a receipted DEM mosaic spanning it, including its headwaters and outlet. Check the mosaic for valid samples throughout the polygon before making any basin-coverage claim.
2. Build regular rectangular overview tiles in NAD83 geographic coordinates and NAVD88 meters. Sample the outer edges as vertices, with shared edge coordinates and elevations. Preserve actual data outside the watershed where needed to fill a rectangular tile. Keep the basin boundary as its own overlay. Reject tiles containing missing elevations.
3. For each tile, write a NW-first row-major little-endian Float32 binary and a manifest following the v4 source schema. Pass its path with `--manifest`. Use consistent input grid spacing and component counts across neighboring tiles. The exporter uses one fixed geographic origin and one height encoding across every export. Align neighboring corners and check shared edges before placing overlays.
4. Keep regional overviews separate from reach-scale terrain, bathymetry, calibrated hydraulics and collision. Use appropriately projected high-resolution source tiles and independent control points for local physics.

To verify the converter run `python3 -B -m unittest discover -s tools/terrain`. The tests compare source corners to reconstructed Unreal heights and check both output formats and projected extents.

[Unreal Landscape Technical Guide](https://dev.epicgames.com/documentation/unreal-engine/landscape-technical-guide-in-unreal-engine)
