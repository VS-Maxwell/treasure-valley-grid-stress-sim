"""Check placement against the source class map and the shipped corridor triangle mesh."""
import json
import math
from pathlib import Path
import struct
import tempfile

from build_canopy import LAND, ROOT, raw_grid, sha


def glb(path):
    raw=path.read_bytes()
    magic,version,size,length,typ=struct.unpack_from("<4sIII4s",raw)
    if (magic,version,size,typ)!=(b"glTF",2,len(raw),b"JSON"):
        raise ValueError("Invalid GLB")
    doc=json.loads(raw[20:20+length])
    return doc,raw[28+length:]


def main():
    instances=json.loads((ROOT/"weiser-canopy.json").read_text())["instances"]
    mesh=ROOT/"weiser-canopy.glb"
    proof=json.loads((ROOT/"receipt.json").read_text())
    if sha(mesh)!=proof["glb_sha256"]:
        raise ValueError("Canopy hash mismatch")
    scene,buff=glb(mesh)
    prim=scene["meshes"][0]["primitives"][0]
    assert set(prim["attributes"])=={"POSITION","NORMAL","COLOR_0"}
    indices=scene["accessors"][prim["indices"]]
    index_offset=scene["bufferViews"][indices["bufferView"]]["byteOffset"]
    max_index=max(struct.unpack_from(f'<{indices["count"]}I',buff,index_offset))
    assert max_index < scene["accessors"][prim["attributes"]["POSITION"]]["count"]
    ground,gbuf=glb(ROOT.parent/"ecosystem_corridor/layers/weiser.glb")
    a=ground["accessors"][ground["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
    offset=ground["bufferViews"][a["bufferView"]]["byteOffset"]
    def y_at(x,y):
        return struct.unpack_from("<3f",gbuf,offset+12*(301*y+x))[1]
    with tempfile.TemporaryDirectory() as folder:
        classes=raw_grid(LAND,(300,500180,4900810),"Byte",Path(folder))
    errors=[]
    for east,south,height,radius,crown_height,palette in instances:
        x=int((east+1495)/10)
        y=int((south+1495)/10)
        assert all(classes[(y+j)*300+x+i]==10 for j in (-1,0,1) for i in (-1,0,1))
        assert 0<radius<=9 and 0<crown_height<=17 and 0<=palette<5
        actual=(y_at(x,y+1)+y_at(x+1,y))/2
        errors.append(abs(height-actual))
    assert max(errors)<0.00051
    assert len(instances)==proof["number_of_illustrative_crowns"]
    print(f"{len(instances)} woodland placements checked; maximum terrain mismatch {max(errors):.6f} m")


if __name__=="__main__":
    main()
