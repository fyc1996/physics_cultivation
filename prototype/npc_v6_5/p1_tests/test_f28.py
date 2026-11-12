"""Tests for F28 frozen allocation, oversight appeal, and remedy replays."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_f28 import replay_f28
from npc_training.p1_smoke import Trace, _stock
from npc_training.world_runtime import WorldRuntime


class F28OversightReplayTest(TestCase):
    def test_f28_all_four_combinations_pass(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            result = replay_f28(Path(tmp))
        self.assertEqual(result["case_id"], "F28")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(len(result["combinations"]), 4)
        enabled_favor = result["combinations"]["independent_review_enabled:favor"]
        self.assertEqual(enabled_favor["authority_state"]["reviews"]["review.allocation"]["finding"], "favoritism")
        self.assertEqual(len(enabled_favor["authority_state"]["remedies"]), 1)
        enabled_fair = result["combinations"]["independent_review_enabled:fair"]
        self.assertEqual(enabled_fair["authority_state"]["reviews"]["review.allocation"]["finding"], "no_favoritism")
        self.assertEqual(len(enabled_fair["authority_state"]["remedies"]), 0)
        disabled_favor = result["combinations"]["independent_review_disabled:favor"]
        self.assertEqual(disabled_favor["authority_state"]["reviews"]["review.allocation"]["status"], "unavailable")
        self.assertIsNone(disabled_favor["authority_state"]["reviews"]["review.allocation"]["finding"])
        self.assertEqual(disabled_favor["remedy_guard"]["decision"], "rejected")

    def test_unauthorized_allocation_and_missing_receipt_are_rejected(self):
        world = WorldRuntime(
            seed=17,
            sites=["谷口"],
            actors=[dict(actor_ref=ref, site_ref="谷口", age_s=100, remaining_lifespan_s=500) for ref in ("A", "B", "C")],
            resources=[
                *(_stock(f"wallet.{ref}", ref, "spirit_stones", 10, None) for ref in ("A", "B", "C")),
                _stock("lot.shared", "A", "cultivation_material", 3, "谷口"),
            ],
            oversight={"independent_review": True},
            allocation_authority=["A"],
            extra_entities=("allocation.1",),
        )
        trace = Trace(world)
        # B has no allocation authority
        unauth = trace.submit("B", "cmd.unauth", "authority.allocate", {
            "lot_ref": "lot.shared", "allocation_ref": "allocation.1",
            "allocations": {"B": 1, "C": 2}, "policy": "fair",
        }, accepted=False)
        self.assertEqual(unauth["reason"], "unauthorized_allocation")
        # A allocates properly
        trace.submit("A", "cmd.alloc", "authority.allocate", {
            "lot_ref": "lot.shared", "allocation_ref": "allocation.1",
            "allocations": {"B": 2, "C": 1}, "policy": "favor",
        })
        # B cannot use C's private receipt to appeal
        bad_evidence = trace.submit("B", "cmd.bad_appeal", "authority.appeal", {
            "allocation_ref": "allocation.1", "evidence_ref": "allocation.receipt.c",
        }, accepted=False)
        self.assertEqual(bad_evidence["reason"], "missing_allocation_evidence")
