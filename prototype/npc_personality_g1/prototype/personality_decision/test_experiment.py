import unittest
from dataclasses import replace

from prototype.personality_decision.decision import (
    CANDIDATE_FIELDS, PERSONALITY, STATE_FIELDS, VALUES, encode, rank, utility,
)
from prototype.personality_decision.world import Loan, Offer, World


class DecisionContractTest(unittest.TestCase):
    def setUp(self):
        self.world = World.create(17, 4)

    def take(self, actor, kind):
        return next(c for c in self.world.observe(actor).candidates if c.kind == kind)

    def test_utility_matches_hand_calculation(self):
        self.assertAlmostEqual(utility(.25, .15, -.15, .05, .55), .03)
        self.assertAlmostEqual(utility(.25, .15, -.15, .05, .55, .5), -.07)

    def test_explicit_schema_and_hidden_state_isolation(self):
        before = self.world.observe(0)
        self.world.actors[1].wealth += 400
        self.world.actors[1].faction = "魔道"
        self.world.actors[0].faction = "正道"
        after = self.world.observe(0)
        self.assertEqual(before, after)
        self.assertEqual(len(PERSONALITY), 15)
        self.assertEqual(len(VALUES), 10)
        self.assertEqual((len(STATE_FIELDS), len(CANDIDATE_FIELDS)), (128, 96))
        self.assertEqual(encode(before), encode(after))

    def test_candidate_permutation_preserves_rank(self):
        obs = self.world.observe(0)
        self.assertEqual(rank(obs), rank(replace(obs, candidates=obs.candidates[::-1])))

    def test_stale_selection_never_spends_resources(self):
        obs = self.world.observe(0)
        wait = self.take(0, "wait")
        self.world.commit(0, obs.revision, wait.id)
        with self.assertRaises(ValueError):
            self.world.commit(0, obs.revision, wait.id)

    def test_uncertain_request_can_be_proposed_then_fail(self):
        self.world.actors[0].herbs = 1
        self.world.actors[1].herbs = 0
        trade = self.take(0, "trade")
        self.world.commit(0, self.world.revision, trade.id)
        self.assertIn("decline", {c.kind for c in self.world.observe(1).candidates})
        self.assertNotIn("accept", {c.kind for c in self.world.observe(1).candidates})

    def test_counteroffer_requires_confirmation_and_refunds_once_after_load(self):
        self.world.offer = Offer("loan", 0, 1, 4, 6, 6)
        total = self.world.money()
        counter = self.take(1, "counter")
        event = self.world.commit(1, self.world.revision, counter.id)
        self.assertEqual(event.kind, "counter")
        self.assertEqual(self.world.money(), total)
        self.assertIsNone(self.world.loan)
        accept = self.take(0, "accept")
        self.world.commit(0, self.world.revision, accept.id)
        self.assertIsNotNone(self.world.loan)
        restored = World.loads(self.world.dumps())
        for world in (self.world, restored):
            for _ in range(12):
                world.commit(2, world.revision, "wait")
                self.assertEqual(world.money(), total)
        self.assertEqual(restored.dumps(), self.world.dumps())
        self.assertEqual(sum(e.kind == "returned" for e in restored.events), 1)

    def test_decline_leaves_resources_and_updates_only_observers(self):
        self.world.offer = Offer("loan", 0, 1, 4, 6, 6)
        total = self.world.money()
        self.world.commit(1, self.world.revision, "decline")
        self.assertIsNone(self.world.offer)
        self.assertEqual(self.world.money(), total)
        self.assertEqual(self.world.actors[2].experience, {})

    def test_moral_principle_distinguishes_conditional_and_factual_evidence(self):
        actor = self.world.actors[0]
        actor.moral = "absolute"
        self.assertNotIn("pressure", {c.kind for c in self.world.observe(0).candidates})
        actor.moral = "conditional"
        self.assertNotIn("pressure", {c.kind for c in self.world.observe(0).candidates})
        actor.knowledge["0"] = .92
        self.assertIn("pressure", {c.kind for c in self.world.observe(0).candidates})
        actor.moral = "permissive"
        actor.knowledge.clear()
        self.assertIn("pressure", {c.kind for c in self.world.observe(0).candidates})


class ExperimentTrainingTest(unittest.TestCase):
    def test_corpus_groups_and_counterfactual_pairs_are_disjoint(self):
        from prototype.personality_decision.data import corpus, sample_groups
        splits = sample_groups(100)
        self.assertEqual([len(ids) for ids in splits.values()], [80, 10, 10])
        self.assertEqual(len(set().union(*splits.values())), 100)
        rows = list(corpus(range(2), 50))
        self.assertEqual(len(rows), 100)
        paired = [r for r in rows if r["cf"]]
        self.assertGreater(len(paired), 0)
        for low, high in zip(paired[::2], paired[1::2]):
            self.assertEqual(low["world_group"], high["world_group"])
            self.assertEqual(low["cf"], high["cf"])
            self.assertEqual(sum(a != b for a, b in zip(low["raw_traits"], high["raw_traits"])), 1)
            self.assertEqual(low["candidate_ids"], high["candidate_ids"])

    def test_declined_proposal_never_labels_fulfillment(self):
        from prototype.personality_decision.data import trial
        world = World.create(3, 4)
        world.actors[0].site = world.actors[1].site
        world.actors[0].wealth = 30
        world.loan = Loan(2, 1, 6, 9)
        candidate = next(c for c in world.observe(0).candidates if c.id == "loan")
        before = world.dumps()
        outcomes = trial(world, 0, candidate, 42)
        self.assertEqual(outcomes[0], 0.)
        self.assertIsNone(outcomes[1])
        self.assertEqual(before, world.dumps())


class WorldContinuationTest(unittest.TestCase):
    def test_autonomous_resume_preserves_schedule(self):
        from prototype.personality_decision.__main__ import simulate
        full, full_world, _ = simulate(601, 72, 20, rank)
        _, partial, _ = simulate(601, 31, 20, rank)
        _, resumed, _ = simulate(601, 41, 20, rank, World.loads(partial.dumps()))
        self.assertEqual(full_world.dumps(), resumed.dumps())
        self.assertEqual(full["invariant_violations"], 0)

    def test_lender_moving_does_not_move_furnace_in_use(self):
        world = World.create(17, 4)
        world.offer = Offer("loan", 0, 1, 4, 6, 6)
        world.commit(1, world.revision, "accept")
        previous = world.observe(0).resources[-1]
        world.commit(1, world.revision, "travel:1")
        self.assertEqual(world.observe(0).resources[-1], previous)

    def test_cancel_clears_terms_without_charging(self):
        world = World.create(17, 4)
        world.offer = Offer("loan", 0, 1, 4, 6, 6)
        money = world.money()
        self.assertEqual(world.commit(0, world.revision, "cancel").kind, "cancel")
        self.assertIsNone(world.offer)
        self.assertIsNone(world.loan)
        self.assertEqual(world.money(), money)

    def test_new_facts_require_actor_to_investigate(self):
        world = World.create(17, 4)
        before = world.observe(0)
        world.site_signals[0] = .98
        self.assertEqual(before, world.observe(0))
        world.commit(0, world.revision, "investigate")
        self.assertTrue(world.observe(0).evidence_known)
        self.assertFalse(world.observe(1).evidence_known)

class RuntimeModelTest(unittest.TestCase):
    def test_padding_does_not_enter_list_loss(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch is required for model tests")

        from prototype.personality_decision.data import corpus
        from prototype.personality_decision.learning import TwoTower, dataset, ranking_loss

        rows = list(corpus(range(1), 12, run_trials=False))
        data = dataset(rows)
        network = TwoTower(1)
        initial = ranking_loss(network, data, hybrid=True)
        data["candidate"][~data["valid"]] = 999.
        data["teacher"][~data["valid"]] = 999.
        changed = ranking_loss(network, data, hybrid=True)
        self.assertTrue(torch.isfinite(initial))
        torch.testing.assert_close(initial, changed)

    def test_checkpoint_with_bad_checksum_uses_rules(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch is required for model tests")

        from pathlib import Path
        from tempfile import TemporaryDirectory
        from prototype.personality_decision.decision import FEATURE_VERSION
        from prototype.personality_decision.learning import Policy, TwoTower

        with TemporaryDirectory(dir="prototype/personality_decision") as directory:
            checkpoint = Path(directory) / "seed.pt"
            torch.save({"feature_version": FEATURE_VERSION, "m1": TwoTower(6).state_dict(),
                        "m0": TwoTower(1).state_dict(), "outcome_supported": (True,) * 6}, checkpoint)
            checkpoint.with_suffix(".manifest.json").write_text('{"sha256":"invalid"}', encoding="utf-8")
            decision = Policy.load(checkpoint, "hybrid")
            self.assertIsNone(decision.outcome)
            self.assertIsNone(decision.residual)
            obs = World.create(17, 4).observe(0)
            self.assertEqual(decision.decide(obs), rank(obs))

    def test_network_inference_is_identical_after_candidate_reordering(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch is required for model tests")

        from prototype.personality_decision.learning import Policy, TwoTower

        torch.manual_seed(42)
        policy = Policy(TwoTower(6).eval(), TwoTower(1).eval(), (True,) * 6)
        observation = World.create(17, 4).observe(0)
        reordered = replace(observation, candidates=observation.candidates[::-1])
        self.assertEqual(policy.decide(observation), policy.decide(reordered))

class LoanTermsTest(unittest.TestCase):
    def test_lender_observes_full_terms_without_charging_lender(self):
        world = World.create(17, 4)
        world.offer = Offer("loan", 0, 1, 4, 6, 6)
        first = next(c for c in world.observe(1).candidates if c.id == "accept")
        self.assertEqual((first.fee, first.deposit, first.q), (4, 6, 0.))
        world.offer = replace(world.offer, fee=8)
        second = next(c for c in world.observe(1).candidates if c.id == "accept")
        self.assertGreater(second.values[4], first.values[4])

    def test_borrower_gets_a_turn_to_use_the_furnace_before_due(self):
        world = World.create(17, 20)
        world.next_actor = 5
        world.actors[0].herbs = 3
        world.offer = Offer("loan", 0, 1, 4, 6, 3)
        world.commit(1, world.revision, "accept")

        def choose_research(observation):
            return tuple(sorted(rank(observation), key=lambda item: item.id != "research"))

        event, _, _ = world.step(choose_research)
        self.assertEqual((event.actor, event.kind, world.actors[0].research), (0, "research", 3))
        self.assertEqual(world.next_actor, 5)
