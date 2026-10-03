import unittest
from concurrent.futures import ThreadPoolExecutor

from backend.combat import create_combat, ENEMY_ID
from backend.game_state import GameState, GameRuleError


class CombatTests(unittest.TestCase):
    def setUp(self):
        self.game = GameState(seed=503)
        self.world = self.game._world
        self.player = self.world.player
        self.combat = self.world.combat
        self.player.realm_id = "qi_1"
        self.player.first_breakthrough = True
        self.player.root_revealed = True
        self.player.intro_granted = True
        self.player.techniques = ["basic_breathing"]
        realm = self.game._realms["qi_1"][1]
        self.player.hp = self.player.max_hp = realm["max_hp"]
        self.player.mp = self.player.max_mp = realm["max_mp"]
        self.player.x, self.player.y = self.combat.enemy_x, self.combat.enemy_y + 1

    def ticks(self, count):
        for _ in range(count):
            self.game.tick()

    def assert_rejected(self, code, action):
        facts, rng = self.game.snapshot(), self.game._rng.getstate()
        with self.assertRaises(GameRuleError) as raised:
            action()
        self.assertEqual(code, raised.exception.code)
        self.assertEqual(facts, self.game.snapshot())
        self.assertEqual(rng, self.game._rng.getstate())

    def test_placement_preserves_existing_facts_and_rng(self):
        fresh = GameState(seed=503)
        fresh._world.combat = None
        before = fresh._rng.getstate()
        a, b = create_combat(fresh._world), create_combat(fresh._world)
        self.assertEqual(a, b)
        self.assertEqual(before, fresh._rng.getstate())
        occupied = {(c.x, c.y) for c in [fresh._world.player, *fresh._world.npcs]}
        occupied.update((i["x"], i["y"]) for i in fresh._world.interactions)
        self.assertNotIn((a.enemy_x, a.enemy_y), occupied)
        self.assertNotIn((a.camp_x, a.camp_y), occupied)
        self.assertNotEqual((a.enemy_x, a.enemy_y), (a.camp_x, a.camp_y))

    def test_attack_requirements_leave_facts_unchanged(self):
        self.assert_rejected("invalid_request", lambda: self.game.start_combat(True))
        self.assert_rejected("target_not_found", lambda: self.game.start_combat("missing"))
        self.player.realm_id = "mortal"
        self.assert_rejected("realm_required", lambda: self.game.start_combat(ENEMY_ID))
        self.player.realm_id = "qi_1"
        self.player.y += 1
        self.assert_rejected("out_of_range", lambda: self.game.start_combat(ENEMY_ID))
        self.game.set_paused(True)
        self.assert_rejected("world_paused", lambda: self.game.start_combat(ENEMY_ID))

    def test_concurrent_start_does_not_accelerate_round(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.game.start_combat(ENEMY_ID), range(8)))
        self.assertEqual(2, self.combat.next_round_tick)
        self.ticks(1)
        self.game.start_combat(ENEMY_ID)
        self.assertEqual(72, self.combat.enemy_hp)
        self.ticks(1)
        self.assertEqual(60, self.combat.enemy_hp)
        self.assertEqual(self.player.max_hp - 8, self.player.hp)

    def test_victory_rewards_once_and_refresh_at_exact_tick(self):
        cultivation = self.player.cultivation = 240
        self.game.start_combat(ENEMY_ID)
        self.ticks(11)
        self.assertEqual(12, self.combat.enemy_hp)
        self.ticks(1)
        self.assertEqual((1, 1, "victory"), (self.combat.wins, self.combat.herbs, self.combat.result))
        self.assertEqual(0, self.combat.next_round_tick)
        self.assertEqual(self.player.max_hp - 40, self.player.hp)
        self.assert_rejected("enemy_unavailable", lambda: self.game.start_combat(ENEMY_ID))
        self.game.retreat()
        self.ticks(19)
        self.assertFalse(self.game.snapshot()["combat"]["enemy"]["alive"])
        self.ticks(1)
        self.assertTrue(self.game.snapshot()["combat"]["enemy"]["alive"])
        self.assertEqual((1, 1, cultivation), (self.combat.wins, self.combat.herbs, self.player.cultivation))
        self.game.start_combat(ENEMY_ID)

    def test_retreat_and_defeat_keep_resources_and_cultivation(self):
        self.combat.herbs = 2
        self.player.cultivation = 240
        self.player.hp = 20
        self.game.start_combat(ENEMY_ID)
        self.ticks(2)
        self.game.retreat()
        before = self.game.snapshot()
        self.game.retreat()
        self.assertEqual(before, self.game.snapshot())
        self.assertEqual(12, self.player.hp)
        self.assertEqual((self.combat.camp_x, self.combat.camp_y), (self.player.x, self.player.y))
        self.assertEqual((72, 14), (self.combat.enemy_hp, self.combat.respawn_tick))
        self.ticks(12)
        self.player.x, self.player.y = self.combat.enemy_x, self.combat.enemy_y + 1
        self.player.hp = 8
        self.game.start_combat(ENEMY_ID)
        self.ticks(2)
        self.assertEqual((1, "defeat", 0, 2, 240),
                         (self.player.hp, self.combat.result, self.combat.wins, self.combat.herbs, self.player.cultivation))

    def test_combat_excludes_other_actions_and_pause_freezes_rng(self):
        self.game.start_combat(ENEMY_ID)
        for action in [lambda: self.game.move_player(1, 0), lambda: self.game.set_cultivation(True),
                       lambda: self.game.set_cultivation(False), lambda: self.game.interact("root_stone_001"),
                       lambda: self.game.breakthrough("qi_1"), lambda: self.game.set_rest(True), self.game.use_herb]:
            self.assert_rejected("combat_active", action)
        self.game.set_paused(True)
        before, rng = self.game.snapshot(), self.game._rng.getstate()
        self.ticks(20)
        self.assertEqual(before, self.game.snapshot())
        self.assertEqual(rng, self.game._rng.getstate())
        self.game.set_paused(False)
        self.ticks(2)
        self.assertEqual(60, self.combat.enemy_hp)

    def test_rest_herbs_and_mutual_exclusion(self):
        self.player.hp = self.player.max_hp - 10
        self.player.x, self.player.y = 10, 10
        self.assert_rejected("not_at_camp", lambda: self.game.set_rest(True))
        self.player.x, self.player.y = self.combat.camp_x, self.combat.camp_y
        self.game.set_rest(True)
        before = self.game.snapshot()
        self.game.set_rest(True)
        self.assertEqual(before, self.game.snapshot())
        self.ticks(1)
        self.assertEqual(self.player.max_hp - 2, self.player.hp)
        self.game.set_paused(True)
        self.ticks(10)
        self.assertEqual(self.player.max_hp - 2, self.player.hp)
        self.game.set_paused(False)
        self.ticks(1)
        self.assertEqual((self.player.max_hp, "探索"), (self.player.hp, self.player.action_state))
        self.combat.herbs = 1
        self.assert_rejected("health_full", self.game.use_herb)
        self.player.hp -= 10
        self.game.set_rest(True)
        self.game.use_herb()
        self.assertEqual((0, self.player.max_hp, "探索"), (self.combat.herbs, self.player.hp, self.player.action_state))
        self.player.hp -= 50
        self.assert_rejected("no_herbs", self.game.use_herb)
        self.combat.herbs = 1
        self.game.use_herb()
        self.assertEqual(self.player.max_hp - 10, self.player.hp)
        self.game.set_rest(True)
        self.game.set_cultivation(True)
        self.assertEqual("吐纳", self.player.action_state)

    def test_reserved_tiles_block_movement(self):
        self.game.move_player(0, -1)
        self.assertNotEqual((self.combat.enemy_x, self.combat.enemy_y), (self.player.x, self.player.y))
        self.ticks(120)
        reserved = {(self.combat.enemy_x, self.combat.enemy_y), (self.combat.camp_x, self.combat.camp_y)}
        self.assertTrue(all((npc.x, npc.y) not in reserved for npc in self.world.npcs))


if __name__ == "__main__":
    unittest.main()
