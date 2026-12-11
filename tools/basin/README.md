# Snake River geographic foundation

The map layers in `layers/` cover the Upper, Middle and Lower Snake. The mainstem starts at the upstream end of the NHDPlusV2 Yellowstone headwater reach and ends where the Snake joins the Columbia near Pasco, Washington. The basin includes the Salmon and Clearwater drainage areas.

| Layer | Use |
| --- | --- |
| `snake-basin.geojson` | One dissolved WBD basin outline. Use for the overview and terrain coverage planning. |
| `snake-subregions.geojson` | Three WBD polygons carrying HUC4 identifiers, names and provider area estimates. |
| `snake-mainstem.geojson` | Ordered USGS NLDI downstream flowlines with an NHDPlus COMID for each reach. Use as a cartographic river centerline. |
| `receipt.json` | Original provider URLs and SHA-256 hashes, output hashes, display tolerances and verified HUC6 membership. |

Coordinates are WGS 84 longitude and latitude. For Unreal, transform them through the project's georeference and sample elevation from terrain with a documented vertical datum. These two-dimensional layers contain no channel depth, water level, velocity or discharge. Boundary and flowline simplification are intended for basin-scale display. Use the preserved source geometries for analysis.

## Rebuild

Use Python 3.11+ and GDAL with ogr2ogr, SQLite and GEOS. Supply a new output directory.

```sh
python3 tools/basin/acquire_foundation.py /tmp/snake-foundation
```

The builder downloads original public USGS WBD and NLDI responses, checks HUC4 and HUC6 membership, dissolves the full-resolution polygons, and simplifies a copy for display. It follows downstream navigation from COMID 23123613 through COMID 23475172, checks that every adjacent pair meets, and discards reaches beyond the confluence. Original responses and their hashes are retained under the chosen output directory. Provider revisions may change the hashes on later runs.

Sources: [USGS Watershed Boundary Dataset](https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer) and [USGS Network Linked Data Index](https://api.water.usgs.gov/nldi/linked-data).
