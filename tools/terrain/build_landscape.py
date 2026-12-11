"""Convert a receipted NW-first regular geographic elevation grid into Unreal R16."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zlib
import tempfile

DEFAULT_MANIFEST = (Path(__file__).resolve().parents[2] / "app/public/data" /
                    "usgs-3dep-snake-plain-terrain-manifest-v4.json")
RADIUS_M = 6371008.8
STANDARD_PARALLEL = 44
ORIGIN = (-115, 44)
QUADS = 63


def little_endian_array(data, typecode):
    values = array(typecode)
    values.frombytes(data)
    if sys.byteorder != "little":
        values.byteswap()
    return values


def projected_xy_cm(lon, lat):
    """Local Unreal flat-map axes: +X east, +Y south. Fixed across all manifests."""
    x = math.radians(lon - ORIGIN[0]) * math.cos(math.radians(STANDARD_PARALLEL))
    y = math.radians(ORIGIN[1] - lat)
    return [x * RADIUS_M * 100, y * RADIUS_M * 100]


def grayscale_png(encoded, width, height):
    """16-bit PNG embeds rectangular dimensions for the Unreal import dialog."""
    pixels = little_endian_array(encoded, "H")
    if sys.byteorder == "little":
        pixels.byteswap()
    rows = pixels.tobytes()
    stride = 2 * width
    filtered = b"".join(b"\0" + rows[i:i + stride] for i in range(0, len(rows), stride))

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload)))

    header = struct.pack(">2I5B", width, height, 16, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(filtered)) + chunk(b"IEND", b""))


def build(manifest_path, out):
    manifest = json.loads(manifest_path.read_text())
    mesh, binary = manifest["mesh"], manifest["binary"]
    if (manifest["elevation_unit"] != "meters" or
        manifest["vertical_datum"] != "NAVD88" or
        manifest["horizontal_datum"] not in ("NAD83", "WGS84") or
        mesh["geographic_interpolation"] != "regular longitude-latitude grid" or
        binary["encoding"] != "little-endian-float32" or
        binary["order"] != "row-major-northwest-to-southeast-elevation-meters"):
        raise ValueError("Requires NAD83 or WGS84 longitude/latitude, NAVD88 meters, a uniform NW-first geographic Float32 grid")
    bounds = mesh["bounds_wgs84"]
    west, east, north, south = [bounds[key] for key in ("west", "east", "north", "south")]
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Invalid geographic extent")
    cols, rows = mesh["columns"], mesh["rows"]
    data = (manifest_path.parent / binary["file"]).read_bytes()
    if min(cols, rows) < 2 or len(data) != rows * cols * 4:
        raise ValueError("Float32 data shape mismatch")
    if hashlib.sha256(data).hexdigest() != binary["sha256"]:
        raise ValueError("Terrain SHA-256 mismatch")
    samples = little_endian_array(data, "f")
    if any(not math.isfinite(h) or h < -500 or h > 9000 for h in samples):
        raise ValueError("Invalid elevation or no-data value; supply a complete rectangular tile")

    components_x = math.ceil((cols - 1) / QUADS)
    components_y = math.ceil((rows - 1) / QUADS)
    if components_x * components_y > 1024:
        raise ValueError("Split the source into tiles with shared edge samples first")
    width, height = components_x * QUADS + 1, components_y * QUADS + 1
    # A fixed offset and quantum preserve common-edge heights across independently built tiles.
    datum_offset_m, quantum_m = 3000, 0.25
    raw = array("H")
    for y in range(height):
        sy = y * (rows - 1) / (height - 1)
        iy = min(int(sy), rows - 2)
        fy = sy - iy
        for x in range(width):
            sx = x * (cols - 1) / (width - 1)
            ix = min(int(sx), cols - 2)
            fx = sx - ix
            i = iy * cols + ix
            top = samples[i] * (1 - fx) + samples[i + 1] * fx
            bottom = samples[i + cols] * (1 - fx) + samples[i + cols + 1] * fx
            elevation = top * (1 - fy) + bottom * fy
            raw.append(round((elevation - datum_offset_m) / quantum_m) + 32768)
    if sys.byteorder != "little":
        raw.byteswap()
    encoded = raw.tobytes()
    northwest = projected_xy_cm(west, north)
    southeast = projected_xy_cm(east, south)
    registration = {
        "source_id": manifest["id"], "source_sha256": binary["sha256"],
        "r16_sha256": hashlib.sha256(encoded).hexdigest(),
        "scope": "Source rectangle only; basin coverage unverified",
        "bounds_degrees": bounds, "input_vertices_xy": [cols, rows],
        "output_vertices_xy": [width, height], "components_xy": [components_x, components_y],
        "quads_per_section": QUADS, "sections_per_component": 1,
        "projection": "+proj=eqc +lat_ts=44 +lat_0=44 +lon_0=-115 +R=6371008.8 +units=m",
        "source_horizontal_datum": manifest["horizontal_datum"],
        "vertical_datum": manifest["vertical_datum"],
        "unreal_axes": ["east", "south", "up"],
        "northwest_vertex_xy_cm": northwest, "southeast_vertex_xy_cm": southeast,
        "scale_xyz": [(southeast[0] - northwest[0]) / (width - 1),
                      (southeast[1] - northwest[1]) / (height - 1), quantum_m * 100 * 128],
        "z_location_cm": datum_offset_m * 100, "height_quantum_m": quantum_m,
        "heightmap": "landscape.png", "raw_heightmap": "landscape.r16", "endianness": "little", "row_zero": "north",
        "source_min_max_m": [min(samples), max(samples)],
    }
    # Publish a complete new export. Refuse to replace a previous export.
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "export"
        stage.mkdir()
        (stage / "landscape.r16").write_bytes(encoded)
        (stage / "landscape.png").write_bytes(grayscale_png(encoded, width, height))
        (stage / "registration.json").write_text(json.dumps(registration, indent=2) + "\n")
        stage.rename(out)
    return registration


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New export directory")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    print(json.dumps(build(args.manifest, args.output), indent=2))
