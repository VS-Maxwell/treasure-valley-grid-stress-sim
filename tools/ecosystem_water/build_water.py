"""Build a low-opacity visual water layer over the permanent-water class at Weiser."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MASK = ROOT / "ecosystem_vegetation/weiser-worldcover-2021.tif"
BASE = ROOT / "ecosystem_corridor/layers/weiser.glb"
LIFT = 0.15  # m of graphical separation, never interpreted as stage


def read_terrain(path):
    data = path.read_bytes()
    magic, version, total, n, kind = struct.unpack_from("<4sIII4s", data)
    if (magic, version, total, kind) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Invalid terrain GLB")
    doc = json.loads(data[20:20+n])
    payload = memoryview(data)[28+n:]
    part = doc["meshes"][0]["primitives"][0]
    def values(accessor, fmt, expected_count):
        a = doc["accessors"][accessor]
        v = doc["bufferViews"][a["bufferView"]]
        if a["count"] != expected_count or a.get("byteOffset", 0) or "byteStride" in v:
            raise ValueError("Unexpected source terrain layout")
        start = v.get("byteOffset", 0)
        return list(struct.iter_unpack(fmt, payload[start:start+v["byteLength"]]))
    coords = values(part["attributes"]["POSITION"], "<3f", 301**2)
    normals = values(part["attributes"]["NORMAL"], "<3f", 301**2)
    indices = values(part["indices"], "<I", 300**2*6)
    return coords, normals, indices, hashlib.sha256(data).hexdigest()


def read_mask(path):
    info = json.loads(subprocess.check_output(["gdalinfo", "-json", str(path)]))
    if (info["size"] != [300, 300] or info["geoTransform"] != [500180, 10, 0, 4900810, 0, -10]
            or 'ID["EPSG",32611]' not in info["coordinateSystem"]["wkt"]):
        raise ValueError("Expected the 10 m UTM 11N Weiser WorldCover window")
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)/"cover.bin"
        subprocess.run(["gdal_translate", "-q", "-of", "ENVI", "-ot", "Byte", str(path), str(out)], check=True)
        return out.read_bytes()


def build(mask_path, base_path, output):
    classes = read_mask(mask_path)
    coords, normals, indices, base_digest = read_terrain(base_path)
    wet = {i for i, cls in enumerate(classes) if cls == 80}
    if not 0 < len(wet) < len(classes):
        raise ValueError("Unexpected water classification")
    # Exclude shoreline cells adjoining land to limit mismatches between acquisition years.
    interior = [i for i in sorted(wet)
                if all(y*300+x in wet for y in range(max(0,i//300-1),min(300,i//300+2))
                       for x in range(max(0,i%300-1),min(300,i%300+2)))]
    lookup, pos, norm, faces = {}, [], [], []
    for i in interior:
        row, col = divmod(i, 300)
        k = row*301+col
        expected = (k, k+301, k+1, k+1, k+301, k+302)
        if [v[0] for v in indices[6*i:6*i+6]] != list(expected):
            raise ValueError("Terrain topology changed")
        for source_id in expected:
            if source_id not in lookup:
                r, c = divmod(source_id, 301)
                x, y, z = coords[source_id]
                if (x,z) != (c*10-1500,r*10-1500):
                    raise ValueError("Source terrain coordinates differ from land cover")
                lookup[source_id] = len(pos)
                pos.append((x, y+LIFT, z))
                norm.append(normals[source_id])
            faces.append(lookup[source_id])
    if not pos:
        raise ValueError("No interior water cells")
    blocks = [b"".join(struct.pack("<3f", *p) for p in pos),
              b"".join(struct.pack("<3f", *v) for v in norm),
              struct.pack(f"<{len(faces)}I", *faces)]
    buf = b"".join(blocks)
    bounds = list(zip(*pos))
    record = {"name":"Weiser_WorldCover_permanent_water","pbrMetallicRoughness":{
        "baseColorFactor":[0.11,0.21,0.22,0.10],"metallicFactor":0.0,"roughnessFactor":0.26},
        "alphaMode":"BLEND","doubleSided":False}
    doc = {"asset":{"version":"2.0","copyright":"ESA WorldCover 2021; modified Copernicus Sentinel data; USGS 3DEP"},
           "scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
           "meshes":[{"name":"Weiser_PermanentWater","primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]}],
           "materials":[record],"buffers":[{"byteLength":len(buf)}],
           "bufferViews":[{"buffer":0,"byteOffset":sum(map(len,blocks[:i])),"byteLength":len(b),
                           "target":34962 if i<2 else 34963} for i,b in enumerate(blocks)],
           "accessors":[{"bufferView":0,"componentType":5126,"count":len(pos),"type":"VEC3",
                         "min":[min(a) for a in bounds],"max":[max(a) for a in bounds]},
                        {"bufferView":1,"componentType":5126,"count":len(pos),"type":"VEC3"},
                        {"bufferView":2,"componentType":5125,"count":len(faces),"type":"SCALAR"}]}
    header = json.dumps(doc,separators=(",",":")).encode()
    header += b" "*(-len(header)%4)
    glb = (struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(buf),len(header),b"JSON")+header+
           struct.pack("<I4s",len(buf),b"BIN\0")+buf)
    output.mkdir(parents=True, exist_ok=True)
    development = {"landcover":"ESA WorldCover 2021 v200 class 80 (permanent water bodies), CC BY 4.0",
                   "worldcover_sha256":hashlib.sha256(mask_path.read_bytes()).hexdigest(),
                   "terrain_glb_sha256":base_digest,"glb_sha256":hashlib.sha256(glb).hexdigest(),
                   "mapped_water_cells":len(wet),"rendered_interior_cells":len(interior),
                   "rendered_area_m2":len(interior)*100,"shoreline_cells_excluded":len(wet)-len(interior),
                   "cell_size_m":10,"triangles":len(faces)//3,"vertices":len(pos),"overlay_separation_m":LIFT,
                   "height":"Underlying triangulated 3DEP terrain plus display offset; no modeled stage.",
                   "appearance":"10% alpha, static PBR specular highlight. No velocity, direction or flood extent inferred."}
    (output/"weiser-water.glb").write_bytes(glb)
    (output/"receipt.json").write_text(json.dumps(development,indent=2)+"\n")
    return development


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mask",type=Path,default=MASK)
    p.add_argument("--terrain",type=Path,default=BASE)
    p.add_argument("--output",type=Path,default=Path(__file__).parent/"layers")
    a=p.parse_args()
    print(json.dumps(build(a.mask,a.terrain,a.output),indent=2))
