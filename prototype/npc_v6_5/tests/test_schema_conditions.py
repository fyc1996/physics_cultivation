from copy import deepcopy
import unittest

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None

from npc_training.contract import encode, load_contract


@unittest.skipUnless(Draft202012Validator, "Draft 2020-12 parity check needs the development jsonschema library")
class SchemaParityTest(unittest.TestCase):
    def setUp(self):
        self.mind, self.manifest = load_contract()
        Draft202012Validator.check_schema(self.mind)

    def example(self, mode):
        data = {}
        for row in self.manifest["vectors"][mode]:
            if row["missing"] == "required":
                data.setdefault(row["source"], {})[row["field"]] = row["raw_default"]
        if mode == "candidate":
            data["candidate_template"]["subtype"] = "wait"
        return data

    def agrees(self, vector, data, valid, *, model="M0", **context):
        schema = "candidate_m1" if vector == "candidate" and model == "M1" else vector
        view = {"$ref": f"#/$defs/prepared_{schema}", "$defs": self.mind["$defs"]}
        self.assertEqual(Draft202012Validator(view).is_valid(data), valid)
        if valid:
            encode(self.manifest, vector, data, model=model, **context)
        else:
            with self.assertRaises(ValueError):
                encode(self.manifest, vector, data, model=model, **context)

    def test_state_goal_conditions_one_hot_and_json_integers(self):
        state = self.example("state")
        state["self_personality"]["anxiety"] = 50.0
        self.agrees("state", state, True)
        state["self_personality"]["anxiety"] = 50.5
        self.agrees("state", state, False)
        state["self_personality"]["anxiety"] = 50
        state["self_goals"]["goal1.progress"] = 0
        self.agrees("state", state, False)
        state["self_goals"]["goal1.present"] = True
        self.agrees("state", state, False)
        state["self_goals"]["goal1.kind"] = "duty"
        self.agrees("state", state, True)
        state["own_resources"] = {"realm_advanced": False}
        self.agrees("state", state, False)
        state["own_resources"]["realm_formation"] = True
        self.agrees("state", state, True)

    def test_candidate_family_applicable_prior_and_goal_position(self):
        data = self.example("candidate")
        data["rule_prior"] = {"accept_probability": None}
        self.agrees("candidate", data, False)
        data["candidate_template"]["subtype"] = "borrow_offer"
        self.agrees("candidate", data, False)
        data["candidate_template"].update(wait=False, borrow=True)
        self.agrees("candidate", data, True)
        data["candidate_goal"] = {"goal1": .2}
        self.agrees("candidate", data, False)
        data["candidate_goal"]["goal_refs"] = [None] * 4
        self.agrees("candidate", data, False, goal_slot_refs=(None,) * 4)
        data["candidate_goal"]["goal_refs"][0] = "a"
        self.agrees("candidate", data, True, goal_slot_refs=("a", None, None, None))

    def test_m1_schema_does_not_admit_frozen_m1(self):
        data = self.example("candidate")
        data["frozen_m1"] = dict(feature_version=self.manifest["schema_version"], subtype="wait",
            checkpoint_sha256="a" * 64, calibration_id="cal.1", as_of_s=0.0,
            observation_id="obs.1", candidate_id="wait.1", predictions={})
        self.agrees("candidate", data, True, model="M0")
        self.agrees("candidate", data, False, model="M1")
        changed = deepcopy(data)
        changed["frozen_m1"]["as_of_s"] = -1
        self.agrees("candidate", changed, False, model="M0")
