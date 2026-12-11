"""Focus the basin overview in an interactive editor once its viewport is ready."""
import time
import unreal

_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
_actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
_started = time.monotonic()


def _focus_overview(_delta):
    cameras = [actor for actor in _actors.get_all_level_actors()
               if actor.get_actor_label() == "Basin overview camera"]
    if cameras:
        _editor.pilot_level_actor(cameras[0])
        unreal.unregister_slate_post_tick_callback(_focus_handle)
        unreal.log("Snake River basin overview camera selected")
    elif time.monotonic() - _started > 60:
        unreal.unregister_slate_post_tick_callback(_focus_handle)
        unreal.log_warning("Basin overview camera unavailable in the open level")


_focus_handle = unreal.register_slate_post_tick_callback(_focus_overview)
