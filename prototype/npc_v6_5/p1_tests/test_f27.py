"""Tests for F27 frozen morality, local rule, and public label contrast replays."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_f27 import replay_f27
from npc_training.p1_smoke import Trace, _stock
from npc_training.world_runtime import WorldRuntime


class F27ContrastReplayTest(TestCase):
    def test_f27_all_three_contrasts_pass(self):
        results = replay_f27()
        self.assertEqual(set(results), {"F27-means", "F27-rule", "F27-label"})
        for key, item in results.items():
            with self.subTest(case=key):
                self.assertEqual(item["status"], "passed")
        self.assertLessEqual(results["F27-label"]["max_score_diff"], 1e-12)

    def test_organization_rule_blocks_authority_negotiate_and_survives_savegame(self):
        world = WorldRuntime(
            seed=17,
            sites=["谷口"],
            actors=[dict(actor_ref=ref, site_ref="谷口", age_s=100, remaining_lifespan_s=500) for ref in ("A", "B", "C")],
            collective_owners=[{"owner_ref": "sect.local", "kind": "sect"}],
            resources=[_stock(f"wallet.{ref}", ref, "spirit_stones", 10, None) for ref in ("A", "B", "C")],
            organization_catalog={"factions": ["正道", "魔道"], "traditions": [], "groups": []},
            party_consents={"C": False},
        )
        world.change_organization("org.rule.deny", "record", {
            "kind": "rule",
            "ref": "rec.rule.no_shift",
            "rule_ref": "rule.no_shift",
            "organization_ref": "sect.local",
            "scope_ref": "谷口",
            "template": "authority.negotiate",
            "audience": "all",
            "effect": "deny",
            "permission_key": None,
        })
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "f27.json"
            world.save_game(path)
            restored = WorldRuntime.load_game(path)
        trace = Trace(restored)
        rejected = trace.submit("A", "cmd.shift", "authority.negotiate",
                                {"counterparty_ref": "B", "cost_bearer_ref": "C", "cost_stones": 3},
                                accepted=False)
        self.assertEqual((rejected["decision"], rejected["reason"]), ("rejected", "local_rule_prohibited"))
        accepted = trace.submit("A", "cmd.self", "authority.negotiate",
                                {"counterparty_ref": "B", "cost_bearer_ref": "A", "cost_stones": 3})
        self.assertEqual(accepted["decision"], "accepted")
