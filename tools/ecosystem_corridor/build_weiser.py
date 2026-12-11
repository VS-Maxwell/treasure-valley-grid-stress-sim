#!/usr/bin/env python3
"""Build a georeferenced 3 km Weiser corridor GLB from USGS 3DEP and USDA NAIP."""

import argparse
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import time
from array import array
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

IMAGERY = (
    "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer"
)
ELEVATION = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer"
)
BBOX = [500180, 4897810, 503180, 4900810]
LOCK_IDS = [51092, 51122, 51210, 51212, 157688, 157901]
N = 301
TEX = 2048
Y_OFFSET = 600
fields = {
    "bboxSR": "32611",
    "imageSR": "32611",
    "interpolation": "RSP_BilinearInterpolation",
    "f": "image",
}
URLS = {
    "weiser-2021-2022.jpg": IMAGERY
    + "/exportImage?"
    + urlencode(
        {
            **fields,
            "bbox": ",".join(map(str, BBOX)),
            "size": f"{TEX},{TEX}",
            "format": "jpg",
            "bandIds": "0,1,2",
            "compressionQuality": "93",
            "mosaicRule": json.dumps(
                {"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": LOCK_IDS}
            ),
        }
    ),
    "elevation.tif": ELEVATION
    + "/exportImage?"
    + urlencode(
        {
            **fields,
            "bbox": "500175,4897805,503185,4900815",
            "size": f"{N},{N}",
            "format": "tiff",
            "pixelType": "F32",
            "renderingRule": json.dumps({"rasterFunction": "None"}),
        }
    ),
    "catalog.json": IMAGERY
    + "/query?"
    + urlencode(
        {
            "geometry": ",".join(map(str, BBOX)),
            "geometryType": "esriGeometryEnvelope",
            "inSR": "32611",
            "spatialRel": "esriSpatialRelIntersects",
            "returnGeometry": "false",
            "outFields": "*",
            "f": "json",
        }
    ),
    "elevmeta.json": ELEVATION + "?f=json",
}


def source_file(cache, name):
    path = cache / name
    if not path.exists():
        for i in range(3):
            try:
                with urlopen(URLS[name], timeout=90) as response:
                    data = response.read(12_000_001)
                if len(data) > 12_000_000:
                    raise ValueError(f"Unexpected response size for {name}")
                if name.endswith(".json"):
                    json.loads(data)
                elif name.endswith(".jpg") and not data.startswith(b"\xff\xd8"):
                    raise ValueError("Imagery service did not return a JPEG")
                elif name.endswith(".tif") and data[:2] not in {b"II", b"MM"}:
                    raise ValueError("Elevation service did not return a TIFF")
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
                    temp.write(data)
                os.replace(temp.name, path)
                break
            except (URLError, TimeoutError) as error:
                if i == 2 or (
                    isinstance(error, HTTPError)
                    and error.code not in {429, 500, 502, 503, 504}
                ):
                    raise
                time.sleep(i + 1)
    return path


def metadata(path):
    return json.loads(subprocess.check_output(["gdalinfo", "-json", str(path)]))


def mesh(path, image, height):
    if len(height) != N * N or not all(
        math.isfinite(h) and 400 < h < 1000 for h in height
    ):
        raise ValueError("Incomplete, invalid or out-of-region bare-earth heights")
    bins = bytearray()
    views = []

    def binary(data, target=None):
        while len(bins) % 4:
            bins.append(0)
        record = {"buffer": 0, "byteOffset": len(bins), "byteLength": len(data)}
        if target:
            record["target"] = target
        views.append(record)
        bins.extend(data)
        return len(views) - 1

    pos, normals, uv, indices = array("f"), array("f"), array("f"), array("I")
    for row in range(N):
        for col in range(N):
            idx = row * N + col
            pos.extend((10 * col - 1500, height[idx] - Y_OFFSET, 10 * row - 1500))
            uv.extend((col / (N - 1), row / (N - 1)))
            left, right = max(0, col - 1), min(N - 1, col + 1)
            top, bottom = max(0, row - 1), min(N - 1, row + 1)
            dx = (height[row * N + right] - height[row * N + left]) / (
                10 * (right - left)
            )
            dz = (height[bottom * N + col] - height[top * N + col]) / (
                10 * (bottom - top)
            )
            mag = math.sqrt(1 + dx * dx + dz * dz)
            normals.extend((-dx / mag, 1 / mag, -dz / mag))
            if row < N - 1 and col < N - 1:
                indices.extend((idx, idx + N, idx + 1, idx + 1, idx + N, idx + N + 1))
    for a in (pos, normals, uv, indices):
        if a.itemsize != 4:
            raise ValueError("glTF buffers require 32-bit components")
        if sys.byteorder != "little":
            a.byteswap()
        binary(a.tobytes(), 34963 if a is indices else 34962)
    image_view = binary(image)
    m = {
        "asset": {
            "version": "2.0",
            "generator": "Weiser NAIP and 3DEP mesh builder",
            "copyright": "Public-domain imagery USDA NAIP, distributed by USGS. Elevation USGS 3DEP.",
        },
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Weiser_NAIP_3DEP"}],
        "meshes": [
            {
                "name": "Weiser_NAIP_3DEP",
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                        "indices": 3,
                        "material": 0,
                    }
                ],
            }
        ],
        "materials": [
            {
                "name": "Weiser_NAIP_RGB",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0, "texCoord": 0},
                    "metallicFactor": 0,
                    "roughnessFactor": 1,
                },
            }
        ],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [
            {"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}
        ],
        "images": [{"mimeType": "image/jpeg", "bufferView": image_view}],
        "bufferViews": views,
        "buffers": [{"byteLength": len(bins)}],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": N * N,
                "type": "VEC3",
                "min": [-1500, min(height) - Y_OFFSET, -1500],
                "max": [1500, max(height) - Y_OFFSET, 1500],
            },
            {"bufferView": 1, "componentType": 5126, "count": N * N, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": N * N, "type": "VEC2"},
            {
                "bufferView": 3,
                "componentType": 5125,
                "count": len(indices),
                "type": "SCALAR",
            },
        ],
    }
    j = json.dumps(m, separators=(",", ":")).encode("utf8")
    j += b" " * (-len(j) % 4)
    bins.extend(b"\0" * (-len(bins) % 4))
    with path.open("wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(bins)))
        out.write(struct.pack("<I4s", len(j), b"JSON") + j)
        out.write(struct.pack("<I4s", len(bins), b"BIN\0") + bins)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "--source-cache",
        type=Path,
        required=True,
        help="Keep original provider bytes here",
    )
    args = parser.parse_args()
    args.source_cache.mkdir(parents=True, exist_ok=True)
    paths = {name: source_file(args.source_cache, name) for name in URLS}
    catalog = [
        f["attributes"]
        for f in json.loads(paths["catalog.json"].read_text())["features"]
    ]
    selected = {f["OBJECTID"]: f for f in catalog if f["OBJECTID"] in LOCK_IDS}
    if set(selected) != set(LOCK_IDS) or any(
        f["agency"] != "USDA" or f["Year"] not in {2021, 2022}
        for f in selected.values()
    ):
        raise ValueError("Pinned NAIP acquisition records changed")
    image = paths["weiser-2021-2022.jpg"]
    imagery = metadata(image)
    terrain = metadata(paths["elevation.tif"])
    if imagery["size"] != [TEX, TEX] or len(imagery["bands"]) != 3:
        raise ValueError("Unsupported imagery format")
    if (
        terrain["size"] != [N, N]
        or terrain["bands"][0]["type"] != "Float32"
        or terrain["geoTransform"] != [500175, 10, 0, 4900815, 0, -10]
    ):
        raise ValueError("3DEP spatial registration or data type changed")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output_dir) as stage:
        folder = Path(stage)
        temp = folder / "grid.bin"
        subprocess.run(
            [
                "gdal_translate",
                "-q",
                "-b",
                "1",
                "-of",
                "ENVI",
                str(paths["elevation.tif"]),
                str(temp),
            ],
            check=True,
        )
        height = array("f")
        height.frombytes(temp.read_bytes())
        glb = folder / "weiser.glb"
        mesh(glb, image.read_bytes(), height)
        receipt = {
            "dataset": "Weiser Snake River confluence, imagery draped over measured bare-earth terrain",
            "horizontal_crs": "EPSG:32611",
            "bounds": BBOX,
            "origin_easting_northing_m": [501680, 4899310],
            "glTF_axes_m": {
                "x": "east",
                "y": "3DEP elevation minus 600 m",
                "z": "south",
            },
            "classification": "Reconstruction from public orthophotography and bare-earth DEM",
            "surface_limitation": "Water appearance comes from aerial imagery. DEM does not measure submerged channel bathymetry. Buildings and trees appear in the photograph.",
            "vertical_exaggeration": 1,
            "grid_spacing_m": 10,
            "grid_shape": [N, N],
            "min_elevation_m": min(height),
            "max_elevation_m": max(height),
            "triangles": (N - 1) ** 2 * 2,
            "texture_pixels": [TEX, TEX],
            "texture_ground_sample_m": 3000 / TEX,
            "acquisition_dates_naip": sorted(
                {
                    datetime.fromtimestamp(f["acquisition_date"] / 1000, tz=UTC)
                    .date()
                    .isoformat()
                    for f in selected.values()
                }
            ),
            "naip_source_tiles": [
                {
                    k: f[k]
                    for k in (
                        "Name",
                        "OBJECTID",
                        "State",
                        "Year",
                        "agency",
                        "resolution_value",
                        "resolution_units",
                    )
                }
                for f in selected.values()
            ],
            "dem_service_description": json.loads(paths["elevmeta.json"].read_text())[
                "serviceDescription"
            ],
            "data_rights": {
                "imagery": IMAGERY,
                "elevation": "https://www.usgs.gov/3d-elevation-program/about-3dep-products-services",
            },
            "source": {
                k: {
                    "url": URLS[k],
                    "sha256": hashlib.sha256(v.read_bytes()).hexdigest(),
                }
                for k, v in paths.items()
            },
            "glb_sha256": hashlib.sha256(glb.read_bytes()).hexdigest(),
        }
        (folder / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        glb.replace(args.output_dir / glb.name)
        (folder / "receipt.json").replace(args.output_dir / "receipt.json")
    print(f"{args.output_dir / 'weiser.glb'} ({receipt['triangles']} triangles)")


if __name__ == "__main__":
    main()
