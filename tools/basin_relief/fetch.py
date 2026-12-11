"""Fetch a pinned USGS 3DEP overview or independently verify the committed GeoTIFF.

Requires Python 3 and GDAL CLI (gdalinfo, gdal_translate).
From the repository root: python3 tools/basin_relief/fetch.py
Use --download to verify fresh service bytes against the original before restoring a missing file.
"""
import argparse
from array import array
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
ASSET = ROOT / "data/basin-relief/usgs-3dep-snake-basin-001deg.tif"
RECEIPT = ROOT / "receipts/usgs-3dep-snake-basin-001deg-20261211.json"
SERVICE = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer"
QUERY = {"bbox": "-119.1,41.1,-109.7,47.7", "bboxSR": 4326, "imageSR": 4326,
         "size": "940,660", "adjustAspectRatio": "false", "format": "tiff",
         "pixelType": "F32", "renderingRule": '{"rasterFunction":"None"}',
         "interpolation": "RSP_BilinearInterpolation", "f": "image"}
URL = SERVICE + "/exportImage?" + urlencode(QUERY)
GRID = [-119.1, 0.01, 0, 47.7, 0, -0.01]


def verify(path, expected_digest):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_digest:
        raise ValueError(f"USGS bytes differ from the pinned acquisition: {digest}")
    env = {**os.environ, "GDAL_PAM_ENABLED": "NO"}
    with tempfile.TemporaryDirectory() as tmp:
        info = json.loads(subprocess.check_output(["gdalinfo", "-json", str(path)], env=env))
        if (info["driverShortName"] != "GTiff" or info["size"] != [940, 660]
                or info["stac"].get("proj:epsg") != 4326
                or any(abs(a - b) > 1e-9 for a, b in zip(info["geoTransform"], GRID))
                or info["metadata"][""].get("AREA_OR_POINT") != "Area"
                or [band["type"] for band in info["bands"]] != ["Float32"]):
            raise ValueError("Unexpected raster geometry, CRS or sample type")
        # Read the effective GDAL validity mask as well as every numeric sample.
        raster = Path(tmp) / "height.bin"
        mask = Path(tmp) / "mask.bin"
        for band, out in [("1", raster), ("mask,1", mask)]:
            subprocess.run(["gdal_translate", "-q", "-of", "ENVI", "-b", band,
                            str(path), str(out)], check=True, env=env)
        samples = array("f")
        samples.frombytes(raster.read_bytes())
        valid = mask.read_bytes()
        if len(samples) != 940 * 660 or len(valid) != len(samples):
            raise ValueError("Incomplete elevation or validity array")
        if not all(valid) or not all(math.isfinite(z) for z in samples):
            raise ValueError("Coverage contains masked or nonfinite cells")
        return {"sha256": digest, "bytes": path.stat().st_size,
                "valid_count": len(samples), "nodata_count": 0,
                "elevation_range_m": [min(samples), max(samples)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="reacquire the pinned source")
    args = parser.parse_args()
    receipt = json.loads(RECEIPT.read_text())
    if receipt["source_request"] != URL:
        raise ValueError("Request differs from the acquisition receipt")
    with tempfile.TemporaryDirectory(dir=ASSET.parent) as tmp:
        candidate = ASSET
        if args.download:
            candidate = Path(tmp) / "source.tif"
            with urlopen(URL, timeout=90) as response:
                candidate.write_bytes(response.read(8 * 1024 * 1024 + 1))
        result = verify(candidate, receipt["verified"]["sha256"])
        if result != receipt["verified"]:
            raise ValueError(f"Raster validation differs from the receipt: {result}")
        if args.download and not ASSET.exists():
            os.replace(candidate, ASSET)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
