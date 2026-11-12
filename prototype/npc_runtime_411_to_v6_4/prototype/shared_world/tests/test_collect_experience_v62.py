import gzip
import json
from pathlib import Path
import tempfile
import unittest

from prototype.shared_world.tools import collect_experience_v62 as collector


class CollectionV62Tests(unittest.TestCase):
    def collect(self, family, **options):
        return collector.collect_pair(
            family=family, seed=73000, variant='market', count=4, design=1, **options)

    def test_grid_keeps_pairs_and_world_seeds_in_one_split(self):
        grids = collector.collection_grid(73000)
        seeds = set()
        for split, pairs in (('train', 6), ('dev', 3), ('holdout', 3)):
            cases = grids[split]
            for family in ('journey', 'teaching', 'evidence'):
                for regime in ('fertile', 'conflict'):
                    self.assertEqual(sum(case['family'] == family and case['regime'] == regime
                                         for case in cases), pairs)
            for variant in ('market', 'herb_valley', 'workshops'):
                self.assertEqual(sum(case['family'] == 'natural' and case['variant'] == variant
                                     for case in cases), 3)
            for case in cases:
                self.assertNotIn(case['seed'], seeds)
                seeds.add(case['seed'])
        self.assertEqual(len(seeds), 99)

    def test_journey_pair_observes_contributions_and_exit(self):
        case, (good, bad) = self.collect('journey')
        self.assertEqual(good['group'], bad['group'])
        self.assertNotEqual(good['episode'], bad['episode'])
        self.assertTrue(good['forced'] and bad['forced'])
        self.assertEqual(good['action']['verb'], 'journey_propose')
        self.assertEqual(good['actor'], case['roles']['initiator'])
        self.assertEqual(good['labels']['completion'], 1.)
        self.assertEqual(bad['labels']['completion'], 0.)
        fertile, conflict = case['branches']
        self.assertEqual(fertile['fork_world_sha256'], conflict['fork_world_sha256'])
        self.assertEqual(len(fertile['terminal']['contributions']), 2)
        self.assertEqual(conflict['terminal']['status'], 'cancelled')
        self.assertTrue(all(command['receipt']['accepted'] for branch in case['branches']
                            for command in branch['commands']))

    def test_paid_teaching_observes_actual_tuition_and_learning(self):
        case, (good, bad) = self.collect('teaching')
        good_evidence = case['branches'][0]['label_evidence']
        self.assertEqual(good['action']['verb'], 'society_propose')
        self.assertNotEqual(good_evidence['response']['actor'], good['actor'])
        self.assertEqual(good_evidence['money_spent'], 2)
        self.assertGreater(good['labels']['cost'], 0.)
        self.assertEqual(bad['labels']['cost'], 0.)
        self.assertIn('SocietySkillLearned', [event['kind'] for event in good_evidence['events']])
        self.assertEqual(good['labels']['completion'], 1.)
        self.assertEqual(bad['labels']['completion'], 0.)

    def test_dispute_uses_received_snapshot_and_observed_loan_followup(self):
        for regime, expected in (('fertile', 'matches_snapshot'), ('conflict', 'differs_from_snapshot')):
            case, (good, bad) = self.collect('evidence', regime=regime)
            evidence = case['branches'][0]['evidence']
            claim, proof = evidence['claim'], evidence['snapshot']
            self.assertEqual((claim['to'], claim['subject'], claim['topic']),
                             (proof['to'], proof['subject'], proof['topic']))
            self.assertEqual(claim['at'], proof['at'])
            self.assertEqual(proof['source'], 'consented_snapshot')
            self.assertEqual(evidence['verification']['outcome'], expected)
            self.assertEqual(evidence['verification']['proof'], proof['id'])
            self.assertEqual(evidence['verification']['claim'], claim['id'])
            self.assertEqual((good['labels']['response'], bad['labels']['response']), (1., 0.))
            self.assertEqual(case['branches'][0]['evidence']['followup']['status'], 'settled')
            self.assertEqual(case['branches'][1]['evidence']['followup']['status'], 'declined')

    def test_short_window_leaves_unresolved_labels_null(self):
        _, (good, _) = self.collect('journey', max_seconds=30)
        self.assertEqual(good['labels']['response'], 1.)
        self.assertIsNone(good['labels']['completion'])
        self.assertIsNone(good['labels']['duration'])
        self.assertIsNone(good['labels']['cost'])

    def test_selected_natural_features_and_audited_split_files(self):
        import torch
        from prototype.npc_policy.checkpoint_v62 import load
        from prototype.shared_world.cultivation_runtime_v62 import binding

        torch.set_num_threads(1)
        scorer = load(Path(__file__).resolve().parents[2] / 'npc_policy/checkpoints/'
                      'mind-v55-20261122-r1/width64-seed619/model.manifest.json')
        manifest, rows = collector.collect_natural(
            scorer, seed=73123, variant='market', count=4, seconds=1200, decisions=8)
        self.assertEqual(len(rows), 8)
        self.assertEqual(len(manifest['decisions']), len(rows))
        self.assertTrue(all(row['forced'] is False and row['group'] is None for row in rows))
        self.assertTrue(all(len(row['features']) == 32 and 'entities' in row['context'] for row in rows))
        self.assertEqual({row['episode'] for row in rows}, {manifest['episode']})
        self.assertTrue(any(row['receipt'] and row['receipt']['accepted'] for row in rows))

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'collection'
            splits = {'train': ([manifest], rows), 'dev': ([], []), 'holdout': ([], [])}
            driver = binding()
            collector.write_collection(output, splits, source={'driver': driver})
            for split, (_, expected) in splits.items():
                with gzip.open(output / (split + '.json.gz'), 'rt', encoding='utf-8') as stream:
                    loaded = json.load(stream)
                self.assertEqual(loaded['split'], split)
                self.assertEqual(loaded['driver'], driver['sha256'])
                self.assertEqual(loaded['rows'], expected)
            with (output / 'report.json').open(encoding='utf-8') as stream:
                report = json.load(stream)
            self.assertEqual(report['splits']['train']['natural_worlds'], 1)


if __name__ == '__main__':
    unittest.main()
