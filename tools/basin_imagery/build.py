#!/usr/bin/env python3
"""Register USDA NAIP RGB over the existing EPSG:5070 Snake basin terrain."""

import argparse
import hashlib
import json
import os
import struct
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from osgeo import gdal

SERVICE = (
    "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer"
)
ROOT = Path(__file__).resolve().parents[2]
SIZE = 3072


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch(cache, name, url, query=None):
    path = cache / name
    if path.exists():
        return path
    for i in range(3):
        try:
            with urlopen(url, data=query, timeout=100) as r:
                body = r.read(60_000_001)
            if len(body) > 60_000_000:
                raise ValueError("Unexpectedly large source response")
            if name.endswith(".tif") and body[:2] not in {b"II", b"MM"}:
                raise ValueError("Missing source TIFF")
            if name.endswith(".json") and "features" not in json.loads(body):
                raise ValueError("Missing catalog features")
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as fp:
                fp.write(body)
            os.replace(fp.name, path)
            return path
        except (URLError, TimeoutError) as exc:
            if i == 2 or (
                isinstance(exc, HTTPError) and exc.code not in {429, 500, 502, 503, 504}
            ):
                raise
            time.sleep(i + 1)


def add_texture(mesh, output, image, center, bounds, drop_colors):
    data = mesh.read_bytes()
    magic, version, length, jlen, tag = struct.unpack_from("<4sIII4s", data)
    if (magic, version, length, tag) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Expected an intact glTF 2 GLB")
    doc = json.loads(data[20 : 20 + jlen])
    binlen, tag = struct.unpack_from("<I4s", data, 20 + jlen)
    if tag != b"BIN\0" or doc["buffers"][0]["byteLength"] > binlen:
        raise ValueError("Missing GLB buffer")
    bins = bytearray(data[28 + jlen : 28 + jlen + doc["buffers"][0]["byteLength"]])
    primitive = doc["meshes"][0]["primitives"][0]
    pos = doc["accessors"][primitive["attributes"]["POSITION"]]
    view = doc["bufferViews"][pos["bufferView"]]
    if (
        pos["componentType"] != 5126
        or pos["type"] != "VEC3"
        or view.get("byteStride", 12) != 12
    ):
        raise ValueError("Unexpected input mesh packing")
    xyz = (
        np.frombuffer(
            bins,
            dtype="<f4",
            count=pos["count"] * 3,
            offset=view.get("byteOffset", 0) + pos.get("byteOffset", 0),
        )
        .reshape((-1, 3))
        .copy()
    )
    west, south, east, north = bounds
    u = (center[0] + xyz[:, 0].astype(float) * 1000 - west) / (east - west)
    v = (north - center[1] + xyz[:, 2].astype(float) * 1000) / (north - south)
    uv = np.stack([u, v], axis=1).astype("<f4")
    if np.min(uv) < 0 or np.max(uv) > 1:
        raise ValueError("A terrain vertex projects outside the texture")

    def append(raw, target=None):
        bins.extend(b"\0" * (-len(bins) % 4))
        view = {"buffer": 0, "byteOffset": len(bins), "byteLength": len(raw)}
        if target:
            view["target"] = target
        doc["bufferViews"].append(view)
        bins.extend(raw)
        return len(doc["bufferViews"]) - 1

    doc["accessors"].append(
        {
            "bufferView": append(uv.tobytes(), 34962),
            "componentType": 5126,
            "count": len(uv),
            "type": "VEC2",
        }
    )
    primitive["attributes"]["TEXCOORD_0"] = len(doc["accessors"]) - 1
    if drop_colors:
        primitive["attributes"].pop("COLOR_0", None)
    doc["images"] = [
        {
            "bufferView": append(image.read_bytes()),
            "mimeType": "image/jpeg",
            "name": "SnakeBasinNAIP",
        }
    ]
    doc["samplers"] = [
        {"wrapS": 33071, "wrapT": 33071, "magFilter": 9729, "minFilter": 9987}
    ]
    doc["textures"] = [{"source": 0, "sampler": 0, "name": "SnakeBasinNAIP"}]
    doc["materials"] = [
        {
            "name": "M_BasinAerial",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0,
                "roughnessFactor": 1,
            },
        }
    ]
    doc["meshes"][0]["name"] = "SnakeBasinAerial"
    doc["nodes"][0]["name"] = "SnakeBasinAerial"
    primitive["material"] = 0
    doc["buffers"][0]["byteLength"] = len(bins)
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    bins.extend(b"\0" * (-len(bins) % 4))
    output.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(bins), len(j), b"JSON")
        + j
        + struct.pack("<I4s", len(bins), b"BIN\0")
        + bins
    )
    return pos["count"]


def run(args):
    gdal.UseExceptions()
    info = json.loads(args.registration.read_text())
    if sha(args.terrain) != info["glb_sha256"] or info["crs"] != "EPSG:5070":
        raise ValueError("Terrain does not match the projected mesh registration")
    cx, cy = info["center_easting_northing_m"]
    width = info["cols"] * info["raster_pixel_m"][0]
    height = -info["rows"] * info["raster_pixel_m"][1]
    bounds = [
        cx - width / 2 - 500,
        cy - height / 2 - 500,
        cx + width / 2 + 500,
        cy + height / 2 + 500,
    ]
    params = {
        "bbox": ",".join(map(str, bounds)),
        "bboxSR": 5070,
        "imageSR": 5070,
        "adjustAspectRatio": "false",
        "size": f"{SIZE},{SIZE}",
        "bandIds": "0,1,2",
        "format": "tiff",
        "f": "image",
        "interpolation": "RSP_BilinearInterpolation",
        "compression": "LZ77",
    }
    url = SERVICE + "/exportImage?" + urlencode(params)
    args.cache.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    provider = fetch(args.cache, "padded-overview.tif", url)
    raster = gdal.Open(str(provider))
    gt = raster.GetGeoTransform()
    if (
        raster.RasterXSize != SIZE
        or raster.RasterYSize != SIZE
        or raster.RasterCount != 3
        or raster.GetSpatialRef().GetAuthorityCode(None) != "5070"
        or not np.allclose(
            [gt[0], gt[3], gt[0] + SIZE * gt[1], gt[3] + SIZE * gt[5]],
            [bounds[0], bounds[3], bounds[2], bounds[1]],
            rtol=0,
            atol=0.01,
        )
    ):
        raise ValueError("Source texture registration changed")
    boundary = ROOT / "tools/basin/layers/snake-basin.geojson"
    shape = json.loads(boundary.read_text())["features"][0]["geometry"]
    rings = [ring[::-1] for ring in shape["coordinates"]]
    geometry = json.dumps(
        {"rings": rings, "spatialReference": {"wkid": 4326}}, separators=(",", ":")
    )
    body = urlencode(
        {
            "where": "Category = 1",
            "geometry": geometry,
            "geometryType": "esriGeometryPolygon",
            "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
            "groupByFieldsForStatistics": "State,Year",
            "outStatistics": json.dumps(
                [
                    {
                        "statisticType": "count",
                        "onStatisticField": "OBJECTID",
                        "outStatisticFieldName": "count_items",
                    }
                ]
            ),
            "returnGeometry": "false",
            "f": "json",
        }
    ).encode()
    catalog = fetch(args.cache, "exact-catalog.json", SERVICE + "/query", body)
    years = [f["attributes"] for f in json.loads(catalog.read_bytes())["features"]]
    if not years:
        raise ValueError("Missing aerial acquisition years")
    hucs = ROOT / "tools/basin/layers/snake-subregions.geojson"
    vector = gdal.VectorTranslate("", str(hucs), format="Memory", dstSRS="EPSG:5070")
    mask = gdal.GetDriverByName("MEM").Create("", SIZE, SIZE, 1, gdal.GDT_UInt16)
    mask.SetGeoTransform(gt)
    mask.SetProjection(raster.GetProjection())
    gdal.RasterizeLayer(mask, [1], vector.GetLayer(), options=["ATTRIBUTE=huc4"])
    regions = mask.ReadAsArray()
    if set(np.unique(regions)) != {0, 1704, 1705, 1706}:
        raise ValueError("HUC4 mask incomplete")
    aprons = gdal.VectorTranslate(
        "", str(boundary), format="Memory", dstSRS="EPSG:5070"
    )
    with tempfile.TemporaryDirectory(dir=args.output) as work:
        stage = Path(work)
        rgb = raster.ReadAsArray()
        signal = (rgb.max(axis=0) > 0) & (rgb.min(axis=0) < 255)
        stats = {}
        for code in (1704, 1705, 1706):
            inside = regions == code
            valid = signal & inside
            stats[str(code)] = {
                "mask_pixels": int(inside.sum()),
                "non_fill_rgb": int(valid.sum()),
                "black_or_white_fill_candidates": int((inside & ~signal).sum()),
            }
            if valid.sum() / inside.sum() < 0.99:
                raise ValueError(f"Substantial source fill in HUC4 {code}")
        # Use the dissolved outline for the released raster so simplified subregion seams cannot leave a crack.
        dissolved_mask = gdal.GetDriverByName("MEM").Create(
            "", SIZE, SIZE, 1, gdal.GDT_Byte
        )
        dissolved_mask.SetGeoTransform(gt)
        dissolved_mask.SetProjection(raster.GetProjection())
        gdal.RasterizeLayer(dissolved_mask, [1], aprons.GetLayer(), burn_values=[255])
        inside = dissolved_mask.ReadAsArray() != 0
        clip = np.where(inside & signal, 255, 0).astype(np.uint8)
        tif = stage / "SnakeBasinNAIP.tif"
        gdal.SetConfigOption("GDAL_TIFF_INTERNAL_MASK", "YES")
        out = gdal.GetDriverByName("GTiff").Create(
            str(tif),
            SIZE,
            SIZE,
            3,
            gdal.GDT_Byte,
            ["COMPRESS=JPEG", "JPEG_QUALITY=90", "PHOTOMETRIC=YCBCR", "TILED=YES"],
        )
        out.SetGeoTransform(gt)
        out.SetProjection(raster.GetProjection())
        for i in range(3):
            band = out.GetRasterBand(i + 1)
            band.SetColorInterpretation(
                [gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand][i]
            )
            band.WriteArray(np.where(inside, rgb[i], 0))
        out.CreateMaskBand(gdal.GMF_PER_DATASET)
        out.GetRasterBand(1).GetMaskBand().WriteArray(clip)
        out = None
        # Clip texture on actual basin geometry in-engine. Preserve a collar for edge filtering and opaque rendering.
        jpeg = stage / "rgb.jpg"
        gdal.Translate(str(jpeg), raster, format="JPEG", creationOptions=["QUALITY=90"])
        mesh = stage / "SnakeBasinAerial.glb"
        count = add_texture(
            args.terrain, mesh, jpeg, (cx, cy), bounds, args.standard_gltf
        )
        xmin, xmax, ymin, ymax = aprons.GetLayer().GetExtent()
        if not (
            bounds[0] <= xmin <= xmax <= bounds[2]
            and bounds[1] <= ymin <= ymax <= bounds[3]
        ):
            raise ValueError("Texture misses part of the WBD boundary")
        receipt = {
            "provider": "USDA National Agriculture Imagery Program via USGS The National Map",
            "source_service": SERVICE,
            "data_rights": "USGS service identifies NAIP source orthoimagery as public domain",
            "source_api": url,
            "source_sha256": sha(provider),
            "catalog_query": SERVICE + "/query",
            "catalog_geometry": "WBD dissolved polygon in EPSG:4326",
            "catalog_query_body_sha256": hashlib.sha256(body).hexdigest(),
            "catalog_sha256": sha(catalog),
            "catalog_state_years": years,
            "time_support": "Acquisition years summarize source tile footprints intersecting the basin. Overview pixels are resampled mosaics with variable acquisition dates.",
            "crs": "EPSG:5070",
            "size": [SIZE, SIZE],
            "bounds_m": bounds,
            "pixel_size_m": [gt[1], -gt[5]],
            "huc_coverage": stats,
            "dissolved_mask_pixels": int(inside.sum()),
            "dissolved_black_or_white_fill_candidates": int((inside & ~signal).sum()),
            "color_support": "undated true-color overview; pure-black or pure-white candidates masked from GeoTIFF; no cloud classifier; exterior collar only in GLB texture to prevent dark edge fringes",
            "geometry": "Original basin terrain triangle positions, indices and normals. Uniform 1:1000 scale; map UVs calculated directly from projected coordinates.",
            "terrain_sha256": sha(args.terrain),
            "wbd_sha256": sha(boundary),
            "vertices": count,
            "native_vertex_colors_preserved": not args.standard_gltf,
            "outputs_sha256": {p.name: sha(p) for p in (mesh, tif)},
        }
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        for p in (mesh, tif, stage / "receipt.json"):
            p.replace(args.output / p.name)
    print(json.dumps(stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terrain", required=True, type=Path)
    parser.add_argument(
        "--registration",
        type=Path,
        default=ROOT / "docs/snake-unreal/world/terrain.json",
    )
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--standard-gltf",
        action="store_true",
        help="Unbind original COLOR_0 to show pure aerial in a generic glTF PBR viewer",
    )
    run(parser.parse_args())
