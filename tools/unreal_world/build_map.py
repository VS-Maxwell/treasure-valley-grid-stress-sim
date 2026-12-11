"""Run with UnrealEditor-Cmd Basin.uproject -run=pythonscript -script=..."""
import json
import os
from pathlib import Path
import unreal as ue

ROOT = "/Game/SnakeBasin"
MAP = ROOT + "/SnakeRiverBasin"
work = Path(os.environ["SNAKE_BASIN_BUILD"])
assets = ue.EditorAssetLibrary
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
if assets.does_asset_exist(MAP):
    raise RuntimeError("Choose a clean output project to preserve the existing map")
import_task = ue.AssetImportTask()
for key, value in {"filename":str(work / "SnakeBasinTerrain.glb"), "destination_path":ROOT,
                   "automated":True, "replace_existing":False, "save":True}.items():
    import_task.set_editor_property(key,value)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([import_task])
meshes = [a for a in assets.list_assets(ROOT) if isinstance(assets.load_asset(a),ue.StaticMesh)]
if len(meshes) != 1:
    raise RuntimeError("Expected one imported terrain mesh, found " + str(meshes))
mesh = assets.load_asset(meshes[0])
if not levels.new_level(MAP):
    raise RuntimeError("Cannot create basin map")
def spawn(kind, label, location=(0,0,0), rotation=None):
    actor = actors.spawn_actor_from_class(kind,ue.Vector(*location),rotation or ue.Rotator())
    actor.set_actor_label(label)
    return actor
terrain = spawn(ue.StaticMeshActor,"Snake River Basin | USGS elevation and WBD boundary")
terrain.static_mesh_component.set_static_mesh(mesh)
# Use actual vertex elevation colors without relying on importer material defaults.
material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
    "M_Elevation", ROOT, ue.Material, ue.MaterialFactoryNew())
expr = ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionVertexColor)
if not ue.MaterialEditingLibrary.connect_material_property(expr,"",ue.MaterialProperty.MP_BASE_COLOR):
    raise RuntimeError("Cannot connect elevation vertex colors")
ue.MaterialEditingLibrary.recompile_material(material)
if not assets.save_loaded_asset(material,False):
    raise RuntimeError("Cannot save elevation material")
terrain.static_mesh_component.set_material(0,material)
camera = spawn(ue.CameraActor,"Basin overview camera",(0,0,80000),
               ue.Rotator(pitch=-90,yaw=0,roll=0))
camera.camera_component.set_editor_property("projection_mode",ue.CameraProjectionMode.ORTHOGRAPHIC)
camera.camera_component.set_editor_property("ortho_width",145000.0)
sun = spawn(ue.DirectionalLight,"Basin daylight",(0,0,50000),
            ue.Rotator(pitch=-50,yaw=-35,roll=0))
sun.light_component.set_mobility(ue.ComponentMobility.MOVABLE)
spawn(ue.PlayerStart,"Basin overview player start",(0,0,65000),
      ue.Rotator(pitch=-82,yaw=0,roll=0))
if not levels.save_current_level():
    raise RuntimeError("Cannot save basin map")
print("SNAKE_WORLD_CREATED " + json.dumps({"map":MAP,"mesh":meshes[0]}))
