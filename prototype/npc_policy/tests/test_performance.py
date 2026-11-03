import json
from pathlib import Path
import tempfile
import unittest


class PerformanceTests(unittest.TestCase):
    def report(self, **changes):
        from prototype.npc_policy.performance import acceptance_report
        episode = {'population': 500, 'status': 'complete', 'world_seconds': 86400,
                   'historical_world_seconds': 0, 'historical_decisions': 0,
                   'wall_seconds': 20, 'configuration': {'rounds': 24}}
        audit = {'errors': [], 'audit_status': 'complete', 'network_people_new': 500,
                 'submitted_people': 500, 'successful_people': 436, 'world_replay_performed': True}
        episode.update(changes.pop('episode', {}))
        audit.update(changes.pop('audit', {}))
        return acceptance_report(episode, audit, **changes)

    def test_report_does_not_call_accepted_steps_results(self):
        report = self.report()
        self.assertEqual(report['counts']['accepted_step_people'], 436)
        self.assertIsNone(report['counts']['result_people'])
        self.assertIsNone(report['counts']['goal_progress_people'])
        self.assertEqual(report['counts']['no_accepted_step_people'], 64)
        self.assertEqual(report['behavior_status']['status'], 'not_assessed')
        self.assertEqual(report['integrity_status']['status'], 'pass')
        self.assertEqual(report['experience_status']['status'], 'not_assessed')

    def test_resume_prefix_is_not_new_inference(self):
        report = self.report(episode={'historical_decisions': 76940},
                             audit={'network_people': 500, 'network_people_new': 366})
        self.assertEqual(report['counts']['new_model_people'], 366)
        self.assertEqual(report['coverage_status']['status'], 'incomplete')
        self.assertIsNone(report['counts']['new_attempt_people'])

    def test_capacity_does_not_turn_partial_year_into_pass(self):
        report = self.report(episode={'status': 'incomplete', 'error': 'event_limit',
            'world_seconds': 744 * 3600, 'configuration': {'rounds': 8760}})
        self.assertEqual(report['integrity_status']['status'], 'pass')
        self.assertEqual(report['capacity_status']['status'], 'incomplete')

    def test_skipping_replay_cannot_pass_integrity(self):
        self.assertEqual(self.report(audit={'world_replay_performed':False})['integrity_status']['status'], 'incomplete')

    def test_unverified_model_attribution_cannot_pass_coverage(self):
        report=self.report(audit={'errors':['missing_native_evidence']})
        self.assertNotEqual(report['coverage_status']['status'],'pass')
        self.assertEqual(report['counts']['no_attempt_people'],0)

    def test_capacity_requires_audit_tree_memory_and_not_single_process_max(self):
        from prototype.npc_policy.performance import acceptance_report
        episode={'population':2,'status':'complete','world_seconds':3600,'wall_seconds':1,
                 'configuration':{'rounds':1}}
        audit={'errors':[],'audit_status':'complete','audit_wall_seconds':2}
        memory={'process_scope':'roots_and_descendants','samples':[{'processes':{'1':{'rss_bytes':100}}}]}
        self.assertEqual(acceptance_report(episode,audit,memory=memory)['capacity_status']['status'],'incomplete')
        audit_memory={'process_scope':'roots_and_descendants','samples':[{'processes':{
            '1':{'rss_bytes':6*1024**3},'2':{'rss_bytes':6*1024**3}}}]}
        self.assertEqual(acceptance_report(episode,audit,memory=memory,audit_memory=audit_memory)['capacity_status']['status'],'incomplete')

    def test_unscoped_old_memory_does_not_establish_tree_budget(self):
        from prototype.npc_policy.performance import memory_summary
        memory={'samples':[{'processes':{'1':{'rss_bytes':100}}}]}
        self.assertIsNone(memory_summary(memory)['sampled_process_tree_peak_bytes'])

    def test_resource_measurement_and_audit_budget_required_for_capacity(self):
        from prototype.npc_policy.performance import acceptance_report
        episode={'population':2,'status':'complete','world_seconds':3600,'wall_seconds':1,
                 'configuration':{'rounds':1}}
        audit={'errors':[],'audit_status':'complete','audit_wall_seconds':2}
        memory={'process_scope':'roots_and_descendants','samples':[{'processes':{'1':{'rss_bytes':100}}}]}
        self.assertEqual(acceptance_report(episode,audit)['capacity_status']['status'],'incomplete')
        self.assertEqual(acceptance_report(episode,audit,memory=memory,audit_memory=memory)['capacity_status']['status'],'pass')
        audit['audit_wall_seconds']=1900
        self.assertEqual(acceptance_report(episode,audit,memory=memory)['capacity_status']['status'],'incomplete')

    def test_peak_rss_has_measurement_scope(self):
        from prototype.npc_policy.performance import memory_summary
        result = memory_summary({'process_scope':'roots_and_descendants','samples': [
            {'processes': {'10': {'rss_bytes': 10, 'rss_highwater_bytes': 100},
                           '11': {'rss_bytes': 20, 'rss_highwater_bytes': 80}}},
            {'processes': {'10': {'rss_bytes': 25, 'rss_highwater_bytes': 100}}}
        ], 'scope': 'explicit roots and descendants', 'gpu_counter_error': 'unavailable'})
        self.assertEqual(result['sampled_process_tree_peak_bytes'], 30)
        self.assertEqual(result['process_lifetime_highwater_bytes'], {'10': 100, '11': 80})
        self.assertIsNone(result['gpu_process_peak_bytes'])
        self.assertNotIn('audit_peak_bytes', result)

    def test_stage_timer_records_failed_work_and_inclusions(self):
        from prototype.npc_policy.performance import PhaseTimer
        timer = PhaseTimer('restore', background_load='unknown')
        with self.assertRaises(ValueError):
            with timer.measure('checkpoint_read'):
                raise ValueError('bad snapshot')
        data = timer.report()
        self.assertEqual(data['mode'], 'restore')
        self.assertEqual(data['phases']['checkpoint_read']['count'], 1)
        self.assertEqual(data['phases']['checkpoint_read']['failed'], 1)
        self.assertFalse(data['includes']['new_world_execution'])
        with self.assertRaises(ValueError):
            PhaseTimer('made_up')

    def test_process_tree_discovers_only_descendants_of_explicit_roots(self):
        from metrics import process_tree
        self.assertEqual(process_tree([(10, 1), (11, 10), (12, 11), (20, 1)], [10]),
                         {10, 11, 12})
        self.assertEqual(process_tree([(10, 1), (11, 10), (12, 11), (20, 1)], [10, 11]),
                         {10, 11, 12})

    def test_native_timing_stays_out_of_world_and_save(self):
        from prototype.npc_policy.dataset import ROOT
        from native import NativeWorld
        path = ROOT/'prototype/shared_world/build_n0/shared_world.dll'
        self.assertTrue(path.exists(), 'build N0 instrumentation first')
        world = NativeWorld(8, 37, 1, dll_path=path)
        self.addCleanup(world.close)
        before = world.dump()
        first = world.diagnostics()
        self.assertEqual(world.dump(), before)
        world.command('measure', 0, 'cultivate')
        world.advance(3600)
        data = world.diagnostics()
        self.assertGreater(data['shared_backup']['count'], first['shared_backup']['count'])
        self.assertGreater(data['core_backup']['count'], first['core_backup']['count'])
        self.assertGreater(data['core_validation']['count'], first['core_validation']['count'])
        self.assertNotIn('core_backup', world.state())

    def test_existing_baseline_keeps_measurement_boundaries(self):
        from prototype.npc_policy.performance import existing_baseline
        result = existing_baseline()
        self.assertTrue(result['existing_evidence_only'])
        self.assertEqual(result['annual_capacity_pass'], False)
        self.assertEqual(result['blind_accepted_step_people'], [436, 500, 393])
        self.assertTrue(all(x['source_sha256'] for x in result['evidence']))

    def test_audit_entry_emits_five_separate_statuses(self):
        from prototype.npc_policy.dataset import collect_episode
        from prototype.npc_policy.backend import NativePolicyBackend
        from prototype.npc_policy.evaluate import audit_run
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root / 'runs') as tmp:
            with NativePolicyBackend(root / 'checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode({'population': 8, 'seed': 37, 'rounds': 1,
                    'group': 'n0-status', 'split': 'validation', 'output': tmp}, policy)
            result = audit_run(tmp)
            for key in ('integrity_status', 'coverage_status', 'behavior_status',
                        'capacity_status', 'experience_status'):
                self.assertIn(key, result['acceptance'])
            self.assertEqual(result['acceptance']['behavior_status']['status'], 'not_assessed')

    def test_memory_audit_does_not_reuse_a_previous_audit_memory_file(self):
        from prototype.npc_policy.dataset import collect_episode
        from prototype.npc_policy.backend import NativePolicyBackend
        from prototype.npc_policy.evaluate import audit_run
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            with NativePolicyBackend(root/'checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode({'population':8,'seed':37,'rounds':1,'group':'rss-scope',
                                 'split':'validation','output':tmp},policy)
            streamed=audit_run(tmp,mode='streaming')
            self.assertIsNotNone(streamed['acceptance']['audit_memory']['sampled_process_tree_peak_bytes'])
            direct=audit_run(tmp,mode='memory')
            self.assertIsNone(direct['acceptance']['audit_memory']['sampled_process_tree_peak_bytes'])

    def test_resume_attempts_include_execution_of_old_authorized_plan(self):
        from prototype.npc_policy.dataset import collect_episode,read_rows
        from prototype.npc_policy.teacher import HeuristicBackend
        from prototype.npc_policy.evaluate import audit_run
        class MultiStepRule(HeuristicBackend):
            def choose_person(self,person,options):
                result=super().choose_person(person,options)
                choice=next((i for i,c in enumerate(result['request']['candidates'])
                             if c['strategy']=='make_and_sell'),None)
                if choice is not None:
                    result['choice']=choice;result['response']['choice']=choice
                return result
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            base=dict(population=8,seed=37,rounds=1,group='old-plan-attempt',split='validation')
            cut=Path(tmp)/'cut';resumed=Path(tmp)/'resumed'
            collect_episode(dict(base,output=str(cut)),MultiStepRule())
            prefix_count=len(list(read_rows(cut/'execution.jsonl.gz')))
            report=collect_episode(dict(base,output=str(resumed),resume_from=str(cut)),MultiStepRule())
            suffix=list(read_rows(resumed/'execution.jsonl.gz'))[prefix_count:]
            self.assertTrue(any(t['decision']<report['historical_decisions'] for t in suffix))
            audit=audit_run(resumed)
            self.assertEqual(audit['errors'],[])
            self.assertEqual(audit['submitted_people_new'],len({t['actor'] for t in suffix}))

    def test_native_probe_reads_parts_checkpoint_as_decoded_mapping(self):
        from prototype.npc_policy.performance import native_history_probe
        from prototype.npc_policy.dataset import collect_episode, ROOT
        from prototype.npc_policy.backend import NativePolicyBackend
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            with NativePolicyBackend(root/'checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode({'population': 8, 'seed': 37, 'rounds': 1,
                    'group': 'n0-probe', 'split': 'validation', 'output': tmp}, policy)
            result = native_history_probe(ROOT/'prototype/shared_world/build_n0/shared_world.dll',
                                         [tmp], population=8, operations=1)
            self.assertEqual(len(result['rows']), 2)
            self.assertEqual(result['rows'][1]['world_at'], result['rows'][0]['world_at']+3600)

    def test_instrumented_native_matches_frozen_execution(self):
        from prototype.npc_policy.dataset import ROOT
        from native import NativeWorld
        a = NativeWorld(8,37,1)
        b = NativeWorld(8,37,1,dll_path=ROOT/'prototype/shared_world/build_n0/shared_world.dll')
        self.addCleanup(a.close);self.addCleanup(b.close)
        for i in range(24):
            actor, verb = i%8, ('cultivate','cancel','process')[i%3]
            self.assertEqual(a.command(f'parity-{i}',actor,verb), b.command(f'parity-{i}',actor,verb))
            a.advance(3600);b.advance(3600)
            self.assertEqual(a.dump(),b.dump())


if __name__ == '__main__':
    unittest.main()
