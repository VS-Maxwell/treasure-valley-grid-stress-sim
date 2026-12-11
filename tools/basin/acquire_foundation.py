#!/usr/bin/env python3
"""Acquire verified Snake River basin and mainstem map layers for ArcGIS and Unreal."""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

WBD = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer"
NLDI = "https://api.water.usgs.gov/nldi/linked-data/comid"
UNITS = {"1704": "Upper Snake", "1705": "Middle Snake", "1706": "Lower Snake"}
BASINS = {"170401", "170402", "170501", "170502", "170601", "170602", "170603"}
HEAD_COMID, MOUTH_COMID = 23123613, 23475172


def download(directory, filename, layer, params, sources):
    url = layer + "?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "Treasure-Valley-Basin-Builder/1"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=90) as response:
                body = response.read(80_000_001)
            break
        except (URLError, TimeoutError) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and error.code not in {429, 500, 502, 503, 504}):
                raise
            time.sleep(2 ** attempt)
    if len(body) > 80_000_000:
        raise ValueError("Source exceeds 80 MB limit")
    data = json.loads(body)
    if "error" in data or data.get("exceededTransferLimit"):
        raise ValueError(f"Incomplete source response for {filename}: {data.get('error', 'transfer limit')}")
    (directory / filename).write_bytes(body)
    sources[filename] = {"url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    return data


def write_json(path, data):
    path.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def collection(features):
    return {"type": "FeatureCollection", "features": features}


def ogr(target, source, *options):
    subprocess.run(["ogr2ogr", "-f", "GeoJSON", *options, "-lco", "RFC7946=YES",
                    "-lco", "COORDINATE_PRECISION=6", str(target), str(source)], check=True)


def build(target):
    raw = target / "originals"
    raw.mkdir()
    sources = {}
    subregions = download(raw, "subregions.geojson", WBD + "/2/query", {
        "where": "huc4 IN ('1704','1705','1706')", "outFields": "huc4,name,areasqkm,tnmid",
        "returnGeometry": "true", "outSR": "4326", "f": "geojson"}, sources)
    units = subregions["features"]
    if len(units) != 3 or {f["properties"]["huc4"]: f["properties"]["name"] for f in units} != UNITS:
        raise ValueError("Unexpected WBD subregions")
    hierarchy = download(raw, "huc6.json", WBD + "/3/query", {
        "where": " OR ".join(f"huc6 LIKE '{code}%'" for code in UNITS),
        "outFields": "huc6,name,areasqkm", "returnGeometry": "false", "f": "json"}, sources)
    children = [f["attributes"] for f in hierarchy["features"]]
    if len(children) != len(BASINS) or {x["huc6"] for x in children} != BASINS:
        raise ValueError("Incomplete HUC6 hierarchy")
    # Dissolve before generalizing so the outer boundary has no artificial seams.
    ogr(target / "snake-basin.geojson", raw / "subregions.geojson", "-dialect", "SQLite", "-sql",
        "SELECT ST_Union(geometry) AS geometry, 'Snake River Basin' AS name FROM subregions",
        "-simplify", "0.0005")
    basin = json.loads((target / "snake-basin.geojson").read_text())["features"]
    if len(basin) != 1 or basin[0]["geometry"]["type"] not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Basin dissolve did not produce polygon geometry")
    ogr(target / "snake-subregions.geojson", raw / "subregions.geojson", "-simplify", "0.0005")
    mainstem = download(raw, "downstream-navigation.geojson",
                        f"{NLDI}/{HEAD_COMID}/navigation/DM/flowlines",
                        {"f": "json", "distance": "1900"}, sources)
    reaches = []
    seen = set()
    last_endpoint = None
    for feature in mainstem["features"]:
        comid = feature["properties"]["nhdplus_comid"]
        if comid in seen or feature["geometry"]["type"] != "LineString":
            raise ValueError(f"Repeated or invalid flowline: {comid}")
        seen.add(comid)
        coords = feature["geometry"]["coordinates"]
        if len(coords) < 2 or (last_endpoint is not None and coords[0] != last_endpoint):
            raise ValueError(f"Directed path has a geometry gap at {comid}")
        if not reaches and (comid != HEAD_COMID or math.dist(coords[0], (-110.18933, 44.13498)) > 0.005):
            raise ValueError("Navigation starts outside the expected Yellowstone headwater reach")
        last_endpoint = coords[-1]
        reaches.append(feature)
        if comid == MOUTH_COMID:
            break
    if MOUTH_COMID not in seen or math.dist(last_endpoint, (-119.03069, 46.18843)) > 0.005:
        raise ValueError("Navigation did not reach the Snake–Columbia confluence")
    merged = raw / "merged.geojson"
    write_json(merged, collection(reaches))
    ogr(target / "snake-mainstem.geojson", merged, "-simplify", "0.0002")
    merged.unlink()
    fields = {"created_utc": datetime.now(timezone.utc).isoformat(), "horizontal_crs": "OGC:CRS84",
              "axis_order": ["longitude", "latitude"], "wbd_huc4": UNITS,
              "wbd_huc6": sorted(children, key=lambda x: x["huc6"]),
              "area_sq_km_from_provider": round(sum(f["properties"]["areasqkm"] for f in units), 2),
              "mainstem_reaches": len(reaches), "headwater_comid": HEAD_COMID, "confluence_comid": MOUTH_COMID,
              "endpoint_continuity": "every pair of successive source coordinates matches",
              "polygon_display_tolerance_degrees": 0.0005, "line_display_tolerance_degrees": 0.0002,
              "sources": sources,
              "outputs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in target.glob("*.geojson")}}
    (target / "receipt.json").write_text(json.dumps(fields, indent=2) + "\n")
    print(f"Verified 3 WBD subregions, 7 HUC6 units and {len(reaches)} mainstem reaches.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path, help="New path for the complete acquisition")
    target = parser.parse_args().output_directory.resolve()
    if target.exists():
        parser.error("Use a new output directory to preserve existing receipts.")
    if not shutil.which("ogr2ogr"):
        parser.error("GDAL ogr2ogr with SQLite/GEOS support is required.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as stage:
        data = Path(stage) / "dataset"
        data.mkdir()
        build(data)
        os.rename(data, target)


if __name__ == "__main__":
    main()
