"""P2-01 unit and contract tests for the 40-base-scenario library and stratified parameter sampler."""

import json
import subprocess
import sys
from unittest import TestCase

from npc_training.p2_sampler import SPLIT_SEED_BOUNDS, TRAITS, VALUES, derive_split_seed
from npc_training.p2_scenarios import EXPECTED_CLUSTER_COUNTS, LIBRARY_VERSION, ScenarioLibrary
from npc_training.versioning import digest_json


class P2ScenarioLibraryTest(TestCase):
    def setUp(self):
        self.lib = ScenarioLibrary()

    def test_template_manifest_covers_all_40_base_scenarios_and_six_clusters(self):
        manifest = self.lib.template_manifest()
        self.assertEqual(manifest["library_version"], LIBRARY_VERSION)
        self.assertEqual(manifest["template_count"], 40)
        self.assertEqual(len(self.lib.scenario_ids), 40)
        self.assertEqual(len(self.lib.challenge_ids), 5)
        for row in manifest["templates"]:
            self.assertGreaterEqual(row["candidate_count"], 4)
            self.assertGreaterEqual(row["viable_candidate_count"], 1)
            self.assertTrue(row["template_version"].endswith("@p2-template/1"))

    def test_deterministic_instantiation_and_split_seed_bounds(self):
        for sid in ("B01", "B04", "B07", "B19", "B31", "B37"):
            left = self.lib.instantiate(sid, variant_index=3)
            right = self.lib.instantiate(sid, variant_index=3)
            self.assertEqual(digest_json(left), digest_json(right))
            other = self.lib.instantiate(sid, variant_index=4)
            self.assertNotEqual(digest_json(left), digest_json(other))
            split = left["provenance"]["split"]
            low, high = SPLIT_SEED_BOUNDS[split]
            self.assertTrue(low <= left["provenance"]["world_seed"] <= high)
            self.assertTrue(low <= other["provenance"]["world_seed"] <= high)

    def test_coverage_manifest_passes_p0_04_audit_and_v1_2_quotas(self):
        cov = self.lib.build_coverage_manifest(variants_per_scenario=10)
        self.assertEqual(cov["total_instances"], 400)
        self.assertEqual(cov["scenario_count"], 40)
        # Exact V1.2 §7.3 cluster counts (x10)
        for cluster, expected in EXPECTED_CLUSTER_COUNTS.items():
            self.assertEqual(cov["cluster_counts"][cluster], expected * 10)
        # Exact P0-04 split counts: 32/4/4 (x10)
        self.assertEqual(cov["split_counts"], {"test": 40, "train": 320, "validation": 40})
        # V1.2 §7.3 initiator & interaction minimums
        self.assertGreaterEqual(cov["proactive_ratio"], 0.40)
        self.assertGreaterEqual(cov["npc_npc_ratio"], 0.50)
        self.assertGreaterEqual(cov["min_candidates_per_scenario"], 4)
        self.assertGreaterEqual(cov["min_viable_per_scenario"], 1)
        # V1.2 §8.2a stratified trait coverage (low, mid, high, extreme all present)
        for stratum in ("low_20_35", "mid_40_60", "high_65_80", "extreme"):
            self.assertGreater(cov["trait_strata_counts"][stratum], 0)
        # V1.2 §8.2a all 3 value modes present
        for mode in ("single_dominant", "multi_conflict", "near_balanced"):
            self.assertGreater(cov["value_mode_counts"][mode], 0)
        # Frozen P0-04 split audit passed with zero cross-split leakage
        self.assertEqual(cov["split_audit"], {"train": 320, "validation": 40, "test": 40})

    def test_all_40_scenarios_build_valid_world_runtime_and_mind_projection(self):
        for sid in self.lib.scenario_ids:
            with self.subTest(scenario_id=sid):
                inst = self.lib.instantiate(sid, variant_index=0)
                world = self.lib.build_world(inst)
                mind = world.observe_mind(inst["focus_actor"])
                self.assertEqual(mind["schema_version"], "npc-mind/3")
                self.assertEqual(set(mind["personality"].keys()), set(TRAITS))
                self.assertEqual(set(mind["values"].keys()), set(VALUES))
                self.assertGreaterEqual(len(mind["goals"]), 2)
                self.assertEqual(len({g["kind"] for g in mind["goals"]}), len(mind["goals"]))

    def test_counterfactual_group_and_overrides_preserve_split_isolation(self):
        base = self.lib.instantiate("B01", variant_index=2, counterfactual_group="cf.b01.org.001", shuffle_candidates=False)
        high_org = self.lib.instantiate(
            "B01", variant_index=2, counterfactual_group="cf.b01.org.001", shuffle_candidates=False,
            overrides={"mind": {"personality": {**base["actor_bundle"]["mind"]["personality"], "organization": 85}}},
        )
        self.assertEqual(base["provenance"]["world_seed"], high_org["provenance"]["world_seed"])
        self.assertEqual(base["provenance"]["counterfactual_group"], high_org["provenance"]["counterfactual_group"])
        self.assertEqual(high_org["actor_bundle"]["mind"]["personality"]["organization"], 85)
        self.assertEqual(base["actor_bundle"]["mind"]["values"], high_org["actor_bundle"]["mind"]["values"])

    def test_derive_split_seed_rejects_out_of_range_base(self):
        with self.assertRaises(ValueError):
            derive_split_seed("train", 20001, 0)
        with self.assertRaises(ValueError):
            derive_split_seed("validation", 10001, 0)

    def test_cli_audit_p2_scenarios_outputs_valid_manifest(self):
        args = [sys.executable, "-B", "-X", "utf8", "-m", "npc_training.cli", "audit_p2_scenarios", "--variants", "2"]
        out = subprocess.check_output(args, encoding="utf-8", timeout=30)
        data = json.loads(out)
        self.assertEqual(data["templates"]["template_count"], 40)
        self.assertEqual(data["coverage"]["total_instances"], 80)
        self.assertEqual(data["coverage"]["split_audit"], {"train": 64, "validation": 8, "test": 8})
