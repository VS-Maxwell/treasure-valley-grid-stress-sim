"""Create a true-color variant from a saved basin map and validate both worlds."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unreal as ue

root = "/Game/SnakeBasin"
base = root+"/SnakeRiverBasin"
variant = root+"/SnakeRiverBasinAerial"
destination = root+"/Imagery"
build = Path(os.environ["SNAKE_BASIN_BUILD"])
source = build/"SnakeBasinAerial.glb"
assets = ue.EditorAssetLibrary
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)


def surface():
    return next(a for a in actors.get_all_level_actors()
                if a.get_actor_label().startswith("Snake River Basin |")).static_mesh_component


def load(path):
    if not levels.load_level(path):
        raise RuntimeError("Could not load "+path)
    return surface()


def build_variant():
    if assets.does_asset_exist(variant):
        raise RuntimeError("Choose a new staging project to preserve the existing map")
    glb = source.read_bytes()
    length = struct.unpack_from("<I",glb,12)[0]
    doc = json.loads(glb[20:20+length])
    attributes = doc["meshes"][0]["primitives"][0]["attributes"]
    if not {"POSITION","COLOR_0","TEXCOORD_0"} <= set(attributes):
        raise ValueError("Expected registered terrain, elevation vertex colors and UVs")
    task = ue.AssetImportTask()
    for key,val in {"filename":str(source),"destination_path":destination+"/Source",
                    "automated":True,"replace_existing":False,"save":True}.items():
        task.set_editor_property(key,val)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    loaded = [assets.load_asset(p) for p in assets.list_assets(destination+"/Source")]
    meshes = [a for a in loaded if isinstance(a,ue.StaticMesh)]
    photos = [a for a in loaded if isinstance(a,ue.Texture2D)]
    if len(meshes)!=1 or len(photos)!=1:
        raise RuntimeError("Expected one aerial mesh and one native imagery texture")
    material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_BasinAerial",destination,ue.Material,ue.MaterialFactoryNew())
    node=ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionTextureSample)
    node.set_editor_property("texture",photos[0])
    if not ue.MaterialEditingLibrary.connect_material_property(node,"RGB",ue.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Could not connect the true-color texture")
    ue.MaterialEditingLibrary.recompile_material(material)
    if not assets.save_loaded_asset(material,False):
        raise RuntimeError("Could not save the aerial material")
    original = load(base)
    source_box = original.static_mesh.get_bounding_box()
    incoming_box = meshes[0].get_bounding_box()
    for edge in ("min","max"):
        a,b = getattr(source_box,edge),getattr(incoming_box,edge)
        if max(abs(getattr(a,t)-getattr(b,t)) for t in ("x","y","z")) > .1:
            raise RuntimeError("Aerial geometry is displaced relative to the scientific mesh")
    world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not ue.EditorLoadingAndSavingUtils.save_map(world,variant):
        raise RuntimeError("Could not create native map variant")
    target = load(variant)
    target.set_static_mesh(meshes[0])
    target.set_material(0,material)
    if not levels.save_current_level():
        raise RuntimeError("Could not save aerial world")
    print("SNAKE_AERIAL_BUILT",variant)


def verify():
    original_material = load(base).get_material(0).get_path_name()
    if not original_material.endswith("M_Elevation.M_Elevation"):
        raise RuntimeError("The elevation-map surface material changed")
    component = load(variant)
    material=component.get_material(0)
    node=ue.MaterialEditingLibrary.get_material_property_input_node(material,ue.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,ue.MaterialExpressionTextureSample):
        raise RuntimeError("Native aerial material does not sample imagery")
    texture=node.get_editor_property("texture")
    if texture is None or not texture.get_editor_property("srgb"):
        raise RuntimeError("Expected linked sRGB imagery")
    receipt={"map":variant,"original_map":base,"preserved_material":original_material,
             "imagery_material":material.get_path_name(),"texture":texture.get_path_name(),
             "texture_size":[texture.blueprint_get_size_x(),texture.blueprint_get_size_y()],
             "mesh":component.static_mesh.get_path_name(),"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
             "actors":sorted(a.get_actor_label() for a in actors.get_all_level_actors()
                             if a.get_level()==levels.get_current_level())}
    (build/"basin-aerial-verified.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print("SNAKE_AERIAL_VERIFIED",json.dumps(receipt))


if os.environ.get("SNAKE_BASIN_ACTION","verify") == "build":
    build_variant()
else:
    verify()
