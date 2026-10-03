import unittest

from backend.game_state import GameState


class GameStateTests(unittest.TestCase):
    def setUp(self):
        self.game = GameState(seed=12345)

    def unlock_cultivation(self, game):
        game.move_player(1, 0)
        game.interact("root_stone_001")
        game.move_player(-1, 0)

    def test_seed_reproduces_world_and_simulation(self):
        other = GameState(seed=12345)
        self.assertEqual(self.game.snapshot(), other.snapshot())
        self.unlock_cultivation(self.game)
        self.unlock_cultivation(other)
        self.game.set_cultivation(True)
        other.set_cultivation(True)
        for _ in range(30):
            self.game.tick()
            other.tick()
        self.assertEqual(self.game.snapshot(), other.snapshot())
        self.assertNotEqual(self.game.snapshot()["map"], GameState(seed=67890).snapshot()["map"])

    def test_characters_stay_on_legal_tiles_across_ticks(self):
        for seed in (1, 12345, 20260721):
            with self.subTest(seed=seed):
                game = GameState(seed=seed)
                for _ in range(100):
                    game.tick()
                    world = game._world
                    characters = [world.player, *world.npcs]
                    for character in characters:
                        self.assertTrue(0 <= character.x < world.width)
                        self.assertTrue(0 <= character.y < world.height)
                        self.assertFalse(world.tiles[character.y][character.x].blocked)
                    npc_positions = [(npc.x, npc.y) for npc in world.npcs]
                    self.assertEqual(len(npc_positions), len(set(npc_positions)))
                    self.assertNotIn((world.player.x, world.player.y), npc_positions)
                self.assertEqual(game.snapshot()["time"]["tick"], 100)

    def test_map_edges_and_blocked_terrain_prevent_movement(self):
        # Controlled placement exercises boundaries without depending on map layout.
        player = self.game._world.player
        for x, y, dx, dy in ((0, 10, -1, 0), (47, 10, 1, 0),
                              (10, 0, 0, -1), (10, 47, 0, 1)):
            with self.subTest(position=(x, y), direction=(dx, dy)):
                player.x, player.y = x, y
                result = self.game.move_player(dx, dy)
                self.assertEqual((result["player"]["x"], result["player"]["y"]), (x, y))
        player.x, player.y = 24, 24
        self.game._world.tiles[24][25].blocked = True
        result = self.game.move_player(1, 0)
        self.assertEqual((result["player"]["x"], result["player"]["y"]), (24, 24))

    def test_successful_movement_stops_cultivation(self):
        self.unlock_cultivation(self.game)
        self.game.set_cultivation(True)
        result = self.game.move_player(1, 0)
        self.assertEqual(result["player"]["x"], 25)
        self.assertEqual(result["player"]["action_state"], "探索")
        self.game.tick()
        self.assertEqual(self.game.snapshot()["player"]["cultivation"], 0)

    def test_exploring_does_not_increase_cultivation(self):
        for _ in range(20):
            self.game.tick()
        self.assertEqual(self.game.snapshot()["player"]["cultivation"], 0)
        self.unlock_cultivation(self.game)
        self.game.set_cultivation(True)
        self.game.tick()
        self.assertGreater(self.game.snapshot()["player"]["cultivation"], 0)
        self.game.set_cultivation(False)
        before = self.game.snapshot()["player"]["cultivation"]
        self.game.tick()
        self.assertEqual(self.game.snapshot()["player"]["cultivation"], before)

    def test_spirit_density_changes_actual_tick_gain(self):
        low, high = GameState(seed=12345), GameState(seed=12345)
        for game, density in ((low, 1.0), (high, 2.0)):
            self.unlock_cultivation(game)
            player = game._world.player
            game._world.tiles[player.y][player.x].spirit_density = density
            game.set_cultivation(True)
            game.tick()
        self.assertAlmostEqual(high.snapshot()["player"]["cultivation"],
                               low.snapshot()["player"]["cultivation"] * 2, delta=0.01)
        self.assertGreater(low.snapshot()["player"]["cultivation"], 0)

    def test_snapshot_mutation_cannot_change_game(self):
        original = self.game.snapshot()
        modified = self.game.snapshot()
        modified["player"]["x"] = -999
        modified["npcs"][0]["hp"] = -999
        modified["npcs"][0]["root_elements"].append("fake")
        modified["npcs"][0]["techniques"].append("fake")
        modified["interactions"][0]["x"] = -999
        modified["map"]["tiles"][24][24]["blocked"] = True
        modified["log"].append("external mutation")
        modified["progression"]["required"] = -1
        self.assertEqual(original, self.game.snapshot())
