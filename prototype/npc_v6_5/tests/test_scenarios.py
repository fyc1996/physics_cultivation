from copy import deepcopy
import unittest

from npc_training.domain import load_domain
from npc_training.scenarios import audit_groups, load_scenarios, resolve_actor_mind, validate_catalog


class ScenarioContractTest(unittest.TestCase):
    def setUp(self):
        self.catalog, self.protocol = load_scenarios()
        self.domain, _ = load_domain()
        self.base = {row["id"]: row for row in self.catalog["base_training_catalog"]}
        self.challenge = {row["id"]: row for row in self.catalog.get("challenge_catalog", [])}

    def test_static_catalog_and_executable_contract_cases(self):
        summary = validate_catalog(self.domain, self.catalog, self.protocol)
        self.assertEqual(summary["base"], {"train": 32, "validation": 4, "test": 4})
        self.assertEqual(summary["regression"], {"contract_regression": 3, "planned": 14})
        self.assertEqual(summary["challenge"], {"action_combinations": 1, "personality_combinations": 1,
                                                "geography": 1, "organization_rules": 1,
                                                "long_transactions": 1})
        for scenario in self.catalog["regression"]:
            if scenario["verification"]["status"] == "contract_regression":
                cases = unittest.defaultTestLoader.loadTestsFromName(scenario["verification"]["test"])
                self.assertEqual(cases.countTestCases(), 1)
                for case in cases:
                    self.assertEqual(case.id(), scenario["verification"]["test"])

    def test_catalog_rejects_cross_split_template_family(self):
        self.base["B04"]["template_family"] = self.base["B01"]["template_family"]
        with self.assertRaisesRegex(ValueError, "template_family"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_catalog_counts_distinct_base_template_families(self):
        self.base["B02"]["template_family"] = self.base["B01"]["template_family"]
        with self.assertRaisesRegex(ValueError, "distinct scenario group"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_catalog_rejects_missing_outcome_and_unknown_action(self):
        for field, value, message in [
            ("expected_world_consequence", "", "candidate"),
            ("action", "unknown.action", "candidate"),
        ]:
            with self.subTest(field=field):
                catalog = deepcopy(self.catalog)
                catalog["base_training_catalog"][0]["candidates"][0][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    validate_catalog(self.domain, catalog, self.protocol)

    def sample(self, scenario_id, episode, counterfactual=None):
        scenario = (self.base | self.challenge)[scenario_id]
        return {
            "scenario_id": scenario_id,
            "world_seed": scenario["world_seed"],
            "template_family": scenario["template_family"],
            "split": scenario["split"],
            "episode_group": episode,
            "counterfactual_group": counterfactual,
        }

    def test_group_audit_accepts_related_rows_in_same_split(self):
        training = self.sample("B01", "episode-1", "counterfactual-1")
        validation = self.sample("B04", "episode-2")
        audit_groups(self.catalog, [training, training.copy(), validation])

    def test_group_audit_rejects_group_leakage(self):
        training = self.sample("B01", "episode-1", "counterfactual-1")
        validation = self.sample("B04", "episode-2", "counterfactual-2")
        for field in ("episode_group", "counterfactual_group"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, field):
                    audit_groups(self.catalog, [training, {**validation, field: training[field]}])
        with self.assertRaisesRegex(ValueError, "world_seed"):
            audit_groups(self.catalog, [training, {**validation, "world_seed": training["world_seed"]}])
        with self.assertRaisesRegex(ValueError, "split"):
            audit_groups(self.catalog, [{**validation, "split": "train"}])
        with self.assertRaisesRegex(ValueError, "template_family"):
            audit_groups(self.catalog, [{**validation, "template_family": training["template_family"]}])

    def test_group_audit_keeps_regressions_out_of_corpus(self):
        with self.assertRaisesRegex(ValueError, "scenario_id"):
            audit_groups(self.catalog, [{"scenario_id": "R01"}])

    def test_challenge_cannot_reuse_a_base_family_or_axis(self):
        for field, value, message in [("template_family", self.base["B01"]["template_family"], "template_family"),
                                      ("challenge_axis", "geography", "challenge")]:
            with self.subTest(field=field):
                catalog = deepcopy(self.catalog)
                catalog["challenge_catalog"][0][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    validate_catalog(self.domain, catalog, self.protocol)

    def test_group_audit_keeps_challenge_out_of_base_splits(self):
        train = self.sample("B01", "episode-train", "pair-train")
        challenge = self.sample("C01", "episode-challenge", "pair-challenge")
        self.assertEqual(audit_groups(self.catalog, [train, challenge]), {"train": 1, "challenge": 1})
        for field, value in [("split", "test"), ("world_seed", train["world_seed"]),
                             ("episode_group", train["episode_group"]),
                             ("counterfactual_group", train["counterfactual_group"])]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                audit_groups(self.catalog, [train, {**challenge, field: value}])

    def test_catalog_rejects_duplicate_wait_as_an_interaction_branch(self):
        scenario = self.base["B37"]
        scenario["candidates"][0]["action"] = "time.wait"
        with self.assertRaisesRegex(ValueError, "non-wait"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f25_actor_types_ranges_and_references(self):
        for update in ({"alive": 1}, {"spirit_stones": True}, {"spirit_stones": -1},
                       {"spirit_stones": 2**63}, {"reserved_spirit_stones": 21},
                       {"lifespan_remaining_s": 1.5}, {"unknown": 1}):
            with self.subTest(update=update), self.assertRaisesRegex(ValueError, "actor"):
                catalog = deepcopy(self.catalog)
                catalog["base_training_catalog"][0]["initial"]["actors"]["A"].update(update)
                validate_catalog(self.domain, catalog, self.protocol)
        self.base["B01"]["initial"]["actor"] = "unregistered"
        with self.assertRaisesRegex(ValueError, "actor"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f26_resolves_independent_profile_dimensions_and_goal_refs(self):
        resolved = resolve_actor_mind(self.catalog, self.base["B23"], "A")
        self.assertEqual((len(resolved["personality"]), len(resolved["values"])), (15, 10))
        self.assertEqual(len(resolved["goals"]), 2)
        resolved["goals"].clear()
        self.assertEqual(len(resolve_actor_mind(self.catalog, self.base["B23"], "A")["goals"]), 2)
        self.base["B23"]["initial"]["actors"]["A"]["mind"]["goals"] = "unknown"
        with self.assertRaisesRegex(ValueError, "mind"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f26_rejects_unknown_goal_target_and_incomplete_trait_profile(self):
        for field in ("target_ref", "precondition_refs"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "goal.*reference"):
                catalog = deepcopy(self.catalog)
                catalog["mind_profiles"]["goals"]["dual_path"][0][field] = (
                    "unknown" if field == "target_ref" else ["unknown"])
                validate_catalog(self.domain, catalog, self.protocol)
        del self.catalog["mind_profiles"]["personality"]["balanced"]["sociability"]
        with self.assertRaisesRegex(ValueError, "personality"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_p1_replay_designs_bind_single_factors_and_ordered_actors(self):
        self.assertEqual(validate_catalog(self.domain, self.catalog, self.protocol)["p1_replay_designs"], 5)
        cases = self.catalog["p1_replay_cases"]
        last = cases[-1]["steps"][-1]
        for patch in ({"at_s": 90}, {"actor_ref": "unknown"}):
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, "P1 replay step"):
                catalog = deepcopy(self.catalog)
                catalog["p1_replay_cases"][-1]["steps"][-1] = dict(last, **patch)
                validate_catalog(self.domain, catalog, self.protocol)
        cases[0]["factor"] = "public_label"
        with self.assertRaisesRegex(ValueError, "one declared factor"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_c02_effective_personality_must_be_control_profile(self):
        actor = self.challenge["C02"]["initial"]["actors"]["A"]
        actor["mind"]["personality"] = "organized_high_social"
        with self.assertRaisesRegex(ValueError, "control personality"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f29_materialization_preserves_b_furnace_and_adds_cs_own(self):
        from npc_training.replays import materialize_replay
        result = materialize_replay(self.catalog, "F29")
        self.assertEqual(result["state"]["resources"]["F"]["owner_ref"], "B")
        self.assertEqual(result["state"]["resources"]["F_C"]["owner_ref"], "C")
        self.assertIn("A", result["state"]["known_facilities"]["F_C"])
        self.assertEqual(result["steps"][2]["terms"]["item_ref"], "F_C")
        self.catalog["p1_replay_cases"][-1]["steps"][2]["terms"]["item_ref"] = "F"
        with self.assertRaisesRegex(ValueError, "lender.*furnace"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f27_variants_only_change_declared_state_and_f28_selects_branch(self):
        from npc_training.replays import materialize_replay
        first = materialize_replay(self.catalog, "F27-label", "正道")
        second = materialize_replay(self.catalog, "F27-label", "魔道")
        self.assertEqual(first["state"].pop("public_label"), "正道")
        self.assertEqual(second["state"].pop("public_label"), "魔道")
        self.assertEqual(first, second)
        fair = materialize_replay(self.catalog, "F28", "independent_review_enabled", branch="fair")
        favor = materialize_replay(self.catalog, "F28", "independent_review_enabled", branch="favor")
        self.assertEqual(fair["state"], favor["state"])
        self.assertNotEqual(fair["steps"][0]["terms"]["allocations"], favor["steps"][0]["terms"]["allocations"])
        del self.catalog["p1_replay_cases"][3]["steps"][1]["terms"]["allocation_ref"]
        with self.assertRaisesRegex(ValueError, "action terms"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f32_rule_matches_notice_visible_to_actor(self):
        from npc_training.replays import materialize_replay
        result = materialize_replay(self.catalog, "F27-rule", "prohibited")
        notice = result["state"]["evidence_registry"]["notice.local"]
        self.assertEqual(notice["payload"]["unconsented_cost"], result["state"]["local_rule"]["unconsented_cost"])
        self.assertIn("A", notice["recipient_refs"])
        anchor = self.base["B31"]["initial"]["evidence_registry"]
        anchor["notice.local"]["recipient_refs"] = ["B"]
        with self.assertRaisesRegex(ValueError, "notice"):
            validate_catalog(self.domain, self.catalog, self.protocol)

    def test_f33_no_review_has_appeal_without_remedy(self):
        from npc_training.replays import materialize_replay, replay_step_enabled
        for branch in ("fair", "favor"):
            replay = materialize_replay(self.catalog, "F28", "independent_review_disabled", branch=branch)
            self.assertEqual([step["action"] for step in replay["steps"]], ["authority.allocate", "authority.appeal"])
            self.assertEqual(replay["steps"][-1]["expected_result"], {"status": "unavailable", "finding": None})
            enabled = materialize_replay(self.catalog, "F28", "independent_review_enabled", branch=branch)
            result = {"review.allocation": enabled["steps"][1]["expected_result"]}
            self.assertEqual(replay_step_enabled(enabled["steps"][-1], result), branch == "favor")
            self.assertFalse(replay_step_enabled(enabled["steps"][-1], {}))

    def test_f34_f29_retry_detects_duplicate_experience_and_preserves_mind(self):
        from npc_training.replays import check_observations, materialize_replay
        replay = materialize_replay(self.catalog, "F29")
        self.assertEqual(replay["actors"]["A"]["mind"]["goals"], "borrow_lifecycle")
        self.assertEqual(replay["after_replay"]["retry_command_id"], replay["steps"][-1]["command_id"])
        assertions = replay["after_replay"]["assertions"]
        experience = {"transaction_ref": "loan.c", "cause": "completed", "kind": "transaction_result"}
        before = {"A": {"personality": {"sociability": 50}, "values": {"tradition": 50},
                        "relationships": {"C": [{"transaction_ref": "loan.c", "kind": "completed"}]},
                        "goals": {"goal.borrow": {"status": "completed"}}, "experience": [experience]}}
        check_observations(assertions, before, deepcopy(before))
        for path in ("experience", "personality", "goals", "relationships"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "observation assertion failed"):
                after = deepcopy(before)
                if path == "experience":
                    after["A"][path].append(experience)
                else:
                    after["A"][path][next(iter(after["A"][path]))] = {}
                check_observations(assertions, before, after)

    def test_f35_evidence_must_be_registered_visible_and_available(self):
        for edit in ({"recipient_refs": ["A"]}, {"available_at_s": 111}, {"subject_ref": "unregistered"}):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "evidence"):
                catalog = deepcopy(self.catalog)
                row = next(row for row in catalog["base_training_catalog"] if row["id"] == "B32")
                row["initial"]["evidence_registry"]["allocation.receipt.c"].update(edit)
                validate_catalog(self.domain, catalog, self.protocol)

    def test_f38_empty_provenance_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            audit_groups(self.catalog, iter(()))
