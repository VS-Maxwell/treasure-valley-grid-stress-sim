"""Create or verify the three-camera Level Sequence in a generated basin project.

Run after build_map and add_river under UnrealEditor-Cmd with -run=pythonscript.
Set SNAKE_BASIN_BUILD to the folder with terrain.json. Run a second, fresh editor
process with SNAKE_TOUR_MODE=verify to inspect the persisted asset.
"""
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(os.environ["SNAKE_BASIN_BUILD"])
MAP = "/Game/SnakeBasin/SnakeRiverBasin"
FOLDER = "/Game/SnakeBasin/Sequences"
NAME = "SnakeRiverTour"
PATH = FOLDER + "/" + NAME
FPS = 24

# EPSG:5070 metres, projected with gdaltransform from the indicated WGS84 pairs.
# Weiser: USGS-13269000 site in tools/hydraulics/usgs-weiser-daily.geojson.
# Mouth: final NHDPlus reach 23475172 in tools/basin/layers/snake-mainstem.geojson.
SHOTS = [
    ("Snake basin overview", 0, 192, None, None, (0, 37000, 155000), (0, 26000, 117000)),
    ("Weiser gauge corridor", 192, 360, (-116.980833333333, 44.2455555555556),
     (-1657109.40314815, 2545366.24003263), (-3100, 2900, 8700), (-1650, 1400, 5300)),
    ("Lower Snake at the Columbia", 360, 552, (-119.030690, 46.188429),
     (-1764121.46684642, 2792583.44075452), (3600, 3300, 8300), (1800, 1500, 4900)),
]


def planned():
    meta = json.loads((ROOT / "terrain.json").read_text())
    if meta["crs"] != "EPSG:5070" or meta["vertical_exaggeration"] != 1:
        raise ValueError("Unsupported terrain coordinate system or scale")
    cx, cy = meta["center_easting_northing_m"]
    for name, start, end, lonlat, xy, first, last in SHOTS:
        # prepare_basin glTF = (east, elevation, south) / 1000. UE Interchange
        # swaps Y/Z and converts glTF metres to cm, giving 1 UE cm = 10 m.
        target = (0, 0, 130) if xy is None else ((xy[0]-cx)/10, (cy-xy[1])/10, 60 if start == 192 else 12)
        keys = []
        for frame, offset in [(start, first), (end-1, last)]:
            pos = tuple(x + y for x, y in zip(target, offset))
            rot = ue.MathLibrary.find_look_at_rotation(ue.Vector(*pos), ue.Vector(*target))
            keys.append((frame, (*pos, rot.roll, rot.pitch, rot.yaw)))
        yield {"name": name, "start": start, "end": end, "focus_lon_lat": lonlat,
               "focus_local_cm": target, "keys": keys}


def channels(section):
    return section.get_channels_by_type(ue.MovieSceneScriptingDoubleChannel)[:6]


def build():
    if ue.EditorAssetLibrary.does_asset_exist(PATH):
        raise FileExistsError("Use verify mode or a new project copy")
    seq = ue.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
    seq.set_display_rate(ue.FrameRate(numerator=FPS, denominator=1))
    seq.set_playback_start(0)
    seq.set_playback_end(SHOTS[-1][2])
    cuts = seq.add_track(ue.MovieSceneCameraCutTrack)
    for shot in planned():
        actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        exemplar = actors.spawn_actor_from_class(ue.CineCameraActor, ue.Vector(), ue.Rotator(), transient=True)
        camera = exemplar.get_cine_camera_component()
        camera.set_editor_property("current_focal_length", 26.0)
        # Fixed manual focus avoids synthetic blur across the basin.
        focus = camera.get_editor_property("focus_settings")
        focus.set_editor_property("focus_method", ue.CameraFocusMethod.DISABLE)
        camera.set_editor_property("focus_settings", focus)
        binding = seq.add_spawnable_from_instance(exemplar)
        actors.destroy_actor(exemplar)
        binding.set_display_name(shot["name"])
        transform = binding.add_track(ue.MovieScene3DTransformTrack).add_section()
        transform.set_range(shot["start"], shot["end"])
        keys = channels(transform)
        if len(keys) != 6:
            raise RuntimeError("Missing transform channels")
        for frame, values in shot["keys"]:
            for channel, value in zip(keys, values):
                channel.add_key(ue.FrameNumber(frame), value, interpolation=ue.MovieSceneKeyInterpolation.LINEAR)
        cut = cuts.add_section()
        cut.set_range(shot["start"], shot["end"])
        cut.set_camera_binding_id(seq.get_binding_id(binding))
    if not ue.EditorAssetLibrary.save_loaded_asset(seq, False):
        raise RuntimeError("Could not save tour")


def verify():
    seq = ue.EditorAssetLibrary.load_asset(PATH)
    if not seq or seq.get_playback_start() != 0 or seq.get_playback_end() != 552:
        raise ValueError("Tour playback range differs from plan")
    rate = seq.get_display_rate()
    if (rate.numerator, rate.denominator) != (FPS, 1):
        raise ValueError("Unexpected frame rate")
    cuts = seq.find_tracks_by_type(ue.MovieSceneCameraCutTrack)[0].get_sections()
    ordered = sorted(cuts, key=lambda c: c.get_start_frame())
    bindings = {str(b.get_display_name()): b for b in seq.get_bindings()}
    shots = list(planned())
    if len(ordered) != len(shots) or len(bindings) != len(shots):
        raise ValueError("Expected one camera binding and one cut per stop")
    for shot, cut in zip(shots, ordered):
        binding = bindings[shot["name"]]
        if not isinstance(binding.get_object_template(), ue.CineCameraActor):
            raise ValueError("Missing cinematic camera")
        if cut.get_camera_binding_id().export_text() != seq.get_binding_id(binding).export_text():
            raise ValueError("Cut camera binding mismatch")
        track = binding.find_tracks_by_type(ue.MovieScene3DTransformTrack)[0]
        section = track.get_sections()[0]
        for obj in (cut, section):
            if (obj.get_start_frame(), obj.get_end_frame()) != (shot["start"], shot["end"]):
                raise ValueError("Cut/transform frame range mismatch")
        for i, channel in enumerate(channels(section)):
            keys = channel.get_keys()
            if len(keys) != 2:
                raise ValueError("Camera motion missing")
            for key, (frame, values) in zip(keys, shot["keys"]):
                if key.get_time().frame_number.value != frame or not math.isclose(key.get_value(), values[i], abs_tol=.005):
                    raise ValueError("Camera key differs from projected flight path")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    player, _actor = ue.LevelSequencePlayer.create_level_sequence_player(
        world, seq, ue.MovieSceneSequencePlaybackSettings())
    frames = []
    camera_paths = set()
    try:
        for shot in shots:
            paths = set()
            for frame, values in shot["keys"]:
                params = ue.MovieSceneSequencePlaybackParams()
                params.frame = ue.FrameTime(ue.FrameNumber(frame))
                params.position_type = ue.MovieScenePositionType.FRAME
                player.set_playback_position(params)
                camera = player.get_active_camera_component()
                if not isinstance(camera, ue.CineCameraComponent):
                    raise ValueError(f"No active cinematic camera at frame {frame}")
                pos = camera.get_world_location()
                rot = camera.get_world_rotation()
                xyz = [pos.x, pos.y, pos.z]
                if any(abs(a-b) > .01 for a,b in zip(xyz, values[:3])):
                    raise ValueError(f"Evaluated camera off course at frame {frame}")
                if any(abs((a-b+180)%360-180) > .01 for a,b in zip([rot.roll,rot.pitch,rot.yaw],values[3:])):
                    raise ValueError(f"Evaluated camera off target at frame {frame}")
                paths.add(camera.get_path_name())
                frames.append({"frame": frame, "shot": shot["name"], "evaluated_location_cm": xyz,
                               "focal_length_mm": camera.current_focal_length})
            if len(paths) != 1 or paths & camera_paths:
                raise ValueError("Camera cut selected the wrong camera")
            camera_paths.update(paths)
    finally:
        player.stop()
    record = {"evaluated_frames": frames, "sequence": PATH, "map": MAP, "fps": FPS, "duration_seconds": 23,
              "reopened_verified": True, "shots": shots}
    (ROOT / "tour.json").write_text(json.dumps(record, indent=2) + "\n")
    print("SNAKE_TOUR_VERIFIED " + json.dumps(record))


if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
    raise RuntimeError("Cannot open basin world")
if os.getenv("SNAKE_TOUR_MODE", "build") == "verify":
    verify()
else:
    build()
