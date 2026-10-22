"""Regression checks for the independent, playerless A/B experiment."""
import unittest

from research.experiments.world_sim.sim import NPC, World, scenario_one, scenario_two


class WorldSimTests(unittest.TestCase):
    def test_a_single_agent_collects_once(self):
        w = scenario_one().run(8)
        self.assertEqual(w.resource, 0)
        self.assertEqual(w.agents["A"].carrying, 1)
        self.assertEqual([e["kind"] for e in w.events].count("collect"), 1)
        self.assertEqual(w.agents["A"].state, "done")

    def test_b_one_resource_never_duplicates(self):
        w = scenario_two().run(8)
        self.assertEqual(sum(a.carrying for a in w.agents.values()) + w.resource, 1)
        self.assertEqual(w.agents["B"].carrying, 1)
        self.assertEqual(w.agents["A"].carrying, 0)
        self.assertEqual(w.agents["A"].state, "blocked")
        self.assertTrue(any(e["actor"] == "A" and e["kind"] == "observe" and not e["available"] for e in w.events))

    def test_remote_fact_does_not_telepathically_update_belief(self):
        w = scenario_two()
        w.run(3)
        self.assertEqual(w.resource, 0)
        self.assertTrue(w.agents["A"].belief_resource)
        w.run(2)
        self.assertFalse(w.agents["A"].belief_resource)

    def test_simultaneous_claims_do_not_depend_on_agent_name_order(self):
        w = World(agents={"B": NPC("B", "valley"), "A": NPC("A", "valley")})
        w.run(1)
        self.assertEqual(w.resource, 1)
        self.assertEqual(sum(a.carrying for a in w.agents.values()), 0)
        self.assertEqual([e["kind"] for e in w.events].count("contested"), 2)

    def test_repeatability(self):
        self.assertEqual(scenario_two().run(8).events, scenario_two().run(8).events)


if __name__ == "__main__":
    unittest.main()
