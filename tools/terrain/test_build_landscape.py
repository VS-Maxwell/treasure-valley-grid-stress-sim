import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import build_landscape as terrain


class LandscapeExport(unittest.TestCase):
    def test_real_overview_corners_and_png_pixels(self):
        with tempfile.TemporaryDirectory() as folder:
            export = Path(folder) / "pack"
            reg = terrain.build(terrain.DEFAULT_MANIFEST, export)
            w, h = reg["output_vertices_xy"]
            self.assertEqual((w, h), (442, 253))
            raw_bytes = (export / "landscape.r16").read_bytes()
            heights = struct.unpack(f"<{w*h}H", raw_bytes)
            png = (export / "landscape.png").read_bytes()
            self.assertEqual(struct.unpack_from(">2IBB", png, 16), (w, h, 16, 0))
            size = struct.unpack_from(">I", png, 33)[0]
            filtered = zlib.decompress(png[41:41 + size])
            rows = [filtered[y*(2*w+1):(y+1)*(2*w+1)] for y in range(h)]
            self.assertTrue(all(r[0] == 0 for r in rows))
            self.assertEqual(struct.unpack(f">{w*h}H", b"".join(r[1:] for r in rows)), heights)
            manifest = json.loads(terrain.DEFAULT_MANIFEST.read_text())
            path = terrain.DEFAULT_MANIFEST.parent / manifest["binary"]["file"]
            source = struct.unpack("<80601f", path.read_bytes())
            for out_index, in_index in [(0, 0), (w-1, 400), (-w, -401), (-1, -1)]:
                cm = (heights[out_index] - 32768) * reg["scale_xyz"][2] / 128 + reg["z_location_cm"]
                self.assertAlmostEqual(cm / 100, source[in_index], delta=0.125001)
            for axis, count in enumerate([w, h]):
                last = reg["northwest_vertex_xy_cm"][axis] + (count-1)*reg["scale_xyz"][axis]
                self.assertAlmostEqual(last, reg["southeast_vertex_xy_cm"][axis])
            with self.assertRaises(FileExistsError):
                terrain.build(terrain.DEFAULT_MANIFEST, export)

    def test_reject_corrupt_source(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            manifest = json.loads(terrain.DEFAULT_MANIFEST.read_text())
            source = struct.pack("<4f", 1, 2, 3, 4)
            manifest["mesh"].update(columns=2, rows=2)
            manifest["binary"].update(file="input.bin", sha256=hashlib.sha256(source).hexdigest())
            (p / "input.bin").write_bytes(source[::-1])
            (p / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                terrain.build(p / "manifest.json", p / "output")
            self.assertFalse((p / "output").exists())


if __name__ == "__main__":
    unittest.main()
