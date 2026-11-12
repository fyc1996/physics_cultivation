"""End-to-end G3 acceptance using an independently approved synthetic test source."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from npc_training.acceptance import load_acceptance, load_runtime_coverage
from npc_training.acceptance_evidence import assess_g3, partition_lineage
from npc_training.acceptance_provenance import SOURCE_SCHEMA, derive_metric
from npc_training.versioning import digest_json
from test_acceptance import approved_source


DERIVED = {"g3_independent_groups", "relationship_outcome", "relationship_violations", "autonomous_initiation"}


def world_log():
    return {name: {} for name in ("events", "observations", "snapshots", "opportunities")}


def opportunity(authority, ref, family, *, successful, pending=False):
    authority["opportunities"][ref] = dict(family=family, actor_ref="npc", at_s=10,
                                          opportunity_exists=True, valid_opportunity=True, trigger="npc", pending=pending)
    row = dict(opportunity_id=ref, family=family, status="pending" if pending else "available_not_initiated")
    if family == "replan":
        refusal, observation = f"{ref}.refusal", f"{ref}.observation"
        authority["events"][refusal] = dict(kind="refusal", observer_ref="npc", event_at_s=12, candidate_ref="old")
        authority["observations"][observation] = dict(event_ref=refusal, recipient_ref="npc", observed_at_s=15)
        authority["opportunities"][ref].update(refusal_event_ref=refusal, rejected_candidate_ref="old")
    if successful:
        action = f"{ref}.applied"
        authority["events"][action] = dict(opportunity_id=ref, actor_ref="npc", family=family, status="applied",
                                           candidate_ref="alternative", event_at_s=20)
        row.update(status="initiated", action_event_ref=action)
        if family == "replan":
            row.update(status="replanned_after_refusal", refusal_event_ref=refusal, refusal_observation_ref=observation)
    return row


def relationship(source, ref, kind, direction):
    authority = source["authority"]
    event = dict(kind=kind, observer_ref="npc", counterparty_ref="other", event_at_s=9)
    authority["events"][ref] = event
    observation = f"{ref}.observation"
    authority["observations"][observation] = dict(event_ref=ref, recipient_ref="npc", observed_at_s=10)
    binding = dict(event_ref=ref, observation_ref=observation, observer_ref="npc", counterparty_ref="other")
    source["relationship_events"].append(dict(binding, kind=kind, event_at_s=9))
    source["relationship_updates"].append(dict(binding, at_s=11, delta=.2 * direction))


class G3AcceptanceTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.metrics, cls.protocol, _ = load_acceptance()
        cls.registry, cls.features = load_runtime_coverage()
        cls.required = set(cls.protocol["gates"]["G3"]["required_metrics"])

    def fixture(self, *, group_count=50, model_success=True, prior_success=False, pending=False):
        source = dict(schema_version=SOURCE_SCHEMA, stage="G3", split="test", decisions={}, samples={},
                      primary_metric="replan_success", authority=world_log(), baseline_authority=world_log(),
                      relationship_events=[], relationship_updates=[], relationship_reloads=[], relationship_checkpoints={},
                      opportunities=[], baseline_opportunities=[], replan_pairs={})
        decisions, samples = source["decisions"], source["samples"]

        def decision(ref, seed, **fields):
            decisions[ref] = dict(world_seed=seed, episode_group=ref, counterfactual_group=None,
                                  candidates={"a": True}, **fields)

        for i in range(50 + int(pending)):
            pair = f"pair.{i}"
            model, prior = f"model.{i}", f"prior.{i}"
            is_pending = pending and i == 50
            decision(pair, i % group_count, opportunity_id=model, baseline_opportunity_id=prior)
            source["opportunities"].append(opportunity(source["authority"], model, "replan",
                                                       successful=model_success and not is_pending, pending=is_pending))
            source["baseline_opportunities"].append(opportunity(source["baseline_authority"], prior, "replan",
                                                                successful=prior_success))
            fields = dict(decision_id=pair, opportunity_id=model, baseline_opportunity_id=prior,
                          exclusion="censored" if is_pending else None)
            source["replan_pairs"][pair] = fields
            samples[pair] = dict(fields, metric_id="replan_success", pair_id=pair, denominator=1,
                                 numerator=int(model_success), baseline_numerator=int(prior_success))

        for family in self.protocol["autonomous_behavior"]["required_families"]:
            if family != "replan":
                source["opportunities"].append(opportunity(source["authority"], family, family, successful=True))
        for kind, direction in self.protocol["relationship_outcomes"]["event_directions"].items():
            relationship(source, kind, kind, direction)
        self.add_checkpoint(source, "save")

        for metric in self.required - DERIVED - {"behavior_coverage", "replan_success"}:
            numerator = int(self.metrics["metrics"][metric]["criterion"]["op"] != "eq")
            for i in range(2):
                samples[f"{metric}.{i}"] = dict(metric_id=metric, decision_id=f"pair.{i}", denominator=1,
                                                numerator=numerator, baseline_numerator=numerator)
        subtypes = self.features["action_subtypes"]
        for unit_id, unit in self.registry["units"].items():
            if "G3" not in unit.get("runtime", {}):
                continue
            fields = {"cluster": unit["ref"]} if unit["kind"] == "cluster" else {
                "action_subtype": next(ref for ref, row in subtypes.items() if row["family"] == unit["ref"])}
            for outcome in ("positive", "negative"):
                ref = f"coverage.{unit_id}.{outcome}"
                decision(ref, 1000 + len(decisions), **fields)
                samples[ref] = dict(metric_id="behavior_coverage", decision_id=ref, unit_id=unit_id,
                                    split="test", outcome=outcome, denominator=1, numerator=1, baseline_numerator=1)
        return source

    def add_checkpoint(self, source, checkpoint):
        state = {"relationships": {"npc/other": .2}}
        refs = {}
        for mode in ("continuous", "restored"):
            ref = f"{checkpoint}.{mode}"
            refs[f"{mode}_ref"] = ref
            source["authority"]["snapshots"][ref] = dict(
                mode=mode, run_ref=mode, checkpoint_ref=checkpoint, purpose="formal", state=deepcopy(state))
        source["relationship_checkpoints"][checkpoint] = refs
        source["relationship_reloads"].append(dict(refs, continuous_sha256=digest_json(state),
                                                   restored_sha256=digest_json(state)))

    def test_negative_formal_checkpoint_requires_complete_unique_evidence(self):
        source = self.fixture()
        self.add_checkpoint(source, "second")
        source["authority"]["snapshots"]["debug"] = dict(purpose="debug", state={"unrelated": True})
        self.assertEqual(self.assess(source)["status"], "passed")

        missing = deepcopy(source)
        missing["relationship_reloads"].pop()
        with self.assertRaisesRegex(ValueError, "every formal checkpoint"):
            self.assess(missing)

        unregistered = deepcopy(missing)
        unregistered["relationship_checkpoints"].pop("second")
        unregistered["authority"]["snapshots"]["second.restored"]["state"]["relationships"]["npc/other"] = 0
        with self.assertRaisesRegex(ValueError, "omits a formal snapshot"):
            self.assess(unregistered)

        duplicate = deepcopy(source)
        duplicate["relationship_reloads"].append(duplicate["relationship_reloads"][0])
        with self.assertRaisesRegex(ValueError, "exactly once"):
            self.assess(duplicate)

    def packet(self, source):
        reports = {metric: derive_metric(source, digest_json(source), metric, self.metrics["metrics"][metric],
                                        self.protocol, partition_lineage) for metric in self.required - DERIVED}
        return dict(source=source, metric_reports=reports)

    def assess(self, source, *, with_reports=True):
        with approved_source(source) as approval:
            packet = self.packet(source) if with_reports else dict(source=source)
            return assess_g3(packet, self.protocol, self.metrics, registration_id=approval)

    def test_complete_g3_passes_with_all_bound_reports(self):
        result = self.assess(self.fixture(pending=True))
        self.assertEqual(result["status"], "passed")
        self.assertEqual(set(result["metric_reports"]), self.required)
        self.assertEqual(result["independent_groups"]["independent_groups"], 50)
        replan = result["metric_reports"]["replan_success"]
        self.assertEqual((replan["denominator"], replan["exclusions"], replan["interval95"]), (50, {"censored": 1}, [1, 1]))
        self.assertEqual(result["relationship"]["eligible"], 4)
        self.assertEqual(result["autonomy"]["families"]["replan"]["pending"], 1)
        self.assertEqual(result["metric_reports"]["behavior_coverage"]["coverage"], {"required": 18, "missing": []})

    def test_negative_unsubmitted_authority_relationship_or_trade_opportunity(self):
        source = self.fixture()
        relationship(source, "fifth", "help", 1)
        source["relationship_events"].pop()
        source["relationship_updates"].pop()
        with self.assertRaisesRegex(ValueError, "entire registered authority scope"):
            self.assess(source)
        source = self.fixture()
        opportunity(source["authority"], "trade.omitted", "trade", successful=False)
        with self.assertRaisesRegex(ValueError, "every registered opportunity"):
            self.assess(source)

    def test_negative_replan_missing_failures_successes_pending_or_duplicate(self):
        for model, prior, pending, excluded in [(False, False, False, 0), (True, True, False, 0), (True, False, True, 50)]:
            source = self.fixture(model_success=model, prior_success=prior, pending=pending)
            removed = f"pair.{excluded}"
            with self.subTest(model=model, prior=prior, pending=pending):
                source["samples"].pop(removed)
                with self.assertRaisesRegex(ValueError, "omit registered pairs"):
                    self.assess(source, with_reports=False)
                source["replan_pairs"].pop(removed)
                with self.assertRaisesRegex(ValueError, "cover every candidate and baseline"):
                    self.assess(source, with_reports=False)
        source = self.fixture()
        source["samples"]["duplicate"] = deepcopy(source["samples"]["pair.0"])
        with self.assertRaisesRegex(ValueError, "unique registered pair"):
            self.assess(source, with_reports=False)
        source = self.fixture(pending=True)
        for row in (source["replan_pairs"]["pair.50"], source["samples"]["pair.50"]):
            row["exclusion"] = None
        with self.assertRaisesRegex(ValueError, "preregistered settlement"):
            self.assess(source, with_reports=False)

    def test_negative_group_shortage_and_no_improvement_block_joint_gate(self):
        short = self.assess(self.fixture(group_count=3))
        self.assertEqual(short["status"], "insufficient_evidence")
        self.assertEqual(short["independent_groups"]["independent_groups"], 3)
        equal = self.assess(self.fixture(prior_success=True))
        self.assertEqual(equal["status"], "failed")
        self.assertNotEqual(equal["metric_reports"]["replan_success"]["improvement"], "passed")
        source = self.fixture()
        source["authority"]["snapshots"]["save.restored"]["state"]["relationships"]["npc/other"] = .3
        changed = self.assess(source)
        self.assertEqual(changed["relationship"]["violations"], 1)
        self.assertEqual(changed["status"], "failed")

    def test_negative_untrusted_or_altered_source_is_rejected(self):
        source = self.fixture()
        packet = self.packet(source)
        with self.assertRaisesRegex(ValueError, "registration is unknown"):
            assess_g3(packet, self.protocol, self.metrics, registration_id=digest_json(source))
        with approved_source(source) as approval:
            altered = dict(source, primary_metric="goal_progress")
            with self.assertRaisesRegex(ValueError, "registered hash"):
                assess_g3(dict(packet, source=altered), self.protocol, self.metrics, registration_id=approval)
            with self.assertRaisesRegex(ValueError, "test partition"):
                assess_g3(dict(packet, source=dict(source, split="train")), self.protocol, self.metrics, registration_id=approval)

    def test_negative_coverage_uses_frozen_test_cells_and_both_polarities(self):
        source = self.fixture()
        rows = {ref: row for ref, row in source["samples"].items() if row["metric_id"] == "behavior_coverage"}
        sample = next(ref for ref, row in rows.items() if row["outcome"] == "negative")
        deleted = deepcopy(source)
        del deleted["samples"][sample]
        report = self.assess(deleted)
        self.assertEqual(report["status"], "insufficient_evidence")
        self.assertEqual(report["metric_reports"]["behavior_coverage"]["coverage"]["missing"], [rows[sample]["unit_id"]])
        only_one = deepcopy(source)
        for ref in rows.keys() - {sample}:
            del only_one["samples"][ref]
        self.assertEqual(self.assess(only_one)["status"], "insufficient_evidence")
        with self.assertRaisesRegex(ValueError, "manifest schema"):
            self.assess(dict(only_one, required_behavior_cells=[rows[sample]["unit_id"]]))
        wrong_split = deepcopy(source)
        wrong_split["samples"][sample]["split"] = "train"
        with self.assertRaisesRegex(ValueError, "frozen unit, split or provenance"):
            self.assess(wrong_split)
        from npc_training.acceptance import read_json
        def edited_registry(path):
            registry = read_json(path)
            if path == "coverage_registry.json":
                del registry["units"][rows[sample]["unit_id"]]
            return registry
        with patch("npc_training.acceptance.read_json", side_effect=edited_registry):
            with self.assertRaisesRegex(ValueError, "coverage"):
                self.assess(source)
