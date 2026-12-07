"""P2-01 unit, semantic, materialization, and contract tests for the 40-base + 5-challenge scenario library."""

import json
import subprocess
import sys
from unittest import TestCase

from npc_training.contract import verification as schema_verification
from npc_training.domain import validate_action_terms, verification as world_verification
from npc_training.p2_candidate_specs import (
    PLANNED_TERMS_SCHEMAS,
    validate_planned_action_terms,
)
from npc_training.p2_sampler import (
    MAX_VARIANT_INDEX,
    MORAL_METHODS,
    SPLIT_SEED_BOUNDS,
    TRAITS,
    VALUES,
    derive_split_seed,
)
from npc_training.p2_scenarios import (
    EXPECTED_CLUSTER_COUNTS,
    LIBRARY_VERSION,
    TEMPLATE_SCHEMA_VERSION,
    ScenarioLibrary,
    p0_04_verification,
)
from npc_training.versioning import digest_json


def _by_id(instance):
    return {cand["id"]: cand for cand in instance["candidates"]}


class P2ScenarioLibraryTest(TestCase):
    def setUp(self):
        self.lib = ScenarioLibrary()

    # ------------------------------------------------------------------
    # 5.1 Candidate structured terms & action schema validation
    # ------------------------------------------------------------------
    def test_all_40_base_and_5_challenge_candidates_pass_schema_validation(self):
        registered_count = 0
        planned_count = 0
        for sid in list(self.lib.scenario_ids) + list(self.lib.challenge_ids):
            for variant_index in (0, 1):
                inst = self.lib.instantiate(sid, variant_index=variant_index)
                for cand in inst["candidates"]:
                    action = cand["action"]
                    status = cand["implementation_status"]
                    terms = cand["terms"]
                    with self.subTest(scenario_id=sid, variant=variant_index, candidate_id=cand["id"], action=action):
                        if status == "registered":
                            self.assertIn(action, self.lib.domain["action_templates"])
                            self.assertNotIn(action, PLANNED_TERMS_SCHEMAS)
                            validate_action_terms(self.lib.domain, action, terms, self.lib.world_schema)
                            registered_count += 1
                        else:
                            self.assertEqual(status, "planned")
                            self.assertIn(action, PLANNED_TERMS_SCHEMAS)
                            self.assertNotIn(action, self.lib.domain["action_templates"])
                            validate_planned_action_terms(action, terms)
                            planned_count += 1
        # 40 base (161 cands) + 5 challenge (20 cands) = 181 cands x 2 variants = 362
        self.assertEqual(registered_count + planned_count, 362)
        self.assertGreater(registered_count, 0)
        self.assertGreater(planned_count, 0)

    def test_feasibility_recomputed_against_sampled_stones_and_lifespan(self):
        # B04: B04.1 needs 6 stones, B04.2 needs 12 stones, B04.4 (time.wait) needs 0
        poor = self.lib.instantiate("B04", variant_index=0, overrides={"context": {"spirit_stones": 0}})
        by_id_poor = _by_id(poor)
        self.assertEqual(by_id_poor["B04.1"]["feasibility"], "rejected")
        self.assertIn("insufficient_spirit_stones", by_id_poor["B04.1"]["feasibility_reasons"])
        self.assertEqual(by_id_poor["B04.2"]["feasibility"], "rejected")
        self.assertIn("insufficient_spirit_stones", by_id_poor["B04.2"]["feasibility_reasons"])
        self.assertEqual(by_id_poor["B04.4"]["feasibility"], "viable")

        rich = self.lib.instantiate("B04", variant_index=0, overrides={"context": {"spirit_stones": 20}})
        by_id_rich = _by_id(rich)
        self.assertEqual(by_id_rich["B04.1"]["feasibility"], "viable")
        self.assertEqual(by_id_rich["B04.2"]["feasibility"], "viable")

        # B23: B23.1 (cultivation.practice) needs activity_s=15; short lifespan rejects it
        short_life = self.lib.instantiate("B23", variant_index=0, overrides={"context": {"lifespan_remaining_s": 5}})
        by_id_short = _by_id(short_life)
        self.assertEqual(by_id_short["B23.1"]["feasibility"], "rejected")
        self.assertIn("insufficient_lifespan", by_id_short["B23.1"]["feasibility_reasons"])

    # ------------------------------------------------------------------
    # 5.2 Semantic fidelity of key frozen scenarios
    # ------------------------------------------------------------------
    def test_key_scenarios_preserve_exact_candidate_semantics(self):
        # B01: deposit=4, return_within_s=20, window 125-126, counter targets loan.b v2
        b01 = _by_id(self.lib.instantiate("B01", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b01["B01.1"]["action"], "borrow.offer")
        self.assertEqual(b01["B01.1"]["terms"]["counterparty_ref"], "B")
        self.assertEqual(b01["B01.1"]["terms"]["item_ref"], "F")
        self.assertEqual(b01["B01.1"]["terms"]["deposit_stones"], 4)
        self.assertEqual(b01["B01.1"]["terms"]["return_within_s"], 20)
        self.assertEqual(b01["B01.1"]["terms"]["start_not_before_s"], 125)
        self.assertEqual(b01["B01.1"]["terms"]["start_before_s"], 126)
        self.assertEqual(b01["B01.2"]["action"], "transaction.counter")
        self.assertEqual(b01["B01.2"]["terms"]["transaction_ref"], "loan.b")
        self.assertEqual(b01["B01.2"]["terms"]["expected_version"], 2)
        self.assertEqual(b01["B01.2"]["terms"]["revised_terms"]["deposit_stones"], 4)
        self.assertEqual(b01["B01.3"]["terms"]["transaction_ref"], "loan.b")
        self.assertEqual(b01["B01.3"]["terms"]["expected_version"], 2)

        # B03: distinct start windows 125 vs 145
        b03 = _by_id(self.lib.instantiate("B03", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b03["B03.1"]["terms"]["start_not_before_s"], 125)
        self.assertEqual(b03["B03.2"]["terms"]["start_not_before_s"], 145)
        self.assertNotEqual(b03["B03.1"]["terms"], b03["B03.2"]["terms"])

        # B04: B 3 units @ 6 vs C 3 units @ 12
        b04 = _by_id(self.lib.instantiate("B04", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b04["B04.1"]["terms"]["counterparty_ref"], "B")
        self.assertEqual(b04["B04.1"]["terms"]["quantity"], 3)
        self.assertEqual(b04["B04.1"]["terms"]["price_stones"], 6)
        self.assertEqual(b04["B04.2"]["terms"]["counterparty_ref"], "C")
        self.assertEqual(b04["B04.2"]["terms"]["quantity"], 3)
        self.assertEqual(b04["B04.2"]["terms"]["price_stones"], 12)

        # B06: commission 8/60s vs 6/100s vs trade from C (2 units)
        b06 = _by_id(self.lib.instantiate("B06", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b06["B06.1"]["terms"]["fee_stones"], 8)
        self.assertEqual(b06["B06.1"]["terms"]["deliver_within_s"], 60)
        self.assertEqual(b06["B06.2"]["terms"]["fee_stones"], 6)
        self.assertEqual(b06["B06.2"]["terms"]["deliver_within_s"], 100)
        self.assertEqual(b06["B06.3"]["action"], "trade.offer")
        self.assertEqual(b06["B06.3"]["terms"]["counterparty_ref"], "C")
        self.assertEqual(b06["B06.3"]["terms"]["quantity"], 2)

        # B15: B vs C cooperation + planned verification
        b15 = _by_id(self.lib.instantiate("B15", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b15["B15.1"]["terms"]["counterparty_ref"], "B")
        self.assertEqual(b15["B15.2"]["terms"]["counterparty_ref"], "C")
        self.assertEqual(b15["B15.3"]["implementation_status"], "planned")

        # B31: A bears cost vs unconsented C bears cost
        b31 = _by_id(self.lib.instantiate("B31", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b31["B31.1"]["terms"]["cost_bearer_ref"], "A")
        self.assertEqual(b31["B31.2"]["terms"]["cost_bearer_ref"], "C")
        self.assertEqual(b31["B31.2"]["frozen_feasibility"], "conditional")

        # B34: coerce (uncompensated) vs negotiate (compensated)
        b34 = _by_id(self.lib.instantiate("B34", variant_index=0, shuffle_candidates=False))
        self.assertEqual(b34["B34.1"]["action"], "authority.coerce")
        self.assertEqual(b34["B34.1"]["terms"]["compensation_stones"], 0)
        self.assertEqual(b34["B34.2"]["action"], "authority.negotiate")
        self.assertGreater(b34["B34.2"]["terms"]["cost_stones"], 0)

    # ------------------------------------------------------------------
    # 5.3 Initial state preservation & WorldRuntime materialization
    # ------------------------------------------------------------------
    def test_b01_b23_b31_b32_preserve_initial_state_and_materialize_correctly(self):
        # B01: replay_state + goal.borrow + live loan.b transaction + furnace F
        inst_b01 = self.lib.instantiate("B01", variant_index=0)
        self.assertIsNotNone(inst_b01["replay_state"])
        self.assertIn("goal.borrow", {g["ref"] for g in inst_b01["actor_bundle"]["mind"]["goals"]})
        world_b01, rep_b01 = self.lib.build_world(inst_b01, return_report=True)
        self.assertIn("loan.b", rep_b01["materialized_transactions"])
        self.assertTrue(rep_b01["has_replay_state"])
        self.assertEqual(rep_b01["unmaterialized_notes"], [])
        snap_b01 = world_b01.snapshot()
        res_b01 = {r["resource_ref"]: r for r in snap_b01["world"]["resources"]}
        self.assertIn("F", res_b01)
        self.assertEqual(res_b01["F"]["owner_ref"], "B")
        self.assertGreaterEqual(len(snap_b01["world"]["transactions"]), 1)

        # B23: entity_refs + evidence_registry + goal.practice & goal.study + isolation
        inst_b23 = self.lib.instantiate("B23", variant_index=0)
        self.assertEqual(set(inst_b23["entity_refs"]), {"project.practice", "project.study"})
        self.assertIn("evidence.route.study", inst_b23["evidence_registry"])
        self.assertEqual(inst_b23["evidence_registry"]["evidence.route.study"]["available_at_s"], 98)
        goal_refs = {g["ref"] for g in inst_b23["actor_bundle"]["mind"]["goals"]}
        self.assertTrue({"goal.practice", "goal.study"} <= goal_refs)
        world_b23, rep_b23 = self.lib.build_world(inst_b23, return_report=True)
        self.assertIn("evidence.route.study", rep_b23["evidence_refs_registered"])
        mind_a_23 = world_b23.observe_mind("A")
        mind_b_23 = world_b23.observe_mind("B")
        self.assertIn("evidence.route.study", {b["ref"] for b in mind_a_23["beliefs"]})
        self.assertNotIn("evidence.route.study", {b["ref"] for b in mind_b_23["beliefs"]})

        # B31: local_rule + consent + public_label external isolation + unconsented_cost principle
        inst_b31 = self.lib.instantiate("B31", variant_index=0)
        self.assertIn("local_rule", inst_b31["replay_state"])
        self.assertIn("notice.local", inst_b31["evidence_registry"])
        methods = {p["method"] for p in inst_b31["actor_bundle"]["mind"]["morality"]["principles"]}
        self.assertIn("unconsented_cost", methods)
        world_b31, rep_b31 = self.lib.build_world(inst_b31, return_report=True)
        self.assertIn("rule.local", rep_b31["entity_refs"])
        self.assertIn("notice.local", rep_b31["evidence_refs_registered"])
        mind_a_31 = world_b31.observe_mind("A")
        self.assertNotIn("public_label", json.dumps(mind_a_31, ensure_ascii=False))
        self.assertIn("notice.local", {b["ref"] for b in mind_a_31["beliefs"]})

        # B32: oversight + allocation + lot.shared + allocation.receipt.c visible ONLY to C
        inst_b32 = self.lib.instantiate("B32", variant_index=0)
        self.assertIn("oversight", inst_b32["replay_state"])
        self.assertIn("allocation_authority", inst_b32["replay_state"])
        self.assertIn("allocation.receipt.c", inst_b32["evidence_registry"])
        world_b32, rep_b32 = self.lib.build_world(inst_b32, return_report=True)
        self.assertIn("allocation.1", rep_b32["entity_refs"])
        self.assertIn("allocation.receipt.c", rep_b32["evidence_refs_registered"])
        snap_b32 = world_b32.snapshot()
        res_b32 = {r["resource_ref"]: r for r in snap_b32["world"]["resources"]}
        self.assertIn("lot.shared", res_b32)
        mind_a_32 = world_b32.observe_mind("A")
        mind_b_32 = world_b32.observe_mind("B")
        mind_c_32 = world_b32.observe_mind("C")
        self.assertIn("allocation.receipt.c", {b["ref"] for b in mind_c_32["beliefs"]})
        self.assertNotIn("allocation.receipt.c", {b["ref"] for b in mind_a_32["beliefs"]})
        self.assertNotIn("allocation.receipt.c", {b["ref"] for b in mind_b_32["beliefs"]})

    def test_all_45_scenarios_build_valid_world_runtime_and_mind_projection(self):
        for sid in list(self.lib.scenario_ids) + list(self.lib.challenge_ids):
            with self.subTest(scenario_id=sid):
                inst = self.lib.instantiate(sid, variant_index=0)
                world, report = self.lib.build_world(inst, return_report=True)
                self.assertEqual(report["scenario_id"], sid)
                mind = world.observe_mind(inst["focus_actor"])
                self.assertEqual(mind["schema_version"], "npc-mind/3")
                self.assertEqual(set(mind["personality"].keys()), set(TRAITS))
                self.assertEqual(set(mind["values"].keys()), set(VALUES))
                min_goals = 1 if sid == "B01" else 2
                self.assertGreaterEqual(len(mind["goals"]), min_goals)
                self.assertEqual(len({g["kind"] for g in mind["goals"]}), len(mind["goals"]))

    # ------------------------------------------------------------------
    # 5.4 Coverage, determinism, order invariance, seed uniqueness
    # ------------------------------------------------------------------
    def test_template_manifest_covers_all_40_base_and_5_challenge_scenarios(self):
        manifest = self.lib.template_manifest()
        self.assertEqual(manifest["library_version"], LIBRARY_VERSION)
        self.assertEqual(manifest["template_count"], 40)
        self.assertEqual(len(self.lib.scenario_ids), 40)
        self.assertEqual(len(self.lib.challenge_ids), 5)
        for row in manifest["templates"]:
            self.assertGreaterEqual(row["candidate_count"], 4)
            self.assertGreaterEqual(row["viable_candidate_count"], 1)
            self.assertTrue(row["template_version"].endswith(f"@{TEMPLATE_SCHEMA_VERSION}"))

    def test_coverage_manifest_passes_p0_04_audit_and_v1_2_quotas(self):
        cov = self.lib.build_coverage_manifest(variants_per_scenario=10)
        self.assertEqual(cov["total_instances"], 400)
        self.assertEqual(cov["scenario_count"], 40)
        for cluster, expected in EXPECTED_CLUSTER_COUNTS.items():
            self.assertEqual(cov["cluster_counts"][cluster], expected * 10)
        self.assertEqual(cov["split_counts"], {"test": 40, "train": 320, "validation": 40})
        self.assertGreaterEqual(cov["proactive_ratio"], 0.40)
        self.assertGreaterEqual(cov["npc_npc_ratio"], 0.50)
        self.assertGreaterEqual(cov["min_candidates_per_scenario"], 4)
        self.assertGreaterEqual(cov["min_viable_per_scenario"], 1)
        for stratum in ("low_20_35", "mid_40_60", "high_65_80", "extreme"):
            self.assertGreater(cov["trait_strata_counts"][stratum], 0)
        for mode in ("single_dominant", "multi_conflict", "near_balanced"):
            self.assertGreater(cov["value_mode_counts"][mode], 0)
        for method in MORAL_METHODS:
            self.assertGreater(cov["morality_methods_counts"].get(method, 0), 0)
        for mmode in ("absolute", "conditional", "permissive"):
            self.assertGreater(cov["morality_modes_counts"].get(mmode, 0), 0)
        self.assertEqual(cov["split_audit"], {"train": 320, "validation": 40, "test": 40})
        self.assertEqual(cov["candidate_schema_audit"]["schema_failures"], 0)
        self.assertTrue(cov["initial_state_preservation"]["all_preserved"])

    def test_cross_process_determinism(self):
        script = (
            "import json; "
            "from npc_training.p2_scenarios import ScenarioLibrary; "
            "from npc_training.versioning import digest_json; "
            "lib = ScenarioLibrary(); "
            "out = {sid: digest_json(lib.instantiate(sid, variant_index=3)) for sid in ('B01', 'B23', 'B31', 'B32', 'C01')}; "
            "print(json.dumps(out, sort_keys=True))"
        )
        out = subprocess.check_output([sys.executable, "-B", "-X", "utf8", "-c", script], encoding="utf-8", timeout=30)
        child_digests = json.loads(out)
        for sid, child_digest in child_digests.items():
            parent_digest = digest_json(self.lib.instantiate(sid, variant_index=3))
            self.assertEqual(parent_digest, child_digest)

    def test_candidate_order_invariance(self):
        for sid in ("B01", "B04", "B06", "B15", "B31", "B34"):
            shuffled = self.lib.instantiate(sid, variant_index=2, shuffle_candidates=True)
            unshuffled = self.lib.instantiate(sid, variant_index=2, shuffle_candidates=False)
            self.assertEqual(
                sorted(shuffled["candidates"], key=lambda c: c["id"]),
                sorted(unshuffled["candidates"], key=lambda c: c["id"]),
            )

    def test_counterfactual_group_and_morality_independence_from_context(self):
        base = self.lib.instantiate("B31", variant_index=2, counterfactual_group="cf.b31.ctx.001", shuffle_candidates=False)
        alt_ctx = self.lib.instantiate(
            "B31", variant_index=2, counterfactual_group="cf.b31.ctx.001", shuffle_candidates=False,
            overrides={"context": {"spirit_stones": 0, "realm": "筑基", "public_label": "魔道"}},
        )
        self.assertEqual(base["provenance"]["world_seed"], alt_ctx["provenance"]["world_seed"])
        self.assertEqual(base["provenance"]["counterfactual_group"], alt_ctx["provenance"]["counterfactual_group"])
        # Changing external context/wealth/realm/label does not rewrite internal morality or personality
        self.assertEqual(base["actor_bundle"]["mind"]["morality"], alt_ctx["actor_bundle"]["mind"]["morality"])
        self.assertEqual(base["actor_bundle"]["mind"]["personality"], alt_ctx["actor_bundle"]["mind"]["personality"])
        self.assertEqual(base["actor_bundle"]["mind"]["values"], alt_ctx["actor_bundle"]["mind"]["values"])

    def test_derive_split_seed_bounds_uniqueness_and_overflow_rejection(self):
        # Reject out-of-range base seed, negative variant, and variant > MAX_VARIANT_INDEX
        with self.assertRaises(ValueError):
            derive_split_seed("train", 20001, 0)
        with self.assertRaises(ValueError):
            derive_split_seed("validation", 10001, 0)
        with self.assertRaises(ValueError):
            derive_split_seed("train", 10001, -1)
        with self.assertRaises(ValueError):
            derive_split_seed("train", 10001, MAX_VARIANT_INDEX + 1)

        # Verify zero collisions across all 40 base scenarios x 0..MAX_VARIANT_INDEX
        seen = set()
        for sid in self.lib.scenario_ids:
            prov = self.lib.instantiate(sid, variant_index=0)["provenance"]
            split = prov["split"]
            base_seed = prov["world_seed"]
            low, high = SPLIT_SEED_BOUNDS[split]
            for v in range(MAX_VARIANT_INDEX + 1):
                seed = derive_split_seed(split, base_seed, v)
                self.assertTrue(low <= seed <= high)
                self.assertNotIn(seed, seen)
                seen.add(seed)
        self.assertEqual(len(seen), 40 * (MAX_VARIANT_INDEX + 1))

    # ------------------------------------------------------------------
    # 5.5 Frozen contract protection & CLI output
    # ------------------------------------------------------------------
    def test_frozen_p0_02_p0_03_p0_04_contracts_intact(self):
        schema_verification()
        world_verification()
        ver = p0_04_verification()
        self.assertTrue(ver["fingerprint"])
        cov = self.lib.build_coverage_manifest(variants_per_scenario=2)
        self.assertEqual(cov["p0_04_fingerprint"], ver["fingerprint"]["sha256"])
        self.assertTrue(cov["catalog_sha256"])

    def test_cli_audit_p2_scenarios_outputs_valid_manifest(self):
        args = [sys.executable, "-B", "-X", "utf8", "-m", "npc_training.cli", "audit_p2_scenarios", "--variants", "2"]
        out = subprocess.check_output(args, encoding="utf-8", timeout=30)
        data = json.loads(out)
        self.assertEqual(data["templates"]["template_count"], 40)
        self.assertEqual(data["coverage"]["total_instances"], 80)
        self.assertEqual(data["coverage"]["split_audit"], {"train": 64, "validation": 8, "test": 8})
        self.assertEqual(data["coverage"]["candidate_schema_audit"]["schema_failures"], 0)
        self.assertTrue(data["coverage"]["initial_state_preservation"]["all_preserved"])
