from concurrent.futures import ThreadPoolExecutor
import copy
import unittest
from unittest.mock import Mock, patch

from backend.game_state import GameState, GameRuleError, load_progression
from backend.data_loader import DataValidationError


class GameplayTests(unittest.TestCase):
    def setUp(self):
        self.game = GameState(seed=7)

    def detect(self):
        self.game.move_player(1, 0)
        return self.game.interact("root_stone_001")

    def assert_error_unchanged(self, code, operation):
        before, rng = self.game.snapshot(), self.game._rng.getstate()
        with self.assertRaises(GameRuleError) as caught:
            operation()
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(before, self.game.snapshot())
        self.assertEqual(rng, self.game._rng.getstate())

    def test_hidden_root_not_exposed_and_stone_accessible(self):
        snapshot = self.game.snapshot()
        player = snapshot["player"]
        self.assertEqual(player["spiritual_root"], "未测")
        self.assertEqual(player["root_elements"], [])
        self.assertIsNone(player["root_id"])
        self.assertIsNone(player["root_efficiency"])
        self.assertFalse(player["can_cultivate"])
        stone = snapshot["interactions"][0]
        self.assertFalse(snapshot["map"]["tiles"][stone["y"]][stone["x"]]["blocked"])
        original_root = (self.game._world.player.root_id, list(self.game._world.player.root_elements))
        detected = self.detect()["player"]
        self.assertEqual((detected["root_id"], detected["root_elements"]), original_root)

    def test_root_weight_boundaries_and_element_cardinality(self):
        for roll, root_id in ((0, "root_poor"), (.349999, "root_poor"),
                              (.35, "root_mixed"), (.799999, "root_mixed"),
                              (.8, "root_single"), (.989999, "root_single"),
                              (.99, "root_heavenly"), (.999999, "root_heavenly")):
            with self.subTest(roll=roll):
                rng = Mock()
                rng.random.return_value = roll
                rng.choice.return_value = "metal"
                with patch.object(self.game, "_rng", rng):
                    selected, elements = self.game._generate_root()
                self.assertEqual(selected, root_id)
                self.assertEqual(len(elements), 5 if root_id == "root_mixed" else 1)

    def test_invalid_weights_and_progression_references_fail(self):
        config = self.game._data["progression"]
        for weight in (0, -1, True, float("nan"), float("inf"), "35", 10 ** 400):
            invalid = copy.deepcopy(config)
            invalid["root_weights"]["root_poor"] = weight
            with patch("backend.game_state.load_json", return_value=invalid):
                with self.assertRaises(DataValidationError):
                    load_progression(self.game._data)
        with patch("backend.game_state.load_json", return_value=[]):
            with self.assertRaises(DataValidationError):
                load_progression(self.game._data)
        invalid = copy.deepcopy(config)
        invalid["root_weights"]["root_none"] = invalid["root_weights"].pop("root_poor")
        with patch("backend.game_state.load_json", return_value=invalid):
            with self.assertRaises(DataValidationError):
                load_progression(self.game._data)

    def test_detection_repeat_and_concurrency_are_idempotent(self):
        self.game.move_player(1, 0)
        rng = self.game._rng.getstate()
        with ThreadPoolExecutor(max_workers=4) as pool:
            snapshots = list(pool.map(lambda _: self.game.interact("root_stone_001"), range(8)))
        self.assertTrue(all(s == snapshots[0] for s in snapshots))
        self.assertEqual(self.game._world.player.techniques, ["basic_breathing"])
        self.assertTrue(self.game._world.player.intro_granted)
        self.assertEqual(self.game._rng.getstate(), rng)

    def test_detection_errors_do_not_change_state(self):
        self.assert_error_unchanged("out_of_range", lambda: self.game.interact("root_stone_001"))
        self.assert_error_unchanged("target_not_found", lambda: self.game.interact("missing"))
        self.game.set_paused(True)
        self.assert_error_unchanged("world_paused", lambda: self.game.interact("root_stone_001"))

    def test_cultivation_preconditions_and_exact_gain(self):
        self.assert_error_unchanged("root_not_revealed", lambda: self.game.set_cultivation(True))
        self.game.tick()
        self.assertEqual(self.game._world.player.cultivation, 0)
        self.detect()
        player = self.game._world.player
        player.techniques = []
        self.assert_error_unchanged("technique_required", lambda: self.game.set_cultivation(True))
        player.techniques = ["basic_breathing"]
        self.game.set_cultivation(True)
        gain = round(.35 * self.game.snapshot()["player"]["root_efficiency"] * self.game.snapshot()["current_tile"]["spirit_density"], 2)
        self.game.tick()
        self.assertEqual(player.cultivation, gain)

    def test_cultivation_sets_are_idempotent_and_blocked_move_keeps_action(self):
        before = self.game.snapshot()
        self.assertEqual(before, self.game.set_cultivation(False))
        self.detect()
        self.game.set_cultivation(True)
        before, rng = self.game.snapshot(), self.game._rng.getstate()
        self.assertEqual(before, self.game.set_cultivation(True))
        self.assertEqual(rng, self.game._rng.getstate())
        player = self.game._world.player
        self.game._world.tiles[player.y][player.x + 1].blocked = True
        result = self.game.move_player(1, 0)
        self.assertEqual(result["player"]["action_state"], "吐纳")
        self.game.move_player(-1, 0)
        self.assertEqual(self.game._world.player.action_state, "探索")

    def test_breakthrough_checks_order_and_exact_threshold(self):
        self.assert_error_unchanged("realm_not_available", lambda: self.game.breakthrough("qi_2"))
        self.assert_error_unchanged("root_not_revealed", lambda: self.game.breakthrough("qi_1"))
        self.detect()
        player = self.game._world.player
        player.techniques = []
        self.assert_error_unchanged("technique_required", lambda: self.game.breakthrough("qi_1"))
        player.techniques = ["basic_breathing"]
        player.cultivation = 99
        self.assert_error_unchanged("insufficient_cultivation", lambda: self.game.breakthrough("qi_1"))
        self.game.set_cultivation(True)
        player.cultivation = 100
        self.assertTrue(self.game.snapshot()["progression"]["can_breakthrough"])
        rng = self.game._rng.getstate()
        result = self.game.breakthrough("qi_1")
        self.assertEqual((player.realm_id, player.cultivation, player.hp, player.mp), ("qi_1", 0, 130, 50))
        self.assertEqual(player.action_state, "探索")
        self.assertTrue(player.first_breakthrough)
        self.assertFalse(result["progression"]["next_realm_available"])
        self.assertEqual(rng, self.game._rng.getstate())

    def test_breakthrough_concurrent_repeat_no_double_deduction_or_healing(self):
        self.detect()
        self.game._world.player.cultivation = 123.45
        with ThreadPoolExecutor(max_workers=4) as pool:
            snapshots = list(pool.map(lambda _: self.game.breakthrough("qi_1"), range(8)))
        self.assertTrue(all(s == snapshots[0] for s in snapshots))
        self.assertEqual(self.game._world.player.cultivation, 23.45)
        self.game._world.player.hp = 10
        before = self.game.snapshot()
        self.assertEqual(before, self.game.breakthrough("qi_1"))
        self.assert_error_unchanged("realm_not_available", lambda: self.game.breakthrough("qi_2"))

    def test_cultivation_stops_exactly_at_cap_without_auto_breakthrough(self):
        self.detect()
        self.game._world.player.cultivation = 99.99
        self.game.set_cultivation(True)
        for _ in range(10):
            self.game.tick()
        self.assertEqual(self.game._world.player.realm_id, "mortal")
        self.assertEqual(self.game._world.player.cultivation, 100)
        self.assertEqual(self.game._world.player.action_state, "探索")
        self.assertFalse(self.game.snapshot()["progression"]["can_cultivate"])
        self.assertTrue(self.game.snapshot()["progression"]["can_breakthrough"])
        self.assert_error_unchanged("cultivation_capped", lambda: self.game.set_cultivation(True))

    def test_qi_cap_and_legacy_surplus_survive_save_reload(self):
        self.detect()
        self.game._world.player.cultivation = 123.45
        self.assert_error_unchanged("cultivation_capped", lambda: self.game.set_cultivation(True))
        self.game.breakthrough("qi_1")
        self.game._world.player.cultivation = 239.99
        self.game.set_cultivation(True)
        self.game.tick()
        self.assertEqual(self.game._world.player.cultivation, 240)
        saved = self.game.export_save()
        self.game.import_save(saved)
        for _ in range(10):
            self.game.tick()
        self.assertEqual(self.game._world.player.cultivation, 240)
        self.assert_error_unchanged("cultivation_capped", lambda: self.game.set_cultivation(True))

    def test_pause_freezes_world_and_rng_and_rejects_commands(self):
        self.detect()
        self.game.set_cultivation(True)
        before = self.game.set_paused(True)
        rng = self.game._rng.getstate()
        for _ in range(10):
            self.game.tick()
        self.assertEqual(before, self.game.snapshot())
        self.assertEqual(before, self.game.set_paused(True))
        self.assertEqual(rng, self.game._rng.getstate())
        for action in (lambda: self.game.move_player(1, 0), lambda: self.game.set_cultivation(False),
                       lambda: self.game.breakthrough("qi_1"), lambda: self.game.interact("root_stone_001")):
            self.assert_error_unchanged("world_paused", action)
        self.game.set_paused(False)
        self.game.tick()
        self.assertEqual(self.game._world.tick, 1)
        self.assertGreater(self.game._world.player.cultivation, 0)

    def test_direct_command_types_reject_booleans_as_ints(self):
        for action in (lambda: self.game.move_player(True, 0), lambda: self.game.move_player(0, 1.2),
                       lambda: self.game.set_cultivation(1), lambda: self.game.set_paused("yes"),
                       lambda: self.game.breakthrough(None), lambda: self.game.interact([])):
            self.assert_error_unchanged("invalid_request", action)


if __name__ == "__main__":
    unittest.main()
