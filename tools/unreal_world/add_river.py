"""Add a separate, toggleable mainstem symbol to an existing basin map."""
import os
from pathlib import Path
import unreal as ue

root = "/Game/SnakeBasin"
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets = ue.EditorAssetLibrary
if not levels.load_level(root + "/SnakeRiverBasin"):
    raise RuntimeError("Cannot open terrain base")
label = "Snake River mainstem | NHDPlus centerline"
if any(a.get_actor_label() == label for a in actors.get_all_level_actors()):
    raise RuntimeError("River is already present in this map")
task = ue.AssetImportTask()
path = Path(os.environ["SNAKE_BASIN_BUILD"])/"SnakeMainstem.glb"
for key,value in {"filename":str(path), "destination_path":root+"/Hydrography",
                  "automated":True,"save":True,"replace_existing":False}.items():
    task.set_editor_property(key,value)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
meshes = [a for a in assets.list_assets(root+"/Hydrography") if isinstance(assets.load_asset(a),ue.StaticMesh)]
if len(meshes) != 1:
    raise RuntimeError("Expected a single mainstem static mesh")
material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
    "M_Mainstem",root+"/Hydrography",ue.Material,ue.MaterialFactoryNew())
material.set_editor_property("shading_model",ue.MaterialShadingModel.MSM_UNLIT)
material.set_editor_property("two_sided", True)
expr = ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionVertexColor)
if not ue.MaterialEditingLibrary.connect_material_property(expr,"",ue.MaterialProperty.MP_EMISSIVE_COLOR):
    raise RuntimeError("Cannot connect mainstem vertex colors")
ue.MaterialEditingLibrary.recompile_material(material)
if not assets.save_loaded_asset(material,False):
    raise RuntimeError("Could not save river material")
water = actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(0,0,0))
water.set_actor_label(label)
water.static_mesh_component.set_static_mesh(assets.load_asset(meshes[0]))
water.static_mesh_component.set_material(0,material)
water.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
camera = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == "Basin overview camera")
camera.set_editor_property("auto_activate_for_player",ue.AutoReceiveInput.PLAYER0)
ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
    camera.get_actor_location(), camera.get_actor_rotation())
if not levels.save_current_level():
    raise RuntimeError("Could not save mainstem overlay")
print("SNAKE_MAINSTEM_SAVED")
