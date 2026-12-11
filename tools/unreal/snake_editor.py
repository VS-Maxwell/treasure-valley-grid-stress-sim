"""Inspect the current editing level and build bounded Sequencer drafts in UE 5.x."""
import hashlib
import json
import re
import struct
import time
import zlib
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

# Keep the asynchronous screenshot task alive until the editor writes the PNG.
_pending = {}
_asset_path = re.compile(r"/Game/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+")
_png_end = bytes.fromhex("0000000049454e44ae426082")


def _current_level(ue):
    editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if editor.is_in_play_in_editor():
        raise RuntimeError("Stop Play In Editor to inspect the editing level")
    level = editor.get_current_level()
    if level is None:
        raise RuntimeError("No editing level is loaded")
    return level


def inventory():
    """Return each currently loaded actor belonging to the selected editing level."""
    import unreal as ue
    level = _current_level(ue)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    rows = [
        {"label": a.get_actor_label(), "class": a.get_class().get_name(),
         "path": a.get_path_name()}
        for a in actors if a.get_level() == level
    ]
    rows.sort(key=lambda row: (row["label"].casefold(), row["path"]))
    return {"level": level.get_path_name(), "scope": "loaded actors in current editing level",
            "count": len(rows), "actors": rows}


def _png_complete(data):
    if (len(data) < 45 or not data.startswith(b"\x89PNG\r\n\x1a\n")
            or data[12:16] != b"IHDR" or not data.endswith(_png_end)
            or struct.unpack(">II", data[16:24]) != (1280, 720)):
        return False
    offset = 8
    saw_image = False
    while offset + 12 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        end = offset + 8 + length
        if end + 4 > len(data):
            return False
        chunk = data[offset + 4:end]
        if zlib.crc32(chunk) != int.from_bytes(data[end:end + 4], "big"):
            return False
        kind = chunk[:4]
        if kind == b"IEND":
            return saw_image and length == 0 and end + 4 == len(data)
        if kind == b"IDAT" and length > 0:
            saw_image = True
        offset = end + 4
    return False


def _write_receipt(path, values):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def capture(camera_path, output_dir):
    """Queue one fixed-camera 720p capture. Poll the returned JSON receipt off-thread."""
    import unreal as ue
    level = _current_level(ue)
    if _pending:
        raise RuntimeError("An editor screenshot is still pending")
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    camera = next((actor for actor in actors.get_all_level_actors()
                   if actor.get_path_name() == camera_path), None)
    if not isinstance(camera, ue.CameraActor) or camera.get_level() != level:
        raise ValueError("Choose a CameraActor path from inventory() in this level")
    folder = Path(output_dir).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    stem = uuid4().hex
    png = folder / (stem + ".png")
    receipt = folder / (stem + ".json")
    component = camera.camera_component
    record = {"status": "queued", "level": level.get_path_name(), "camera": camera_path,
              "camera_transform": component.get_world_transform().export_text(),
              "fov_degrees": component.field_of_view, "width": 1280, "height": 720,
              "png": png.name}
    _write_receipt(receipt, record)
    deadline = time.monotonic() + 90

    def tick(_delta):
        try:
            if png.is_file():
                data = png.read_bytes()
                if _png_complete(data):
                    record.update(status="written", sha256=hashlib.sha256(data).hexdigest())
            if record["status"] == "queued" and time.monotonic() >= deadline:
                raise TimeoutError("No complete 1280x720 PNG arrived within 90 seconds")
        except Exception as exc:
            record.update(status="failed", error=str(exc))
        if record["status"] != "queued":
            try:
                _write_receipt(receipt, record)
            finally:
                ue.unregister_slate_post_tick_callback(_pending.pop(stem)[1])

    try:
        task = ue.AutomationLibrary.take_high_res_screenshot(1280, 720, str(png), camera=camera)
        if task is None:
            raise RuntimeError("Editor did not accept the screenshot")
        _pending[stem] = (task, ue.register_slate_post_tick_callback(tick))
    except Exception as exc:
        record.update(status="failed", error=str(exc))
        _write_receipt(receipt, record)
        raise
    return str(receipt)


def _validate_plan(shots, rate):
    if not isinstance(shots, list) or not 1 <= len(shots) <= 12:
        raise ValueError("Supply 1 to 12 shot sections")
    previous_end = 0
    for item in shots:
        if not isinstance(item, dict) or set(item) != {"start", "end", "sequence"}:
            raise ValueError("Each shot needs sequence, start and end")
        start, end = item["start"], item["end"]
        if not isinstance(item["sequence"], str) or not _asset_path.fullmatch(item["sequence"]):
            raise ValueError("Use a /Game package path for each shot sequence")
        if type(start) is not int or type(end) is not int or start != previous_end or end <= start:
            raise ValueError("Use consecutive nonempty integer frame ranges beginning at zero")
        previous_end = end
    if rate <= 0 or previous_end / rate > 60:
        raise ValueError("Maximum timeline length is 60 seconds at the master display rate")


def _rate(sequence):
    rate = sequence.get_display_rate()
    return Fraction(rate.numerator, rate.denominator)


def draft_shots(source_sequence_path, output_asset_path, shots, apply=False):
    """Preview or build a new master from existing shot sequences. Source stays intact."""
    import unreal as ue
    if not isinstance(output_asset_path, str) or not _asset_path.fullmatch(output_asset_path):
        raise ValueError("Use a /Game package path for the output")
    library = ue.EditorAssetLibrary
    if library.does_asset_exist(output_asset_path):
        raise FileExistsError(output_asset_path)

    def load_sequence(path):
        if not isinstance(path, str) or not _asset_path.fullmatch(path):
            raise ValueError("Use a /Game package path for the sequence")
        asset = library.load_asset(path)
        if not isinstance(asset, ue.LevelSequence):
            raise ValueError(f"Expected a LevelSequence at {path}")
        return asset

    source = load_sequence(source_sequence_path) if source_sequence_path is not None else None
    rate = _rate(source) if source else Fraction(24)
    _validate_plan(shots, rate)
    shot_type = ue.MovieSceneCinematicShotTrack
    if source and len(source.find_tracks_by_type(shot_type)) > 1:
        raise ValueError("Select a master with at most one cinematic shot track")
    children = [load_sequence(item["sequence"]) for item in shots]
    for child, item in zip(children, shots):
        duration = (child.get_playback_end() - child.get_playback_start()) / _rate(child)
        if (item["end"] - item["start"]) / rate > duration:
            raise ValueError(f"Shot exceeds child playback duration: {item['sequence']}")
    result = {"output": output_asset_path, "display_rate": str(rate), "shots": shots,
              "end_exclusive": shots[-1]["end"], "status": "preview"}
    if not apply:
        return result

    parent, name = output_asset_path.rsplit("/", 1)
    if source:
        draft = library.duplicate_asset(source_sequence_path, output_asset_path)
    else:
        draft = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            name, parent, ue.LevelSequence, ue.LevelSequenceFactoryNew())
    if draft is None:
        raise RuntimeError(f"Could not create draft at {output_asset_path}")
    # Retain a failed draft for inspection. An existing path is never overwritten.
    try:
        if not source:
            draft.set_display_rate(ue.FrameRate(numerator=24, denominator=1))
        for old_track in draft.find_tracks_by_type(shot_type):
            if not draft.remove_track(old_track):
                raise RuntimeError("Could not remove the previous draft shot track")
        track = draft.add_track(shot_type)
        for child, item in zip(children, shots):
            section = track.add_section()
            section.set_sequence(child)
            section.set_range(item["start"], item["end"])
        draft.set_playback_start(0)
        draft.set_playback_end(shots[-1]["end"])
        expected = [(s["start"], s["end"], c.get_path_name()) for s, c in zip(shots, children)]
        actual = sorted((s.get_start_frame(), s.get_end_frame(), s.get_sequence().get_path_name())
                        for s in track.get_sections())
        if (actual != expected or draft.get_playback_start() != 0
                or draft.get_playback_end() != expected[-1][1] or _rate(draft) != rate):
            raise RuntimeError("Frame or sequence binding readback differs from requested edit")
        if not library.save_loaded_asset(draft, only_if_is_dirty=False):
            raise RuntimeError("Editor could not save the verified draft")
    except Exception as exc:
        raise RuntimeError(f"Draft incomplete at {output_asset_path}: {exc}") from exc
    result["status"] = "saved"
    return result
