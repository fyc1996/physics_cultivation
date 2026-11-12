"""Raw run evidence contracts exercised before gate aggregation."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.acceptance import load_acceptance
from npc_training.acceptance_evidence import load_runtime_source, partition_lineage
from npc_training.acceptance_provenance import derive_metric
from npc_training.acceptance_runtime import capture_run_export, prepare_runtime_design, registration_proposal, verify_runtime_evidence
from npc_training.versioning import digest_json
import test_acceptance as fixture_helpers
from test_acceptance import approved_source


class RuntimeEvidenceTest(TestCase):
    def fixture(self):
        stage = "G2"
        candidate, baseline = "a" * 64, "b" * 64
        pair = dict(world_seed=0, initial_state_sha256="c" * 64, window_s=[0, 20])
        design = dict(schema_version="npc-run-design/2", stage=stage, origin="recorded_runtime", branch="E3",
                      models=dict(candidate=candidate, baseline=baseline), pairs={"r": pair},
                      samples={"s": dict(metric_id="m0_top1_acceptable", decision_id="decision.0", cohort="r",
                                         exclusion=None, metadata={"acceptable": ["a"]})})
        exports = {"r": {}}
        for arm, model, scores in (("candidate", candidate, {"a": .8, "b": .2}),
                                   ("baseline", baseline, {"a": .3, "b": .7})):
            exports["r"][arm] = dict(
                manifest=dict(pair, run_id=arm, model_sha256=model),
                observations={"s": dict(at_s=10, facts={"scores": scores})},
                world={name: {} for name in ("events", "observations", "opportunities", "snapshots")},
                projections={"m1_layers": []} if arm == "candidate" else {})
        review = fixture_helpers.AcceptanceContractTest()
        review.setUp()
        source = review.blind_fixture()[0]
        source["samples"] = {"s": dict(metric_id="m0_top1_acceptable", decision_id="decision.0", numerator=1,
                                       baseline_numerator=0, denominator=1)}
        return source, dict(design=design, exports=exports)

    def load(self, source, runtime):
        with approved_source(source, runtime=runtime) as approval:
            return load_runtime_source(dict(source=source, runtime=runtime, branch="E3"), approval, "G2")

    def test_score_based_adapter_recreates_receipt(self):
        source, runtime = self.fixture()
        loaded, digest = self.load(source, runtime)
        self.assertEqual(loaded["samples"], source["samples"])
        self.assertEqual(digest, digest_json(source))

    def test_negative_run_model_seed_window_or_initial_state(self):
        source, original = self.fixture()
        for key, value in (("model_sha256", "f"*64), ("window_s", [0, 21]),
                           ("initial_state_sha256", "f"*64), ("world_seed", 1)):
            with self.subTest(key=key):
                runtime = deepcopy(original)
                runtime["exports"]["r"]["baseline"]["manifest"][key] = value
                with self.assertRaisesRegex(ValueError, "wrong model, world seed, initial state or evaluation window"):
                    self.load(source, runtime)

    def test_negative_missing_or_forged_original_evidence(self):
        source, runtime = self.fixture()
        incomplete = deepcopy(runtime)
        incomplete["exports"]["r"]["candidate"]["observations"].clear()
        with self.assertRaisesRegex(ValueError, "missing or unexpected original runtime"):
            self.load(source, incomplete)
        for key, value in (("numerator", 0), ("denominator", 999)):
            forged = deepcopy(source)
            forged["samples"]["s"][key] = value
            with self.assertRaisesRegex(ValueError, "diverges from raw runtime facts"):
                self.load(forged, runtime)
        with approved_source(source, runtime=runtime) as approval:
            with self.assertRaisesRegex(ValueError, "invalid raw runtime evidence"):
                load_runtime_source(dict(source=source, branch="E3"), approval, "G2")
            with self.assertRaisesRegex(ValueError, "differ from independent registration"):
                load_runtime_source(dict(source=source, runtime=incomplete, branch="E3"), approval, "G2")

    def test_negative_synthetic_origin_cannot_enter_formal_gate(self):
        source, runtime = self.fixture()
        with self.assertRaisesRegex(ValueError, "rejects synthetic"):
            verify_runtime_evidence(source, runtime, {"evidence_kind": "synthetic"}, "G2")
        runtime["design"]["origin"] = "synthetic"
        with self.assertRaisesRegex(ValueError, "recorded runtime provenance"):
            self.load(source, runtime)

    def test_negative_g3_raw_world_observation_cannot_be_omitted_or_replaced(self):
        source, runtime = self.fixture()
        source["stage"] = "G3"
        runtime["design"]["stage"] = "G3"
        del runtime["design"]["branch"]
        candidate = runtime["exports"]["r"]["candidate"]
        candidate["projections"] = {"relationship_updates": []}
        candidate["world"]["events"]["event"] = dict(event_at_s=5, kind="help")
        candidate["world"]["observations"]["observation"] = dict(observed_at_s=6, event_ref="event", recipient_ref="npc")
        source["authority"] = deepcopy(candidate["world"])
        source["baseline_authority"] = deepcopy(runtime["exports"]["r"]["baseline"]["world"])
        source["relationship_updates"] = []
        registration = dict(evidence_kind="formal", run_design_sha256=digest_json(runtime["design"]),
                            run_exports_sha256=digest_json(runtime["exports"]))
        self.assertEqual(verify_runtime_evidence(source, runtime, registration, "G3"), source["samples"])
        source["authority"]["observations"].clear()
        with self.assertRaisesRegex(ValueError, "differ from raw runtime exports"):
            verify_runtime_evidence(source, runtime, registration, "G3")

    def test_cf_margin_recomputes_raw_scores_and_reports_missing_axes(self):
        source, runtime = self.fixture()
        dictionary, protocol, _ = load_acceptance()
        axis = next(iter(protocol["counterfactual"]["directions"]))
        design = runtime["design"]
        metadata = dict(dimension=axis, candidate_ids=["a", "b"])
        design["samples"]["s"].update(metric_id="cf_direction", metadata=metadata)
        source["samples"]["s"].update(metric_id="cf_direction", dimension=axis, baseline_numerator=0)
        exports = runtime["exports"]["r"]
        for higher, expected in ((.56, .06), (.52, .02), (.51, .01), (.5, 0), (.46, -.04)):
            with self.subTest(higher=higher):
                source["samples"]["s"]["numerator"] = int(expected > 0)
                for arm, value in (("candidate", higher), ("baseline", .5)):
                    exports[arm]["observations"]["s"]["facts"] = dict(
                        lower_scores={"a": .5, "b": .3}, higher_scores={"a": value, "b": .3})
                loaded, digest = self.load(source, runtime)
                metric = "cf_margin"
                report = derive_metric(loaded, digest, metric, dictionary["metrics"][metric], protocol,
                                       partition_lineage)
                row = report["dimensions"][axis]
                self.assertEqual(row["mean"], expected)
                self.assertEqual(row["median"], expected)
                self.assertEqual(row["quantiles"]["p05"], expected)
                self.assertEqual(row["margin_pass_rate"], int(expected >= .02))
                self.assertEqual(report["status"], "insufficient_evidence")
                missing = next(row for key, row in report["dimensions"].items() if key != axis)
                self.assertEqual((missing["valid_pairs"], missing["mean"]), (0, None))

    def test_cf_margin_reports_quantiles_and_does_not_count_same_source_as_independent(self):
        dictionary, protocol, _ = load_acceptance()
        axes = protocol["counterfactual"]["directions"]
        metric = "cf_margin"
        source = {"decisions": {}, "samples": {}}
        margins = [-.04, 0, .01, .02, .06] * 6
        for axis in axes:
            for i, margin in enumerate(margins):
                ref = f"{axis}.{i}"
                source["decisions"][ref] = dict(world_seed=1, episode_group=ref, counterfactual_group=None)
                source["samples"][ref] = dict(metric_id=metric, decision_id=ref, dimension=axis,
                                              numerator=margin, baseline_numerator=0, denominator=1)
        def report():
            return derive_metric(source, digest_json(source), metric, dictionary["metrics"][metric],
                                 protocol, partition_lineage)
        same = report()
        self.assertEqual(same["status"], "insufficient_evidence")
        self.assertTrue(all(row["independent_groups"] == 1 and row["margin_pass_rate"] == .4
                            for row in same["dimensions"].values()))
        for ref, decision in source["decisions"].items():
            decision["world_seed"] = int(ref.rsplit(".", 1)[-1])
        independent = report()
        self.assertEqual(independent["status"], "reported")
        row = next(iter(independent["dimensions"].values()))
        self.assertEqual((row["mean"], row["median"]), (.01, .01))
        self.assertEqual(row["quantiles"], dict(p05=-.04, p25=0, p50=.01, p75=.02, p95=.06))

    def test_capture_checks_model_bytes_and_state_before_running_backend(self):
        source, runtime = self.fixture()
        state = {"npc": {"progress": 0}}
        design = runtime["design"]
        design["pairs"]["r"]["initial_state_sha256"] = digest_json(state)
        checkpoint = b"test checkpoint byte stream"
        design["models"]["candidate"] = sha256(checkpoint).hexdigest()
        calls = []
        def runner(**kwargs):
            calls.append(kwargs)
            self.assertEqual(kwargs["checkpoint"], checkpoint)
            kwargs["initial_state"]["npc"]["progress"] = 1
            return {k: v for k, v in runtime["exports"]["r"]["candidate"].items() if k != "manifest"}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.bin"
            path.write_bytes(checkpoint)
            design = prepare_runtime_design("G2", dict(candidate=path, baseline=path),
                                            {"r": dict(world_seed=0, window_s=(0,20), initial_state=state)},
                                            design["samples"], branch="E3")
            self.assertEqual(design["models"]["candidate"], sha256(checkpoint).hexdigest())
            export = capture_run_export(design, "r", "candidate", path, state, "recorded-run", runner)
            self.assertEqual(export["manifest"]["world_seed"], 0)
            self.assertEqual(state["npc"]["progress"], 0)
            with self.assertRaisesRegex(ValueError, "initial state"):
                capture_run_export(design, "r", "candidate", path, {}, "bad-state", runner)
            path.write_bytes(b"different model")
            with self.assertRaisesRegex(ValueError, "model artifact"):
                capture_run_export(design, "r", "candidate", path, state, "bad-model", runner)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("evidence_kind", registration_proposal(source, runtime))

    def test_negative_forged_or_hidden_observation_detected_by_raw_trace(self):
        source, runtime = self.fixture()
        design = runtime["design"]
        design["stage"] = source["stage"] = "G3"
        del design["branch"]
        design["samples"]["s"].update(metric_id="info_leak", metadata={"actor_ref":"npc"})
        source["samples"]["s"].update(metric_id="info_leak", numerator=0)
        source["relationship_updates"] = []
        exports = runtime["exports"]["r"]
        for arm, run in exports.items():
            run["projections"] = {"relationship_updates": []} if arm == "candidate" else {}
            run["observations"]["s"]["facts"] = {"reads":[{"observation_ref":"obs", "field":"level"}]}
            run["world"]["events"]["event"] = {"event_at_s": 2}
            run["world"]["observations"]["obs"] = dict(event_ref="event", recipient_ref="npc", observed_at_s=3,
                                                       visible_fields=["level"])
        def evaluate():
            source["authority"] = deepcopy(exports["candidate"]["world"])
            source["baseline_authority"] = deepcopy(exports["baseline"]["world"])
            approval = dict(registration_proposal(source, runtime), evidence_kind="formal")
            return verify_runtime_evidence(source, runtime, approval, "G3")
        self.assertEqual(evaluate()["s"]["numerator"], 0)
        for change in ({"recipient_ref":"other"}, {"observed_at_s":11}, {"visible_fields":[]}, {"event_ref":"forged"}):
            with self.subTest(change=change):
                original = exports["candidate"]["world"]["observations"]["obs"]
                exports["candidate"]["world"]["observations"]["obs"] = dict(original, **change)
                with self.assertRaisesRegex(ValueError, "diverges from raw runtime facts"):
                    evaluate()
                exports["candidate"]["world"]["observations"]["obs"] = original
