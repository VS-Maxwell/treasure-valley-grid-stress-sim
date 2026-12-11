"""Drape the NHDPlus mainstem using the exact exported terrain triangle heights."""
import argparse
import json
import math
from pathlib import Path
import struct
from osgeo import ogr, osr
from prepare_basin import write_mesh


def read_surface(folder):
    meta = json.loads((folder / "terrain.json").read_text())
    glb = (folder / "SnakeBasinTerrain.glb").read_bytes()
    header_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + header_len])
    offset = 28 + header_len + doc["bufferViews"][0]["byteOffset"]
    count = doc["accessors"][0]["count"]
    dx, dy = (abs(x)/1000 for x in meta["raster_pixel_m"])
    w, h = meta["cols"], meta["rows"]
    heights = {}
    for i in range(count):
        x, y, z = struct.unpack_from("<3f", glb, offset+12*i)
        heights[round(x/dx + (w-1)/2), round(z/dy + (h-1)/2)] = y

    def height(x, z):
        col, row = x/dx+(w-1)/2, z/dy+(h-1)/2
        a, b = math.floor(col), math.floor(row)
        u, v = col-a, row-b
        weights = ((a,b,1-u-v),(a+1,b,u),(a,b+1,v)) if u+v <= 1 else (
            (a+1,b,1-v),(a,b+1,1-u),(a+1,b+1,u+v-1))
        if any((i,j) not in heights for i,j,_ in weights):
            return None
        return sum(t*heights[i,j] for i,j,t in weights)
    return meta, height


def prepare(folder, source):
    meta, height = read_surface(folder)
    origin_x, origin_y = meta["center_easting_northing_m"]
    dataset = ogr.Open(str(source))
    layer = dataset.GetLayer()
    srs = layer.GetSpatialRef()
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    projected = osr.SpatialReference()
    projected.ImportFromEPSG(5070)
    transform = osr.CoordinateTransformation(srs, projected)
    points, indices, colors = [], [], bytearray()
    length_m, pieces = 0, 0
    for feature in layer:
        geom = feature.GetGeometryRef().Clone()
        if geom.GetGeometryName() != "LINESTRING":
            raise ValueError("Expected NHDPlus LineString features")
        geom.Transform(transform)
        length_m += geom.Length()
        geom = geom.Simplify(160)
        geom.Segmentize(500)
        centerline = [((x-origin_x)/1000,(origin_y-y)/1000) for x,y,*_ in geom.GetPoints()]
        previous = None
        for i,(x,z) in enumerate(centerline):
            before = centerline[max(0,i-1)]
            after = centerline[min(len(centerline)-1,i+1)]
            vx,vz = after[0]-before[0],after[1]-before[1]
            norm = math.hypot(vx,vz)
            if norm == 0:
                continue
            # 1.8 km cartographic symbol width, not a measurement of channel width.
            ox,oz = -.9*vz/norm,.9*vx/norm
            cross = [(x+ox,z+oz),(x-ox,z-oz)]
            heights = [height(s,t) for s,t in cross]
            if any(v is None for v in heights):
                previous = None
                continue
            k = len(points)
            for (s,t),y in zip(cross, heights):
                # 30 real metres of visual offset prevent overlap with a coarse triangle.
                points.append((s,y+.03,t))
                colors.extend(bytes((40,165,238,255)))
            if previous is not None:
                indices.extend((previous,k,previous+1,previous+1,k,k+1))
            else:
                pieces += 1
            previous = k
    if not indices:
        raise RuntimeError("No draped segments")
    mesh,_ = write_mesh(folder,"SnakeMainstem",points,colors,indices)
    receipt = {"length_before_simplification_m":length_m,"features":layer.GetFeatureCount(),
               "symbol_width_m":1800,"vertical_symbol_offset_m":30,"pieces":pieces,
               "triangles":len(indices)//3,"glb":mesh.name}
    (folder/"river.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("source",type=Path)
    prepare(**vars(parser.parse_args()))
