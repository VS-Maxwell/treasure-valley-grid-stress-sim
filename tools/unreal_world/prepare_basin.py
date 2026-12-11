"""Prepare a projected, WBD-clipped, elevation-colored glTF mesh for Unreal."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from osgeo import gdal

PALETTE = [(0, (66, 98, 88)), (500, (100, 139, 107)), (1200, (169, 165, 109)),
           (2200, (159, 131, 103)), (3300, (202, 192, 174)), (4500, (240, 238, 225))]


def color(z):
    for (low, a), (high, b) in zip(PALETTE, PALETTE[1:]):
        if z <= high:
            t = max(0, (z-low)/(high-low))
            return bytes(round(x + (y-x)*t) for x, y in zip(a, b)) + b'\xff'
    return bytes(PALETTE[-1][1]) + b'\xff'


def write_mesh(output, name, points, colors, indices):
    normals = [[0., 0., 0.] for p in points]
    for k in range(0,len(indices),3):
        ids = indices[k:k+3]
        a,b,c = (points[i] for i in ids)
        u = [b[j]-a[j] for j in range(3)]
        v = [c[j]-a[j] for j in range(3)]
        n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
        for i in ids:
            for j in range(3):
                normals[i][j] += n[j]
    def unit(n):
        length = sum(x*x for x in n)**.5
        return [x/length for x in n] if length else [0,1,0]
    bounds = [[f(p[j] for p in points) for j in range(3)] for f in (min, max)]
    blobs = [b"".join(struct.pack("<3f", *p) for p in points),
             b"".join(struct.pack("<3f", *unit(n)) for n in normals), colors,
             struct.pack("<" + "I"*len(indices), *indices)]
    offset, views = 0, []
    for blob in blobs:
        views.append({"buffer":0,"byteOffset":offset,"byteLength":len(blob)})
        offset += len(blob)
    accessors = [{"bufferView":0,"componentType":5126,"count":len(points),"type":"VEC3",
                  "min":bounds[0],"max":bounds[1]},
                 {"bufferView":1,"componentType":5126,"count":len(points),"type":"VEC3"},
                 {"bufferView":2,"componentType":5121,"count":len(points),"type":"VEC4","normalized":True},
                 {"bufferView":3,"componentType":5125,"count":len(indices),"type":"SCALAR"}]
    doc = {"asset":{"version":"2.0"},"buffers":[{"byteLength":offset}],"bufferViews":views,
           "accessors":accessors,"meshes":[{"name":name,"primitives":[{
               "attributes":{"POSITION":0,"NORMAL":1,"COLOR_0":2},"indices":3}]}],
           "nodes":[{"mesh":0,"name":name}],"scenes":[{"nodes":[0]}],"scene":0}
    header = json.dumps(doc,separators=(",",":")).encode()
    header += b" "*(-len(header)%4)
    binary = b"".join(blobs)
    output.mkdir(parents=True, exist_ok=True)
    mesh = output/(name + ".glb")
    mesh.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(header)+len(binary))
                     +struct.pack("<I4s",len(header),b"JSON")+header
                     +struct.pack("<I4s",len(binary),b"BIN\x00")+binary)
    return mesh, bounds


def generate(dem, boundary, output):
    gdal.UseExceptions()
    with open(boundary) as f:
        features = json.load(f)["features"]
    if sorted(str(f["properties"]["huc4"]) for f in features) != ["1704", "1705", "1706"]:
        raise ValueError("Expected the Upper, Middle and Lower Snake HUC4 geometries")
    raster = gdal.Warp("", str(dem), format="MEM", dstSRS="EPSG:5070",
                       cutlineDSName=str(boundary), cropToCutline=True, width=201, height=161,
                       dstNodata=-9999, resampleAlg="bilinear", outputType=gdal.GDT_Float32)
    w, h = raster.RasterXSize, raster.RasterYSize
    elevations = struct.unpack("=" + "f" * (w*h), raster.GetRasterBand(1).ReadRaster())
    x0, dx, _, y0, _, dy = raster.GetGeoTransform()
    cx, cy = x0 + w * dx / 2, y0 + h * dy / 2
    points, colors, lookup = [], bytearray(), {}
    for i, z in enumerate(elevations):
        if not -500 < z < 6000:
            continue
        row, col = divmod(i, w)
        lookup[i] = len(points)
        # glTF right/up/back. Real-world metres are uniformly reduced 1:1000.
        points.append(((x0 + (col+.5)*dx-cx)/1000, z/1000, (cy-y0-(row+.5)*dy)/1000))
        colors.extend(color(z))
    indices = []
    for r in range(h-1):
        for c in range(w-1):
            a = r*w+c
            for triangle in ((a, a+w, a+1), (a+1, a+w, a+w+1)):
                if all(i in lookup for i in triangle):
                    indices.extend(lookup[i] for i in triangle)
    if not indices:
        raise ValueError("No valid terrain triangles")
    mesh, bounds = write_mesh(output, "SnakeBasinTerrain", points, colors, indices)
    source = gdal.Open(str(dem))
    result = {"source_dimensions":[source.RasterXSize,source.RasterYSize],
              "source_geotransform":list(source.GetGeoTransform()),
              "source_crs":source.GetSpatialRef().GetAuthorityCode(None),
              "crs":"EPSG:5070","center_easting_northing_m":[cx,cy],"raster_pixel_m":[dx,dy],
              "units":"Uniform 1:1000 visualization scale; glTF metres = physical metres / 1000, one Unreal cm = 10 ground metres",
              "vertical_exaggeration":1,"rows":h,"cols":w,"valid_vertices":len(points),
              "triangles":len(indices)//3,"lowest_highest_elevation_m":[b[1]*1000 for b in bounds],
              "huc4":["1704","1705","1706"],"glb_sha256":hashlib.sha256(mesh.read_bytes()).hexdigest(),
              "source_dem_sha256":hashlib.sha256(dem.read_bytes()).hexdigest(),
              "source_boundary_sha256":hashlib.sha256(boundary.read_bytes()).hexdigest()}
    if result["source_dem_sha256"] == "5b1809b6f78fa1562630e634233b5a44b82569e53a523a13aad5f64a0f87f330":
        result["source_dem_url"] = (
            "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?"
            "bbox=-119.2125%2C40.9875%2C-109.5875%2C47.8125&size=385%2C273&bboxSR=4269&imageSR=4269"
            "&format=tiff&pixelType=F32&renderingRule=%7B%22rasterFunction%22%3A+%22None%22%7D"
            "&interpolation=RSP_BilinearInterpolation&adjustAspectRatio=false&f=image")
        result["vertical_reference"] = "No vertical transformation; presumed NAVD88 per CONUS 3DEP convention"
    (output/"terrain.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("dem","boundary","output"):
        parser.add_argument(arg,type=Path)
    generate(**vars(parser.parse_args()))
