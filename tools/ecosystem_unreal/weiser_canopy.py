"""Import the WorldCover-conditioned canopy mesh into the native Weiser scene."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unreal as ue

folder = Path(os.environ["SNAKE_ECOSYSTEM_BUILD"])
source = folder/"weiser-canopy.glb"
data = source.read_bytes()
chunk_size = struct.unpack_from("<I",data,12)[0]
doc = json.loads(data[20:20+chunk_size])
if not all("COLOR_0" in part["attributes"] for mesh in doc["meshes"] for part in mesh["primitives"]):
    raise ValueError("Canopy import expects baked vertex colors on every primitive")
root = "/Game/Ecosystems/Weiser/Canopy"
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets = ue.EditorAssetLibrary
if not levels.load_level("/Game/Ecosystems/Weiser/WeiserEcosystem"):
    raise RuntimeError("Weiser base is unavailable")
label = "Weiser canopy | WorldCover-conditioned reconstruction"
if any(a.get_actor_label()==label for a in actors.get_all_level_actors()):
    raise RuntimeError("Map already has a canopy actor")
task = ue.AssetImportTask()
for name,value in {"filename":str(source),"destination_path":root+"/Source",
                   "automated":True,"replace_existing":False,"save":True}.items():
    task.set_editor_property(name,value)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
meshes = [a for p in assets.list_assets(root) if isinstance((a:=assets.load_asset(p)),ue.StaticMesh)]
if len(meshes)!=1:
    raise RuntimeError("Expected one batched canopy mesh, got "+str(meshes))
material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
    "M_WeiserCanopy",root,ue.Material,ue.MaterialFactoryNew())
node = ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionVertexColor)
if not ue.MaterialEditingLibrary.connect_material_property(node,"",ue.MaterialProperty.MP_BASE_COLOR):
    raise RuntimeError("Could not attach canopy vertex color")
material.set_editor_property("two_sided",True)
ue.MaterialEditingLibrary.recompile_material(material)
if not assets.save_loaded_asset(material,False):
    raise RuntimeError("Could not save canopy material")
actor = actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(0,0,0))
actor.set_actor_label(label)
component = actor.static_mesh_component
component.set_static_mesh(meshes[0])
for index in range(component.get_num_materials()):
    component.set_material(index,material)
component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
if not levels.save_current_level():
    raise RuntimeError("Could not save canopy layer in native map")
record = {"source_glb_sha256":hashlib.sha256(data).hexdigest(),
          "source_triangles":sum(doc["accessors"][p["indices"]]["count"]//3
                                 for m in doc["meshes"] for p in m["primitives"]),
          "actor":label,"mesh":meshes[0].get_path_name(),
          "evidence":"Reconstructed crowns conditional on observed land-cover class; individual crowns are illustrative"}
(folder/"weiser-canopy-import.json").write_text(json.dumps(record,indent=2)+"\n")
print("WEISER_CANOPY_SAVED",json.dumps(record))
