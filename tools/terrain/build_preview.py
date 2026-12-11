"""Package the verified basin shape, height field and regional inventories into one offline map."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_text())


def build(foundation, output):
    geo = ROOT / "tools/terrain/generated/snake-basin"
    reg = read(geo / "registration.json")
    heights = (geo / "landscape.r16").read_bytes()
    if hashlib.sha256(heights).hexdigest() != reg["r16_sha256"]:
        raise ValueError("Landscape checksum mismatch")
    subregions = read(foundation / "snake-subregions.geojson")["features"]
    lines = read(foundation / "snake-mainstem.geojson")["features"]
    if len(subregions) != 3 or not lines:
        raise ValueError("Missing subregions or mainstem")
    tables = ROOT / "data/tables"
    dams = read(tables / "usace-nid-snake-plain-dams-v3.json")["records"]
    plants = read(tables / "eia-hydropower-snake-plain-v1.json")["plants"]
    def point(item, label, field):
        return [round(item["longitude"], 5), round(item["latitude"], 5), item[label], item[field]]
    data = {
        "reg": reg, "height": base64.b64encode(heights).decode(),
        "regions": [f["geometry"] for f in subregions],
        "river": [f["geometry"] for f in lines],
        "dams": [point(p, "name", "nid_id") for p in dams],
        "plants": [point(p, "plant_name", "nameplate_capacity_mw") for p in plants],
    }
    template = Path(__file__).with_name("preview-template.html").read_text()
    encoded = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    output.write_text(template.replace("/* MAP_DATA */", encoded))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("foundation", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.foundation, args.output)
