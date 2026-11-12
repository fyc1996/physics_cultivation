"""Collect matched native branches and fit an experimental shared outcome head."""

import argparse
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path

import torch
from torch.nn import functional as F

from prototype.npc_policy import bound_policy_v64 as bound_model, interaction_outcomes_v64 as model
from prototype.npc_policy.mind_v5 import digest
from .. import cultivation_runtime_v64_outposts as driver
from .. import cultivation_runtime_v64_bound as bound_driver
from .. import evacuation_v64 as evac, lesson_appointments_v64 as lessons, research_v64 as research
from .. import assisted_recovery_v64 as care, outposts_v64 as posts, station_pass_v64 as station_pass
from . import collect_assisted_recovery_v64, collect_evacuation_v64, collect_field_stewardship_v64
from . import collect_lesson_appointments_v64, collect_research_v64, collect_station_shelter_v64
from .collect_experience_v59 import Commands
from .evaluate_interactions_v63 import prepare


A, B, C, D, E = (f'actor.{i}' for i in range(5))


def use(base):
    return driver.SocialWorld(base.state, base.native)


def scenes(seed):
    world = use(collect_lesson_appointments_v64.fixture(seed))
    commands = Commands(world, 'joint.lesson')
    agreement = prepare(world, 'accepted-valley')['references']['agreement']
    give = lessons.options
    yield 'lesson-propose', world, A, give, {lessons.PROPOSE}
    commands.submit(A, lessons.PROPOSE, agreement=agreement, delay=300, window=900)
    slot = world.observe(A)['lesson_appointments_v64']['slots'][-1]['id']
    yield 'lesson-reply', world, B, give, {lessons.REPLY, lessons.COUNTER}
    commands.submit(B, lessons.REPLY, slot=slot, version=1, decision='accept')
    world.advance(300)
    for actor in (A, B):
        commands.submit(actor, lessons.CHECK_IN, slot=slot)
    commands.submit(B, 'society_work', agreement=agreement)
    yield 'lesson-work', world, A, give, {'society_work'}
    commands.submit(A, 'society_work', agreement=agreement)
    lesson = next(g for g in world.observe(A)['society']['agreements'] if g['id'] == agreement)
    world.advance(lesson['terms']['seconds']-600)
    yield 'lesson-completion', world, A, lambda _: [
        dict(action=dict(verb='society_exit', terms=dict(agreement=agreement)))], {'society_exit'}

    base, agreement = collect_research_v64.fixture(seed)
    world = use(base)
    commands = Commands(world, 'joint.research')
    yield 'research-propose', world, A, research.options, {research.PROPOSE}
    commands.submit(A, research.PROPOSE, agreement=agreement, minimum=2)
    yield 'research-reply', world, B, research.options, {research.REPLY}
    commands.submit(B, research.REPLY, agreement=agreement, decision='accept')
    for actor in (A, B):
        commands.submit(actor, 'society_work', agreement=agreement)
    world.advance(600)
    yield 'research-review', world, A, research.options, {research.REVIEW}

    world = use(collect_evacuation_v64.fixture(seed))
    commands = Commands(world, 'joint.evacuation')
    yield 'evacuation-request', world, A, evac.options, {evac.REQUEST}
    commands.submit(A, evac.REQUEST, to=B, destination='valley', water=0, seconds=1800)
    case = world.observe(A)['evacuation_v64']['cases'][-1]['id']
    yield 'evacuation-reply', world, B, evac.options, {evac.REPLY}
    commands.submit(B, evac.REPLY, evacuation=case, decision='accept')
    commands.move(B, 'fields')
    commands.submit(A, evac.MEET, evacuation=case)
    commands.move(A, 'valley')
    commands.move(B, 'valley')
    yield 'evacuation-finish', world, A, evac.options, {evac.FINISH, evac.EXIT}

    world = use(collect_assisted_recovery_v64.fixture(seed))
    commands = Commands(world, 'joint.recovery')
    yield 'care-request', world, A, care.options, {care.REQUEST}
    commands.submit(A, care.REQUEST, to=B, seconds=7*86400)
    case = world.observe(A)['assisted_recovery_v64']['cases'][-1]['id']
    yield 'care-reply', world, B, care.options, {care.REPLY}
    commands.submit(B, care.REPLY, care=case, decision='accept')
    yield 'care-start', world, A, care.options, {care.START, care.STOP}
    commands.submit(A, care.START, care=case)
    world.advance(world.state['actors'][A]['wound']['required_s']-600)
    yield 'care-continue', world, A, care.options, {care.STOP}

    world = use(collect_field_stewardship_v64.fixture(seed, transfer=True))
    commands = Commands(world, 'joint.station-pass')
    charter = world.observe(A)['field_stewardship_v64']['charters'][0]['id']
    station = world.observe(C)['local_station_v64']['groups'][0]['id']
    commands.submit(D, 'field_request_pass', charter=charter)
    yield 'pass-seek', world, D, station_pass.options, {station_pass.SEEK}
    commands.submit(D, station_pass.SEEK, charter=charter, station=station, seconds=900)
    case = world.observe(D)['station_pass_v64']['cases'][-1]['id']
    yield 'pass-sponsor', world, C, station_pass.options, {station_pass.SPONSOR}
    commands.submit(C, station_pass.SPONSOR, case=case, decision='accept')
    yield 'pass-review', world, E, station_pass.options, {station_pass.REVIEW}
    commands.submit(E, station_pass.REVIEW, case=case, decision='accept')
    yield 'pass-answer', world, A, station_pass.options, {'field_answer_pass'}

    world = use(collect_station_shelter_v64.fixture(seed))
    commands = Commands(world, 'joint.outpost')
    station = world.observe(A)['local_station_v64']['groups'][0]['id']
    yield 'outpost-deploy', world, A, posts.options, {posts.DEPLOY}
    commands.submit(A, posts.DEPLOY, station=station, to=B, place='fields', seconds=3600)
    post = world.observe(B)['outposts_v64']['assignments'][0]['id']
    commands.move(B, 'fields')
    commands.move(C, 'fields')
    yield 'outpost-staff', world, B, posts.options, {posts.REPLY}
    commands.submit(B, posts.REPLY, post=post, decision='accept')
    yield 'outpost-request', world, C, posts.options, {posts.REQUEST}
    commands.submit(C, posts.REQUEST, post=post, quantity=1)
    request = world.observe(B)['outposts_v64']['requests'][0]['id']
    yield 'outpost-offer', world, B, posts.options, {posts.OFFER, posts.CLOSE_REQUEST}
    proposal = commands.submit(B, posts.OFFER, request=request, lot=commands.lot(B, evac.WATER))
    yield 'outpost-collect', world, C, posts.options, {'social_respond'}
    commands.move(B, 'valley')
    # Replay the offer the guest already saw, while the worker has actually left.
    def last_seen_offer(_):
        return [dict(action=dict(verb='social_respond',
                                 terms=dict(proposal=proposal, decision='accept', version=1)))]

    yield 'outpost-stale', world, C, last_seen_offer, {'social_respond'}


def settlement(event, actor):
    if actor not in (event['actor'], event['other']) and actor not in event.get('audience', ()):
        return False
    kind = event['kind']
    return (kind in ('RecoveryCompleted', 'SocietySkillLearned', 'SocialTransfer')
            or kind == evac.EVENT and event['verb'] == evac.FINISH
            or kind == research.EVENT and event['verb'] == research.REVIEW
            or kind == 'FieldStewardshipChanged' and event['verb'] == 'field_answer_pass'
            and event['result']['decision'] == 'accept')


def collect(scorer, roots, *, bound=False):
    rows = []
    for seed in roots:
        for phase, world, actor, options, verbs in scenes(seed):
            runtime = driver.MindRuntime(world, scorer)
            context = runtime.context(actor)
            mind = runtime.minds[actor]
            mind.observe(context)
            start = world.state['sequence']
            snapshot = digest(world.state)
            candidates = list({digest(r['action']): r for r in options(context['observation'])
                               if r['action']['verb'] in verbs}.values())
            if not candidates:
                raise ValueError(f'{phase}: no candidates from seed {seed}')
            candidates.append(dict(action=dict(verb='wait', terms=dict(seconds=model.HORIZON))))
            if bound:
                with torch.inference_mode():
                    encoded = bound_model.features(context, mind, runtime.brains[actor], scorer,
                                                   candidates, mind.state['personal_goals']).cpu().tolist()
            else:
                encoded = [model.features(context, mind, runtime.brains[actor], scorer, row['action'])
                           for row in candidates]
            for candidate, inputs in zip(candidates, encoded):
                action = candidate['action']
                branch = driver.SocialWorld(deepcopy(world.state), world.native)
                verb, terms = action['verb'], action['terms']
                receipt = (None if verb == 'wait' else branch.command('joint.branch', actor, verb, **terms))
                branch.advance(model.HORIZON)
                events = branch.state['events'][start:]
                settled = [e['sequence'] for e in events if settlement(e, actor)]
                rows.append(dict(seed=seed, phase=phase, actor=actor, snapshot=snapshot, inputs=inputs,
                                 action=action, receipt=receipt, settled=settled, events=events))
        print(f'collected seed {seed}: {len(rows)} rows', flush=True)
    return rows


def tensors(rows):
    features = torch.tensor([r['inputs'] for r in rows], dtype=torch.float32)
    targets = torch.tensor([[bool(r['receipt'] and r['receipt']['accepted']), bool(r['settled'])]
                            for r in rows], dtype=torch.float32)
    mask = torch.tensor([[r['receipt'] is not None, True] for r in rows])
    return features, targets, mask


def metrics(prediction, labels, mask):
    values = {}
    for i, name in enumerate(model.LABELS):
        active = mask[:, i]
        truth, logits = labels[active, i], prediction[active, i]
        positives = truth.bool()
        correct = (logits >= 0) == positives
        values[name] = dict(samples=len(truth), positive=int(truth.sum()),
                            loss=float(F.binary_cross_entropy_with_logits(logits, truth)),
                            accuracy=float(correct.float().mean()),
                            recall=float(correct[positives].float().mean()) if positives.any() else None,
                            specificity=float(correct[~positives].float().mean()) if (~positives).any() else None)
    return values


def run(args):
    torch.set_num_threads(1)
    torch.manual_seed(6407)
    execution = bound_driver if args.bound else driver
    scorer = execution.load(args.model, args.parent_weights)
    args.output.mkdir(parents=True, exist_ok=False)
    split = {'train': args.train_seeds, 'development': args.dev_seeds, 'heldout': args.heldout_seeds}
    if len(set(sum(split.values(), []))) != sum(map(len, split.values())):
        raise ValueError('seeds must be disjoint')
    data = {}
    for name, roots in split.items():
        rows = collect(scorer, roots, bound=args.bound)
        with gzip.open(args.output / f'{name}.jsonl.gz', 'wt', encoding='utf-8') as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        data[name] = tensors(rows)
    head = bound_model.BoundHead() if args.bound else model.OutcomeHead()
    optimizer = torch.optim.AdamW(head.parameters(), lr=.003)
    x, y, mask = data['train']
    xd, yd, md = data['development']
    xh, yh, mh = data['heldout']
    with torch.no_grad():
        initial = metrics(head(xh)[:, :len(model.LABELS)], yh, mh)
    positives = (y * mask).sum(0)
    negatives = ((1-y) * mask).sum(0)
    balance = (negatives.clamp_min(1)/positives.clamp_min(1)).sqrt()
    best = float('inf')
    for update in range(1, args.updates+1):
        ids = torch.randint(len(x), (64,))
        scores = head(x[ids])[:, :len(model.LABELS)]
        selected = mask[ids]
        loss = F.binary_cross_entropy_with_logits(scores, y[ids], pos_weight=balance, reduction='none')[selected].mean()
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        with torch.no_grad():
            dev = F.binary_cross_entropy_with_logits(head(xd)[:, :len(model.LABELS)][md], yd[md]).item()
        if dev < best:
            best, best_update = dev, update
            saved = deepcopy(head.state_dict())
    weights = args.output / 'weights.pt'
    torch.save(saved, weights)
    manifest = dict(schema=bound_model.SCHEMA if args.bound else model.SCHEMA,
                    parent=scorer.bound_parent if args.bound else scorer.identity, driver=execution.binding()['sha256'],
                    width=model.WIDTH, horizon=model.HORIZON, labels=list(model.LABELS),
                    implementation=sha256(Path((bound_model if args.bound else model).__file__).read_bytes()).hexdigest(),
                    weights=sha256(weights.read_bytes()).hexdigest(), split=split,
                    data={name: sha256((args.output / f'{name}.jsonl.gz').read_bytes()).hexdigest()
                          for name in split},
                    updates=args.updates, selected_update=best_update)
    if args.bound:
        manifest.update(outputs=list(bound_model.OUTPUTS), value_trained=False)
    path = args.output / 'manifest.json'
    path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    loader = bound_model.load if args.bound else model.load
    reloaded = loader(path, parent=manifest['parent'], driver=manifest['driver'])
    with torch.no_grad():
        head.load_state_dict(saved)
        predicted = reloaded(xh)
        torch.testing.assert_close(predicted, head(xh), rtol=0, atol=0)
        if args.bound:
            torch.testing.assert_close(predicted[:, -1], torch.zeros_like(predicted[:, -1]), rtol=0, atol=0)
        report = dict(initial=initial, heldout=metrics(predicted[:, :len(model.LABELS)], yh, mh), development_loss=best,
                      reload_exact=True, branches={name: len(data[name][0]) for name in data})
    (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--parent-weights', type=Path)
    parser.add_argument('--bound', action='store_true', help='train consequences with object-bound features')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--updates', type=int, default=144)
    parser.add_argument('--train-seeds', type=int, nargs='+', default=[31, 32, 33, 34, 35, 36])
    parser.add_argument('--dev-seeds', type=int, nargs='+', default=[41, 42])
    parser.add_argument('--heldout-seeds', type=int, nargs='+', default=[51, 52])
    args = parser.parse_args()
    if args.updates < 1:
        parser.error('updates must be positive')
    run(args)


if __name__ == '__main__':
    main()
