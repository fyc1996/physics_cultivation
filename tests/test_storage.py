from copy import deepcopy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from backend.game_state import GameState
from backend.save_manager import SaveError, SaveManager


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.game = GameState(seed=20260721)
        self.manager = SaveManager(self.game, Path(self.directory.name))
        self.primary = Path(self.directory.name) / "slot01.json"
        self.backup = Path(self.directory.name) / "slot01.json.bak"

    def facts(self):
        facts = deepcopy(self.game.export_save())
        facts.pop("metadata")
        return facts

    def test_hidden_paused_and_rng_roundtrip(self):
        self.game.set_paused(True)
        original = self.facts()
        result = self.manager.save()
        self.assertEqual(result["save_result"]["tick"], 0)
        self.assertIsNone(result["player"].get("root_id"))
        self.assertEqual(result["player"]["root_elements"], [])
        self.game.set_paused(False)
        self.game.tick()
        self.manager.load()
        self.assertEqual(self.facts(), original)
        self.game.tick()
        self.assertEqual(self.facts(), original)
        self.assertEqual(self.manager.status(), {"exists": True, "backup_exists": False})

    def test_discovery_breakthrough_remaining_roundtrip(self):
        self.game.move_player(1, 0)
        self.game.interact("root_stone_001")
        with self.game._lock:
            self.game._world.player.cultivation = 123.45
        self.game.breakthrough("qi_1")
        self.manager.save()
        original = self.facts()
        for _ in range(10):
            self.game.tick()
        expected_rng = self.game.export_save()["rng_state"]
        self.manager.load()
        self.assertEqual(self.facts(), original)
        self.assertEqual(self.game.snapshot()["player"]["cultivation"], 23.45)
        for _ in range(10):
            self.game.tick()
        self.assertEqual(self.game.export_save()["rng_state"], expected_rng)

    def test_backup_recovery_does_not_rewrite_files(self):
        self.manager.save()
        original = self.facts()
        self.game.tick()
        self.manager.save()
        self.primary.write_bytes(b"broken")
        before = self.backup.read_bytes()
        result = self.manager.load()
        self.assertEqual(result["load_result"]["source"], "backup")
        self.assertEqual(self.facts(), original)
        self.assertEqual(self.primary.read_bytes(), b"broken")
        self.assertEqual(self.backup.read_bytes(), before)
        self.manager.save()
        self.assertEqual(self.backup.read_bytes(), before)

    def test_future_files_are_never_overwritten(self):
        self.manager.save()
        original = self.primary.read_bytes()
        future = json.loads(original)
        future["save_version"] = 3
        future_bytes = json.dumps(future).encode()
        self.backup.write_bytes(original)
        self.primary.write_bytes(future_bytes)
        for operation in (self.manager.load, self.manager.save):
            with self.assertRaises(SaveError) as caught:
                operation()
            self.assertEqual(caught.exception.code, "save_version_unsupported")
            self.assertEqual(self.primary.read_bytes(), future_bytes)
            self.assertEqual(self.backup.read_bytes(), original)
        self.primary.write_bytes(original)
        self.backup.write_bytes(future_bytes)
        with self.assertRaises(SaveError):
            self.manager.save()
        self.assertEqual(self.backup.read_bytes(), future_bytes)

    def test_invalid_json_and_references_do_not_change_world(self):
        original = self.facts()
        document = self.game.export_save()
        bad_ref = deepcopy(document)
        bad_ref["player"]["root_id"] = "unknown"
        bad_flag = deepcopy(document)
        bad_flag["player"]["first_breakthrough"] = True
        bad_tile = deepcopy(document)
        bad_tile["world"]["tiles"][24][24]["blocked"] = True
        bad_rng = deepcopy(document)
        bad_rng["rng_state"] = [3, [True] * 625, None]
        cases = [json.dumps(item).encode() for item in (bad_ref, bad_flag, bad_tile, bad_rng)]
        cases += [b'{"save_version":1,"save_version":2}', b'{"value":NaN}', b'{"value":Infinity}', b"x" * (2 * 1024 * 1024 + 1)]
        for content in cases:
            with self.subTest(content=content[:80]):
                self.primary.write_bytes(content)
                with self.assertRaises(SaveError):
                    self.manager.load()
                self.assertEqual(self.facts(), original)

    def test_invalid_slot_and_missing(self):
        for slot in ("../escape", "slot02", None, True):
            with self.assertRaises(SaveError) as caught:
                self.manager.save(slot)
            self.assertEqual(caught.exception.status, 400)
        with self.assertRaises(SaveError) as caught:
            self.manager.load()
        self.assertEqual(caught.exception.code, "save_not_found")

    def test_corrupt_primary_and_backup_preserve_current_world(self):
        original = self.facts()
        self.primary.write_bytes(b"broken")
        self.backup.write_bytes(b"broken too")
        with self.assertRaises(SaveError) as caught:
            self.manager.load()
        self.assertEqual(caught.exception.code, "save_invalid")
        self.assertEqual(self.facts(), original)
        self.manager.save()
        self.manager.load()

    def test_deep_rng_rejects_without_recursion_and_recovers_backup(self):
        self.manager.save()
        valid = self.primary.read_bytes()
        original = self.facts()
        document = json.loads(valid)
        nested = 1
        for _ in range(600):
            nested = [nested]
        document["rng_state"] = nested
        self.primary.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(SaveError) as caught:
            self.manager.load()
        self.assertEqual(caught.exception.code, "save_invalid")
        self.assertEqual(self.facts(), original)
        self.backup.write_bytes(valid)
        result = self.manager.load()
        self.assertEqual(result["load_result"]["source"], "backup")
        self.assertEqual(self.facts(), original)
        self.manager.save()
        self.assertEqual(self.backup.read_bytes(), valid)

    def test_duplicate_character_coordinates_reject_and_recover(self):
        self.manager.save()
        valid = self.primary.read_bytes()
        original = self.facts()
        for target in ("player", "npc"):
            with self.subTest(target=target):
                document = json.loads(valid)
                source = document["player"] if target == "player" else document["npcs"][1]
                document["npcs"][0]["x"] = source["x"]
                document["npcs"][0]["y"] = source["y"]
                self.primary.write_text(json.dumps(document), encoding="utf-8")
                self.backup.unlink(missing_ok=True)
                with self.assertRaises(SaveError) as caught:
                    self.manager.load()
                self.assertEqual(caught.exception.code, "save_invalid")
                self.assertEqual(self.facts(), original)
                self.backup.write_bytes(valid)
                result = self.manager.load()
                self.assertEqual(result["load_result"]["source"], "backup")
                self.assertEqual(self.facts(), original)

    def test_paused_load_under_active_clock_never_advances(self):
        self.game.set_paused(True)
        self.manager.save()
        stop = threading.Event()
        def clock():
            while not stop.wait(.001):
                self.game.tick()
        thread = threading.Thread(target=clock)
        thread.start()
        try:
            for _ in range(3):
                self.manager.load()
                self.assertEqual(self.game.snapshot()["time"]["tick"], 0)
                self.assertTrue(self.game.snapshot()["time"]["paused"])
        finally:
            stop.set()
            thread.join(2)
        self.assertFalse(thread.is_alive())

    def test_primary_replace_failure_after_backup_preserves_recovery(self):
        self.manager.save()
        original = self.primary.read_bytes()
        self.game.tick()
        import os
        real_replace = os.replace
        def fail_primary(source, destination):
            if destination == self.primary:
                raise OSError("failed primary replacement")
            return real_replace(source, destination)
        with patch("backend.save_manager.os.replace", side_effect=fail_primary):
            with self.assertRaises(SaveError):
                self.manager.save()
        self.assertEqual(self.primary.read_bytes(), original)
        self.assertEqual(self.backup.read_bytes(), original)
        self.assertFalse(list(Path(self.directory.name).glob("*.tmp")))
        self.manager.load()
        self.manager.save()

    def test_write_and_replace_failure_release_lock_preserve_primary(self):
        self.manager.save()
        original = self.primary.read_bytes()
        self.game.tick()
        for operation in ("backend.save_manager.os.fsync", "backend.save_manager.os.replace"):
            with patch(operation, side_effect=OSError("secret/internal/path")):
                with self.assertRaises(SaveError) as caught:
                    self.manager.save()
            self.assertEqual(caught.exception.code, "save_io_error")
            self.assertNotIn("secret", str(caught.exception))
            self.assertEqual(self.primary.read_bytes(), original)
            self.assertFalse(list(Path(self.directory.name).glob("*.tmp")))
            self.manager.load()
        self.manager.save()

    def test_same_slot_transactions_serialize(self):
        self.manager.save()
        for second_name in ("save", "load"):
            with self.subTest(second=second_name):
                entered, release, completed = threading.Event(), threading.Event(), threading.Event()
                original_read = self.manager._read
                first_thread = None
                calls = []
                errors = []
                def blocked_read(path):
                    calls.append(threading.current_thread().name)
                    if threading.current_thread() is first_thread and not entered.is_set():
                        entered.set()
                        if not release.wait(3):
                            raise RuntimeError("test timeout")
                    return original_read(path)
                def invoke(operation, done=False):
                    try:
                        operation()
                    except Exception as exc:
                        errors.append(exc)
                    finally:
                        if done:
                            completed.set()
                with patch.object(self.manager, "_read", side_effect=blocked_read):
                    first_thread = threading.Thread(target=invoke, args=(self.manager.save,), name="first")
                    second = threading.Thread(target=invoke, args=(getattr(self.manager, second_name), True), name="second")
                    first_thread.start()
                    self.assertTrue(entered.wait(2))
                    second.start()
                    self.assertFalse(completed.wait(.05))
                    self.assertEqual(calls, ["first"])
                    release.set()
                    first_thread.join(3)
                    second.join(3)
                    self.assertFalse(first_thread.is_alive() or second.is_alive())
                self.assertEqual(errors, [])
                self.manager.load()

    def test_failed_concurrent_save_releases_transaction_for_next_save(self):
        self.manager.save()
        before = self.facts()
        entered, release = threading.Event(), threading.Event()
        errors = []
        import os
        real_fsync = os.fsync
        first_thread = None
        def fail_first(descriptor):
            if threading.current_thread() is first_thread:
                entered.set()
                if not release.wait(3):
                    raise RuntimeError("test timeout")
                raise OSError("injected storage fault")
            return real_fsync(descriptor)
        def invoke():
            try:
                self.manager.save()
            except Exception as exc:
                errors.append(exc)
        with patch("backend.save_manager.os.fsync", side_effect=fail_first):
            first_thread = threading.Thread(target=invoke)
            second = threading.Thread(target=invoke)
            first_thread.start()
            self.assertTrue(entered.wait(2))
            second.start()
            release.set()
            first_thread.join(3)
            second.join(3)
            self.assertFalse(first_thread.is_alive() or second.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], SaveError)
        self.assertEqual(errors[0].code, "save_io_error")
        self.assertEqual(self.facts(), before)
        self.manager.load()
        self.assertFalse(list(Path(self.directory.name).glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
