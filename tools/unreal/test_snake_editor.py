"""Host-side validation tests. Engine integration runs in Unreal Editor."""
import struct
import sys
import unittest
import zlib
from fractions import Fraction
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import snake_editor as editor


def shot(start, end):
    return {"sequence": "/Game/Sequences/Boise", "start": start, "end": end}


def png():
    def chunk(kind, body):
        content = kind + body
        return struct.pack(">I", len(body)) + content + struct.pack(">I", zlib.crc32(content))
    header = struct.pack(">2I5B", 1280, 720, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(1281 * 720))) + chunk(b"IEND", b""))


class ValidationTests(unittest.TestCase):
    def test_plan_boundaries(self):
        editor._validate_plan([shot(0, 24), shot(24, 1440)], Fraction(24))
        for plan in ([], [shot(0, True)], [shot(1, 2)], [shot(0, 0)], [shot(0, 1441)],
                     [shot(0, 24), shot(23, 48)], [shot(0, 24), shot(25, 48)],
                     [dict(shot(0, 1), sequence="/Game/../Other")]):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                editor._validate_plan(plan, Fraction(24))

    def test_fractional_frame_rate(self):
        with self.assertRaises(ValueError):
            editor._validate_plan([shot(0, 1440)], Fraction(24000, 1001))

    def test_png_completion_and_integrity(self):
        data = png()
        self.assertTrue(editor._png_complete(data))
        for bad in (data[:-1], data[:24], data[:20] + bytes(4) + data[24:],
                    data[:41] + bytes([data[41] ^ 1]) + data[42:]):
            self.assertFalse(editor._png_complete(bad))

    def test_inventory_filters_level_and_preserves_duplicate_labels(self):
        current, other = MagicMock(), MagicMock()
        current.get_path_name.return_value = "/Game/Test:PersistentLevel"
        actors = []
        for level, path in [(current, "B"), (other, "outside"), (current, "A")]:
            actor = MagicMock()
            actor.get_level.return_value = level
            actor.get_actor_label.return_value = "River"
            actor.get_path_name.return_value = path
            actor.get_class.return_value.get_name.return_value = "Actor"
            actors.append(actor)
        level_api = SimpleNamespace(get_current_level=lambda: current, is_in_play_in_editor=lambda: False)
        actor_api = SimpleNamespace(get_all_level_actors=lambda: actors)
        ue = SimpleNamespace(LevelEditorSubsystem="level", EditorActorSubsystem="actor",
                             get_editor_subsystem={"level": level_api, "actor": actor_api}.get)
        with patch.dict(sys.modules, unreal=ue):
            result = editor.inventory()
        self.assertEqual(result["count"], 2)
        self.assertEqual([a["path"] for a in result["actors"]], ["A", "B"])


if __name__ == "__main__":
    unittest.main()
