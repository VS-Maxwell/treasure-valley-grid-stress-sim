"""In a running editor, switch to the published Weiser scene after its readiness flag."""
import time
from pathlib import Path
import unreal

_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
_flag = _dir / "Saved/WeiserSceneReady"
_stop = time.monotonic() + 1800
_level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
_actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _check(_delta):
    if not _flag.exists():
        if time.monotonic() > _stop:
            unreal.unregister_slate_post_tick_callback(_handle)
        return
    unreal.unregister_slate_post_tick_callback(_handle)
    if not _level.load_level("/Game/Ecosystems/Weiser/WeiserEcosystem"):
        unreal.log_error("Verified Weiser level could not be loaded")
        return
    camera = next((a for a in _actors.get_all_level_actors() if a.get_actor_label() == "Weiser aerial"), None)
    if camera:
        _level.pilot_level_actor(camera)
        (_dir / "Saved/WeiserSceneVisible").write_text(camera.get_path_name())
        unreal.log("Weiser ecosystem aerial camera selected")


_handle = unreal.register_slate_post_tick_callback(_check)
