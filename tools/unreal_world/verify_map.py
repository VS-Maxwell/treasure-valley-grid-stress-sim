"""Reload the native basin world and check the saved actors, geometry and material."""
import json
import os
from pathlib import Path
import unreal as ue

levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not levels.load_level("/Game/SnakeBasin/SnakeRiverBasin"):
    raise RuntimeError("Could not reload saved world")
level = levels.get_current_level()
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
rows = [{"label":a.get_actor_label(), "class":a.get_class().get_name()} for a in actors
        if a.get_level() == level]
classes = {r["class"] for r in rows}
if not {"StaticMeshActor","CameraActor","DirectionalLight","PlayerStart"} <= classes:
    raise RuntimeError(str(rows))
terrain = next(a for a in actors if a.get_actor_label().startswith("Snake River Basin |"))
component = terrain.static_mesh_component
mesh = component.static_mesh
bounds = mesh.get_bounding_box()
result = {"map":level.get_path_name(), "actors":sorted(rows,key=lambda r:r["label"]),
          "actor_count":len(rows),"mesh":mesh.get_path_name(),
          "material":component.get_material(0).get_path_name(),
          "bounds_cm":{"min":[bounds.min.x,bounds.min.y,bounds.min.z],
                       "max":[bounds.max.x,bounds.max.y,bounds.max.z]}}
extent = [b-a for a,b in zip(result["bounds_cm"]["min"],result["bounds_cm"]["max"])]
if not (extent[0] > 50000 and extent[1] > 50000 and 100 < extent[2] < 1000):
    raise RuntimeError("Unexpected reloaded mesh extent: " + str(extent))
if not result["material"].endswith("M_Elevation.M_Elevation"):
    raise RuntimeError("Expected elevation material override")
camera = next(a for a in actors if a.get_actor_label() == "Basin overview camera")
water = next(a for a in actors if a.get_actor_label() == "Snake River mainstem | NHDPlus centerline")
water_mesh = water.static_mesh_component.static_mesh
if water_mesh is None or camera.get_auto_activate_player_index() != 0:
    raise RuntimeError("Missing river mesh or inactive overview camera")
result["mainstem_mesh"] = water_mesh.get_path_name()
result["overview_camera"] = {"player_index":0,"ortho_width_cm":camera.camera_component.ortho_width}
Path(os.environ["SNAKE_BASIN_BUILD"],"verified.json").write_text(json.dumps(result,indent=2)+"\n")
print("SNAKE_WORLD_VERIFIED " + json.dumps(result))
