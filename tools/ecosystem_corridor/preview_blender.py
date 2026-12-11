"""Import, verify and render the Weiser terrain using the Blender Python interpreter."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

base = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(base / "weiser.glb"))
obj = next(o for o in bpy.data.objects if o.type == "MESH")
assert (
    len(obj.data.vertices) == 90601
    and len(obj.data.polygons) == 180000
    and len(obj.data.uv_layers) == 1
)
mat = obj.data.materials[0]
node = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE")
assert tuple(node.image.size) == (2048, 2048) and node.image.packed_file
print(
    "IMPORT PASS:",
    obj.name,
    len(obj.data.vertices),
    len(obj.data.polygons),
    list(node.image.size),
    flush=True,
)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 2
scene.world = bpy.data.worlds.new("Sky")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.68, 0.78, 0.9, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
bpy.ops.object.light_add(type="SUN", location=(100, -500, 500))
sun = bpy.context.object
sun.rotation_euler = (0.3, -0.4, -0.2)
sun.data.energy = 2.0
bpy.ops.object.camera_add(location=(-150, -1800, 1140))
cam = bpy.context.object
cam.rotation_euler = (
    (Vector((0, -180, 38)) - cam.location).to_track_quat("-Z", "Y").to_euler()
)
cam.data.lens = 34
cam.data.clip_end = 10000
scene.camera = cam
scene.render.resolution_x = 1280
scene.render.resolution_y = 800
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"
scene.render.filepath = str(base.parent / "weiser-blender-preview.jpg")
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 93
bpy.ops.render.render(write_still=True)
