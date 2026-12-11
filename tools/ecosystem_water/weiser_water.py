"""Import the optional mapped-water surface into the native Weiser level."""
import hashlib
import json
import os
from pathlib import Path
import unreal as ue

ROOT = "/Game/Ecosystems/Weiser/Water"
MAP = "/Game/Ecosystems/Weiser/WeiserEcosystem"
LABEL = "Weiser water | 2021 WorldCover permanent-water interior"
build = Path(os.environ["SNAKE_ECOSYSTEM_BUILD"])
source = build / "weiser-water.glb"
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
library = ue.EditorAssetLibrary
if not levels.load_level(MAP):
    raise RuntimeError("Weiser corridor map unavailable")
existing = [a for a in actors.get_all_level_actors() if a.get_actor_label()==LABEL]
if existing:
    raise RuntimeError("Water layer is already present")
task = ue.AssetImportTask()
for key, value in dict(filename=str(source), destination_path=ROOT+"/Source",
                       automated=True, replace_existing=False, save=True).items():
    task.set_editor_property(key,value)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
meshes = [a for p in library.list_assets(ROOT+"/Source")
          if isinstance((a:=library.load_asset(p)),ue.StaticMesh)]
if len(meshes)!=1:
    raise RuntimeError(f"Expected one mapped-water mesh, found {len(meshes)}")
material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
    "M_WeiserMappedWater", ROOT, ue.Material, ue.MaterialFactoryNew())
if material is None:
    raise RuntimeError("Unable to create water material")
material.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
material.set_editor_property("translucency_lighting_mode",
                             ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
editor = ue.MaterialEditingLibrary
color = editor.create_material_expression(material, ue.MaterialExpressionConstant3Vector)
color.set_editor_property("constant",ue.LinearColor(0.11,0.21,0.22,1))
if not editor.connect_material_property(color,"",ue.MaterialProperty.MP_BASE_COLOR):
    raise RuntimeError("Could not connect water tint")
for key, value in [(ue.MaterialProperty.MP_OPACITY,0.10),
                   (ue.MaterialProperty.MP_ROUGHNESS,0.26),
                   (ue.MaterialProperty.MP_SPECULAR,0.42)]:
    constant = editor.create_material_expression(material, ue.MaterialExpressionConstant)
    constant.set_editor_property("r",value)
    if not editor.connect_material_property(constant,"",key):
        raise RuntimeError(f"Could not connect {key}")
editor.recompile_material(material)
if not library.save_loaded_asset(material,False):
    raise RuntimeError("Could not persist water material")
actor = actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(0,0,0))
actor.set_actor_label(LABEL)
component = actor.static_mesh_component
component.set_static_mesh(meshes[0])
component.set_material(0,material)
component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
component.set_editor_property("cast_shadow",False)
if not levels.save_current_level() or not levels.load_level(MAP):
    raise RuntimeError("Water scene save or reload failed")
matched = [a for a in actors.get_all_level_actors() if a.get_actor_label()==LABEL]
if len(matched)!=1:
    raise RuntimeError("Expected one reloaded mapped-water actor")
loaded = matched[0].static_mesh_component
if loaded.static_mesh.get_path_name()!=meshes[0].get_path_name() or loaded.get_material(0)!=material:
    raise RuntimeError("Reloaded actor lost its mesh or translucent material")
receipt = {"map":MAP,"actor":LABEL,"mesh":loaded.static_mesh.get_path_name(),
           "material":material.get_path_name(),"opacity":0.10,"collision":"disabled",
           "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"reloaded":True}
(build/"weiser-water-import.json").write_text(json.dumps(receipt,indent=2)+"\n")
print("WEISER_WATER_SAVED",json.dumps(receipt))
