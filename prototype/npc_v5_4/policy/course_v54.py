"""Bounded native curriculum, personal time credit, and strictly replayable choices.

Builds only train/dev groups. Controlled preparations are executed commands,
not natural behavior or teacher labels. A decision contains every complete
branch offered by policy_v54, with unknown counterfactual outcomes masked.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from .mind_v5 import TRAITS, VALUES, digest
from .model_v54 import WIDTH, OUTCOMES
from .model_v52 import sha
from .policy_v54 import FEATURE_SHA, bootstrap_scores

DAY = 86400
SEEDS = dict(train=tuple(range(91000, 91012)), dev=tuple(range(92000, 92006)))
PROFILES = ('natural', 'informed', 'loan_due', 'service_accepted', 'service_working', 'permission', 'service_completed', 'growth_ready')
PARENT_COURSE = Path('prototype/npc_policy/datasets/mind-v53-20261120-r5')


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def write_gzip(path, value):
    with gzip.open(path, 'wt', encoding='utf-8', compresslevel=1) as stream:
        # Trajectories are bounded. Encode once so gzip does not receive millions
        # of tiny Python writes for the dense numeric candidate matrix.
        stream.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False))


def read_gzip(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def source_bindings():
    """A superset of the scorer bindings, including native and legacy behavior."""
    from .model_v54 import bindings
    from .model_v53 import bindings as old_bindings
    paths = set(bindings()) | set(old_bindings())
    paths.update(str(p).replace('\\', '/') for directory in
                 ('prototype/npc_policy', 'prototype/shared_world')
                 for p in Path(directory).glob('*.py'))
    for directory in ('prototype/shared_world/build_g1math', 'prototype/shared_world/build'):
        paths.update(str(p).replace('\\', '/') for p in Path(directory).glob('*')
                     if p.suffix in ('.dll', '.json'))
    return {p: sha(p) for p in sorted(paths)}


def freeze(output):
    path = Path(output)
    if path.exists():raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dict(schema='mind-source-freeze/0.5.4', feature_sha256=FEATURE_SHA, sources=source_bindings())
    write_json(path, data)
    return data


def assert_frozen(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if (data.get('schema') != 'mind-source-freeze/0.5.4' or data.get('feature_sha256') != FEATURE_SHA
            or data.get('sources') != source_bindings()):
        raise ValueError('v54 frozen sources changed or incomplete')
    return data['sources']


def check_splits(splits):
    if set(splits) != {'train', 'dev'}:raise ValueError('train/dev splits required')
    for name, seeds in splits.items():
        allowed = SEEDS[name]
        if not seeds or len(seeds) != len(set(seeds)) or any(type(s) is not int or s not in allowed for s in seeds):
            raise ValueError('reserved/invalid curriculum seed')
    if set(splits['train']) & set(splits['dev']):raise ValueError('world group overlap')


def softmax(scores, temperature=1.):
    scores = np.asarray(scores, np.float64) / temperature
    if temperature <= 0 or not np.isfinite(scores).all():raise ValueError('invalid logits')
    p = np.exp(scores - scores.max())
    return p / p.sum()


class BootstrapBehavior:
    """Known mixed distribution explores domains without inventing gold labels."""
    source = 'BOOTSTRAP_EXPLORATION_V54'
    identity = None

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def score(self, x):
        logits = bootstrap_scores(x)
        base = softmax(logits, 1.)
        social = np.asarray(x)[:, 344] == 0
        explore = np.zeros(len(base), np.float64)
        # Give each available domain an equal share of exploration mass.
        domains = np.asarray(x)[:, 345:355].argmax(-1)
        available = sorted(set(domains[social]))
        if available:
            for domain in available:
                indices = social & (domains == domain)
                explore[indices] = 1. / (len(available) * indices.sum())
        else:explore[:] = 1. / len(base)
        self.probabilities = .55 * base + .45 * explore
        self.logits = np.asarray(logits, np.float32)
        index = int(self.rng.choice(len(base), p=self.probabilities))
        scores = np.zeros(len(base), np.float32)
        scores[index] = 1.
        return scores


def initial(seed, profile='natural', count=8, variant=0):
    from prototype.shared_world.social_v54 import SocialWorld
    from prototype.shared_world.mind_runtime_v54 import MindRuntime
    if profile not in PROFILES:raise ValueError('unknown curriculum profile')
    inherited_preparation=None
    if profile=='growth_ready':
        if count!=8:raise ValueError('growth_ready uses the audited eight-person native preparation')
        from prototype.shared_world.mind_initial_v53 import world as prepared_world
        from prototype.shared_world.social_v54 import SCHEMA
        growth_profile=('near_theory','fresh_practice','near_practice')[seed%3]
        base=prepared_world(seed,growth_profile);state=deepcopy(base.state)
        inherited_preparation=deepcopy(base.mind53_preparation)
        state['social_v54']=dict(schema=SCHEMA,proposals={},obligations={},evidence=[],ended_contacts=[],
            initial=dict(at=state['supply']['t0'],money=deepcopy(state['continuation']['initial']['money']),
                         origin='audited native pre-T0 growth; no invented social history'))
        world=SocialWorld(state,base.native)
    else:world = SocialWorld.fixture(count=count, seed=seed, practice_source=True)
    preparation = []

    def command(actor, verb, **terms):
        cid = f'course54.prepare.{len(preparation)}'
        result = world.command(cid, actor, verb, **terms)
        preparation.append(dict(id=cid, actor=actor, action=dict(verb=verb, terms=terms), receipt=deepcopy(result)))
        if not result['accepted']:raise ValueError(f'controlled preparation rejected: {preparation[-1]}')
        return result['reference']

    if profile=='growth_ready':
        from prototype.shared_world.g1_execution import TARGET
        focus=max((a for a in sorted(world.state['actors']) if world.state['actors'][a]['stage']==TARGET),
                  key=lambda a:world.state['continuation']['theory'][a])
        if growth_profile=='near_theory':
            copy=next(iter(world.state['continuation']['copies'].values()));seconds=min(28800,world._learning_left(focus))
            if copy['owner']==focus:command(focus,'self_study',copy=copy['id'],seconds=seconds)
            else:
                access=next(key for key,a in world.state['practice']['access'].items()
                            if a['copy']==copy['id'] and a['expires']>world.state['now'])
                command(focus,'use_access',access=access,seconds=seconds)
            world.advance(seconds-1)
        elif growth_profile=='near_practice':
            if world.state['actors'][focus]['mana']<world.practice_rules['start_mana']:
                command(focus,'breathe',seconds=7*DAY);world.advance(7*DAY)
            if world._learning_left(focus)<=0:world.advance(DAY-world.state['now']%DAY)
            source=next(iter(world.state['practice']['sources']));exercise=next(iter(world.practice_rules['exercises']))
            definition=world.practice_rules['exercises'][exercise];seconds=min(28800,world._learning_left(focus))
            command(focus,'practice_foundation',source=source,exercise=exercise,seconds=seconds,
                    pulse=definition['pulse'],route=definition['route'],vent=True)
            world.advance(seconds-1)

    if profile not in ('natural','growth_ready'):
        inquiry = command('actor.0', 'inquire', to='actor.1', topic='skills')
        command('actor.1', 'inform', to='actor.0', topic='skills', inquiry=inquiry)
        inquiry = command('actor.0', 'inquire', to='actor.1', topic='inventory')
        command('actor.1', 'inform', to='actor.0', topic='inventory', inquiry=inquiry)
        if profile == 'loan_due':
            key = command('actor.1', 'social_propose', to='actor.0', kind='loan',
                          terms=dict(amount=3, duration=3600), ttl=DAY)
            command('actor.0', 'social_respond', proposal=key, version=1, decision='accept')
            world.advance(3601)
        elif profile in ('service_accepted', 'service_working','service_completed'):
            key = command('actor.0', 'social_propose', to='actor.1', kind='service',
                          terms=dict(recipe='proc.binder', heat='stove', fee=2, duration=7*DAY), ttl=DAY)
            command('actor.1', 'social_respond', proposal=key, version=1, decision='accept')
            if profile in ('service_working','service_completed'):
                obligation = world.state['social_v54']['proposals'][key]['obligation']
                command('actor.1', 'service_work', obligation=obligation)
                if profile=='service_completed':world.advance(1800)
        elif profile == 'permission':
            copy = next(iter(world.state['continuation']['copies']))
            owner = world.state['continuation']['copies'][copy]['owner']
            key = command('actor.0', 'social_propose', to=owner, kind='permission',
                          terms=dict(copy=copy, seconds=3600, price=0, duration=7*DAY), ttl=DAY)
            command(owner, 'social_respond', proposal=key, version=1, decision='accept')
    world.validate()
    runtime = MindRuntime(world, BootstrapBehavior(seed + 540000 + variant))
    # Every one of the 14 personality dimensions varies across actors/worlds.
    rng = np.random.default_rng(np.random.SeedSequence([seed, variant, 54]))
    for i, (actor, mind) in enumerate(sorted(runtime.minds.items())):
        for group, names in (('traits', TRAITS), ('values', VALUES)):
            for j, name in enumerate(names):
                mind.state[group][name] = int(rng.integers(5, 96)) if variant == 0 else (15 if (i+j+variant) % 2 else 85)
    # Explicit single-person capability curricula: other controllers are quiet,
    # not cooperative puppets. The learner still chooses its own goal/actions.
    # Natural, informed and ordinary negotiations keep every NPC active.
    if profile in ('growth_ready','service_completed'):
        if profile=='service_completed':focus='actor.0'
        else:
            from prototype.shared_world.g1_execution import TARGET
            focus=max((a for a in sorted(runtime.minds) if world.state['actors'][a]['stage']==TARGET),
                      key=lambda a:world.state['continuation']['theory'][a])
        runtime.reviews={focus:runtime.reviews[focus]}
        if profile=='growth_ready':runtime.new_interactions=False
    return runtime, dict(group_seed=seed, profile=profile, controlled=profile != 'natural',
                         personality_variant=variant, commands=preparation,
                         inherited_native_preparation=inherited_preparation,
                         active_decision_actors=sorted(runtime.reviews),
                         new_interactions_enabled=runtime.new_interactions,
                         description='executed pre-T0 commands; not counted as autonomous policy choices')


def _observations(context):
    return context['observation']


def _state_delta(before, after):
    def stock(v):return sum(r['quantity'] for r in v['inventory'] if r['item'] == 'res.medium_g1')
    y = np.zeros(8, np.float32)
    y[:5] = ((after['self']['money'] - before['self']['money']) / 40,
             (stock(after) - stock(before)) / 4,
             (after['continuation']['theory_seconds'] - before['continuation']['theory_seconds']) / (160*3600),
             (after['practice']['progress_seconds'] - before['practice']['progress_seconds']) / (480*3600),
             (after['self']['control'] - before['self']['control']) / 100)
    y[7] = (after['at'] - before['at']) / DAY
    return y


def action_references(row, after):
    terms = row['action']['terms']
    refs = {v for k, v in terms.items() if k in ('proposal', 'obligation', 'work') and isinstance(v, str)}
    receipt = row.get('receipt') or {}
    if receipt.get('accepted') and isinstance(receipt.get('reference'), str):refs.add(receipt['reference'])
    records = after.get('interactions', {})
    # Close only exact IDs, never all active work in the actor's future.
    for _ in range(3):
        for item in records.get('proposals', []) + records.get('obligations', []):
            if item['id'] in refs or item.get('proposal') in refs:
                refs.update(v for k, v in item.items() if k in ('id', 'obligation', 'work', 'result') and isinstance(v, str))
    return sorted(refs)


def outcome_targets(row, future, events, *, horizon_reached=False):
    """Actual fixed-horizon observations; completion requires referenced events.

    Outcome heads describe associations with the selected action. They make no
    counterfactual claims about unselected candidates or other actors' work.
    """
    before, after = _observations(row['context']), _observations(future)
    if future['actor'] != row['actor'] or after['at'] < before['at']:raise ValueError('personal credit mismatch')
    y = _state_delta(before, after)
    observed = np.ones(8, bool)
    refs = action_references(row, after)
    linked = []
    for event in events:
        if (before['at'] <= event['at'] <= after['at'] and row['actor'] in (event.get('actor'), event.get('other'))
                and any(event.get(k) in refs for k in ('work', 'origin', 'obligation', 'proposal', 'attempt', 'job', 'reference'))):
            linked.append(event)
    completed = ('SocialWorkCompleted', 'SocialRepaid', 'SupplyProduced', 'ReadingEnded', 'PracticeEnded',
                 'RecoveryCompleted', 'FoundationStable')
    failures = ('SocialWorkFailed', 'SocialOverdue', 'AttemptEnded', 'MaterialPreparationFailed')
    success = [e for e in linked if e['kind'] in completed and e.get('outcome', 'completed') == 'completed']
    failed = [e for e in linked if e['kind'] in failures and e.get('outcome') not in ('completed','stable')]
    receipt = row.get('receipt') or {}
    y[5] = float(bool(success))
    y[6] = float(bool(failed) or receipt.get('accepted') is False)
    terminal = not after['self'].get('alive', True)
    censored = not (horizon_reached or terminal)
    # Unfinished follow-up is not a zero completion/failure label.
    observed[2:5] = not censored
    observed[5] = bool(success) or not censored
    observed[6] = bool(y[6]) or not censored
    return y, observed, dict(references=refs, events=success+failed, censored=censored,
                             horizon_reached=bool(horizon_reached), terminal=terminal, observed_until=after['at'])


def utility(y, state, facts=None):
    """Explicit engineering utility, weighted by the person's actual preferences.

    cash/material/learning/control are realized deltas; fulfillment and harm
    require real observations. Costs expose privacy/autonomy/ethical tradeoffs.
    This is a declared reward design, not human gold or inferred moral truth.
    """
    t = {k: state['traits'].get(k, 50)/100 for k in TRAITS}
    v = {k: state['values'].get(k, 50)/100 for k in VALUES}
    f = facts or {}
    result = (0.3+2*v['wealth'])*y[0] + (.4+v['survival']+v['cultivation'])*y[1]
    stage_gain=float(f.get('stage_gain',0))
    control=max(0.,float(y[4])) if stage_gain else y[4]
    result += (0.5+2*v['cultivation'])*(y[2]+y[3]+control)
    result += (.1+3*v['cultivation']+v['survival'])*stage_gain
    result += (.1+v['integrity']+v['reciprocity']+.4*v['reputation'])*y[5]
    result -= (.2+t['caution']+v['survival'])*y[6] + .015*(1.5-t['patience'])*y[7]
    result -= (.1+t['suspicion']+v['autonomy'])*f.get('privacy', 0)
    result -= .1*v['autonomy']*f.get('commitment', 0)
    result -= (v['integrity']+v['reciprocity'])*f.get('harm', 0)
    result += .1*(t['sociability']+v['affiliation'])*f.get('relation_repair', 0)
    return float(result)


def time_returns(rewards, durations, *, gamma=.97, bootstrap=0., terminal=False):
    rewards, durations = np.asarray(rewards, np.float64), np.asarray(durations, np.float64)
    if rewards.shape != durations.shape or not np.isfinite(rewards).all() or not np.isfinite(durations).all() or np.any(durations < 0):
        raise ValueError('invalid temporal returns')
    if not 0 < gamma <= 1 or not np.isfinite(bootstrap):raise ValueError('invalid discount/bootstrap')
    result = np.empty(len(rewards), np.float32)
    continuation = 0. if terminal else float(bootstrap)
    for i in reversed(range(len(rewards))):
        continuation = rewards[i] + gamma**(durations[i]/DAY) * continuation
        result[i] = continuation
    return result


def timed_reward(immediate, observed, elapsed, *, gamma=.97):
    """Conservative endpoint timing: do not date delayed observations at submit."""
    if elapsed < 0 or not 0 < gamma <= 1:raise ValueError('invalid reward timing')
    return float(immediate + gamma**(elapsed/DAY)*observed)


def _strip_timing(row):
    return {k: v for k, v in row.items() if k not in ('profile_ms', 'model_ms')}


def rollout(runtime, *, turns=240, seconds=30*DAY, horizon=7*DAY, preparation=None,tail_turns=0):
    """Collect every actual decision; stop after bounded decisions, never fake tails."""
    if not 1 <= turns <= 1000 or not 1 <= horizon <= 365*DAY:raise ValueError('bounded trajectory required')
    initial_save = runtime.checkpoint()
    groups, executions, post = [], [], []
    pending = []

    def collect(context, mind, rows, x, scores, selected_index):
        scorer = runtime.scorer
        p = getattr(scorer, 'probabilities', None)
        if p is None:
            p = np.zeros(len(rows), np.float64);p[selected_index] = 1.
        group = dict(context=deepcopy(context), mind=mind.dump(), options=deepcopy(rows),
                     x=np.asarray(x, np.float32).copy(), scores=np.asarray(scores, np.float32).tolist(),
                     logits=np.asarray(getattr(scorer, 'logits', scores), np.float32).tolist(),
                     probabilities=np.asarray(p).tolist(), selected=int(selected_index),
                     event_cursor=len(runtime.world.state['events']))
        groups.append(group);pending.append(len(groups)-1)

    runtime.collect = collect
    for row in runtime.iter_run(turns, seconds):
        if 'action' not in row:continue
        if len(pending) != 1:raise ValueError('missing/duplicate decision callback')
        index = pending.pop()
        if groups[index]['options'][groups[index]['selected']]['action'] != row['action']:raise ValueError('execution/choice mismatch')
        executions.append(_strip_timing(deepcopy(row)))
        post.append(deepcopy(runtime.context(row['actor'])))
    if not groups:raise ValueError('trajectory contains no actual decisions')
    tail=[];tail_pending=[];tail_seconds=max(0,initial_save['runtime']['world']['now']+seconds-runtime.world.state['now'])
    def tail_collect(context,mind,rows,x,scores,selected_index):
        tail_pending.append(dict(encoded_sha256=hashlib.sha256(np.asarray(x,np.float32).tobytes()).hexdigest(),
                                 scores=np.asarray(scores,np.float32).tolist()))
    runtime.collect=tail_collect
    if tail_turns and tail_seconds:
        for row in runtime.iter_run(tail_turns,tail_seconds):
            if 'action' not in row:continue
            if len(tail_pending)!=1:raise ValueError('continuation callback mismatch')
            entry=tail_pending.pop();entry.update(execution_sha256=digest(_strip_timing(row)),
                context=label_context(row['context']),action=deepcopy(row['action']),receipt=deepcopy(row.get('receipt')),
                actor=row['actor'],at=row['at'])
            tail.append(entry)
    final_contexts = {a:deepcopy(runtime.context(a)) for a in sorted(runtime.minds)}
    final_save = runtime.checkpoint()
    all_events = deepcopy(runtime.world.state['events'])
    by_actor = defaultdict(list)
    for i, row in enumerate(executions):by_actor[row['actor']].append(i)
    for actor, ids in by_actor.items():
        for j, i in enumerate(ids):
            row, group = executions[i], groups[i]
            next_index = ids[j+1] if j+1 < len(ids) else None
            endpoint = executions[next_index]['context'] if next_index is not None else final_contexts[actor]
            end_cursor = groups[next_index]['event_cursor'] if next_index is not None else len(all_events)
            interval_events = all_events[group['event_cursor']:end_cursor]
            before, after = row['context']['observation'], endpoint['observation']
            reward_y = _state_delta(before, after)
            participant_events = [e for e in interval_events if actor in (e.get('actor'), e.get('other'))]
            reward_y[5] = sum(e['kind'] in ('SocialWorkCompleted', 'SocialRepaid') for e in participant_events)
            reward_y[6] = sum(e['kind'] in ('SocialWorkFailed', 'SocialOverdue') or
                              e['kind']=='AttemptEnded' and e.get('outcome') not in ('stable','completed')
                              for e in participant_events)
            rejected=float((row.get('receipt') or {}).get('accepted') is False)
            selected = group['options'][group['selected']]
            facts = dict(selected.get('facts54', {}))
            # Exposure/commitment is an explicit executed preference cost, not teacher rank.
            facts['privacy'] = float(row['action']['verb'] == 'inform' and row['action']['terms'].get('topic') in ('money', 'inventory'))
            facts['commitment'] = float(row['action']['verb'] == 'social_respond' and row['action']['terms'].get('decision') == 'accept')
            if row['action']['verb'] == 'claim' and row['action']['terms'].get('topic') == 'money':
                facts['harm'] = float(row['action']['terms']['value'] != before['self']['money'])
            if (row.get('receipt') or {}).get('accepted') is False:
                facts = dict(privacy=0.,commitment=0.,harm=0.,relation_repair=0.)
            immediate=np.zeros(8,np.float32);immediate[6]=rejected
            from prototype.shared_world.g1_execution import TARGET
            outcome_facts=dict(stage_gain=float(before['self'].get('stage')!=after['self'].get('stage') and after['self'].get('stage')==TARGET))
            group['reward_immediate'] = utility(immediate,group['mind'],facts)
            group['reward_observed'] = utility(reward_y,group['mind'],outcome_facts)
            group['reward'] = group['reward_immediate'] + group['reward_observed']
            components=reward_y.copy();components[6]+=rejected
            group['reward_components'] = dict(zip(OUTCOMES, map(float, components)))
            group['outcome_tradeoffs']=outcome_facts
            group['tradeoffs'] = facts
            group['duration'] = after['at'] - before['at']
            group['terminal'] = not after['self'].get('alive', True)
            group['trajectory_cut'] = next_index is None and not group['terminal']
            # Find a real observation at the fixed follow-up horizon, never the
            # last arbitrary pre-horizon observation disguised as a full label.
            eligible = ([executions[k]['context'] for k in ids[j+1:]] +
                        [r['context'] for r in tail if r['actor']==actor] + [final_contexts[actor]])
            reached_observations = [c for c in eligible if c['observation']['at'] >= row['at']+horizon]
            future = reached_observations[0] if reached_observations else eligible[-1]
            reached = future['observation']['at'] >= row['at']+horizon
            y, observed, credit = outcome_targets(row, future,
                all_events[group['event_cursor']:], horizon_reached=reached)
            group.update(outcome=y.tolist(), observed=observed.tolist(), credit=credit,
                         post=post[i], future=future, execution=executions[i])
    return dict(schema='mind-trajectory/0.5.4', preparation=preparation, initial=initial_save,
                final=final_save, final_contexts=final_contexts, turns=turns, seconds=seconds, horizon=horizon,
                behavior=dict(source=runtime.scorer.source, identity=getattr(runtime.scorer, 'identity', None)),
                groups=groups,tail=tail,tail_turns=tail_turns,tail_seconds=tail_seconds)


def label_context(context):
    """Only actual personal fields needed for later labels, no inferred state."""
    v=context['observation'];social=v.get('interactions',{})
    refs=lambda rows:[{k:r[k] for k in ('id','proposal','obligation','work','result') if k in r} for r in rows]
    return dict(actor=context['actor'],observation=dict(actor=v['actor'],at=v['at'],
        self={k:v['self'][k] for k in ('money','control','alive')},
        inventory=[dict(item=r['item'],quantity=r['quantity']) for r in v['inventory']],
        continuation=dict(theory_seconds=v['continuation']['theory_seconds']),
        practice=dict(progress_seconds=v['practice']['progress_seconds']),
        interactions=dict(proposals=refs(social.get('proposals',[])),obligations=refs(social.get('obligations',[])))))


def save_trajectory(path, trajectory):
    serial = dict(trajectory, groups=[{**g, 'x':g['x'].tolist()} for g in trajectory['groups']])
    write_gzip(path, serial)


def replay(trajectory):
    """Reexecute saved choices in the native runtime; compare contexts and world."""
    from prototype.shared_world.mind_runtime_v54 import MindRuntime
    groups = trajectory['groups']

    class Recorded:
        source = trajectory['behavior']['source']
        identity = trajectory['behavior']['identity']
        cursor = 0
        def score(self, x):
            if self.cursor<len(groups):
                group=groups[self.cursor];np.testing.assert_array_equal(x,np.asarray(group['x'],np.float32))
            else:
                group=trajectory['tail'][self.cursor-len(groups)]
                if hashlib.sha256(np.asarray(x,np.float32).tobytes()).hexdigest()!=group['encoded_sha256']:
                    raise ValueError('continuation feature replay')
            self.cursor += 1
            return np.asarray(group['scores'], np.float32)

    scorer = Recorded()
    runtime = MindRuntime.restore(trajectory['initial'], scorer)
    index = 0
    for row in runtime.iter_run(trajectory['turns'], trajectory['seconds']):
        if 'action' not in row:continue
        group = groups[index]
        if digest(_strip_timing(row)) != digest(group['execution']):raise ValueError(f'v54 replay execution {index}')
        if digest(runtime.context(row['actor'])) != digest(group['post']):raise ValueError('v54 replay observation')
        index += 1
    if trajectory.get('tail_turns') and trajectory.get('tail_seconds'):
        continuation=0
        for row in runtime.iter_run(trajectory['tail_turns'],trajectory['tail_seconds']):
            if 'action' not in row:continue
            entry=trajectory['tail'][continuation]
            if digest(_strip_timing(row))!=entry['execution_sha256'] or label_context(row['context'])!=entry['context']:
                raise ValueError('actual continuation replay')
            continuation+=1
        if continuation!=len(trajectory['tail']):raise ValueError('continuation length')
    final_contexts = {a:runtime.context(a) for a in sorted(runtime.minds)}
    if (index != len(groups) or scorer.cursor != index+len(trajectory.get('tail',[])) or digest(final_contexts) != digest(trajectory['final_contexts'])
            or digest(runtime.checkpoint()) != digest(trajectory['final'])):
        raise ValueError('v54 replay final world/checkpoint mismatch')
    runtime.world.validate()
    return dict(decisions=index, final_sha256=digest(trajectory['final']))


def pack(groups):
    offsets = np.cumsum([0]+[len(g['x']) for g in groups], dtype=np.int64)
    x = np.concatenate([np.asarray(g['x'], np.float32) for g in groups])
    preferences = []
    for g in groups:preferences.append(softmax(bootstrap_scores(g['x']), .8).astype(np.float32))
    return dict(x=x, p=np.concatenate(preferences), offsets=offsets,
                selected=np.asarray([g['selected'] for g in groups], np.int64),
                y=np.asarray([g['outcome'] for g in groups], np.float32),
                observed=np.asarray([g['observed'] for g in groups], bool))


def batch(data, ids):
    ids = np.asarray(ids, np.int64)
    sizes = data['offsets'][ids+1] - data['offsets'][ids]
    x = np.zeros((len(ids), int(sizes.max()), WIDTH), np.float32)
    p = np.zeros(x.shape[:2], np.float32);valid = np.zeros(x.shape[:2], bool)
    for j, i in enumerate(ids):
        a, b = data['offsets'][i:i+2]
        x[j, :b-a] = data['x'][a:b];p[j, :b-a] = data['p'][a:b];valid[j, :b-a] = True
    return x, p, valid, data['selected'][ids], data['y'][ids], data['observed'][ids]


def build(output, *, turns=240, seconds=30*DAY, count=8, splits=None, profiles=PROFILES, frozen_sources=None):
    splits = SEEDS if splits is None else splits
    check_splits(splits)
    sources = assert_frozen(frozen_sources) if frozen_sources else source_bindings()
    root = Path(output);root.mkdir(parents=True, exist_ok=False)
    summaries = {}
    for split, seeds in splits.items():
        all_groups, trajectories, actions = [], [], Counter()
        for seed in seeds:
            for variant, profile in enumerate(profiles):
                runtime, preparation = initial(seed, profile, count, variant % 3)
                trajectory = rollout(runtime, turns=turns, seconds=seconds, preparation=preparation,
                                     tail_turns=500 if profile in ('growth_ready','service_completed') else 0)
                name = f'{split}-{seed}-{profile}.json.gz'
                save_trajectory(root/name, trajectory)
                verified = replay(trajectory)
                start = len(all_groups)
                # Keep only numeric training columns between worlds. Full
                # personal contexts/branch trees are already in the gzip log.
                all_groups.extend({k:g[k] for k in ('x','selected','outcome','observed')} for g in trajectory['groups'])
                actions.update(g['execution']['action']['verb'] for g in trajectory['groups'])
                trajectories.append(dict(file=name, seed=seed, profile=profile, controlled=preparation['controlled'],
                                         start=start, stop=len(all_groups), replay=verified))
                print(json.dumps(dict(split=split, seed=seed, profile=profile, decisions=len(trajectory['groups']))), flush=True)
                del trajectory, runtime
        np.savez_compressed(root/f'{split}.npz', **pack(all_groups))
        summaries[split] = dict(worlds=list(seeds), trajectories=trajectories, groups=len(all_groups), actions=dict(actions))
    if source_bindings() != sources:raise ValueError('sources changed during curriculum generation; dataset not finalized')
    meta = dict(schema='mind-course/0.5.4', width=WIDTH, feature_sha256=FEATURE_SHA, sources=sources,
                splits=summaries, outcomes=list(OUTCOMES), turns=turns, seconds=seconds, profiles=list(profiles),
                labels='engineering bootstrap preference only; actual personal selected outcomes, censor masks; no counterfactual labels',
                behavior='55% teacher softmax +45% domain-balanced social exploration; actual probabilities retained',
                files={p.name:sha(p) for p in root.iterdir() if p.is_file()})
    write_json(root/'manifest.json', meta)
    return meta


def load(root, split='train', *, replay_all=False):
    root = Path(root)
    meta = json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if (meta.get('schema') != 'mind-course/0.5.4' or meta.get('width') != WIDTH
            or meta.get('feature_sha256') != FEATURE_SHA or meta.get('sources') != source_bindings()):
        raise ValueError('v54 course source/feature binding')
    check_splits({k:v['worlds'] for k,v in meta['splits'].items()})
    for name, expected in meta['files'].items():
        if Path(name).name != name or sha(root/name) != expected:raise ValueError('v54 course artifact changed')
    with np.load(root/f'{split}.npz', allow_pickle=False) as archive:data = {k:archive[k] for k in archive.files}
    o, x, p = data['offsets'], data['x'], data['p']
    n = len(o)-1
    if (o.ndim != 1 or n < 1 or o[0] != 0 or o[-1] != len(x) or np.any(np.diff(o) <= 0)
            or x.shape != (len(p), WIDTH) or not np.isfinite(x).all() or not np.isfinite(p).all()
            or np.any(p < 0) or not np.allclose(np.add.reduceat(p, o[:-1]), 1, atol=1e-5)
            or data['selected'].shape != (n,) or np.any(data['selected'] < 0) or np.any(data['selected'] >= np.diff(o))
            or data['y'].shape != (n, 8) or data['observed'].shape != (n, 8) or not np.isfinite(data['y']).all()):
        raise ValueError('v54 ragged arrays')
    cursor = 0
    for info in meta['splits'][split]['trajectories']:
        if info['start'] != cursor:raise ValueError('v54 group provenance gap')
        trajectory = read_gzip(root/info['file'])
        if trajectory['preparation']['group_seed'] != info['seed'] or trajectory['preparation']['profile'] != info['profile']:
            raise ValueError('v54 world provenance mismatch')
        for group in trajectory['groups']:
            a, b = o[cursor:cursor+2]
            if (not np.array_equal(x[a:b], np.asarray(group['x'], np.float32))
                    or group['options'][group['selected']]['action'] != group['execution']['action']
                    or data['selected'][cursor] != group['selected']
                    or not np.array_equal(data['y'][cursor], np.asarray(group['outcome'], np.float32))
                    or not np.array_equal(data['observed'][cursor], group['observed'])):
                raise ValueError('v54 group/execution binding')
            probabilities = np.asarray(group['probabilities'])
            if (len(probabilities) != b-a or np.any(probabilities < 0) or not np.isfinite(probabilities).all()
                    or not np.isclose(probabilities.sum(), 1) or probabilities[group['selected']] <= 0):
                raise ValueError('v54 behavior distribution')
            cursor += 1
        if cursor != info['stop']:raise ValueError('v54 trajectory extent')
        if replay_all:replay(trajectory)
    if cursor != n:raise ValueError('v54 unbound groups')
    return data, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    b = commands.add_parser('build');b.add_argument('--output', required=True)
    b.add_argument('--turns', type=int, default=240);b.add_argument('--seconds', type=int, default=30*DAY)
    b.add_argument('--count', type=int, default=8);b.add_argument('--frozen-sources')
    b.add_argument('--train-seeds', nargs='+', type=int);b.add_argument('--dev-seeds', nargs='+', type=int)
    b.add_argument('--profiles', nargs='+', choices=PROFILES, default=PROFILES)
    f = commands.add_parser('freeze');f.add_argument('--output', required=True)
    v = commands.add_parser('verify');v.add_argument('--dataset', required=True);v.add_argument('--replay', action='store_true')
    args = vars(parser.parse_args());command = args.pop('command')
    if command == 'freeze':freeze(**args);print('source freeze saved')
    elif command == 'verify':
        for split in SEEDS:load(args['dataset'], split, replay_all=args['replay'])
        print('strict dataset and requested replay checks passed')
    else:
        train, dev = args.pop('train_seeds'), args.pop('dev_seeds')
        if train is not None or dev is not None:args['splits'] = dict(train=train or SEEDS['train'], dev=dev or SEEDS['dev'])
        result = build(**args);print(json.dumps(dict(groups={k:v['groups'] for k,v in result['splits'].items()})))


if __name__ == '__main__':main()
