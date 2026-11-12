from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from struct import pack
import unittest

from npc_training.contract import encode, load_contract, validate_contract
from npc_training.projection import (
    goal_features, masked_log_softmax, method_preference, method_summary, pack_candidates, packed_vector, select_candidate,
    target_mask, desire_utility,
)


ROOT = Path(__file__).resolve().parents[1]


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.mind, self.manifest = load_contract()

    def minimal(self, vector):
        data = {}
        for row in self.manifest["vectors"][vector]:
            if row["missing"] == "required":
                data.setdefault(row["source"], {})[row["field"]] = row["raw_default"]
        if vector == "candidate":
            data["candidate_template"]["subtype"] = "wait"
        return data

    def index(self, vector, name):
        return next(row["index"] for row in self.manifest["vectors"][vector] if row["name"] == name)

    def test_goal_order_and_desire_use_the_same_urgent_weight(self):
        base = dict(status="active", kind="duty", progress=.4, attainability=.7, reserved_time_s=0)
        low = dict(base, ref="low", activation=.1, importance=.95)
        urgent = dict(base, ref="urgent", activation=1., importance=.6, deadline_s=100)
        calm = dict(base, ref="calm", activation=1., importance=.7)
        goals = [low, urgent, calm]
        result = goal_features(goals, at_s=100)
        self.assertEqual(result.slot_refs[:3], ("urgent", "calm", "low"))
        self.assertAlmostEqual(result.fields["goal1.priority"], .6)
        self.assertAlmostEqual(desire_utility(goals, {"urgent": 1}, at_s=100), 1.2 / 1.995)

    def test_duplicate_goal_references_fail_even_across_statuses(self):
        base = dict(ref="same", activation=1., importance=.6, progress=0., kind="duty",
                    attainability=.5, reserved_time_s=0)
        with self.assertRaisesRegex(ValueError, "unique"):
            goal_features([dict(base, status="completed"), dict(base, status="active")], at_s=0)
        data = self.minimal("candidate")
        data["candidate_goal"] = {"goal_refs": ["same", "same", None, None], "goal1": .7}
        with self.assertRaisesRegex(ValueError, "unique"):
            encode(self.manifest, "candidate", data, goal_slot_refs=("same", "same", None, None))

    def test_neutral_concealment_and_default_do_not_impute_fault(self):
        for family, subtype, flag in (
            ("investigate", "conceal", "deceptive"),
            ("disengage", "default", "betrayal"),
        ):
            data = self.minimal("candidate")
            data["candidate_template"].update(wait=False, subtype=subtype, **{family: True})
            vector = encode(self.manifest, "candidate", data)
            self.assertEqual(vector.values[self.index("candidate", f"conduct.{flag}")], 0.)

    def test_third_party_harm_comes_from_the_bound_candidate(self):
        data = self.minimal("candidate")
        data["candidate_template"].update(wait=False, subtype="attack", cooperate=True)
        index = self.index("candidate", "conduct.third_party_harm")
        for impact, expected in (({}, (0.,False,False)), ({"transferred_harm":None}, (0.,True,False)),
                                 ({"transferred_harm":0.}, (0.,True,True)),
                                 ({"transferred_harm":.2}, (1.,True,True))):
            data["candidate_cost"] = impact
            vector = encode(self.manifest, "candidate", data)
            self.assertEqual((vector.values[index],vector.applicable[index],vector.known[index]),expected)

    def test_slot_boundaries_and_trait_order(self):
        self.assertEqual(validate_contract(self.mind, self.manifest), self.manifest["network"]["feature_widths"])
        self.assertGreater(len(self.manifest["vectors"]["state"]), 128)
        self.assertGreater(len(self.manifest["vectors"]["candidate"]), 96)
        states = self.manifest["vectors"]["state"]
        self.assertEqual(states[0]["name"], "personality.intellectual_curiosity")
        self.assertEqual(states[14]["name"], "personality.emotional_volatility")
        self.assertEqual(states[15]["name"], "values.self_direction")
        self.assertEqual(states[24]["name"], "values.universalism")
        self.assertEqual(states[127]["name"], "context.has_active_transaction")
        self.assertEqual(self.manifest["vectors"]["candidate"][95]["name"], "mask.has_cost_estimate")

    def test_zero_personality_and_value_normalization(self):
        data = self.minimal("state")
        data["self_personality"]["intellectual_curiosity"] = 0
        data["self_personality"]["emotional_volatility"] = 100
        vector = encode(self.manifest, "state", data)
        self.assertEqual((vector.values[0], vector.values[14]), (-1, 1))
        self.assertEqual(vector.values[15:25], (.1,) * 10)
        data["self_values"]["security"] = 75
        data["self_values"]["achievement"] = 25
        vector = encode(self.manifest, "state", data)
        self.assertEqual((vector.values[18], vector.values[20]), (.25, .75))
        self.assertEqual(sum(vector.values[15:25]), 1)

    def test_unknown_inapplicable_and_known_zero_are_distinct(self):
        data = self.minimal("candidate")
        name = "evidence.trust"
        index = self.index("candidate", name)
        for relations, masks in (({}, (False, False)), ({"trust": None}, (True, False)),
                                 ({"trust": 0}, (True, True))):
            with self.subTest(relations=relations):
                data["self_relationship"] = relations
                vector = encode(self.manifest, "candidate", data)
                self.assertEqual(vector.values[index], 0)
                self.assertEqual((vector.applicable[index], vector.known[index]), masks)

    def test_hidden_or_unlisted_inputs_are_rejected(self):
        data = self.minimal("candidate")
        for source, field in (("world_truth", "inventory"), ("rule_prior", "future_result"),
                              ("self_relationship", "target_personality")):
            with self.subTest(source=source, field=field):
                changed = deepcopy(data)
                changed.setdefault(source, {})[field] = .8
                with self.assertRaisesRegex(ValueError, "whitelist"):
                    encode(self.manifest, "candidate", changed)

    def test_frozen_forecast_is_only_allowed_for_ranker(self):
        data = self.minimal("candidate")
        data["candidate_template"].update(subtype="borrow_offer", wait=False, borrow=True)
        data["rule_prior"] = {"accept_probability": .25}
        data["frozen_m1"] = {
            "feature_version": self.manifest["schema_version"], "calibration_id": "test-run",
            "subtype": "borrow_offer", "as_of_s": 10, "observation_id": "obs.1",
            "candidate_id": "loan.1", "checkpoint_sha256": "a" * 64,
            "predictions": {"accept_probability": {"value": .75, "confidence": .9}},
        }
        calibrations = {"test-run": {"checkpoint_sha256": "a" * 64,
                                     "thresholds": {"borrow_offer": {"accept_probability": .8}}}}
        approved = dict(calibrations=calibrations, observed_at_s=10, observation_id="obs.1", candidate_id="loan.1")
        index = self.index("candidate", "estimate.accept_probability")
        self.assertEqual(encode(self.manifest, "candidate", data, model="M0", **approved).values[index], .75)
        confidence = self.index("candidate", "forecast_confidence.accept_probability")
        self.assertEqual(encode(self.manifest, "candidate", data, **approved).values[confidence], .9)
        self.assertEqual(encode(self.manifest, "candidate", data).values[index], .25)
        self.assertEqual(encode(self.manifest, "candidate", data,
                                **dict(approved, candidate_id="loan.2")).values[index], .25)
        data["frozen_m1"]["checkpoint_sha256"] = "b" * 64
        self.assertEqual(encode(self.manifest, "candidate", data, **approved).values[index], .25)
        data["frozen_m1"]["checkpoint_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "whitelist"):
            encode(self.manifest, "candidate", data, model="M1")
        data["frozen_m1"]["as_of_s"] = 11
        self.assertEqual(encode(self.manifest, "candidate", data, **approved).values[index], .25)
        data["frozen_m1"]["as_of_s"] = 10
        data["frozen_m1"]["observation_id"] = "obs.2"
        self.assertEqual(encode(self.manifest, "candidate", data, **approved).values[index], .25)
        data["frozen_m1"]["observation_id"] = "obs.1"
        data["frozen_m1"]["predictions"]["accept_probability"]["confidence"] = .7
        self.assertEqual(encode(self.manifest, "candidate", data, **approved).values[index], .25)
        data["frozen_m1"]["predictions"]["accept_probability"]["future_label"] = 1
        with self.assertRaisesRegex(ValueError, "whitelist"):
            encode(self.manifest, "candidate", data, **approved)

    def test_missing_required_and_non_finite_input_fail(self):
        data = self.minimal("state")
        del data["self_personality"]["intellectual_curiosity"]
        with self.assertRaisesRegex(ValueError, "required"):
            encode(self.manifest, "state", data)
        data["self_personality"]["intellectual_curiosity"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            encode(self.manifest, "state", data)

    def test_duplicate_slot_and_unapproved_source_fail_validation(self):
        for key, bad in (("index", 1), ("source", "world_truth")):
            changed = deepcopy(self.manifest)
            changed["vectors"]["state"][0][key] = bad
            with self.assertRaises(ValueError):
                validate_contract(self.mind, changed)

    def test_action_family_rejects_two_active_categories(self):
        data = self.minimal("candidate")
        data["candidate_template"]["borrow"] = True
        with self.assertRaisesRegex(ValueError, "exactly one"):
            encode(self.manifest, "candidate", data)

    def test_unknown_realm_can_omit_the_entire_one_hot_group(self):
        data = self.minimal("state")
        self.assertEqual(encode(self.manifest, "state", data).known[40:43], (False,) * 3)
        data["own_resources"] = {"realm_foundation": True, "realm_formation": True}
        with self.assertRaisesRegex(ValueError, "exactly one"):
            encode(self.manifest, "state", data)
        data["own_resources"] = {"realm_formation": True}
        partial = encode(self.manifest, "state", data)
        data["own_resources"].update(realm_foundation=False, realm_advanced=False)
        self.assertEqual(encode(self.manifest, "state", data), partial)

    def test_outcome_known_bits_follow_prediction_availability(self):
        data = self.minimal("candidate")
        data["candidate_template"].update(subtype="borrow_offer", wait=False, borrow=True)
        data["rule_prior"] = {"accept_probability": 0, "fulfillment_given_acceptance": None}
        vector = encode(self.manifest, "candidate", data, model="M1")
        for name, expected in (("accept_probability", 1), ("fulfillment_given_acceptance", 0)):
            self.assertEqual(vector.values[self.index("candidate", f"estimate_known.{name}")], expected)
        data["derived_mask"] = {"estimate_known.accept_probability": False}
        with self.assertRaisesRegex(ValueError, "whitelist"):
            encode(self.manifest, "candidate", data)

    def test_large_time_budgets_remain_distinguishable(self):
        data = self.minimal("candidate")
        data["candidate_terms"] = {"duration_s": 43_200, "due_in_s": 172_800}
        vector = encode(self.manifest, "candidate", data)
        self.assertGreater(vector.values[self.index("candidate", "terms.duration_s")], 0)
        self.assertLess(vector.values[self.index("candidate", "terms.due_in_s")], 1)
        data["candidate_terms"]["duration_s"] = -1
        with self.assertRaisesRegex(ValueError, "range"):
            encode(self.manifest, "candidate", data)

    def test_goal_semantics_distinguish_identical_numeric_objectives(self):
        data = self.minimal("state")
        goal = dict(ref="goal.a", status="active", kind="cultivation", importance=.8,
                    activation=.75, progress=.4, deadline_s=120, attainability=.7, reserved_time_s=60)
        data["self_goals"] = goal_features([goal], at_s=60, available_time_s=120).fields
        cultivate = encode(self.manifest, "state", data)
        data["self_goals"] = goal_features([dict(goal, kind="duty")], at_s=60, available_time_s=120).fields
        duty = encode(self.manifest, "state", data)
        self.assertEqual(cultivate.values[:128], duty.values[:128])
        self.assertEqual(cultivate.values[self.index("state", "goal1_kind.cultivation")], 1)
        self.assertEqual(duty.values[self.index("state", "goal1_kind.duty")], 1)
        self.assertNotEqual(cultivate.values, duty.values)

    def test_full_utility_distinguishes_actions_with_the_same_summary(self):
        traits = self.minimal("state")["self_personality"]
        traits["intellectual_curiosity"] = 100
        traits["aesthetic_sensitivity"] = 0
        a = dict.fromkeys(traits, 0)
        b = a.copy()
        a["intellectual_curiosity"] = 1
        b["aesthetic_sensitivity"] = 1
        groups = self.manifest["method_groups"]
        self.assertEqual(method_summary(groups, a), method_summary(groups, b))
        self.assertEqual(method_preference(groups, traits, a), 1)
        self.assertEqual(method_preference(groups, traits, b), -1)
        data = self.minimal("candidate")
        data["candidate_template"]["method_coefficients"] = a
        index = self.index("candidate", "method_impact.openness")
        self.assertAlmostEqual(encode(self.manifest, "candidate", data).values[index], 1 / 3)
        data["candidate_method"] = {"openness": 0}
        with self.assertRaisesRegex(ValueError, "whitelist"):
            encode(self.manifest, "candidate", data)

    def test_masked_input_and_candidate_permutation(self):
        known = self.minimal("candidate")
        missing = deepcopy(known)
        known["self_relationship"] = {"trust": 0}
        missing["self_relationship"] = {"trust": None}
        a, b = (encode(self.manifest, "candidate", data) for data in (known, missing))
        trust = self.index("candidate", "evidence.trust")
        self.assertEqual(a.values[trust], b.values[trust])
        self.assertNotEqual(a.known[trust], b.known[trust])
        self.assertNotEqual(packed_vector(a), packed_vector(b))
        batch = pack_candidates({"b": b, "a": a}, width=len(a.values), size=3)
        self.assertEqual(batch, pack_candidates({"a": a, "b": b}, width=len(a.values), size=3))
        self.assertEqual(batch.valid_candidate, (True, True, False))
        self.assertEqual(select_candidate(batch, (1., 1., float("nan"))), "a")
        self.assertAlmostEqual(masked_log_softmax(batch, (1., 1., float("nan")))[0], -0.69314718056)
        self.assertIsNone(masked_log_softmax(batch, (1., 1., float("nan")))[2])
        self.assertEqual(target_mask(batch, {"b": False, "a": True}, {"b": True, "a": True}),
                         (True, False, False))
        invalid = pack_candidates({"b": b, "a": a}, width=len(a.values), size=3, valid_ids={"b"})
        self.assertEqual(invalid.valid_candidate, (False, True, False))
        self.assertEqual(invalid.tensors[0], invalid.tensors[2])
        self.assertEqual(select_candidate(invalid, (99., -1., 99.)), "b")
        empty = pack_candidates({}, width=len(a.values), size=1)
        self.assertIsNone(select_candidate(empty, (float("nan"),)))

    def test_behavior_subtypes_preserve_betrayal_and_cooperation(self):
        data = self.minimal("candidate")
        data["candidate_template"].update(wait=False, cooperate=True, subtype="propose_cooperation")
        cooperation = encode(self.manifest, "candidate", data)
        data["candidate_template"]["subtype"] = "betray"
        betrayal = encode(self.manifest, "candidate", data)
        self.assertEqual(cooperation.values[self.index("candidate", "conduct.cooperative")], 1)
        self.assertEqual(betrayal.values[self.index("candidate", "conduct.betrayal")], 1)
        self.assertEqual(betrayal.values[self.index("candidate", "conduct.cooperative")], 0)
        data["rule_prior"] = {"accept_probability": 1}
        with self.assertRaisesRegex(ValueError, "not applicable"):
            encode(self.manifest, "candidate", data)

    def test_numeric_scales_do_not_flatten_expanded_world_ranges_in_float32(self):
        state = self.minimal("state")
        for source, field, samples in (
            ("own_resources", "lifespan_remaining_s", [3_153_600 * 1000, 315_360_000_000, 3_153_600_000_000]),
            ("own_resources", "spirit_stones", [100, 1000, 100_000_000]),
            ("self_commitments", "nearest_due_s", [86_400, 2_592_000, 31_536_000]),
            ("self_experience", "trial_count", [16, 100, 100_000]),
        ):
            row = next(row for row in self.manifest["vectors"]["state"]
                       if row["source"] == source and row["field"] == field)
            encoded = []
            for sample in samples:
                state[source] = {field: sample}
                encoded.append(encode(self.manifest, "state", state).values[row["index"]])
            self.assertEqual(encoded, sorted(encoded))
            self.assertEqual(len({pack("f", v) for v in encoded}), len(samples))
            self.assertLess(max(encoded), 1)

    def test_static_validation_detects_prepared_type_and_network_drift(self):
        mind = deepcopy(self.mind)
        fields = mind["$defs"]["prepared_state"]["properties"]["self_personality"]["properties"]
        fields["anxiety"]["maximum"] = 99
        with self.assertRaisesRegex(ValueError, "types"):
            validate_contract(mind, self.manifest)
        changed = deepcopy(self.manifest)
        changed["network"]["parameter_count"]["M0"] -= 1
        with self.assertRaisesRegex(ValueError, "parameter"):
            validate_contract(self.mind, changed)

    def test_static_validation_rejects_missing_required_source_and_miswired_outcome(self):
        mind = deepcopy(self.mind)
        mind["$defs"]["prepared_state"]["required"].remove("self_values")
        with self.assertRaisesRegex(ValueError, "whitelist"):
            validate_contract(mind, self.manifest)
        manifest = deepcopy(self.manifest)
        row = manifest["vectors"]["candidate"][self.index("candidate", "estimate_known.accept_probability")]
        row["derive"]["slots"] = ["action.wait"]
        with self.assertRaisesRegex(ValueError, "own estimate"):
            validate_contract(self.mind, manifest)

    def test_goal_effect_requires_matching_actor_goal_position(self):
        goal = dict(ref="goal.a", status="active", kind="cultivation", importance=.8,
                    activation=.75, progress=.4, attainability=.7, reserved_time_s=60)
        projected = goal_features([goal], at_s=60, available_time_s=120)
        data = self.minimal("candidate")
        data["candidate_goal"] = {"goal_refs": list(projected.slot_refs), "goal1": .7}
        item = encode(self.manifest, "candidate", data, goal_slot_refs=projected.slot_refs)
        self.assertEqual(item.values[self.index("candidate", "goal_impact.goal1")], .7)
        data["candidate_goal"]["goal4"] = 1
        with self.assertRaisesRegex(ValueError, "current actor goal slots"):
            encode(self.manifest, "candidate", data, goal_slot_refs=projected.slot_refs)
        del data["candidate_goal"]["goal4"]
        with self.assertRaisesRegex(ValueError, "current actor goal slots"):
            encode(self.manifest, "candidate", data, goal_slot_refs=("other", None, None, None))

    def test_price_ratio_and_invalid_numeric_types(self):
        data = self.minimal("candidate")
        index = self.index("candidate", "terms.relative_price")
        for ratio, expected in ((0, 0), (1, .5), (4, .8), (100, 100 / 101)):
            data["candidate_terms"] = {"relative_price": ratio}
            self.assertEqual(encode(self.manifest, "candidate", data).values[index], expected)
        for invalid in (True, float("inf"), -1, "1.0"):
            data["candidate_terms"] = {"relative_price": invalid}
            with self.assertRaises(ValueError):
                encode(self.manifest, "candidate", data)

    def test_cli_checks_frozen_contract(self):
        run = subprocess.run([sys.executable, "-B", "-m", "npc_training", "validate_schema"],
                             cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["dimensions"], self.manifest["network"]["feature_widths"])
