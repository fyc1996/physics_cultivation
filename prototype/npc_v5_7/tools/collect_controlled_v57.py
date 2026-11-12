"""Collect real, equal-time branches from the same observed teaching offer."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

import numpy as np

from prototype.npc_policy.brain_v57 import Scorer
from prototype.npc_policy.course_v55 import personal_endviews
from prototype.npc_policy.experience_v57 import Recorder
from prototype.npc_policy.policy_v56 import CONTROLS, _vocabulary_code
from prototype.shared_world.cultivation_runtime_v57 import MindRuntime, binding
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
from .evaluate_cultivation_v57 import decision_record, experience_source, write_json, SocialWorld


class Intervention:
    """Force only documented decisions. These scores carry no policy propensity."""
    source = 'CONTROLLED_INTERVENTION_V57'

    def __init__(self, scorer, route, control):
        self.scorer = scorer
        self.identity = scorer.identity
        self.route = route
        self.control = control

    def context(self, view, mind, brain, goals):
        state, hidden, _ = self.scorer.context(view, mind, brain, goals)
        return state, hidden, np.asarray([g['objective'] == 'learning.skill' for g in goals], np.float32)

    def stage(self, stage, latent, features):
        if stage == 'control':
            return np.asarray([row[45+CONTROLS.index(self.control)] for row in features], np.float32)
        if stage == 'route':
            route = _vocabulary_code(self.route, 8)
            return np.asarray([np.allclose(row[37:45], route) for row in features], np.float32)
        return np.zeros(len(features), np.float32)

    def legacy(self, features):
        return self.scorer.legacy(features)


def occur(runtime, cid, actor, verb, **terms):
    receipt = runtime.world.command(cid, actor, verb, **terms)
    if not receipt['accepted']:
        raise ValueError(f'{verb}: {receipt["reason"]}')
    return receipt['reference']


def intervene(runtime, scorer, actor, route, control, pair, branch, recorder):
    runtime.scorer = Intervention(scorer, route, control)
    try:
        row = runtime._decide(actor)
    finally:
        runtime.scorer = scorer
    if row['mind_decision']['control'] != control or not any(
            stage['stage'] == 'route' and stage['selected'] == route for stage in row['mind_decision']['stages']):
        raise ValueError(f'intervention not present in actual choice space: {route}')
    if not row.get('receipt', {}).get('accepted'):
        raise ValueError(f'intervention failed: {row.get("receipt")}')
    row['intervention'] = dict(forced=True, pair_id=pair, branch=branch)
    recorder.record(row, row['personal_after'])
    return row


def collect(scorer, seed, variant, split):
    learner, teacher, recipe, seconds, quote = (
        ('actor.4', 'actor.5', 'proc.medium1', 3600, 7) if split == 'holdout'
        else ('actor.0', 'actor.1', 'proc.binder', 1800, 4)
    )
    runtime = MindRuntime(SocialWorld.fixture(count=8, seed=seed, variant=variant, rooms=2, maker=teacher,
                                             practice_source=True, notice_delay=300, redistribute=True), scorer)
    # This intervention's participants meet at the real workshop.
    if runtime.world.observe(learner)['society']['location'] != 'valley':
        occur(runtime, 'trial.arrive', learner, 'travel', place='valley')
        runtime.world.advance(300)
    tuition = min(quote, runtime.world.observe(learner)['self']['money'])
    offer = occur(runtime, 'trial.t0.offer', teacher, 'society_propose', to=learner, kind='teaching',
                  terms=dict(teacher=teacher, recipe=recipe, seconds=seconds, fee=tuition),
                  ttl=3600)
    same_start = runtime.checkpoint()
    horizon = seconds*2
    target = runtime.world.state['now']+horizon
    pair = f'{split}-{seed}-{variant}-offer'
    results = []
    for branch, route in (('fulfill', 'society_respond/accept'), ('decline', 'society_respond/decline'),
                          ('counter', 'counter/teaching'), ('exit', 'society_respond/accept')):
        r = MindRuntime.restore(same_start, scorer)
        r.capture_experience = True
        recorder = Recorder(f'{pair}-{branch}', trajectory_domain='controlled:'+variant)
        row = intervene(r, scorer, learner, route, 'replan', pair, branch, recorder)
        decisions = [decision_record(row)]
        if branch != 'decline':
            changed = row['receipt']['reference'] if branch == 'counter' else offer
            if branch == 'counter':
                occur(r, 'trial.counter.consent', teacher, 'society_respond', proposal=changed,
                      version=2, decision='accept')
            proposal = r.world.state['social_v55']['proposals'][changed]
            agreement = proposal['agreement']
            for participant in (learner, teacher):
                occur(r, 'trial.ready.'+participant, participant, 'society_work', agreement=agreement)
            if branch == 'exit':
                r.world.advance(300)
                decisions.append(decision_record(intervene(r, scorer, learner, 'society_exit', 'interrupt',
                                                            pair, branch, recorder)))
        r.world.advance(target-r.world.state['now'])
        r.world.validate()
        views = personal_endviews(r)
        results.append(dict(branch=branch, root_request=row['mind_decision']['request'],
                            got_skill=recipe in views[learner]['society']['skills'],
                            actual_agreements=deepcopy(views[learner]['society']['agreements']),
                            decisions=decisions, data=recorder.finish(views, at=target, reason='horizon')))
    if len({result['root_request'] for result in results}) != 1:
        raise ValueError('intervention roots had different personal inputs')
    return dict(pair=pair, split=split, seed=seed, variant=variant, elapsed_seconds=horizon,
                learner=learner, teacher=teacher, recipe=recipe, tuition=tuition,
                driver=binding(), branches=results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=97800)
    parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    parser.add_argument('--split', choices=('train', 'dev', 'holdout'), default='train')
    args = parser.parse_args(argv)
    label_source = experience_source()
    report = collect(Scorer(args.model), args.seed, args.variant, args.split)
    if label_source != experience_source():
        raise ValueError('label source changed during collection')
    report['experience_source_sha256'] = label_source
    args.output.mkdir(parents=True, exist_ok=False)
    coverage = []
    for branch in report['branches']:
        dataset = branch.pop('data')
        dataset['experience_source_sha256'] = label_source
        coverage.append(dict(branch=branch['branch'], got_skill=branch['got_skill']))
        with gzip.open(args.output/(branch['branch']+'.json.gz'), 'xt', encoding='utf-8') as stream:
            json.dump(dataset, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    write_json(args.output/'report.json', report)
    print(json.dumps(coverage, ensure_ascii=False))


if __name__ == '__main__':
    main()
