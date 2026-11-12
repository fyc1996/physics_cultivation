"""Measure v61 autonomous behavior, knowledge isolation, profile and exact resume."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
from time import perf_counter

import torch

from prototype.npc_policy.checkpoint_v61 import load
from prototype.npc_policy.brain_v61 import Evidence
from prototype.npc_policy.mind_v5 import TRAITS, VALUES, digest
from prototype.npc_policy.mind_v61 import Mind
from prototype.npc_policy.policy_v61 import choose
from prototype.npc_policy.deliberation_v61 import response_estimate
from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, SocialWorld, binding
from prototype.shared_world.cultivation_world_v57 import HERB, SECT
from prototype.shared_world.tools.collect_experience_v59 import Commands
from prototype.shared_world.tools.evaluate_cultivation_v57 import (
    DAY, VARIANTS, decision_record, personal_endviews, write_json,
)


def fixture(count, seed, variant):
    return SocialWorld.fixture(count=count, seed=seed, variant=variant, rooms=max(2, count//4),
                               practice_source=True, notice_delay=300, redistribute=True)


def private_pair(scorer, variant, seed):
    left, right = [MindRuntime(fixture(8, seed, variant), scorer) for _ in range(2)]
    a, b, c = 'actor.0', 'actor.1', 'actor.3'
    p = right.world.command('check.hidden.gift', c, 'social_propose', to=b, kind='gift',
                            terms=dict(amount=2), ttl=DAY)
    if not p['accepted']:
        raise ValueError(p)
    accept = right.world.command('check.hidden.accept', b, 'social_respond', proposal=p['reference'],
                                 version=1, decision='accept')
    if not accept['accepted']:
        raise ValueError(accept)
    sent = right.world.command('check.hidden.snapshot', b, 'inform', to=c, topic='money')
    if not sent['accepted']:
        raise ValueError(sent)
    forwarded = right.world.command('check.hidden.disclosure', b, 'social_disclose', to='actor.5',
                                    proof=sent['reference'])
    if not forwarded['accepted']:
        raise ValueError(forwarded)
    return left, right, a


def probe(runtime, actor, *, override=None, context=None):
    context = runtime.context(actor) if context is None else deepcopy(context)
    mind = Mind.load(runtime.minds[actor].dump())
    if override:
        key, value = override
        mind.state['traits' if key in TRAITS else 'values'][key] = value
    mind.observe(context)
    brain = deepcopy(runtime.brains[actor])
    selected, trace, _ = choose(context, mind, brain, runtime.scorer, parked={}, capture=True)
    return dict(own=context['observation'], action=selected['action'], goal=selected['objective'],
                scores=trace[0]['scores'], tensor=digest(trace[0]['features']))


def local_contrast(scorer, variant, seed):
    world = fixture(6, seed, variant)
    authority, traveller = 'actor.0', 'actor.1'
    setup = Commands(world, 'local-contrast')
    setup.move(authority, 'fields')
    setup.submit(authority, 'gather', source='dew.spring_bank', quantity=10)
    world.advance(300)
    setup.move(authority, 'guild')
    setup.move(traveller, 'valley')
    setup.submit(authority, 'organization_join', organization=SECT)
    lot = setup.lot(authority, HERB, 10)
    setup.submit(authority, 'local_support', lot=lot, quantity=10)
    setup.submit(authority, 'life_claim_office')
    reference = MindRuntime(SocialWorld(json.loads(world.dump()), world.native), scorer)
    before = probe(reference, traveller)
    charter = setup.submit(authority, 'local_charter', destination='fields', seconds=3600)
    runtime = MindRuntime(world, scorer)
    after = probe(runtime, traveller)
    if not any(c['id'] == charter for c in after['own']['local_v61']['charters']):
        raise ValueError('charter witness did not receive the rule')
    estimates = []
    travel = dict(action=dict(verb='travel', terms=dict(place='fields')),
                  target='fields', objective='exploration.discover')
    for view in (before['own'], after['own']):
        mind = Mind.load(runtime.minds[traveller].dump())
        estimates.append(Evidence(view, mind).profile(
            dict(objective='exploration.discover', budget=dict(seconds=3600, money=0)), row=travel))
    blocked = setup.attempt(traveller, 'travel', place='fields')
    permit = setup.submit(traveller, 'local_pass', charter=charter)
    travel_started = setup.submit(traveller, 'travel', place='fields')
    world.advance(300)
    world.validate()
    return dict(provenance='controlled_world_commands', charter=charter,
                before_action=before['action'], after_action=after['action'],
                travel_risk=[row[2] for row in estimates], blocked=blocked,
                permit=permit, travel_started=travel_started,
                arrived=world.observe(traveller)['society']['location'])


def contrast(scorer, variant, seed):
    left, right, actor = private_pair(scorer, variant, seed)
    first, hidden = probe(left, actor), probe(right, actor)
    receipt = right.world.command('check.delivered', 'actor.1', 'inform', to=actor, topic='money')
    if not receipt['accepted']:
        raise ValueError(receipt)
    received = probe(right, actor)
    pair = {}
    snapshot = right.context(actor)
    for key in TRAITS + VALUES:
        low, high = [probe(right, actor, override=(key, value), context=snapshot) for value in (10, 90)]
        pair[key] = dict(goal=[low['goal'], high['goal']], action=[low['action'], high['action']],
                         tensor_changed=low['tensor'] != high['tensor'],
                         score_changed=low['scores'] != high['scores'])
    history = MindRuntime(fixture(8, seed+100000, variant), scorer)
    author, recipient = 'actor.0', 'actor.1'
    # Native same-place setup, recorded separately from autonomous evaluation.
    for person in (author, recipient):
        Commands(history.world, 'history.'+person).move(person, 'guild')
    before_context = history.context(author)
    history.minds[author].observe(before_context)
    prior = response_estimate(before_context['observation'], history.minds[author], recipient, 'contest')
    invitation = history.world.command('history.invite', author, 'life_invite_contest', to=recipient)
    if not invitation['accepted']:
        raise ValueError(invitation)
    refused = history.world.command('history.decline', recipient, 'life_decline_contest',
                                    contest=invitation['reference'])
    if not refused['accepted']:
        raise ValueError(refused)
    after_context = history.context(author)
    history.minds[author].observe(after_context)
    posterior = response_estimate(after_context['observation'], history.minds[author], recipient, 'contest')
    return dict(variant=variant, seed=seed, private_change_preserved=first == hidden,
                delivered_changed_observation=received['own'] != hidden['own'],
                delivered_changed_score=received['scores'] != hidden['scores'],
                delivered_changed_action=received['action'] != hidden['action'],
                persona=pair, experienced_refusal=dict(provenance='controlled_world_commands',
                    invitation=invitation, refusal=refused, before_estimate=prior, after_estimate=posterior,
                    unrelated_person=response_estimate(after_context['observation'], history.minds[author], 'actor.2', 'contest')),
                local_access=local_contrast(scorer, variant, seed+200000))


def run(runtime, seconds, decisions, wall_seconds, stream, *, recorder=None, checkpoint=None):
    start = runtime.world.state['now']
    started = perf_counter()
    source = binding()
    event_start = len(runtime.world.state['events'])
    actions, accepted, rejected, goals, wait_routes = (Counter() for _ in range(5))
    changed, advanced, actors, waiting_while_active = set(), set(), set(), set()
    preserved = 0
    reviews, reasons, profiling, domains = Counter(), Counter(), Counter(), Counter()
    first_all = None
    observed_opportunities = {}
    affair_stages = Counter()
    completed_affairs = set()
    population = len(runtime.reviews)
    count = 0
    stop = 'horizon'
    while count < decisions and runtime.world.state['now']-start < seconds:
        if perf_counter()-started >= wall_seconds:
            stop = 'wall_budget'
            break
        now = runtime.world.state['now']
        rows = runtime.iter_run(1, seconds-(now-start))
        for row in rows:
            if 'action' not in row:
                continue
            count += 1
            actor, verb = row['actor'], row['action']['verb']
            actors.add(actor)
            if first_all is None and len(actors) == population:
                first_all = dict(wall_seconds=perf_counter()-started, simulated_seconds=row['at']-start,
                                 decisions=count)
            domains[row['domain']] += 1
            for change in row.get('affair_changes', ()):
                after = change['after']
                affair_stages[(after['kind'], after['role'], after['state'])] += 1
                if (after['state'] in ('completed', 'fulfilled', 'settled', 'answered')
                        or (after['state'] == 'payment_observed' and after['basis'].get('remaining') == 0)):
                    completed_affairs.add((after['kind'], after['id']))
            for stage in row['mind_decision']['trace']:
                if stage['stage'] == 'route':
                    for route in stage.get('choices', ()):
                        observed_opportunities.setdefault(route, set()).add(actor)
                    break
            profiling.update(row.get('profile_ms', {}))
            reasons.update(e.get('kind') for e in row['stimuli'])
            reviews[max(0, row.get('scheduled_review_at', row['at'])-row['at'])] += 1
            actions[verb] += 1
            goals[row['objective']] += 1
            if verb == 'wait':
                size = next((s['options'] for s in row['mind_decision']['stages'] if s['stage']=='route'), 0)
                wait_routes[size] += 1
            elif row['receipt']['accepted']:
                accepted[verb] += 1
                before, after = [set(p['reference'] for p in row['personal_plan'][side]
                                     if p['phase'] in ('respond', 'evidence', 'result'))
                                 for side in ('before', 'after')]
                preserved += bool(before & after)
                if row['work_before'] and row['work_before'] == row['work_after']:
                    waiting_while_active.add(actor)
            else:
                rejected[row['receipt']['reason']] += 1
            for change in row['observed_goal_changes']:
                changed.add(actor)
                if change['after'] > change['before']:
                    advanced.add(actor)
            brief = decision_record(row)
            brief.update(goal_accounting=row['goal_accounting'], changes=row['observed_goal_changes'],
                         review_at=row.get('scheduled_review_at'),
                         affair_changes=row.get('affair_changes', []),
                         social_basis=row['context']['observation'].get('social_rules', {}).get('summary', {}))
            brief['personal_estimate'] = row['mind_decision']['personal_estimate']
            brief['local_knowledge'] = row['context']['observation'].get('local_v61', {})
            stream.write(json.dumps(brief, ensure_ascii=False, allow_nan=False)+'\n')
            if recorder is not None:
                recorder.record(row, row['personal_after'])
            if checkpoint is not None and count % 1000 == 0:
                stream.flush()
                checkpoint(runtime, dict(decisions=count, actors=len(actors),
                                         simulated_seconds=runtime.world.state['now']-start,
                                         wall_seconds=perf_counter()-started))
        if runtime.last_run['decisions'] == 0 and runtime.world.state['now'] == now:
            stop = 'no_progress'
            break
    if count == decisions and runtime.world.state['now']-start < seconds:
        stop = 'decision_cap'
    elapsed = runtime.world.state['now']-start
    loop_wall = perf_counter()-started
    final = personal_endviews(runtime)
    dataset = recorder.finish(final, at=runtime.world.state['now'],
                              reason=stop) if recorder else None
    final_changes = {actor: changes for actor, view in final.items()
                     if (changes := runtime.observe_goals(actor, view))}
    for actor, changes in final_changes.items():
        changed.add(actor)
        if any(change['after'] > change['before'] for change in changes):
            advanced.add(actor)
    runtime.world.validate()
    if source != binding():
        raise ValueError('execution source changed')
    events = runtime.world.state['events'][event_start:]
    from prototype.shared_world.affairs_v60 import snapshot, terminal
    pending = {(row['kind'], row['id']) for view in final.values() for row in snapshot(view).values()
               if not terminal(row)}
    return dict(elapsed_seconds=elapsed, horizon=seconds, full_horizon=elapsed == seconds,
                wall_seconds=loop_wall, total_wall_seconds=perf_counter()-started,
                stop=stop, first_at=start, last_at=start+elapsed,
                decisions=count, actors=len(actors), first_all=first_all, actions=actions, goals=goals,
                offered_route_coverage={k:len(v) for k,v in sorted(observed_opportunities.items())},
                observed_affair_stages={' / '.join(k):v for k,v in sorted(affair_stages.items())},
                completed_affairs=Counter(k for k,_ in completed_affairs),
                pending_at_cut=Counter(k for k,_ in pending),
                domains=domains, profiling_ms=profiling, wake_events=reasons, review_delay=reviews,
                accepted=accepted, rejected=rejected, wait_route_sizes=wait_routes,
                changed_actors=sorted(changed), advanced_actors=sorted(advanced),
                actions_preserving_pending=preserved, actors_acting_during_work=sorted(waiting_while_active),
                events=Counter(e['kind'] for e in events),
                completed=Counter(e['kind'] for e in events if e.get('outcome') == 'completed'),
                final_changes=final_changes, model=runtime.scorer.identity, driver=source), dataset


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--weights', type=Path)
    parser.add_argument('--warm-start', type=Path)
    parser.add_argument('--continue-from', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--contrast', action='store_true')
    parser.add_argument('--experience', action='store_true')
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--variant', choices=VARIANTS, default='market')
    parser.add_argument('--seed', type=int, default=98113)
    parser.add_argument('--count', type=int, default=8)
    parser.add_argument('--seconds', type=int, default=7200)
    parser.add_argument('--decisions', type=int, default=150000)
    parser.add_argument('--wall-seconds', type=float, default=120)
    parser.add_argument('--idle-review-seconds', type=int, default=900)
    args = parser.parse_args(argv)
    if not (2 <= args.count <= 500 and 1 <= args.seconds <= 365*DAY and args.decisions > 0
            and 0 < args.wall_seconds <= 3600):
        parser.error('invalid simulation bounds')
    torch.set_num_threads(1)
    scorer = load(args.model, args.weights, warm_start=args.warm_start)
    if args.contrast:
        result = {v: contrast(scorer, v, args.seed+i) for i, v in enumerate(VARIANTS)}
        write_json(args.output, result)
        return
    if args.resume:
        from prototype.shared_world.tests.test_runtime_v55 import strip_timings
        with gzip.open(args.resume, 'rt', encoding='utf-8') as stream:
            runtime = MindRuntime.restore(json.load(stream), scorer)
        rows = strip_timings(list(runtime.iter_run(min(args.decisions, 1000), args.seconds)))
        write_json(args.output, dict(trace=digest(rows), final=digest(runtime.checkpoint()), decisions=len(rows)))
        return
    if args.continue_from:
        if args.experience:
            parser.error('start a separate episode for experience capture')
        with gzip.open(args.continue_from, 'rt', encoding='utf-8') as stream:
            runtime = MindRuntime.restore(json.load(stream), scorer)
        if (len(runtime.minds) != args.count or runtime.world.state['seed'] != args.seed
                or runtime.player is not None):
            raise ValueError('checkpoint population, seed or player differs')
    else:
        runtime = MindRuntime(fixture(args.count, args.seed, args.variant), scorer,
                              idle_review_seconds=args.idle_review_seconds,
                              capture_experience=args.experience)
    recorder = None
    if args.experience:
        from prototype.npc_policy.experience_v57 import Recorder
        name = f'v61/open/{args.seed}/{args.variant}'
        recorder = Recorder(name, episode_id=name, trajectory_domain='natural:'+args.variant)
    args.output.mkdir(parents=True, exist_ok=False)
    def save_checkpoint(world_runtime, target):
        pending = target.with_suffix('.pending')
        with gzip.open(pending, 'xt', encoding='utf-8') as stream:
            json.dump(world_runtime.checkpoint(), stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        pending.replace(target)

    def periodic(world_runtime, progress):
        target = args.output/'latest.json.gz'
        save_checkpoint(world_runtime, target)
        print(dict(progress, checkpoint=str(target)), flush=True)

    with (args.output/'trace.jsonl').open('x', encoding='utf-8') as out:
        report, dataset = run(runtime, args.seconds, args.decisions, args.wall_seconds, out, recorder=recorder, checkpoint=periodic if args.count == 500 else None)
    report.update(seed=args.seed, variant=args.variant, count=args.count,
                  source=scorer.source, idle_review_seconds=runtime.idle_review_seconds,
                  continued_from=str(args.continue_from) if args.continue_from else None)
    save_checkpoint(runtime, args.output/'final.json.gz')
    if dataset is not None:
        with gzip.open(args.output/'experience.json.gz', 'xt', encoding='utf-8') as out:
            json.dump(dataset, out, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    pending_report = args.output/'report.pending'
    write_json(pending_report, report)
    pending_report.replace(args.output/'report.json')
    print({key: report[key] for key in ('variant', 'elapsed_seconds', 'decisions', 'actors', 'wall_seconds')})


if __name__ == '__main__':
    main()
