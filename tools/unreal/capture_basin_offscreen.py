"""Capture the saved basin's overview camera in an isolated rendering commandlet."""
import os
from pathlib import Path
import unreal as ue

level_path = "/Game/SnakeBasin/SnakeRiverBasin"
output = Path(os.environ["SNAKE_BASIN_CAPTURE"]).resolve()
reference = output.with_name(output.stem + "-terrain.png")
if output.exists() or reference.exists():
    raise FileExistsError("Specify fresh capture paths")
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not level.load_level(level_path):
    raise RuntimeError(f"Could not open {level_path}")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
camera, = [a for a in actors.get_all_level_actors() if a.get_actor_label() == "Basin overview camera"]
capture = actors.spawn_actor_from_class(ue.SceneCapture2D, camera.get_actor_location(),
                                       camera.get_actor_rotation(), transient=True)
river, = [a for a in actors.get_all_level_actors() if a.get_actor_label().startswith("Snake River mainstem |")]
component = capture.get_component_by_class(ue.SceneCaptureComponent2D)
target = ue.RenderingLibrary.create_render_target2d(
    capture, 1280, 720, ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property("projection_type", camera.camera_component.projection_mode)
component.set_editor_property("ortho_width", camera.camera_component.ortho_width)
component.set_editor_property("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
component.set_editor_property("texture_target", target)
# Finish the two scene materials at high priority; other editor materials can compile later.
for asset in ("/Game/SnakeBasin/M_Elevation", "/Game/SnakeBasin/Hydrography/M_Mainstem"):
    material = ue.EditorAssetLibrary.load_asset(asset)
    if material is None:
        raise RuntimeError(f"Missing scene material {asset}")
    ue.MaterialEditingLibrary.get_statistics(material)
component.set_editor_property("capture_every_frame", False)
for visible, path in [(False, reference), (True, output)]:
    river.static_mesh_component.set_visibility(visible, True)
    component.capture_scene()
    ue.RenderingLibrary.export_render_target(capture, target, str(path.parent), path.name)
    if not path.is_file() or path.stat().st_size < 100:
        raise RuntimeError(f"Unreal did not write {path.name}")
print("SNAKE_RENDER_COMPLETED")
