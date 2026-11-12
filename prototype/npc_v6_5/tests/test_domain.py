from copy import deepcopy
import unittest

from npc_training.contract import load_contract
from npc_training.domain import load_domain, next_phase, validate_action_terms, validate_domain
from npc_training.versioning import frozen_contract


class DomainContractTest(unittest.TestCase):
    def setUp(self):
        self.mind, self.features = load_contract()
        self.domain, self.schema = load_domain()

    def test_p0_02_fingerprint_and_domain_links(self):
        self.assertEqual(frozen_contract()["feature_version"], self.features["schema_version"])
        report = validate_domain(self.mind, self.features, self.domain, self.schema)
        self.assertEqual(report["transaction_kinds"], 4)
        self.assertGreaterEqual(report["action_templates"], 16)

    def test_borrow_requires_confirmation_and_has_terminal_expiry(self):
        route = self.domain["transaction_protocol"]
        phase = next_phase(route, "offered", "counter")
        phase = next_phase(route, phase, "confirm")
        self.assertEqual(next_phase(route, phase, "start"), "executing")
        self.assertEqual(next_phase(route, "executing", "expire"), "failed")
        for forbidden in (("offered", "settle"), ("settled", "settle"), ("failed", "cancel")):
            with self.subTest(forbidden=forbidden), self.assertRaises(ValueError):
                next_phase(route, *forbidden)

    def test_borrow_offer_rejects_malformed_or_unregistered_terms(self):
        terms = dict(counterparty_ref="npc.b", item_ref="furnace.1", return_within_s=3600, deposit_stones=0,
                     offer_valid_for_s=300, start_not_before_s=400, start_before_s=500)
        validate_action_terms(self.domain, "borrow.offer", terms)
        for invalid in (dict(terms, return_within_s=0), dict(terms, deposit_stones=-1),
                        dict(terms, hidden_inventory=10), dict(terms, deposit_stones=True)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_action_terms(self.domain, "borrow.offer", invalid)

    def test_duplicate_transition_and_unknown_feature_subtype_are_rejected(self):
        broken = deepcopy(self.domain)
        broken["transaction_protocol"]["transitions"].append(broken["transaction_protocol"]["transitions"][0])
        with self.assertRaisesRegex(ValueError, "transition"):
            validate_domain(self.mind, self.features, broken, self.schema)
        broken = deepcopy(self.domain)
        broken["action_templates"]["borrow.offer"]["subtype"] = "arbitrary"
        with self.assertRaisesRegex(ValueError, "subtype"):
            validate_domain(self.mind, self.features, broken, self.schema)
        broken = deepcopy(self.domain)
        broken["action_templates"]["transaction.accept"]["event"] = "cancel"
        with self.assertRaisesRegex(ValueError, "event binding"):
            validate_domain(self.mind, self.features, broken, self.schema)
        broken = deepcopy(self.domain)
        for change in broken["transaction_protocol"]["transitions"]:
            if change["phase"] == "offered" and change["event"] == "counter":
                change["next_phase"] = "confirmed"
        with self.assertRaisesRegex(ValueError, "lifecycle"):
            validate_domain(self.mind, self.features, broken, self.schema)
