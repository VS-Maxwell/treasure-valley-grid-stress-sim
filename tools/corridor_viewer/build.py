"""Bundle the native corridor GLB and local WebGL viewer into an offline HTML file."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def build(mesh, canopy, water, output):
    data = mesh.read_bytes()
    if not data.startswith(b"glTF"):
        raise ValueError("Expected a binary glTF model")
    text = (HERE / "shell.html").read_text()
    values = {"__VIEWER_CODE__": (HERE / "viewer.js").read_text(),
              "__GLB_DATA__": base64.b64encode(data).decode("ascii"),
              "__GLB_HASH__": hashlib.sha256(data).hexdigest()}
    for role, path in [("CANOPY", canopy), ("WATER", water)]:
        blob = path.read_bytes()
        values[f"__{role}_DATA__"] = base64.b64encode(blob).decode("ascii")
        values[f"__{role}_HASH__"] = hashlib.sha256(blob).hexdigest()
    for key, value in values.items():
        if text.count(key) != 1:
            raise ValueError(f"Expected exactly one {key} token")
        text = text.replace(key, value)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text)
    print(json.dumps({"mesh_sha256": values["__GLB_HASH__"], "output_bytes": output.stat().st_size}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", type=Path, default=REPO / "tools/ecosystem_corridor/layers/weiser.glb")
    parser.add_argument("--canopy", type=Path, default=REPO / "tools/ecosystem_vegetation/weiser-canopy.glb")
    parser.add_argument("--water", type=Path, default=REPO / "tools/ecosystem_water/layers/weiser-water.glb")
    parser.add_argument("--output", type=Path, default=REPO / "docs/snake-unreal/preview/ecosystem/index.html")
    args = parser.parse_args()
    build(args.mesh, args.canopy, args.water, args.output)
