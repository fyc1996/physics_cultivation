"""Tiny real worlds and untrained checkpoints; no training or formal dev run."""
from contextlib import redirect_stdout
from copy import deepcopy
import gzip
import importlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


class ParallelDevelopment55Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = importlib.import_module('prototype.shared_world.tools.parallel_dev_v55')
        import torch
        from prototype.npc_policy import model_v55 as m
        from prototype.npc_policy.train_v55 import write_checkpoint
        torch.set_num_threads(1)
        # The desktop sandbox cannot atomically rename files in its virtual Temp.
        cls.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[3])
        cls.base = Path(cls.tmp.name)
        cls.models = []
        for width in (16, 24):
            torch.manual_seed(618)
            cls.models.append(write_checkpoint(m.Model(width=width), cls.base/f'test-only-{width}',
                dict(dataset_sha256='TEST_ONLY_NOT_TRAINED', dataset_metadata_sha256='TEST_ONLY_NOT_TRAINED',
                     seed=618, updates=0, accepted=False)))
        cls.kw = dict(seeds=(97000,), population=2, decisions=4, seconds=1, wall_seconds=30., jobs=2)
        cls.original = cls.base/'original'
        with redirect_stdout(io.StringIO()):
            cls.report = cls.p.develop(cls.models, cls.original, **cls.kw)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def copied(self):
        tmp = tempfile.TemporaryDirectory(dir=self.base)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)/'run'
        shutil.copytree(self.original, root)
        return root

    def resume(self, root, **overrides):
        with redirect_stdout(io.StringIO()):
            return self.p.develop(self.models, root, **dict(self.kw, **overrides))

    def case_paths(self, root):
        return sorted(root.glob('cases/*/retry-*/case-report.json'))

    def test_actual_spawned_scorers_save_bound_artifacts_and_full_replay(self):
        self.assertTrue(self.report['complete'])
        self.assertEqual(len(self.report['selection']['eligible']), 2)
        self.assertIsNotNone(self.report['selection']['selected'])
        self.assertFalse(self.report['blind_seeds_used'])
        self.assertEqual(self.report['common_elapsed_seconds'], {'97000': 1})
        for run in self.report['runs']:
            world = run['worlds'][0]
            self.assertEqual(world['same_horizon']['elapsed_seconds'], 1)
            self.assertEqual(world['full_horizon_metrics']['totals'], world['measurement']['totals'])
        for path in self.case_paths(self.original):
            case = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(case['status'], 'complete')
            self.assertNotEqual(case['pid'], os.getpid())
            self.assertEqual(case['start_method'], 'spawn')
            self.assertEqual(case['torch_threads'], 1)
            result = case['measurement']
            self.assertGreater(result['decisions'], 0)
            for artifact in result['artifacts'].values():
                self.assertEqual(self.p.e.course.sha(path.parent/artifact['path']), artifact['sha256'])
            with gzip.open(path.parent/result['artifacts']['trace']['path'], 'rt', encoding='utf-8') as stream:
                rows = [json.loads(line) for line in stream]
            self.assertEqual(len(rows), result['decisions'])
            self.assertTrue(all(row['model'] == case['model'] for row in rows))
        progress = json.loads((self.original/'progress.json').read_text(encoding='utf-8'))
        self.assertEqual(len(progress['cases']), 2)

    def test_resume_recovers_worker_reports_without_parent_progress_or_rerun(self):
        root = self.copied()
        paths = self.case_paths(root)
        before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths]
        (root/'progress.json').unlink()
        (root/'report.json').unlink()
        report = self.resume(root)
        self.assertEqual(before, [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths])
        self.assertEqual(report['selection'], self.report['selection'])
        self.assertEqual(len(self.case_paths(root)), 2)

    def test_interrupted_attempt_keeps_partial_trace_and_retries_separately(self):
        root = self.copied()
        first, second = self.case_paths(root)
        second_bytes = second.read_bytes()
        case = json.loads(first.read_text(encoding='utf-8'))
        trace = first.parent/case['measurement']['artifacts']['trace']['path']
        trace.write_bytes(b'interrupted gzip bytes')
        first.unlink()  # External termination before the atomic completed report.
        report = self.resume(root)
        self.assertTrue(report['complete'])
        self.assertEqual(trace.read_bytes(), b'interrupted gzip bytes')
        self.assertEqual(json.loads(first.read_text(encoding='utf-8'))['status'], 'incomplete')
        self.assertEqual(second.read_bytes(), second_bytes)
        self.assertEqual(len(self.case_paths(root)), 3)
        self.assertTrue((first.parent.parent/'retry-0001'/'case-report.json').is_file())

    def test_changed_config_evaluator_model_source_and_runner_are_refused(self):
        root = self.copied()
        before = (root/'progress.json').read_bytes()
        for changed in (dict(seconds=2), dict(decisions=5), dict(seeds=(97001,)), dict(jobs=1)):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, 'config'):
                self.resume(root, **changed)
        audit = self.p.e.source_audit()
        for field in ('evaluator_sha256', 'model_sources'):
            altered = deepcopy(audit)
            altered[field] = 'changed'
            with patch.object(self.p.e, 'source_audit', return_value=altered):
                with self.assertRaises(ValueError): self.resume(root)
        with patch.object(self.p, '__file__', self.models[0]):
            with self.assertRaisesRegex(ValueError, 'config'): self.resume(root)
        self.assertEqual(before, (root/'progress.json').read_bytes())

    def test_wrong_manifest_or_checkpoint_is_refused_before_resume(self):
        root = self.copied()
        replacement = self.base/'changed-model'
        shutil.copytree(self.models[0].parent, replacement, dirs_exist_ok=True)
        manifest = replacement/self.models[0].name
        meta = json.loads(manifest.read_text(encoding='utf-8'))
        meta['seed'] = 619
        manifest.write_text(json.dumps(meta), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'config'):
            self.p.develop([manifest, self.models[1]], root, **self.kw)
        weights = replacement/meta['checkpoint']
        weights.write_bytes(weights.read_bytes()+b'tampered')
        with self.assertRaisesRegex(ValueError, 'weights'):
            self.p.develop([manifest, self.models[1]], root, **self.kw)

    def test_completed_report_or_artifact_tamper_never_becomes_retry(self):
        for artifact in ('trace', 'initial', 'final', 'report'):
            with self.subTest(artifact=artifact):
                root = self.copied()
                path = self.case_paths(root)[0]
                case = json.loads(path.read_text(encoding='utf-8'))
                if artifact == 'report':
                    case['measurement']['decisions'] += 1
                    path.write_text(json.dumps(case), encoding='utf-8')
                else:
                    target = path.parent/case['measurement']['artifacts'][artifact]['path']
                    target.write_bytes(target.read_bytes()+b'tampered')
                with self.assertRaises(ValueError): self.resume(root)
                self.assertEqual(len(self.case_paths(root)), 2)

    def test_capped_actual_cases_stay_diagnostics_and_select_explicit_none(self):
        root = self.base/'capped'
        with redirect_stdout(io.StringIO()):
            report = self.p.develop(self.models, root, **dict(self.kw, seconds=86400, decisions=1))
        self.assertTrue(report['complete'])  # Finished execution, not full simulated horizon.
        self.assertIsNone(report['selection']['selected'])
        self.assertEqual(report['selection']['eligible'], [])
        for run in report['runs']:
            case = run['worlds'][0]
            self.assertEqual(case['measurement']['stop'], 'decision_cap')
            self.assertFalse(case['measurement']['full_horizon'])
            self.assertIsNone(case['full_horizon_metrics'])
            self.assertEqual(case['same_horizon']['elapsed_seconds'], 0)
        before = [p.read_bytes() for p in self.case_paths(root)]
        self.resume(root, seconds=86400, decisions=1)
        self.assertEqual(before, [p.read_bytes() for p in self.case_paths(root)])

    def test_selection_uses_full_horizon_only_and_all_requested_worlds(self):
        runs = [dict(model='short', width=64, seed=618, eligible=False,
                     full_horizon_totals=None, same_horizon_totals=dict(utility=999, goal_progress=999)),
                dict(model='full-a', width=64, seed=618, eligible=True,
                     full_horizon_totals=dict(utility=4, goal_progress=1),
                     same_horizon_totals=dict(utility=9, goal_progress=9)),
                dict(model='full-b', width=96, seed=619, eligible=True,
                     full_horizon_totals=dict(utility=5, goal_progress=0),
                     same_horizon_totals=dict(utility=0, goal_progress=0))]
        self.assertEqual(self.p._selection(runs)['selected'], 'full-b')
        self.assertEqual(len(self.p._selection(runs)['ranking']), 2)

    def test_missing_requested_world_prevents_eligibility(self):
        config = deepcopy(self.report['config'])
        config['seeds'].append(97001)
        report = self.p._summarize(self.original, config, self.report['cases'])
        self.assertIsNone(report['selection']['selected'])
        self.assertFalse(report['complete'])
        self.assertIsNone(report['common_elapsed_seconds']['97001'])
        self.assertTrue(all(not r['eligible'] for r in report['runs']))

    def test_failed_worker_is_incomplete_and_retry_preserves_error_and_trace(self):
        root = self.copied()
        config = deepcopy(self.report['config'])
        config['models'][0]['manifest'] = str(root/'missing.manifest.json')
        parent = root/'cases'/'failed'
        directory = parent/'retry-0000'
        directory.mkdir(parents=True)
        trace = directory/'run.jsonl.gz'
        trace.write_bytes(b'partial trace retained')
        self.p._worker(config, 0, 97000, directory)
        before = json.loads((directory/'case-report.json').read_text(encoding='utf-8'))
        self.assertEqual(before['status'], 'incomplete')
        self.assertIn('FileNotFoundError', before['error'])
        # Use the production case naming so the resume discovery sees this attempt.
        target = root/'cases'/'00-97000'
        retry = target/'retry-0001'
        shutil.copytree(directory, retry)
        self.p._attempt(root, config, 0, 97000)
        after = json.loads((retry/'case-report.json').read_text(encoding='utf-8'))
        self.assertEqual(after['error'], before['error'])
        self.assertEqual((retry/'run.jsonl.gz').read_bytes(), b'partial trace retained')
        self.assertTrue((target/'retry-0002').is_dir())

    def test_bad_inputs_cannot_create_output_or_expand_into_blind(self):
        for changed in (dict(seeds=(98000,)), dict(seeds=(96000,)), dict(seeds=()),
                        dict(seeds=(97000, 97000)), dict(models=self.models[:1]),
                        dict(models=self.models*5), dict(models=self.models[:1]*2),
                        dict(jobs=0), dict(wall_seconds=0), dict(population=1)):
            root = self.base/'must-not-exist'
            args = dict(self.kw, **changed)
            models = args.pop('models', self.models)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.p.develop(models, root, **args)
            self.assertFalse(root.exists())

    def test_cli_help_never_runs_worlds(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as status:
            self.p.main(['--help'])
        self.assertEqual(status.exception.code, 0)


if __name__ == '__main__':
    unittest.main()
