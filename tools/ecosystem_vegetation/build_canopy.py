"""Build registered, illustrative crown geometry from ESA WorldCover and 3DEP."""
import argparse
import array
import collections
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
TILE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N42W117_Map.tif"
LAND = ROOT / "weiser-worldcover-2021.tif"
SEED = 13269000
PALETTE = [(77,88,51), (82,95,57), (85,101,65), (94,100,63), (75,90,63)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw_grid(src, size, kind, temp):
    info = json.loads(subprocess.check_output(["gdalinfo", "-json", str(src)]))
    n, west, north = size
    if (info["size"] != [n, n] or info["geoTransform"] != [west, 10, 0, north, 0, -10]
            or 'ID["EPSG",32611]' not in info["coordinateSystem"]["wkt"]):
        raise ValueError(f"Unexpected raster registration: {src.name}")
    dst = temp / (src.stem + ".bin")
    subprocess.run(["gdal_translate", "-q", "-of", "ENVI", "-ot", kind, str(src), str(dst)], check=True)
    data = dst.read_bytes()
    if kind == "Byte":
        return data
    endian = "<" if "byte order = 0" in dst.with_suffix(".hdr").read_text() else ">"
    return struct.unpack(f"{endian}{n*n}f", data)


def select(classes, dem):
    rng = random.Random(SEED)
    instances = []
    for by in range(1, 297, 3):
        for bx in range(1, 297, 3):
            x = bx + rng.randrange(3)
            y = by + rng.randrange(3)
            # Anchor well inside a connected woodland patch. No crowns over adjacent water.
            if any(classes[(y+j)*300+x+i] != 10 for j in (-1,0,1) for i in (-1,0,1)):
                continue
            # Cell centers lie on the NE–SW diagonal of the corridor triangle mesh.
            ground = (dem[y*301+x+1] + dem[(y+1)*301+x])/2 - 600
            if not math.isfinite(ground) or not -100 < ground < 1500:
                raise ValueError("Invalid 3DEP elevation")
            instances.append([x*10-1495,y*10-1495,round(ground,3),
                              round(rng.uniform(5,9),2),round(rng.uniform(9,17),2),rng.randrange(len(PALETTE))])
    return instances


def export_mesh(instances):
    pos, norms, colors = (array.array("f") for _ in range(3))
    inds = array.array("I")
    rng = random.Random(SEED)
    def linear(v):
        v=v/255
        return v/12.92 if v<=0.04045 else ((v+.055)/1.055)**2.4
    def body(x,y,z,r,h,levels,base,sides):
        start=len(pos)//3
        phase=rng.random()*math.tau
        profile=[rng.uniform(.84,1.12) for _ in range(sides)]
        for k,(height,rad) in enumerate(levels):
            for j in range(sides):
                a=phase+math.tau*j/sides
                dx,dz=math.cos(a),math.sin(a)
                radius=rad*r*profile[j]
                pos.extend((x+dx*radius,y+h*height,z+dz*radius))
                slope=(levels[max(k-1,0)][1]-levels[min(k+1,len(levels)-1)][1])*r
                up=slope/((levels[min(k+1,len(levels)-1)][0]-levels[max(k-1,0)][0])*h)
                mag=math.hypot(up,1)
                norms.extend((dx/mag,up/mag,dz/mag))
                shade=(.84+.16*height)*rng.uniform(.94,1.04)
                colors.extend(linear(max(0,min(255,v*shade))) for v in base)
                if k:
                    a0=start+(k-1)*sides+j
                    b0=start+(k-1)*sides+(j+1)%sides
                    inds.extend((a0,a0+sides,b0,b0,a0+sides,b0+sides))
    for x,z,y,r,h,idx in instances:
        body(x,y,z,.35,h,[(0,1),(.55,.7)],(74,66,49),5)
        tilt=r*.29
        body(x-tilt,y,z,r*.85,h,[(.29,.02),(.42,.65),(.61,1),(.85,.74),(.98,0)],PALETTE[idx],7)
        body(x+tilt,y,z+.15*r,.72*r,h,[(.32,0),(.45,.70),(.64,1),(.78,.70),(.88,0)],PALETTE[idx],7)
    data=bytearray()
    views=[]
    access=[]
    for arr,typ,shape,tgt in ((pos,5126,"VEC3",34962),(norms,5126,"VEC3",34962),
                              (colors,5126,"VEC3",34962),(inds,5125,"SCALAR",34963)):
        view=len(views);views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(arr)*4,target=tgt))
        count=len(arr)//(3 if shape=="VEC3" else 1)
        acc=dict(bufferView=view,componentType=typ,count=count,type=shape)
        if view==0:
            acc.update(min=[min(arr[i::3]) for i in range(3)],max=[max(arr[i::3]) for i in range(3)])
        if sys.byteorder != "little":
            arr.byteswap()
        data.extend(arr.tobytes());access.append(acc)
    gltf=dict(asset=dict(version="2.0",generator="Weiser WorldCover canopy proxy"),
              scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name="Weiser_Canopy")],
              meshes=[dict(primitives=[dict(attributes={"POSITION":0,"NORMAL":1,"COLOR_0":2},indices=3,material=0)])],
              materials=[dict(name="WorldCover canopy",pbrMetallicRoughness={"metallicFactor":0,"roughnessFactor":1})],
              buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=access)
    js=json.dumps(gltf,separators=(",",":")).encode()
    js+=b" "*(-len(js)%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(js)+len(data))+struct.pack("<I4s",len(js),b"JSON")+js
            +struct.pack("<I4s",len(data),b"BIN\0")+data),len(pos)//3,len(inds)//3


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elevation",type=Path)
    parser.add_argument("--fetch-cover",action="store_true")
    args=parser.parse_args()
    if args.fetch_cover:
        subprocess.run(["gdalwarp","-q","--config","GDAL_DISABLE_READDIR_ON_OPEN","EMPTY_DIR",
                        "--config","CPL_VSIL_CURL_ALLOWED_EXTENSIONS",".tif","-overwrite","-r","near",
                        "-of","GTiff","-co","COMPRESS=DEFLATE","-t_srs","EPSG:32611","-te","500180","4897810",
                        "503180","4900810","-tr","10","10","-dstnodata","0","/vsicurl/"+TILE,str(LAND)],check=True)
    with tempfile.TemporaryDirectory() as folder:
        classes=raw_grid(LAND,(300,500180,4900810),"Byte",Path(folder))
        dem=raw_grid(args.elevation,(301,500175,4900815),"Float32",Path(folder))
        gpkg=Path(folder)/"classes.gpkg"
        subprocess.run(["gdal_polygonize.py","-q",str(LAND),"-f","GPKG",str(gpkg),"cover","class"],check=True)
        water=ROOT/"weiser-worldcover-water-2021.geojson"
        subprocess.run(["ogr2ogr","-overwrite","-f","GeoJSON","-where","class = 80",
                        "-t_srs","EPSG:4326","-lco","RFC7946=YES","-lco","COORDINATE_PRECISION=7",
                        str(water),str(gpkg),"cover"],check=True)
    rows=select(classes,dem)
    if not rows or 0 in classes:
        raise ValueError("Land-cover source missing")
    glb,nvert,ntri=export_mesh(rows)
    (ROOT/"weiser-canopy.glb").write_bytes(glb)
    instance_file=ROOT/"weiser-canopy.json"
    instance_file.write_text(json.dumps(dict(
        columns=["east_m","south_m","ground_m_minus_600","crown_radius_m","illustrative_height_m","palette_index"],
        instances=rows),separators=(",",":"))+"\n")
    receipt=dict(tile=TILE,source="ESA WorldCover 2021 v200",source_doi="10.5281/zenodo.7254221",
                 source_license="CC BY 4.0",crop_sha256=sha(LAND),dem_sha256=sha(args.elevation),
                 utm_epsg=32611,center=[501680,4899310],elevation_offset_m=600,
                 source_pixel_class_counts=dict(sorted(collections.Counter(classes).items())),
                 placement="Each center and all eight 10 m neighbors must be WorldCover tree cover (class 10).",
                 number_of_illustrative_crowns=len(rows),vertices=nvert,triangles=ntri,seed=SEED,
                 open_water_2021_geojson_sha256=sha(water),
                 per_tree_observation=False,glb_sha256=hashlib.sha256(glb).hexdigest(),instances_sha256=sha(instance_file))
    (ROOT/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(len(rows),"illustrative crowns,",ntri,"triangles")


if __name__=="__main__":
    main()
