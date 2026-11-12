from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from npc_training.acceptance import load_acceptance, validate_acceptance
from npc_training.contract import load_contract
from npc_training.versioning import digest_json


@contextmanager
def approved_source(source, *, registered_stage=None, artifact_overrides=None, runtime=None):
    """Simulate an independent publisher's registry snapshot in an isolated fixture."""
    record = dict(stage=registered_stage or source["stage"], split="test", source_sha256=digest_json(source),
                  evidence_kind="formal" if runtime is not None else "synthetic",
                  run_design_sha256=digest_json((runtime or {}).get("design")),
                  run_exports_sha256=digest_json((runtime or {}).get("exports")))
    if record["stage"] == "G2":
        for field in ("reviewer_directory", "review_export"):
            record[field + "_sha256"] = digest_json(source.get(field))
    record.update(artifact_overrides or {})
    raw = json.dumps(dict(schema_version="npc-test-source-registrations/2",
                          registrations={"approved": record})).encode("utf-8")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "registry.json"
        path.write_bytes(raw)
        with (patch("npc_training.acceptance_provenance.SOURCE_REGISTRY_PATH", path),
              patch("npc_training.acceptance_provenance.SOURCE_REGISTRY_SHA256", sha256(raw).hexdigest())):
            if runtime is not None:
                yield "approved"
            else:
                with patch("npc_training.acceptance_evidence.verify_runtime_evidence",
                           side_effect=lambda bundle, *_: bundle["samples"]):
                    yield "approved"


class AcceptanceContractTest(unittest.TestCase):
    def setUp(self):
        self.metrics, self.protocol, self.host = load_acceptance()
        _, self.features = load_contract()

    def check(self):
        return validate_acceptance(self.metrics, self.protocol, self.host, self.features)

    def test_complete_metrics_and_personality_dimensions(self):
        result = self.check()
        self.assertEqual(result["metric_count"], 52)
        self.assertEqual(result["counterfactual_dimensions"], 25)
        self.assertEqual(result["experiments"], ["E0", "E1", "E2", "E3", "E4", "E5"])

    def test_missing_definition_or_dimension_is_rejected(self):
        del self.protocol["counterfactual"]["directions"]["personality.organization"]
        with self.assertRaisesRegex(ValueError, "counterfactual"):
            self.check()
        self.metrics, self.protocol, _ = load_acceptance()
        del self.metrics["metrics"]["m0_human_pairwise"]["denominator"]
        with self.assertRaisesRegex(ValueError, "denominator"):
            self.check()

    def test_m1_cannot_rename_a_frozen_prediction_or_bypass_prior(self):
        for patch in ({"labels": {**self.protocol["m1"]["labels"], "duration": {
                        "prediction": "invented_duration", "type": "continuous", "valid": "invalid"}}},
                      {"fallback": "accept_unvalidated"}):
            with self.subTest(patch=patch):
                protocol = deepcopy(self.protocol)
                protocol["m1"].update(patch)
                with self.assertRaises(ValueError):
                    validate_acceptance(self.metrics, protocol, self.host, self.features)

    def test_g4_requires_both_gates_and_no_unapproved_limits(self):
        self.protocol["gates"]["G4"]["depends_on"] = ["G4-F"]
        with self.assertRaisesRegex(ValueError, "gate"):
            self.check()
        _, self.protocol, _ = load_acceptance()
        self.protocol["performance"]["release_thresholds"] = {"decision_rate": 2000}
        with self.assertRaisesRegex(ValueError, "unapproved"):
            self.check()

    def test_ablations_cannot_remove_world_rules_and_backlog_must_resolve(self):
        self.protocol["experiments"]["E5"]["remove_world_constraints"] = True
        with self.assertRaisesRegex(ValueError, "ablation"):
            self.check()
        _, self.protocol, _ = load_acceptance()
        self.protocol["pending_acceptance"][0]["metrics"] = ["missing.metric"]
        with self.assertRaisesRegex(ValueError, "pending"):
            self.check()

    def test_f39_absolute_noninferiority_and_superiority_boundaries(self):
        from npc_training.acceptance_results import classify_comparison
        for lower, upper, noninferior, improved in [
            (0, 0, "passed", "failed"),
            (0, .02, "passed", "insufficient_evidence"),
            (-.01, .02, "insufficient_evidence", "insufficient_evidence"),
            (.001, .02, "passed", "passed"),
            (-.03, -.001, "failed", "failed"),
        ]:
            with self.subTest(lower=lower, upper=upper):
                result = classify_comparison(.86, .85, [lower, upper])
                self.assertEqual(result, dict(absolute="passed", noninferiority=noninferior, improvement=improved))
        self.assertEqual(classify_comparison(.84, .85, [.01, .02])["absolute"], "failed")
        self.assertEqual(classify_comparison(None, .85, None)["improvement"], "insufficient_evidence")
        self.assertEqual(classify_comparison(.86, .85, [-.04, -.01], direction="lower")["improvement"], "passed")

    def test_f40_e5_parent_is_deterministic_and_validation_only(self):
        from npc_training.acceptance_results import select_e5_parent
        validation = "a" * 64
        base = dict(split="validation", validation_sha256=validation, eligible=True, gate="passed",
                    m0_checkpoints={str(seed): digit * 64 for seed, digit in zip((17,42,113), "123")},
                    validation_gate_sha256="c"*64,
                    validation_seed_scores={str(seed): dict(m0_human_pairwise=.88, route_success=.72)
                                            for seed in (17,42,113)})
        e3 = dict(base, branch="E3", m1_checkpoint_sha256=None)
        e4 = dict(base, branch="E4", m1_checkpoint_sha256="b"*64)
        selected = select_e5_parent([e4,e3], validation, self.protocol)
        self.assertEqual(selected["branch"], "E3")
        self.assertEqual(selected, select_e5_parent([e3,e4],validation,self.protocol))
        better = dict(e4, validation_seed_scores={seed: dict(scores, route_success=.73)
                                                for seed,scores in base["validation_seed_scores"].items()})
        self.assertEqual(select_e5_parent([e3,better],validation,self.protocol)["branch"],"E4")
        with self.assertRaisesRegex(ValueError,"more than once"):
            select_e5_parent([e3,e3],validation,self.protocol)
        with self.assertRaisesRegex(ValueError,"validation"):
            select_e5_parent([dict(e3,split="test")],validation,self.protocol)

    def test_f41_censored_durations_do_not_enter_point_error(self):
        from npc_training.acceptance_results import duration_summary
        rows = [
            dict(status="observed", elapsed_seconds=10, prediction=8),
            dict(status="right_censored", observed_lower_bound_s=30, prediction=20),
            dict(status="unknown"),
        ]
        result = duration_summary(rows)
        self.assertEqual((result["mae_s"],result["observed"],result["right_censored"],result["under_bound"]), (2,1,1,1))
        self.assertIsNone(duration_summary(rows[1:])["mae_s"])
        with self.assertRaisesRegex(ValueError,"censored"):
            duration_summary([dict(rows[1],elapsed_seconds=30)])

    def test_f42_calibration_requires_output_subtype_and_valid_thresholds(self):
        from npc_training.acceptance_results import validate_calibration_registry
        row = dict(output="elapsed_seconds",subtype="wait",validation_sha256="a"*64,tolerance=30,
                   risk_threshold=None,confidence_floor=None,checkpoint_sha256=None,status="planned")
        entry = self.protocol["m1"]["calibration_registry"]
        validate_calibration_registry(dict(entry, entries=[row]), self.features)
        for change in (dict(subtype="unknown"),dict(tolerance=-1),dict(validation_sha256="test"),
                       dict(status="enabled"),dict(risk_threshold=.5)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_calibration_registry(dict(entry,entries=[dict(row,**change)]),self.features)
        with self.assertRaisesRegex(ValueError,"missing"):
            validate_calibration_registry(entry,self.features,required=[("elapsed_seconds","wait")])
        with self.assertRaisesRegex(ValueError,"missing"):
            validate_calibration_registry(dict(entry, entries=[row]), self.features,
                                          required=[("elapsed_seconds","wait")], enabled_only=True)

    def test_f43_contract_rejects_threshold_gate_and_statistics_drift(self):
        for edit, error in [
            (lambda m,p: m["metrics"]["m0_human_pairwise"]["criterion"].update(value=.80),"metric"),
            (lambda m,p: m["metrics"].update(made_up=m["metrics"].pop("m0_human_pairwise")),"metric"),
            (lambda m,p: p["gates"]["G2"]["required_metrics"].remove("cf_direction"),"gate"),
            (lambda m,p: p["statistics"]["bootstrap"].update(confidence=.90),"statistics"),
            (lambda m,p: p["experiments"]["E5"]["parent_selection"].update(allowed_branches=["E0"]),"E5"),
        ]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError,error):
                metrics,protocol,host=load_acceptance()
                edit(metrics,protocol)
                validate_acceptance(metrics,protocol,host,self.features)

    def test_f43_rejects_nonempty_rewrites_to_metric_definitions(self):
        for field in ("name", "eligible_scope", "numerator", "denominator", "calculation", "failure"):
            with self.subTest(field=field):
                metrics = deepcopy(self.metrics)
                metrics["metrics"]["m0_human_pairwise"][field] += " 使用另一个评估口径。"
                with self.assertRaisesRegex(ValueError, "metric"):
                    validate_acceptance(metrics, self.protocol, self.host, self.features)

    def test_f43_pending_tasks_cannot_be_removed_or_replaced(self):
        for task_id in ("F27", "P2-03"):
            for replacement in (None, f"{task_id}-other"):
                with self.subTest(task_id=task_id, replacement=replacement):
                    protocol = deepcopy(self.protocol)
                    tasks = protocol["pending_acceptance"]
                    index = next(i for i, item in enumerate(tasks) if item["id"] == task_id)
                    if replacement is None:
                        tasks.pop(index)
                    else:
                        tasks[index]["id"] = replacement
                    with self.assertRaisesRegex(ValueError, "pending"):
                        validate_acceptance(self.metrics, protocol, self.host, self.features)

    def test_f43_pending_task_evidence_and_valid_metric_links_cannot_drift(self):
        for changes in (
            {"evidence": "只检查一条已完成记录。"},
            {"metrics": ["goal_progress"]},
            {"phase": "P2", "gate": "G1"},
        ):
            with self.subTest(changes=changes):
                protocol = deepcopy(self.protocol)
                protocol["pending_acceptance"][1].update(changes)
                with self.assertRaisesRegex(ValueError, "pending"):
                    validate_acceptance(self.metrics, protocol, self.host, self.features)

    def test_f43_gate_evidence_and_pass_permissions_cannot_drift(self):
        for changes in ({"evidence": ["只做结构检查。"]}, {"on_pass": "立即发布正式模型"}):
            with self.subTest(changes=changes):
                protocol = deepcopy(self.protocol)
                protocol["gates"]["G0"].update(changes)
                with self.assertRaisesRegex(ValueError, "gate"):
                    validate_acceptance(self.metrics, protocol, self.host, self.features)

    def test_f44_training_health_counts_unique_human_reviews_and_reload(self):
        from npc_training.acceptance_results import assess_training_health
        runs=[dict(seed=seed,probe_sha256="a"*64,losses=[1,.8,.7],nonfinite_training_steps=0,checkpoint_sha256="b"*64,
                   reload_sha256="b"*64,reload_max_abs_error=0,reload_probe_sha256="a"*64,
                   reload_process_isolated=True) for seed in (17,42,113)]
        reviews=[dict(decision_id=f"d{i}",reviewer_ref="r1",source="human",evidence_sha256="a"*64) for i in range(100)]
        self.assertEqual(assess_training_health(runs,reviews,self.protocol)["status"],"passed")
        self.assertEqual(assess_training_health(runs,reviews[:99]+[reviews[0]],self.protocol)["status"],
                         "insufficient_evidence")
        runs[0]["losses"][1]=float("nan")
        self.assertEqual(assess_training_health(runs,reviews,self.protocol)["status"],"failed")
        runs[0]["losses"][1]=.8
        runs[0]["reload_sha256"]="c"*64
        self.assertEqual(assess_training_health(runs,reviews,self.protocol)["status"],"failed")

    def test_f43_01_freezes_complete_fallback_performance_and_experiments(self):
        variants = [
            ("fallback", ("world_constraints",), "optional"),
            ("performance", ("reference_windows", "headless_budget", "measure_wall_s"), 20),
            ("performance", ("reference_windows", "ue_combined", "repetitions"), 1),
            ("world_regression", ("npc_counts", "g4_min"), 20),
            ("world_regression", ("game_horizon_years_g4",), 1),
            *(("experiments", (branch, "comparison"), "modified") for branch in ("E0", "E1", "E2", "E3", "E4")),
        ]
        for section, path, value in variants:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, section):
                protocol = deepcopy(self.protocol)
                cell = protocol[section]
                for key in path[:-1]:
                    cell = cell[key]
                cell[path[-1]] = value
                validate_acceptance(self.metrics, protocol, self.host, self.features)

    def test_f43_02_freeze_metadata_must_describe_actual_result(self):
        from npc_training.acceptance import RUN_MANIFEST, validate_freeze_metadata
        outcome = self.check()
        current = dict(fingerprint={"sha256": "a" * 64}, dependency_fingerprints={"world": "b" * 64})
        frozen = dict(stage="P0-05", status="frozen", coverage=outcome,
                      stage_gate_status={gate: "pending" for gate in outcome["gates"]},
                      verification=dict(manifest=RUN_MANIFEST, tests_passed=100, skipped=0,
                                        python="3.12.4", platform="win-amd64"))
        manifest = dict(stage="P0-05", status="passed", freeze_sha256="c" * 64, coverage=outcome,
                        stage_gate_status=frozen["stage_gate_status"], **current,
                        environment=dict(python_version="3.12.4", platform="win-amd64"),
                        results={"unittest": dict(exit_code=0, tests_run=100, skipped=0)})
        validate_freeze_metadata(frozen, outcome, current, manifest, "c" * 64)
        patches = [
            ("coverage", dict(outcome, metric_count=1)), ("coverage", dict(outcome, pending_tasks=0)),
            ("status", "passed"), ("verification", dict(frozen["verification"], manifest="../not-this-run.json")),
            *(("stage_gate_status", {**frozen["stage_gate_status"], gate: "passed"}) for gate in outcome["gates"]),
        ]
        for field, value in patches:
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_freeze_metadata({**frozen, field: value}, outcome, current, manifest, "c" * 64)
        with self.assertRaisesRegex(ValueError, "manifest"):
            validate_freeze_metadata(frozen, outcome, current, dict(manifest, freeze_sha256="d" * 64), "c" * 64)

    def test_negative_manifest_requires_all_commands_codes_and_hashed_logs(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from npc_training.acceptance import REQUIRED_RUNS, verify_manifest_logs
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            executable = "python.exe"
            raw = b"Ran 1 test in 0.1s\nOK\n"
            results = {}
            for key,(args, code) in REQUIRED_RUNS.items():
                filename = key + ".txt"
                (directory / filename).write_bytes(raw)
                results[key] = dict(command=[executable,"-B","-X","utf8","-m",*args],
                                    stdout_stderr=filename,sha256=sha256(raw).hexdigest(),
                                    expected_exit_code=code,exit_code=code,tests_run=1)
            tests = {"sha256": "a"*64}
            manifest = dict(environment={"executable":executable},results=results,test_files=tests)
            verify_manifest_logs(manifest,directory,tests)
            for patch in ("missing", "exit_code", "expected_exit_code", "test_files"):
                altered = deepcopy(manifest)
                if patch == "missing":
                    del altered["results"]["validate_acceptance"]
                elif patch == "test_files":
                    altered["test_files"] = {}
                else:
                    altered["results"]["validate_acceptance"][patch] = 1
                with self.subTest(patch=patch), self.assertRaises(ValueError):
                    verify_manifest_logs(altered,directory,tests)
            path=directory/"negative_versioning.txt"
            path.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                verify_manifest_logs(manifest,directory,tests)
            path.unlink()
            with self.assertRaisesRegex(ValueError,"missing"):
                verify_manifest_logs(manifest,directory,tests)

    def blind_fixture(self, directional=200):
        from npc_training.versioning import digest_json
        pairs, decisions, reviews = [], {}, {}
        for i in range(200):
            pair, decision = f"pair.{i}", f"decision.{i}"
            candidates = ["a", "b"]
            decisions[decision] = dict(candidates={"a": True, "b": True}, world_seed=i,
                                       episode_group=f"ep.{i}", counterfactual_group=None)
            ballots = []
            for voter in ("judge.a", "judge.b"):
                ballot = dict(record_ref=f"{pair}.{voter}", reviewer_ref=voter, source="human", blind=True,
                              preference="a" if i < directional else "no_direction")
                evidence = dict(ballot, pair_id=pair, decision_id=decision, candidate_ids=candidates)
                hashed = digest_json(evidence)
                reviews[hashed] = evidence
                ballots.append(dict(ballot, evidence_sha256=hashed))
            pairs.append(dict(pair_id=pair, decision_id=decision, candidate_ids=candidates, reviews=ballots))
        source = dict(schema_version="npc-frozen-test-source/2", stage="G2", split="test", decisions=decisions, samples={},
                      reviewer_directory=dict(issuer_ref="directory", identities={"judge.a": "person.a", "judge.b": "person.b"}),
                      review_export=dict(issuer_ref="directory", export_ref="test-export", records=reviews),
                      primary_metric="m0_human_pairwise", m1_layers=[],
                      calibration_registry=self.protocol["m1"]["calibration_registry"])
        digest = digest_json(source)
        for pair in pairs:
            pair["dataset_sha256"] = digest
        return source, pairs, digest

    def test_f47_blind_pairs_require_count_direction_and_registered_evidence(self):
        from npc_training.acceptance_results import assess_blind_review
        for directional, expected in ((1, "insufficient_evidence"), (130, "insufficient_evidence"), (131, "passed")):
            source, rows, hashed = self.blind_fixture(directional)
            result = assess_blind_review(rows, self.protocol, source, hashed)
            self.assertEqual((result["status"], result["directional"], result["valid_pairs"]),
                             (expected, directional, 200))
        for patch in ({"candidate_ids": ["a", "not-registered"]}, {"decision_id": "invented"},
                      {"dataset_sha256": None}, {"pair_id": "made-up", "valid_pair": True}):
            self.assertEqual(assess_blind_review([dict(rows[0], **patch)], self.protocol, source, hashed)["valid_pairs"], 0)
        self.assertEqual(assess_blind_review([rows[0], rows[0]], self.protocol, source, hashed)["valid_pairs"], 0)
        duplicated = deepcopy(rows[:2])
        duplicated[1]["reviews"][0]["evidence_sha256"] = duplicated[0]["reviews"][0]["evidence_sha256"]
        self.assertEqual(assess_blind_review(duplicated, self.protocol, source, hashed)["valid_pairs"], 0)

    def test_f48_risk_recall_and_new_misses_for_all_binary_heads(self):
        from npc_training.acceptance_results import assess_m1_outputs
        policy = self.protocol["m1"]["gate_policy"]["risk"]
        entries, layers = [], []
        for output, target in policy["critical_label"].items():
            common = dict(output=output,subtype="offer_terms",validation_sha256="a"*64,checkpoint_sha256="b"*64)
            entries.append(dict(common,tolerance=.2,risk_threshold=.6,confidence_floor=.8,status="enabled"))
            layers.append(dict(common,labels=100,positive=50,negative=50,
                               evaluation_samples=[dict(sample_id=f"risk.{i}",group_ref=f"group.{i // 2}",label=i % 2,
                                                        prediction=.9 if i % 2 else .1, prior=.7 if i % 2 else .3,
                                                        confidence=1) for i in range(100)]))
        registry = dict(self.protocol["m1"]["calibration_registry"],entries=entries)
        baseline = assess_m1_outputs(layers,registry,self.features,self.protocol)
        self.assertEqual(len(baseline["enabled_layers"]),3)
        self.assertEqual(next(iter(baseline["runtime_calibrations"].values()))
                         ["risk_thresholds"]["offer_terms"]["accept_probability"],.6)
        for index, layer in enumerate(layers):
            output=layer["output"]
            target=policy["critical_label"][output]
            for prior_detected in (True, False):
                altered=deepcopy(layers)
                for risk in altered[index]["evaluation_samples"]:
                    if risk["label"] == target:
                        risk["prediction"]=.5
                        if not prior_detected:
                            risk["prior"]=.5
                report=assess_m1_outputs(altered,registry,self.features,self.protocol)
                self.assertEqual(report["heads"][output]["layers"]["offer_terms"],"calibration_failed")
                self.assertEqual(len(report["enabled_layers"]),2)
        changed=deepcopy(layers)
        changed[0].update(labels=5,positive=2,negative=3)
        self.assertEqual(len(assess_m1_outputs(changed,registry,self.features,self.protocol)["enabled_layers"]),2)

    def test_f49_f43_05_require_model_metric_sources_not_caller_statuses(self):
        from npc_training.acceptance_evidence import assess_g2, partition_lineage
        from npc_training.acceptance_provenance import derive_metric
        from npc_training.versioning import digest_json
        source,pairs,hashed=self.blind_fixture()
        packet=dict(source=source,blind_pairs=pairs,branch="E3")
        def assess(value, digest):
            with approved_source(value["source"] if digest == digest_json(value["source"]) else source) as registration:
                return assess_g2(value,self.protocol,self.features,self.metrics,registration_id=registration)
        with self.assertRaisesRegex(ValueError, "every valid directional review"):
            assess(packet,hashed)
        for injection in ({"group_rows":[]},{"metric_statuses":{"m0_human_pairwise":"passed"}}):
            with self.assertRaisesRegex(ValueError,"free metric"):
                assess(dict(packet,**injection),hashed)
        def bound_source(rows):
            altered=dict(source,samples=rows)
            digest=digest_json(altered)
            reviews=[dict(pair,dataset_sha256=digest) for pair in pairs]
            return dict(packet,source=altered,blind_pairs=reviews),digest
        row=dict(metric_id="m0_human_pairwise",decision_id="decision.0",pair_id="pair.0",denominator=1,
                 numerator=1,baseline_numerator=0,model_choice="a",baseline_choice="b")
        for rows,error in [
            ({"s":dict(row,denominator=0)},"denominator"),
            ({"s":dict(row,world_seed=123)},"lineage"),
            ({"s":row,"other":dict(row,episode_group="other")},"repeats"),
            ({"s":dict(row,pair_id="pair.1")},"directional review"),
        ]:
            altered,digest=bound_source(rows)
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,error):
                assess(altered,digest)
        rows = {str(i): dict(row, decision_id=f"decision.{i}", pair_id=f"pair.{i}") for i in range(200)}
        altered,digest=bound_source(dict(list(rows.items())[:32]))
        with self.assertRaisesRegex(ValueError, "every valid directional review"):
            assess(altered,digest)
        altered,digest=bound_source(rows)
        result=assess(altered,digest)
        self.assertEqual(result["independent_groups"]["independent_groups"],200)
        metric="m0_human_pairwise"
        valid=derive_metric(altered["source"],digest,metric,self.metrics["metrics"][metric],
                            self.protocol,partition_lineage)
        for field,value in (("numerator",0),("dataset_sha256","a"*64),("statistical_groups",1)):
            with self.assertRaisesRegex(ValueError,"diverges"):
                assess(dict(altered,metric_reports={metric:dict(valid,**{field:value})}),digest)
        with self.assertRaisesRegex(ValueError,"registered hash"):
            assess(altered,hashed)

    def test_negative_external_approval_and_review_identity(self):
        from npc_training.acceptance_evidence import assess_g2
        source, pairs, hashed = self.blind_fixture()
        def evaluate(source, pairs, approval):
            return assess_g2(dict(source=source, blind_pairs=pairs, branch="E3"),
                             self.protocol, self.features, self.metrics, registration_id=approval)
        with self.assertRaisesRegex(ValueError, "registration is unknown"):
            evaluate(source, pairs, hashed)
        with approved_source(source) as approval:
            from npc_training.acceptance_provenance import SOURCE_REGISTRY_PATH
            SOURCE_REGISTRY_PATH.write_bytes(SOURCE_REGISTRY_PATH.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "registry digest mismatch"):
                evaluate(source, pairs, approval)
        with approved_source(source, registered_stage="G3") as approval:
            with self.assertRaisesRegex(ValueError, "test partition"):
                evaluate(source, pairs, approval)
        with approved_source(source) as approval:
            with self.assertRaisesRegex(ValueError, "registered hash"):
                evaluate(dict(source, primary_metric="forged"), pairs, approval)
            with self.assertRaisesRegex(ValueError, "test partition"):
                evaluate(dict(source, split="validation"), pairs, approval)
            ballots = deepcopy(pairs)
            ballots[0]["reviews"][0]["preference"] = "b"
            with self.assertRaisesRegex(ValueError, "invalid identity, pairing or original record"):
                evaluate(source, ballots, approval)
            with self.assertRaisesRegex(ValueError, "each accredited export record"):
                evaluate(source, pairs[:-1], approval)
            ballots[0]["reviews"][0]["evidence_sha256"] = ballots[0]["reviews"][1]["evidence_sha256"]
            with self.assertRaisesRegex(ValueError, "each accredited export record"):
                evaluate(source, ballots, approval)

        for aliases in ({"judge.a": "same", "judge.b": "same"}, {"judge.a": "person.a"}):
            changed = dict(source, reviewer_directory=dict(source["reviewer_directory"], identities=aliases))
            reviews = [dict(pair, dataset_sha256=digest_json(changed)) for pair in pairs]
            with approved_source(changed) as approval:
                with self.assertRaisesRegex(ValueError, "invalid identity"):
                    evaluate(changed, reviews, approval)
        with approved_source(source, artifact_overrides={"review_export_sha256": "a"*64}) as approval:
            with self.assertRaisesRegex(ValueError, "independently registered digest"):
                evaluate(source, pairs, approval)

    def test_negative_cf_direction_needs_independent_groups_in_every_dimension(self):
        from npc_training.acceptance_evidence import partition_lineage
        from npc_training.acceptance_provenance import derive_metric

        axes = list(self.protocol["counterfactual"]["directions"])
        metric = "cf_direction"

        def evaluate(seeds_by_axis):
            source = {"decisions": {}, "samples": {}}
            for axis in axes:
                for i in range(30):
                    ref = f"{axis}.{i}"
                    source["decisions"][ref] = dict(world_seed=seeds_by_axis(axis, i), episode_group=ref,
                                                    counterfactual_group=None)
                    source["samples"][ref] = dict(metric_id=metric, decision_id=ref, dimension=axis,
                                                  denominator=1, numerator=1, baseline_numerator=1)
            return derive_metric(source, digest_json(source), metric, self.metrics["metrics"][metric],
                                 self.protocol, partition_lineage)

        same = evaluate(lambda axis, i: 1)
        self.assertEqual(same["denominator"], 750)
        self.assertEqual(same["status"], "insufficient_evidence")
        self.assertTrue(all(row["independent_groups"] == 1 for row in same["dimensions"].values()))
        shortage = evaluate(lambda axis, i: i % 29 if axis == axes[-1] else i)
        self.assertEqual(shortage["dimensions"][axes[-1]]["independent_groups"], 29)
        self.assertEqual(shortage["status"], "insufficient_evidence")
        complete = evaluate(lambda axis, i: i)
        self.assertEqual(complete["status"], "passed")
        self.assertTrue(all(row["independent_groups"] == 30 for row in complete["dimensions"].values()))

    def test_g2_can_pass_with_complete_frozen_receipts_and_prior_only(self):
        from npc_training.acceptance_evidence import assess_g2, partition_lineage
        from npc_training.acceptance_provenance import derive_metric
        from npc_training.versioning import digest_json
        source, pairs, _ = self.blind_fixture()
        samples = source["samples"]
        rules = self.protocol["gates"]["G2"]["required_metrics"]
        derived = {"g2_blind_review_pairs", "g2_independent_groups", "m1_head_routing"}
        for metric in set(rules) - derived:
            if metric == "cf_direction":
                for axis in self.protocol["counterfactual"]["directions"]:
                    for i in range(30):
                        ref=f"{axis}.{i}"
                        source["decisions"][ref]=dict(source["decisions"][f"decision.{i}"])
                        samples[ref]=dict(metric_id=metric,decision_id=ref,denominator=1,dimension=axis,
                                          numerator=1,baseline_numerator=1)
                continue
            for i in range(200 if metric == "m0_human_pairwise" else 2):
                yes = int(self.metrics["metrics"][metric]["criterion"]["op"] != "eq")
                row=dict(metric_id=metric,decision_id=f"decision.{i}",denominator=1,numerator=yes,baseline_numerator=yes)
                if metric == "m0_human_pairwise":
                    row.update(pair_id=f"pair.{i}",model_choice="a",baseline_choice="b",baseline_numerator=0)
                samples[f"{metric}.{i}"]=row
        registered=digest_json(source)
        pairs=[dict(pair,dataset_sha256=registered) for pair in pairs]
        results={metric:derive_metric(source,registered,metric,self.metrics["metrics"][metric],
                                      self.protocol,partition_lineage) for metric in set(rules)-derived}
        packet=dict(source=source,blind_pairs=pairs,branch="E3",metric_reports=results)
        with approved_source(source) as approval:
            outcome=assess_g2(packet,self.protocol,self.features,self.metrics,registration_id=approval)
        self.assertEqual(outcome["status"],"passed")
        self.assertEqual(set(outcome["metric_reports"]), set(rules) | {"cf_margin"})
        self.assertEqual(outcome["deployment_calibrations"],{})

    def test_f49_group_count_collapses_overlapping_lineage(self):
        from npc_training.acceptance_evidence import assess_independent_groups
        rows = [dict(world_seed=i % 3, episode_group=f"ep.{i % 2}", counterfactual_group=None) for i in range(500)]
        for stage, minimum in (("G2", 32), ("G3", 50)):
            with self.subTest(stage=stage):
                self.assertEqual(assess_independent_groups(rows, stage, self.protocol)["independent_groups"], 1)
                independents = [dict(world_seed=i, episode_group=f"ep.{i}", counterfactual_group=None)
                                for i in range(minimum)]
                self.assertEqual(assess_independent_groups(independents[:-1], stage, self.protocol)["status"],
                                 "insufficient_evidence")
                self.assertEqual(assess_independent_groups(independents, stage, self.protocol)["status"], "passed")

    def test_f45_relationship_authority_is_required(self):
        from npc_training.acceptance_evidence import assess_relationships
        from npc_training.versioning import digest_json
        kinds=self.protocol["relationship_outcomes"]["event_directions"]
        events=[dict(event_ref=k,kind=k,event_at_s=10,observer_ref="A",counterparty_ref="B",observation_ref=k+".obs")
                for k in kinds]
        updates=[dict(event_ref=k,observer_ref="A",counterparty_ref="B",observation_ref=k+".obs",at_s=20,delta=v)
                 for k,v in kinds.items()]
        state={"A/B":{"trust":.25}}
        snapshots={mode:dict(mode=mode,run_ref=mode,checkpoint_ref="saved",state=state)
                   for mode in ("continuous","restored")}
        authority=dict(events={row["event_ref"]:row for row in events},
                       observations={k+".obs":dict(event_ref=k,recipient_ref="A",observed_at_s=20) for k in kinds},
                       snapshots=snapshots)
        reloads=[dict(continuous_ref="continuous",restored_ref="restored",continuous_sha256=digest_json(state),
                      restored_sha256=digest_json(state))]
        def check(events=events,updates=updates,reloads=reloads):
            return assess_relationships(events,updates,reloads,self.protocol,authority=authority)
        self.assertEqual(check()["status"],"passed")
        for patch in (dict(at_s=19),dict(counterparty_ref="C"),dict(observation_ref="invented"),dict(event_ref="invented")):
            self.assertEqual(check(updates=[dict(updates[0],**patch),*updates[1:]])["status"],"failed")
        with self.assertRaisesRegex(ValueError,"observation"):
            check(events=[dict(events[0],observation_ref="invented"),*events[1:]])
        with self.assertRaisesRegex(ValueError,"relationship event"):
            check(events=[dict(events[0],event_ref="invented"),*events[1:]])
        self.assertEqual(check(reloads=[dict(reloads[0],continuous_sha256="b"*64,restored_sha256="b"*64)])["status"],"failed")

    def test_f50_replanning_requires_same_actor_refusal_and_real_later_action(self):
        from npc_training.acceptance_evidence import assess_autonomous_opportunities
        authority=dict(opportunities={},events={},observations={})
        def check(rows): return assess_autonomous_opportunities(rows,self.protocol,authority=authority)
        quiet=dict(opportunity_id="quiet",family="trade",status="no_opportunity")
        authority["opportunities"]["quiet"]=dict(family="trade",actor_ref="A",at_s=10,opportunity_exists=False)
        self.assertEqual(check([quiet])["status"],"insufficient_evidence")
        rows=[]
        for family in ("trade","cooperation","negotiation","replan"):
            authority["opportunities"][family]=dict(family=family,actor_ref="A",at_s=10,opportunity_exists=True,
                                                    valid_opportunity=True,trigger="npc")
            authority["events"][family]=dict(actor_ref="A",family=family,event_at_s=30,status="applied",
                                            candidate_ref="alternative",opportunity_id=family)
            rows.append(dict(opportunity_id=family,family=family,status="initiated",action_event_ref=family))
        self.assertEqual(check([dict(rows[0],status="available_not_initiated",action_event_ref=None)])["status"],"failed")
        authority["events"]["declined"]=dict(kind="refusal",observer_ref="A",event_at_s=15,candidate_ref="original")
        authority["observations"]["known"]=dict(event_ref="declined",recipient_ref="A",observed_at_s=20)
        authority["opportunities"]["replan"].update(refusal_event_ref="declined",rejected_candidate_ref="original")
        rows[-1].update(status="replanned_after_refusal",refusal_event_ref="declined",refusal_observation_ref="known")
        self.assertEqual(check(rows)["status"],"passed")
        for patch in (dict(refusal_event_ref="invented"),dict(action_event_ref="invented")):
            with self.assertRaises(ValueError):
                check([*rows[:-1],dict(rows[-1],**patch)])
        original=authority["events"]["replan"]
        for patch in (dict(event_at_s=19),dict(actor_ref="B"),dict(status="proposed")):
            authority["events"]["replan"]=dict(original,**patch)
            with self.assertRaises(ValueError):
                check(rows)

    def test_f46_registry_requires_negative_and_rejects_cross_split_repeat(self):
        from npc_training.acceptance_evidence import audit_coverage
        from npc_training.contract import read_json
        from npc_training.scenarios import load_scenarios
        registry = read_json("coverage_registry.json")
        catalog, _ = load_scenarios()
        row = dict(scenario_id="B01", split="train", world_seed=10001, template_family="borrow_offer",
                   episode_group="ep.1", counterfactual_group=None, unit_id="cluster.deal",
                   sample_id="sample", outcome="positive", applicable=True)
        inapplicable = dict(row, sample_id="na", outcome="not_applicable", applicable=False)
        report = audit_coverage([row, inapplicable], registry, catalog, self.features)
        self.assertIn("cluster.deal/train", report["missing_required"])
        self.assertEqual(report["cells"]["cluster.deal/train"], dict(positive=1, negative=0, not_applicable=1))
        negative = dict(row, sample_id="neg", outcome="negative")
        self.assertNotIn("cluster.deal/train", audit_coverage([row, negative], registry, catalog,
                                                            self.features)["missing_required"])
        cross = dict(row, scenario_id="B04", split="validation", world_seed=20004,
                     template_family="market_price", episode_group="ep.2")
        with self.assertRaisesRegex(ValueError, "split"):
            audit_coverage([row, cross], registry, catalog, self.features)
        with self.assertRaisesRegex(ValueError, "empty"):
            audit_coverage([], registry, catalog, self.features)
        del registry["units"]["cluster.deal"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            validate_acceptance(self.metrics, self.protocol, self.host, self.features, coverage_registry=registry)
        with self.assertRaisesRegex(ValueError, "coverage"):
            audit_coverage([row], registry, catalog, self.features)
