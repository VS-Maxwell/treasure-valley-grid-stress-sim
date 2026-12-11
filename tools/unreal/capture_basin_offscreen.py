"""Capture the saved basin's overview camera in an isolated rendering commandlet."""
import os
from pathlib import Path
import unreal as ue

level_path = "/Game/SnakeBasin/SnakeRiverBasin"
output = Path(os.environ["SNAKE_BASIN_CAPTURE"]).resolve()
if output.exists():
    raise FileExistsError(output)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not level.load_level(level_path):
    raise RuntimeError(f"Could not open {level_path}")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
camera, = [a for a in actors.get_all_level_actors() if a.get_actor_label() == "Basin overview camera"]
capture = actors.spawn_actor_from_class(ue.SceneCapture2D, camera.get_actor_location(),
                                       camera.get_actor_rotation(), transient=True)
component = capture.capture_component2d
target = ue.RenderingLibrary.create_render_target2d(
    capture, 1280, 720, ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property("projection_type", camera.camera_component.projection_mode)
component.set_editor_property("ortho_width", camera.camera_component.ortho_width)
component.set_editor_property("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
component.set_editor_property("texture_target", target)
component.capture_scene()
ue.RenderingLibrary.export_render_target(capture, target, str(output.parent), output.name)
if not output.is_file() or output.stat().st_size < 100:
    raise RuntimeError("Unreal did not write a frame")
print("SNAKE_RENDER_COMPLETED")
