"""Run inside a scratch Unreal project using the Python commandlet and NullRHI."""
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from snake_editor import draft_shots

root = "/Game/SnakeSequenceLab/Run_" + uuid4().hex
shot_path = root + "/CorridorCamera"
sequence = ue.AssetToolsHelpers.get_asset_tools().create_asset(
    "CorridorCamera", root, ue.LevelSequence, ue.LevelSequenceFactoryNew())
sequence.set_display_rate(ue.FrameRate(numerator=24, denominator=1))
sequence.set_playback_end(48)
camera = sequence.add_spawnable_from_class(ue.CineCameraActor)
transform = camera.add_track(ue.MovieScene3DTransformTrack).add_section()
transform.set_range(0, 48)
channels = transform.get_all_channels()
# Metric synthetic exercise. The camera travels 24 metres in Unreal centimetres.
for channel, initial, final in zip(channels[:6], (0, 0, 1500, 0, -15, 0),
                                    (2400, 0, 1500, 0, -15, 0)):
    for frame, value in ((0, initial), (47, final)):
        channel.add_key(ue.FrameNumber(frame), float(value))
cut = sequence.add_track(ue.MovieSceneCameraCutTrack).add_section()
cut.set_range(0, 48)
cut.set_camera_binding_id(sequence.get_binding_id(camera))
assert ue.EditorAssetLibrary.save_loaded_asset(sequence, only_if_is_dirty=False)
first = [{"sequence": shot_path, "start": 0, "end": 48}]
master = draft_shots(None, root + "/Master48", first, apply=True)
proposal = json.loads(Path(os.environ["SNAKE_AI_RECEIPT"]).read_text())
assert proposal["source"]["end"] == 48 and proposal["edit"]["sequence"] == proposal["source"]["sequence"]
edit = [dict(proposal["edit"], sequence=shot_path)]
short = draft_shots(master["output"], root + "/Master36", edit, apply=True)
assert ue.EditorAssetLibrary.load_asset(master["output"]).get_playback_end() == 48
assert cut.get_camera_binding_id().export_text() == sequence.get_binding_id(camera).export_text()
assert len(channels[0].get_keys()) == 2
receipt = {"engine": ue.SystemLibrary.get_engine_version(), "world": "synthetic exercise",
           "camera": "CineCameraActor", "camera_cut_verified": True,
           "motion_keys_x_cm": [0, 2400], "source_master": master, "edited_master": short}
Path(os.environ["SNAKE_SEQUENCE_RECEIPT"]).write_text(json.dumps(receipt, indent=2) + "\n")
