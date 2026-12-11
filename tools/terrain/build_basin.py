"""Build an Unreal Landscape using the receipted full-basin USGS 3DEP GeoTIFF."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from build_landscape import build

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "data/basin-relief/usgs-3dep-snake-basin-001deg.tif"
RECEIPT = REPO / "receipts/usgs-3dep-snake-basin-001deg-20261211.json"


def convert(source, output, expected_sha256):
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest != expected_sha256:
        raise ValueError("GeoTIFF receipt SHA-256 mismatch")
    info = json.loads(subprocess.check_output(["gdalinfo", "-json", str(source)]))
    w, h = info["size"]
    x, dx, rx, y, ry, dy = info["geoTransform"]
    if (w, h) != (940, 660) or dx <= 0 or dy >= 0 or rx or ry or 'ID["EPSG",4326]' not in info["coordinateSystem"]["wkt"]:
        raise ValueError("Expected the north-up WGS84 940 x 660 project GeoTIFF")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        binary = root / "heights.bin"
        subprocess.run(["gdal_translate", "-q", "-of", "ENVI", "-ot", "Float32",
                        str(source), str(binary)], check=True)
        # ENVI metadata declares binary order. Never assume host endian matches the export.
        if "byte order = 0" not in (root / "heights.hdr").read_text():
            raise ValueError("Expected little-endian ENVI")
        bounds = {"west": x+dx/2, "east": x+dx*(w-0.5), "north": y+dy/2, "south": y+dy*(h-0.5)}
        manifest = {
            "id": "usgs-3dep-snake-basin-001deg", "elevation_unit": "meters",
            "horizontal_datum": "WGS84", "vertical_datum": "NAVD88",
            "mesh": {"rows": h, "columns": w, "bounds_wgs84": bounds,
                     "geographic_interpolation": "regular longitude-latitude grid"},
            "binary": {"file": binary.name, "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                       "encoding": "little-endian-float32",
                       "order": "row-major-northwest-to-southeast-elevation-meters"},
        }
        m = root / "manifest.json"
        m.write_text(json.dumps(manifest))
        reg = build(m, output)
    reg.update(source_geotiff_sha256=digest, source_pixel_spacing_degrees=[dx, abs(dy)],
               scope="Overview rectangle enclosing WBD HUC4 1704, 1705 and 1706",
               vertical_reference_basis="USGS CONUS 3DEP convention; the GeoTIFF declares only a horizontal CRS")
    (output / "registration.json").write_text(json.dumps(reg, indent=2) + "\n")
    return reg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--sha256", required=True, help="GeoTIFF digest from the basin-relief receipt")
    args = parser.parse_args()
    print(json.dumps(convert(args.source, args.output, args.sha256), indent=2))
