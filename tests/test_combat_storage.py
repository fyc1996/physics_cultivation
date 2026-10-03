from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from backend.game_state import GameState
from backend.save_codec import SaveValidationError
from backend.save_manager import SaveError, SaveManager


class CombatStorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.game = GameState(seed=20260721)
        self.manager = SaveManager(self.game, Path(self.directory.name))
        self.primary = Path(self.directory.name) / "slot01.json"
        self.backup = Path(self.directory.name) / "slot01.json.bak"

    def facts(self, game=None):
        result = deepcopy((game or self.game).export_save())
        result.pop("metadata")
        return result

    def ready_to_fight(self, hp=None):
        self.game.move_player(1, 0)
        self.game.interact("root_stone_001")
        self.game._world.player.cultivation = 100
        self.game.breakthrough("qi_1")
        world = self.game._world
        combat = world.combat
        occupied = {(npc.x, npc.y) for npc in world.npcs}
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            x, y = combat.enemy_x + dx, combat.enemy_y + dy
            if 0 <= x < 48 and 0 <= y < 48 and not world.tiles[y][x].blocked and (x, y) not in occupied:
                world.player.x, world.player.y = x, y
                break
        else:
            self.fail("test fixture has no free tile adjacent to enemy")
        if hp is not None:
            world.player.hp = hp

    def test_v1_migration_preserves_all_original_facts_and_rng(self):
        for revealed in (False, True):
            with self.subTest(revealed=revealed):
                game = GameState(seed=20260721)
                if revealed:
                    game.move_player(1, 0)
                    game.interact("root_stone_001")
                    # Real 0.2 saves can retain cultivation above the bottleneck.
                    game._world.player.cultivation = 123.45
                    game._world.player.action_state = "吐纳"
                legacy = game.export_save()
                legacy.pop("combat")
                legacy["save_version"] = 1
                legacy["metadata"]["app_version"] = "0.2"
                original = deepcopy(legacy)
                self.game.import_save(json.loads(json.dumps(legacy)))
                migrated = self.game.export_save()
                self.assertEqual(migrated["save_version"], 2)
                self.assertEqual(migrated["metadata"]["app_version"], "0.3")
                new_combat = migrated.pop("combat")
                migrated["save_version"] = 1
                migrated["metadata"] = original["metadata"]
                self.assertEqual(json.loads(json.dumps(migrated)), json.loads(json.dumps(original)))
                self.assertEqual(legacy, original)
                second = GameState(seed=99)
                second.import_save(legacy)
                self.assertEqual(second.export_save()["combat"], new_combat)
                for _ in range(10):
                    self.game.tick()
                    second.tick()
                self.assertEqual(self.facts(), self.facts(second))

    def test_v1_rejects_new_facts_and_actions(self):
        legacy = self.game.export_save()
        legacy.pop("combat")
        legacy["save_version"] = 1
        for action in ("交战", "休息"):
            bad = deepcopy(legacy)
            bad["player"]["action_state"] = action
            with self.assertRaises(SaveValidationError):
                self.game.validate_save(bad)
        legacy["combat"] = self.game.export_save()["combat"]
        with self.assertRaises(SaveValidationError):
            self.game.validate_save(legacy)

    def test_mid_combat_restart_preserves_remaining_round_and_rng(self):
        self.ready_to_fight()
        self.game.start_combat("redtail_001")
        self.game.tick()
        self.assertEqual(self.game._world.combat.next_round_tick - self.game._world.tick, 1)
        self.manager.save()
        before = self.facts()
        restarted = GameState(seed=99)
        SaveManager(restarted, Path(self.directory.name)).load()
        self.assertEqual(self.facts(restarted), before)
        self.game.tick()
        restarted.tick()
        self.assertEqual(self.facts(), self.facts(restarted))
        self.assertEqual(restarted._world.combat.enemy_hp, 60)

    def test_victory_restart_preserves_cooldown_and_never_reissues_reward(self):
        self.ready_to_fight()
        self.game.start_combat("redtail_001")
        for _ in range(12):
            self.game.tick()
        combat = self.game._world.combat
        self.assertEqual((combat.wins, combat.herbs, combat.enemy_hp), (1, 1, 0))
        for _ in range(7):
            self.game.tick()
        self.manager.save()
        restarted = GameState(seed=99)
        SaveManager(restarted, Path(self.directory.name)).load()
        self.assertEqual(self.facts(restarted), self.facts())
        self.assertEqual(restarted._world.combat.respawn_tick - restarted._world.tick, 13)
        restarted.set_paused(True)
        before = self.facts(restarted)
        restarted.tick()
        self.assertEqual(self.facts(restarted), before)
        restarted.set_paused(False)
        for _ in range(12):
            restarted.tick()
        self.assertEqual(restarted._world.combat.enemy_hp, 0)
        restarted.tick()
        self.assertEqual((restarted._world.combat.wins, restarted._world.combat.herbs,
                          restarted._world.combat.enemy_hp, restarted._world.combat.respawn_tick),
                         (1, 1, 72, 0))

    def test_retreat_defeat_and_rest_roundtrip(self):
        for outcome in ("retreat", "defeat"):
            with self.subTest(outcome=outcome):
                self.game = GameState(seed=20260721)
                self.manager = SaveManager(self.game, Path(self.directory.name))
                self.ready_to_fight(hp=1 if outcome == "defeat" else 80)
                self.game.start_combat("redtail_001")
                if outcome == "retreat":
                    self.game.retreat()
                else:
                    self.game.tick()
                    self.game.tick()
                self.assertEqual(self.game._world.combat.result, outcome)
                self.game.set_rest(True)
                before = self.facts()
                self.manager.save()
                self.game.tick()
                self.manager.load()
                self.assertEqual(self.facts(), before)
                self.game.tick()
                self.assertEqual(self.game._world.player.hp, (1 if outcome == "defeat" else 80) + 8)

    def test_invalid_combat_candidates_preserve_world_and_recover_backup(self):
        self.manager.save()
        valid = self.primary.read_bytes()
        original = self.facts()
        document = self.game.export_save()
        cases = []
        for field, value in (("enemy_hp", -1), ("enemy_hp", 73), ("enemy_hp", True),
                             ("enemy_hp", 60), ("herbs", -1), ("wins", True),
                             ("herbs", 1), ("target_id", "unknown"), ("target_id", []),
                             ("result", "unknown"), ("result", []),
                             ("next_round_tick", 1), ("respawn_tick", 1),
                             ("respawn_tick", 21), ("enemy_x", 48), ("camp_y", -1)):
            bad = deepcopy(document)
            bad["combat"][field] = value
            cases.append(bad)
        for field in document["combat"]:
            bad = deepcopy(document)
            del bad["combat"][field]
            cases.append(bad)
        bad = deepcopy(document)
        bad["combat"]["active"] = False
        cases.append(bad)
        bad = deepcopy(document)
        del bad["combat"]
        cases.append(bad)
        for label, source in (("enemy", document["player"]), ("camp", document["npcs"][0]),
                              ("enemy", document["interactions"][0]), ("camp", document["interactions"][0])):
            bad = deepcopy(document)
            bad["combat"][label + "_x"] = source["x"]
            bad["combat"][label + "_y"] = source["y"]
            cases.append(bad)
        for index, bad in enumerate(cases):
            with self.subTest(candidate=index):
                self.primary.write_text(json.dumps(bad), encoding="utf-8")
                self.backup.unlink(missing_ok=True)
                with self.assertRaises(SaveError) as caught:
                    self.manager.load()
                self.assertEqual(caught.exception.code, "save_invalid")
                self.assertEqual(self.facts(), original)
                self.backup.write_bytes(valid)
                result = self.manager.load()
                self.assertEqual(result["load_result"]["source"], "backup")
                self.assertEqual(self.facts(), original)

    def test_active_combat_contradictions_reject(self):
        self.ready_to_fight()
        self.game.start_combat("redtail_001")
        document = self.game.export_save()
        before = self.facts()
        changes = [("combat", "next_round_tick", 0), ("combat", "next_round_tick", 3),
                   ("combat", "respawn_tick", 12), ("combat", "enemy_hp", 0),
                   ("combat", "result", "retreat"),
                   ("combat", "target_id", None), ("player", "action_state", "探索"),
                   ("player", "hp", 0)]
        for section, field, value in changes:
            with self.subTest(section=section, field=field):
                bad = deepcopy(document)
                bad[section][field] = value
                with self.assertRaises(SaveValidationError):
                    self.game.import_save(bad)
                self.assertEqual(self.facts(), before)
        bad = deepcopy(document)
        bad["player"]["x"], bad["player"]["y"] = 24, 24
        with self.assertRaises(SaveValidationError):
            self.game.import_save(bad)

    def test_victory_and_rest_contradictions_and_absolute_ticks(self):
        self.ready_to_fight()
        self.game._world.tick = 100
        self.game.start_combat("redtail_001")
        self.game.validate_save(self.game.export_save())
        for _ in range(12):
            self.game.tick()
        victory = self.game.export_save()
        self.game.validate_save(victory)
        for field, value in (("respawn_tick", 0), ("respawn_tick", 112),
                             ("respawn_tick", 133), ("result", "none"),
                             ("wins", 0), ("target_id", "redtail_001")):
            with self.subTest(field=field):
                bad = deepcopy(victory)
                bad["combat"][field] = value
                with self.assertRaises(SaveValidationError):
                    self.game.validate_save(bad)
        world = self.game._world
        world.player.x, world.player.y = world.combat.camp_x, world.combat.camp_y
        self.game.set_rest(True)
        resting = self.game.export_save()
        self.game.validate_save(resting)
        bad = deepcopy(resting)
        bad["player"]["hp"] = world.player.max_hp
        with self.assertRaises(SaveValidationError):
            self.game.validate_save(bad)
        bad = deepcopy(resting)
        bad["npcs"][0]["action_state"] = "休息"
        with self.assertRaises(SaveValidationError):
            self.game.validate_save(bad)
        # Old saves accepted zero HP; starting recovery must remain saveable.
        world.player.hp = 0
        self.game.validate_save(self.game.export_save())


if __name__ == "__main__":
    unittest.main()
