"""Render Weiser's saved aerial and low-oblique cameras without moving the user's viewport."""
import os
from pathlib import Path
import unreal as ue

output = Path(os.environ["SNAKE_WEISER_CAPTURE"]).resolve()
output.mkdir(parents=True, exist_ok=True)
cameras = [("Weiser aerial", "weiser-aerial"), ("Weiser low oblique", "weiser-oblique")]
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not levels.load_level("/Game/Ecosystems/Weiser/WeiserEcosystem"):
    raise RuntimeError("Cannot open saved Weiser corridor")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
scene = {a.get_actor_label(): a for a in actors.get_all_level_actors() if a.get_level() == levels.get_current_level()}
canopy = scene["Weiser canopy | WorldCover-conditioned reconstruction"].static_mesh_component
for path in ("/Game/Ecosystems/Weiser/M_Weiser_NAIP",
             "/Game/Ecosystems/Weiser/Canopy/M_WeiserCanopy",
             "/Game/Ecosystems/Weiser/Water/M_WeiserMappedWater"):
    material = ue.EditorAssetLibrary.load_asset(path)
    if material is None:
        raise RuntimeError(f"Missing material {path}")
    ue.MaterialEditingLibrary.get_statistics(material)

for label, stem in cameras:
    camera = scene[label]
    capture = actors.spawn_actor_from_class(ue.SceneCapture2D, camera.get_actor_location(),
                                            camera.get_actor_rotation(), transient=True)
    component = capture.get_component_by_class(ue.SceneCaptureComponent2D)
    target = ue.RenderingLibrary.create_render_target2d(
        capture, 1280, 720, ue.TextureRenderTargetFormat.RTF_RGBA8)
    component.set_editor_property("texture_target", target)
    component.set_editor_property("capture_every_frame", False)
    component.set_editor_property("projection_type", camera.camera_component.projection_mode)
    component.set_editor_property("fov_angle", camera.camera_component.field_of_view)
    component.set_editor_property("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for visible, suffix in [(False, "imagery"), (True, "canopy")]:
        frame = output / f"{stem}-{suffix}.png"
        if frame.exists():
            raise FileExistsError(frame)
        canopy.set_visibility(visible, True)
        component.capture_scene()
        ue.RenderingLibrary.export_render_target(capture, target, str(output), frame.name)
        if not frame.exists() or frame.stat().st_size < 100:
            raise RuntimeError(f"Unreal did not export {frame.name}")
    actors.destroy_actor(capture)
print("WEISER_RENDER_COMPLETED")
