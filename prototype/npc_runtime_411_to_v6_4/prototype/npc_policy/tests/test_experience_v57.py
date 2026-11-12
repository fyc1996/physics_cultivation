import json
import unittest

from prototype.npc_policy.experience_v57 import Recorder, coverage, matched_preference, training_loss
from prototype.npc_policy.mind_v5 import TRAITS, VALUES


def view(actor, at, money=40, **extra):
    return dict(actor=actor, at=at, self=dict(id=actor, money=money, alive=True), **extra)


def decision(before, verb, *, terms=None, receipt=None, events=(), trace=(), **extra):
    persona = dict(traits=dict.fromkeys(TRAITS, 50), values=dict.fromkeys(VALUES, 50))
    return dict(actor=before['actor'], at=before['at'], action=dict(verb=verb, terms=terms or {}),
                context=dict(observation=before, mind=persona, brain={'active': None}),
                mind_decision=dict(trace=list(trace)), receipt=receipt, world_events=list(events), **extra)


def receipt(ref, command='cmd', accepted=True):
    return dict(reference=ref, command_id=command, accepted=accepted)


def rows(result):
    return sorted((r for g in result['groups'] for r in g['rows']), key=lambda r: r['index'])


class RecorderTests(unittest.TestCase):
    def test_budget_cut_keeps_receipt_and_separate_next_actor_observation(self):
        rec = Recorder('cut')
        before = view('A', 10)
        rec.record(decision(before, 'society_propose', terms={'kind': 'teaching'},
                            receipt=receipt('p')), view('A', 10))
        rec.record(decision(view('B', 11), 'wait'), view('B', 11))
        rec.record(decision(view('A', 13), 'wait'), view('A', 13))
        report = rec.finish({'A': view('A', 15), 'B': view('B', 15)}, at=15, reason='budget')
        json.dumps(report, allow_nan=False)
        proposed, waited, _ = rows(report)
        self.assertEqual(13, proposed['next_k']['at'])
        self.assertEqual(10, proposed['post_k']['at'])
        self.assertEqual('accepted', proposed['labels']['immediate']['value'])
        self.assertTrue(proposed['labels']['immediate']['mask'])
        self.assertFalse(proposed['labels']['stage']['mask'])
        self.assertTrue(proposed['labels']['stage']['censored'])
        self.assertEqual(5, proposed['labels']['final']['elapsed'])
        self.assertIsNone(proposed['return'])
        self.assertEqual('waiting', waited['labels']['immediate']['value'])
        self.assertIsNone(waited['labels']['final']['success'])
        self.assertFalse(waited['labels']['final']['applicable'])
        self.assertIsNone(waited['next_k'])

    def test_cultivation_work_uses_immediate_capture_and_actual_completion(self):
        rec = Recorder('cultivation')
        before = view('A', 10, cultivation={'knowledge': [], 'assays': {}})
        after = view('A', 10, cultivation={'knowledge': [], 'assays': {}})
        start = dict(kind='CultivationJobStarted', work='study.1', actor='A', at=10)
        rec.record(decision(before, 'cultivation_study', receipt=receipt('study.1'),
                            events=[start], personal_after=after))
        after['cultivation']['knowledge'].append('future')
        early = rows(rec.finish({}, at=20, reason='budget'))[0]
        self.assertEqual('working', early['labels']['stage']['value'])
        self.assertTrue(early['labels']['final']['censored'])
        self.assertEqual([], early['post_k']['cultivation']['knowledge'])
        end = view('A', 30, cultivation={'knowledge': ['scroll'], 'assays': {}}, events=[
            dict(start, kind='CultivationJobEnded', at=30, outcome='completed')])
        mature = rows(rec.finish({'A': end}, at=30, reason='horizon'))[0]
        self.assertEqual('study.1', mature['links']['work_id'])
        self.assertGreater(mature['outcomes']['vector']['cultivation'], 0)

    def test_peer_response_and_work_use_real_ids(self):
        rec = Recorder('teaching')
        before = view('A', 10)
        rec.record(decision(before, 'society_propose', terms={'kind': 'teaching'}, receipt=receipt('p'),
                            personal_plan={'after': {'phase': 'done', 'reference': 'wrong'}}), before)
        proposal = dict(id='p', kind='teaching', author='A', to='B', status='accepted',
                        agreement='g', responded_at=20)
        response = dict(kind='SocietyResponded', actor='B', other='A', at=20, proposal='p',
                        decision='accept', command_id='response')
        rec.record(decision(view('B', 20), 'society_respond', terms={'proposal': 'p', 'decision': 'accept'},
                            receipt=receipt('p', 'response'), events=[response]),
                   view('B', 20, society={'proposals': [proposal]}))
        unrelated = dict(kind='SocietyWorkEnded', actor='A', other='B', at=25, agreement='wrong',
                         outcome='completed')
        stopped = rec.finish({'A': view('A', 25, events=[unrelated])}, at=25, reason='budget')
        initiated, _ = rows(stopped)
        self.assertEqual('accepted', initiated['labels']['stage']['value'])
        self.assertEqual('response', initiated['links']['response_command_id'])
        self.assertEqual('g', initiated['links']['agreement_id'])
        self.assertTrue(initiated['labels']['final']['censored'])

        ended = dict(unrelated, at=40, agreement='g')
        result = rec.finish({'A': view('A', 45, events=[unrelated, ended],
                                      society={'skills': ['binder']})}, at=45, reason='budget')
        initiated, responded = rows(result)
        self.assertEqual('completed', initiated['labels']['final']['value'])
        self.assertEqual(30, initiated['labels']['final']['elapsed'])
        self.assertTrue(responded['labels']['final']['success'])
        self.assertEqual('responder', responded['role'])

    def test_outcome_masks_and_preference_use_observed_branches(self):
        def branch(identifier, delta, *, cash=40, destination='fields', episode='fork'):
            rec = Recorder(identifier, episode_id=episode, trajectory_domain='fork')
            start = view('A', 10, cash, society={'skills': []})
            after = view('A', 10, cash)
            rec.record(decision(start, 'travel', terms={'place': destination}, receipt=receipt('w'),
                                intervention=dict(forced=True, pair_id='fork', branch=identifier)), after)
            end = view('A', 25, cash + delta, society={'skills': []},
                       events=[dict(kind='SocietyJobEnded', actor='A', at=25, work='w', outcome='completed')])
            return rec.finish({'A': end}, at=25, reason='budget')

        left = branch('left', 40)
        right = branch('right', -40, destination='valley')
        positive, negative = rows(left)[0], rows(right)[0]
        self.assertGreater(positive['return'], negative['return'])
        self.assertIsNone(positive['outcomes']['vector']['reputation'])
        self.assertFalse(positive['outcomes']['mask']['reputation'])
        self.assertGreater(matched_preference(positive, negative), 0)
        self.assertIsNone(matched_preference(positive, rows(branch('same-action', -40))[0]))
        self.assertIsNone(matched_preference(positive, rows(branch('different-k', -40, cash=41,
                                                                   destination='valley'))[0]))
        self.assertIsNone(matched_preference(positive, rows(branch('same-result', 40,
                                                                   destination='valley'))[0]))
        self.assertEqual(1, coverage([left, right])['independent_episodes'])
        self.assertEqual(2, coverage([left, right])['trajectories'])

    def test_staged_loss_masks_wait_censored_and_missing_features(self):
        try:
            import torch
        except ImportError:
            self.skipTest('PyTorch unavailable')
        from prototype.npc_policy.brain_v56 import Model
        from prototype.npc_policy.brain_features_v56 import (
            GOAL_CONTEXT_WIDTH, HIDDEN, OPTION_WIDTH, SELF_WIDTH,
        )

        class Inherited(torch.nn.Module):
            def score_goals(self, goals):
                return goals[:, 0]

        model = Model(Inherited(), width=32)
        root = dict(stage='personal_goal', selected=0,
                    features=dict(self_state=[0.] * SELF_WIDTH, entities=[], recurrent=[0.] * HIDDEN,
                                  goals=[[0.] * 32, [1.] * 32],
                                  plans=[[0.] * GOAL_CONTEXT_WIDTH] * 2))
        trace = [root, dict(stage='route', selected=0,
                            features=[[0.] * OPTION_WIDTH, [1.] * OPTION_WIDTH]),
                 dict(stage='final', scores=[100.], selected=0)]
        rec = Recorder('loss')
        start = view('A', 10)
        end = view('A', 10, 80)
        rec.record(decision(start, 'buy', receipt=receipt('sale'), trace=trace), end)
        rec.record(decision(view('B', 10), 'travel', receipt=receipt('unfinished'), trace=trace), view('B', 10))
        rec.record(decision(view('C', 10), 'wait', trace=trace), view('C', 10))
        rec.record(decision(view('D', 10), 'buy', receipt=receipt('missing')), view('D', 10, 80))
        report = rec.finish({}, at=10, reason='budget')
        loss, stats = training_loss(model, report)
        self.assertTrue(torch.isfinite(loss).item())
        self.assertEqual(1, stats['usable_rows'])
        grads = torch.autograd.grad(loss, [model.goal[-1].weight, model.heads['route'][-1].weight])
        self.assertTrue(all(torch.count_nonzero(g).item() for g in grads))
        empty, stats = training_loss(model, {'groups': []})
        self.assertEqual(0, stats['usable_rows'])
        self.assertEqual(0, empty.item())

        branches = []
        for name, selected, cash in [('gain', 0, 80), ('loss', 1, 5)]:
            fork = Recorder('fork-'+name)
            fork.record(decision(start, 'buy' if selected == 0 else 'sell', receipt=receipt('sale'),
                                 trace=[root, dict(trace[1], selected=selected)],
                                 source='CONTROLLED_INTERVENTION_V57',
                                 intervention=dict(forced=True, pair_id='paired', branch=name)),
                        view('A', 10, cash))
            branches.append(fork.finish({'A': view('A', 20, cash)}, at=20, reason='horizon'))
        _, unpaired = training_loss(model, branches[0])
        self.assertEqual(0, unpaired['usable_rows'])
        relative, stats = training_loss(model, branches)
        self.assertEqual(1, stats['pairs'])
        self.assertEqual(1, stats['independent_episodes'])
        gradient, = torch.autograd.grad(relative, [model.heads['route'][-1].weight])
        self.assertTrue(torch.count_nonzero(gradient).item())


if __name__ == '__main__':
    unittest.main()
