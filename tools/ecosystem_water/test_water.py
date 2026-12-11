"""Validate released geometry against land cover and the registered ground mesh."""
import json
from pathlib import Path
import struct
import unittest

from build_water import BASE, MASK, read_mask, read_terrain


class WaterGeometry(unittest.TestCase):
    def test_all_triangles_on_mapped_permanent_water(self):
        data = (Path(__file__).parent/"layers/weiser-water.glb").read_bytes()
        n = struct.unpack_from("<I",data,12)[0]
        doc = json.loads(data[20:20+n])
        self.assertEqual(doc["materials"][0]["alphaMode"],"BLEND")
        self.assertLessEqual(doc["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"][3],0.1)
        buf = memoryview(data)[28+n:]
        def read(view,fmt):
            v = doc["bufferViews"][view]
            s = v["byteOffset"]
            return list(struct.iter_unpack(fmt,buf[s:s+v["byteLength"]]))
        positions = read(0,"<3f")
        ids = [item[0] for item in read(2,"<I")]
        ground,_,_,_ = read_terrain(BASE)
        classes = read_mask(MASK)
        counts = {}
        for x,y,z in positions:
            c,r = round((x+1500)/10),round((z+1500)/10)
            gx,gy,gz = ground[r*301+c]
            self.assertEqual((x,z),(gx,gz))
            self.assertAlmostEqual(y-gy,0.15,delta=0.00001)
        for a,b,c in zip(ids[::3],ids[1::3],ids[2::3]):
            triangle = [positions[i] for i in (a,b,c)]
            col = int((sum(p[0] for p in triangle)/3+1500)//10)
            row = int((sum(p[2] for p in triangle)/3+1500)//10)
            for y in range(max(0,row-1),min(300,row+2)):
                for x in range(max(0,col-1),min(300,col+2)):
                    self.assertEqual(classes[y*300+x],80)
            key = (col,row)
            counts[key] = counts.get(key,0)+1
        self.assertEqual(len(counts),4742)
        self.assertEqual(set(counts.values()),{2})


if __name__=="__main__":
    unittest.main()
