"""Finite actual v55 courses. Importing never collects, freezes or trains.

Branches restore a complete event-runtime checkpoint, intervene at one goal/action
choice, then use an independent behavior policy. Unknown alternatives stay masked.
"""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np

DAY = 86400
ROOT = Path(__file__).resolve().parents[2]
SEEDS = dict(train=tuple(range(96000, 96008)), dev=tuple(range(97000, 97004)))
BLIND_SEEDS = tuple(range(98000, 98006))
PROFILES = ('natural', 'teaching', 'cooperation', 'travel', 'gather',
            'organization', 'legacy_growth', 'loan_due', 'service',
            'teaching_offer', 'teaching_accepted', 'cooperation_offer', 'cooperation_accepted')
WINDOWS = dict(teaching=1801, cooperation=601, travel=301, gather=301,
               organization=301, legacy_growth=DAY+1, loan_due=3602, service=1801)
PURPOSES = dict(teaching='learning.skill', cooperation='cooperation.produce',
                travel='exploration.discover', gather='resources.materials',
                organization='organization.belong', legacy_growth='growth.advance',
                loan_due='agreement.resolve', service='resources.materials')
for _kind, _duration in (('teaching', 1800), ('cooperation', 600)):
    for _stage in ('offer', 'accepted'):
        WINDOWS[_kind+'_'+_stage] = 2*_duration+1
        PURPOSES[_kind+'_'+_stage] = PURPOSES[_kind]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def array_sha(value):
    value = np.ascontiguousarray(value, dtype=np.float32)
    return hashlib.sha256(str(value.shape).encode() + value.tobytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def write_gzip(path, value):
    with gzip.open(path, 'wt', encoding='utf-8', compresslevel=1) as stream:
        json.dump(value, stream, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def read_gzip(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def check_splits(splits):
    if set(splits) != set(SEEDS):
        raise ValueError('finite train/dev splits required')
    for name, seeds in splits.items():
        if (not seeds or len(set(seeds)) != len(seeds)
                or any(type(s) is not int or s not in SEEDS[name] for s in seeds)):
            raise ValueError('reserved, duplicate or invalid world seed')
    if set(splits['train']) & set(splits['dev']):
        raise ValueError('world seed overlap')


def softmax(scores):
    scores = np.asarray(scores, np.float64)
    if scores.ndim != 1 or not len(scores) or not np.isfinite(scores).all():
        raise ValueError('finite nonempty logits required')
    p = np.exp(scores-scores.max()); return p/p.sum()


class BootstrapBehavior:
    """Explicit Teacher bootstrap, sampled reproducibly without hidden RNG state.

    30% uniform goal exploration, 40% action exploration. Busy actors use 2%
    exploration and favor ordinary waiting, allowing real occupied work to end.
    Stateless input-keyed sampling makes runtime checkpoint restore exact.
    """
    source = 'EXPLORATORY_TEACHER_V55'

    def __init__(self, seed):
        from .policy_v55 import Teacher
        self.seed = int(seed); self.teacher = Teacher()
        self.decision_key = None
        self.identity = digest(dict(source=self.source, seed=self.seed, version=2))
        self.provenance = dict(source=self.source, sampling='Teacher exploration mixture; actor/cursor keyed', version=2)

    def begin_decision(self, actor, cursor):
        if not isinstance(actor, str) or type(cursor) is not int or cursor < 0:
            raise ValueError('invalid personal sampling cursor')
        self.decision_key = dict(actor=actor, cursor=cursor)

    def _pick(self, values, logits, mix, stage):
        p = (1-mix)*softmax(logits)+mix/len(logits)
        key = digest(dict(seed=self.seed, stage=stage, inputs=array_sha(values), decision=self.decision_key))
        rng = np.random.default_rng(int(key[:16], 16))
        index = int(rng.choice(len(p), p=p))
        result = np.zeros(len(p), np.float32); result[index] = 1
        return result, p, float(np.log(p[index]))

    def score_goals(self, x):
        scores, self.goal_p, self.goal_logp = self._pick(x, self.teacher.score_goals(x), .3, 'goal')
        return scores

    def score(self, x):
        x = np.asarray(x); logits = self.teacher.score(x).astype(np.float64)
        busy = bool(np.any(x[:, 472+23]))
        if busy:
            # Stable object block fields: waiting plus actual own body occupancy.
            logits += 50*(x[:, 472+27] > 0)*(x[:, 472+29] == 0)*(x[:, 472+31] == 0)
        scores, self.action_p, self.action_logp = self._pick(x, logits, .02 if busy else .4, 'action')
        return scores


class NeuralBehavior(BootstrapBehavior):
    """Actual source-validated neural logits, sampled without Teacher heuristics."""
    source = 'SAMPLED_NEURAL_INDIVIDUAL_MIND_V55'

    def __init__(self, manifest, seed, *, scorer=None):
        from .model_v55 import Scorer, resolve
        path = resolve(manifest).resolve()
        self.scorer = scorer if scorer is not None else Scorer(path)
        self.seed = int(seed); self.decision_key = None
        manifest_sha = sha(path)
        if self.scorer.identity != manifest_sha: raise ValueError('neural behavior manifest identity')
        self.provenance = dict(source=self.source, manifest=str(path), manifest_sha256=manifest_sha,
                               checkpoint_sha256=self.scorer.metadata['checkpoint_sha256'],
                               sampling='softmax of actual neural logits; actor/cursor keyed', version=1)
        self.identity = digest(dict(source=self.source, manifest_sha256=manifest_sha, seed=self.seed, version=1))

    def score_goals(self, x):
        scores, self.goal_p, self.goal_logp = self._pick(x, self.scorer.score_goals(x), 0., 'goal')
        return scores

    def score(self, x):
        scores, self.action_p, self.action_logp = self._pick(x, self.scorer.score(x), 0., 'action')
        return scores


class RootBehavior:
    """One declared deterministic branch intervention; continuation is independent."""
    def __init__(self, base, goal_index=None, action_index=None, action_rule=None):
        self.base = base; self.source = base.source; self.identity = base.identity
        self.provenance = getattr(base, 'provenance', {})
        self.goal_index = goal_index; self.action_index = action_index; self.action_rule = action_rule
        self.first_goal = self.first_action = True

    def begin_decision(self, actor, cursor):
        if hasattr(self.base, 'begin_decision'): self.base.begin_decision(actor, cursor)

    def score_goals(self, x):
        if self.first_goal and self.goal_index is not None:
            result = np.zeros(len(x), np.float32); result[self.goal_index] = 1
            self.goal_logp = 0.
        else:
            result = self.base.score_goals(x); self.goal_logp = getattr(self.base, 'goal_logp', 0.)
        self.first_goal = False; return result

    def score(self, x):
        index = self.action_index
        if self.first_action and self.action_rule:
            wait = np.asarray(x)[:, 472+27] > 0
            ordinary = (np.asarray(x)[:, 472+29] == 0) & (np.asarray(x)[:, 472+31] == 0)
            eligible = np.flatnonzero(wait & ordinary if self.action_rule == 'wait' else ~wait)
            if not len(eligible): raise ValueError('requested root action unavailable')
            index = int(eligible[0])
        if self.first_action and index is not None:
            result = np.zeros(len(x), np.float32); result[index] = 1; self.action_logp = 0.
        else:
            result = self.base.score(x); self.action_logp = getattr(self.base, 'action_logp', 0.)
        self.first_action = False; return result


def initial(seed, profile='natural', count=8, scorer=None):
    """Execute finite preparations; never assign fictional skills, stock or debt."""
    from prototype.shared_world.social_v55 import SocialWorld
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    if profile not in PROFILES or count < 2:
        raise ValueError('unknown profile or insufficient participants')
    world = SocialWorld.fixture(count=count, seed=seed, practice_source=True)
    origin = deepcopy(world.state); steps = []

    def cmd(actor, verb, **terms):
        receipt = world.command(f'course55.prepare.{len(steps)}', actor, verb, **terms)
        steps.append(dict(at=world.state['now'], actor=actor, action=dict(verb=verb, terms=terms), receipt=deepcopy(receipt)))
        if not receipt['accepted']:
            raise ValueError('controlled preparation rejected: '+str(steps[-1]))
        return receipt['reference']

    def advance(seconds):
        world.advance(seconds); steps.append(dict(advance=seconds))

    def lot(actor, item):
        return next(r['id'] for r in world.observe(actor)['inventory'] if r['item'] == item and r['quantity'])

    a, b = 'actor.0', 'actor.1'
    window = WINDOWS.get(profile); growth = {}
    kind, _, stage = profile.partition('_')
    if kind in ('teaching', 'cooperation'):
        if kind == 'teaching':
            terms = dict(teacher=b, recipe='proc.binder', seconds=1800, fee=2)
        else:
            for item, quantity in (('res.rice', 2), ('res.clean_water', 1)):
                p = cmd(b, 'social_propose', to=a, kind='gift', ttl=60,
                        terms=dict(lot=lot(b, item), quantity=quantity))
                cmd(a, 'social_respond', proposal=p, version=1, decision='accept')
            terms = dict(recipe='compost', seconds=600, initiator_units=1+(seed+1)%3,
                         materials={role: [dict(lot=lot(actor, 'res.rice'), quantity=2),
                                           dict(lot=lot(actor, 'res.clean_water'), quantity=1)]
                                    for role, actor in (('initiator', a), ('recipient', b))})
        # Offers are addressed to the focus person. Accepted fixtures leave
        # that person's actual work consent pending; the peer's readiness is
        # an explicitly logged preparation, never a post-root responder.
        author, recipient = (b, a) if stage == 'offer' else (a, b)
        if kind == 'cooperation' and stage == 'offer':
            terms['materials']['initiator'], terms['materials']['recipient'] = (
                terms['materials']['recipient'], terms['materials']['initiator'])
        p = cmd(author, 'society_propose', to=recipient, kind=kind, terms=terms, ttl=3600)
        if stage != 'offer':
            cmd(recipient, 'society_respond', proposal=p, version=1, decision='accept')
            agreement = world.state['social_v55']['proposals'][p]['agreement']
            if not stage: cmd(a, 'society_work', agreement=agreement)
            cmd(b, 'society_work', agreement=agreement)
    elif profile in ('travel', 'gather', 'organization'):
        cmd(a, 'travel', place='guild' if profile == 'organization' else 'fields')
        if profile != 'travel':
            advance(300)
            if profile == 'gather': cmd(a, 'gather', source='rice_fields', quantity=2)
            else:
                cmd(a, 'organization_join', organization='valley_guild')
                cmd(a, 'organization_contribute', organization='valley_guild', lot=lot(a, 'res.medium_g1'), quantity=1)
    elif profile == 'loan_due':
        p = cmd(b, 'social_propose', to=a, kind='loan', terms=dict(amount=3, duration=3600), ttl=DAY)
        cmd(a, 'social_respond', proposal=p, version=1, decision='accept')
    elif profile == 'service':
        p = cmd(a, 'social_propose', to=b, kind='service',
                terms=dict(recipe='proc.binder', heat='stove', fee=2, duration=7*DAY), ttl=DAY)
        cmd(b, 'social_respond', proposal=p, version=1, decision='accept')
        cmd(b, 'service_work', obligation=world.state['social_v54']['proposals'][p]['obligation'])
    elif profile == 'legacy_growth':
        from prototype.shared_world.open_routes import opportunities, allocations
        from prototype.shared_world.mind_runtime_v55 import current_work
        view = world.observe(a)
        if view['self']['progress'] < 10000:
            cmd(a, 'cultivate', seconds=DAY)
        else:
            route = opportunities(view, world)
            if route['blockers']:
                raise ValueError('controlled growth prerequisites: '+str(route['blockers']))
            inputs = next(allocations(route['medium_lots'], route['material_count']), None)
            if inputs is None: raise ValueError('controlled growth needs held native materials')
            cmd(a, 'start_with_lots', inputs=inputs)
        work = current_work(world.observe(a))
        if not work or work.get('due') is None: raise ValueError('controlled growth missing actual work due')
        window = max(window, work['due']-world.state['now']+1)
        growth = dict(focus_work=deepcopy(work),
                      growth_window_scope='current native work phase; later phases are not assumed complete')
    # Preparations change private facts at T0. Never carry an earlier cached K
    # into the initial checkpoint or use another person's K as policy input.
    for actor in sorted(world.state['actors']): world.observe(actor)
    world.validate()
    runtime = MindRuntime(world, scorer or BootstrapBehavior(seed), player=None)
    # Controlled fixtures isolate the focus body's policy; others are scheduled
    # after this short window, but real participant messages may still wake them.
    if profile != 'natural':
        focus = b if profile == 'service' else a
        for actor in runtime.reviews:
            runtime.reviews[actor] = world.state['now'] if actor == focus else world.state['now']+window+DAY
    return runtime, dict(seed=seed, profile=profile, controlled=profile != 'natural',
                         initial_world=origin, steps=steps, commands=[r for r in steps if 'action' in r],
                         prepared_world_sha256=digest(world.state),
                         window_seconds=window, **growth,
                         focus=b if profile == 'service' else a,
                         scheduling='all actors active' if profile == 'natural' else 'focus actor; others deferred, messages may wake',
                         description='Actual command preparation, including independent controlled consents; never natural behavior')


def _predicate(goal, view):
    from .learning_v55 import net_assets, _debts
    from .goals_v55 import amount
    objective = goal.get('desired_state', {}).get('predicate', goal['objective'])
    if objective == 'resources.money': return net_assets(view)
    if objective == 'agreement.resolve': return -sum(_debts(view).values())
    if objective == 'exploration.discover': return len(view.get('society', {}).get('known_places', []))
    if objective == 'relationships.exchange': return None  # Acceptance count is not an achieved desired state.
    return float(amount(objective, view))


def labels(before, after, goal, receipt, *, horizon, state=None):
    """Fixed pre-action predicate, raw actual deltas, and independent censor masks."""
    from .learning_v55 import net_assets, _debts, utility, goal_progress
    elapsed = after['at']-before['at']
    if before['actor'] != after['actor'] or elapsed < 0:
        raise ValueError('personal outcome identity/time mismatch')
    mature = elapsed >= horizon or not after['self'].get('alive', True)
    start, end = _predicate(goal, before), _predicate(goal, after)
    target = goal['desired_state']['target']
    supported = start is not None and end is not None
    # Already-satisfied goals cannot turn an unrelated wait into a new success.
    completed = bool(supported and start < target <= end)
    failed = receipt.get('accepted') is False or not after['self'].get('alive', True)
    stock = lambda v: sum(r['quantity'] for r in v.get('inventory', []) if r['item'] == 'res.medium_g1')
    continuous = [net_assets(after)-net_assets(before), stock(after)-stock(before),
                  after.get('continuation', {}).get('theory_seconds', 0)-before.get('continuation', {}).get('theory_seconds', 0),
                  after.get('practice', {}).get('progress_seconds', 0)-before.get('practice', {}).get('progress_seconds', 0),
                  after['self'].get('control', 0)-before['self'].get('control', 0),
                  goal_progress(before, after, [goal]),
                  sum(_debts(before).values())-sum(_debts(after).values()), elapsed/DAY]
    return dict(probability=[int(completed), int(failed)],
                probability_mask=[supported and (completed or mature), bool(failed or mature)],
                continuous=continuous, continuous_mask=[bool(mature)]*8,
                returns=float(utility(before, after, [goal], [], state=state)), return_mask=bool(mature),
                censor=dict(horizon_seconds=horizon, elapsed_seconds=elapsed, unfinished=not mature,
                            predicate_supported=supported, before=start, after=end, target=target))


def semantic(value):
    if isinstance(value, dict):
        return {k: semantic(v) for k, v in value.items() if k not in ('profile_ms', 'model_ms', 'timing_ms')}
    if isinstance(value, list): return [semantic(v) for v in value]
    return value


def compact(row):
    trace = row['mind_decision']['trace']
    selected = trace[-1]['options'][trace[-1]['selected']]
    return dict(actor=row['actor'], at=row['at'], action=row['action'], receipt=row.get('receipt'),
                goal_id=row['goal_id'], objective=row['objective'], selected_key=selected['key'],
                operation=selected.get('operation'), request=row['mind_decision']['request'],
                source=row['source'], action_source=selected.get('source', selected.get('domain')),
                audit=trace[-1].get('audit'), candidate_count=len(trace[-1]['options']),
                goal_count=len(trace[0]['options']))


def effective_coverage(groups):
    """Effective supervision, excluding masked targets and unexecuted offers."""
    result = dict(groups=len(groups), returns_observed=0, returns_nonzero=0,
                  probability_observed=[0]*2, probability_positive=[0]*2,
                  continuous_observed=[0]*8, continuous_nonzero=[0]*8,
                  objectives={}, actions={}, accepted_commands=0)
    objectives = Counter(); actions = Counter()
    for group in groups:
        objectives[group['goal']['objective']] += 1
        execution = group['execution']; actions[execution['action']['verb']] += 1
        result['accepted_commands'] += int((execution.get('receipt') or {}).get('accepted') is True)
        for name, count_key in (('probability', 'positive'), ('continuous', 'nonzero')):
            for i, (value, mask) in enumerate(zip(group[name], group[name+'_mask'])):
                result[name+'_observed'][i] += int(bool(mask))
                result[name+'_'+count_key][i] += int(bool(mask) and value != 0)
        result['returns_observed'] += int(group['return_mask'])
        result['returns_nonzero'] += int(group['return_mask'] and group['returns'] != 0)
    result['objectives'] = dict(objectives); result['actions'] = dict(actions)
    return result


def merge_coverage(target, source):
    for key, value in source.items():
        if isinstance(value, list): target[key] = [a+b for a, b in zip(target[key], value)]
        elif isinstance(value, dict):
            for name, count in value.items(): target[key][name] = target[key].get(name, 0)+count
        else: target[key] += value


def outcome_horizon(group, after, fallback):
    """Prefer this person's actual work deadline; unstarted offers have none."""
    before = group['before']; action = group['execution']['action']; terms = action['terms']
    due = (group.get('work_after') or {}).get('due')
    if due is None: due = (before.get('active_work') or {}).get('due')
    society = after.get('society', {})
    references = {terms.get('agreement'), terms.get('proposal'),
                  (group['execution'].get('receipt') or {}).get('reference')}-{None}
    kind = {'learning.skill': 'teaching', 'cooperation.produce': 'cooperation'}.get(group['goal']['objective'])
    # An ordinary wait can later be followed by actual work on a personally
    # known agreement/offer. Its true delayed deadline still censors that root.
    if action['verb'] == 'wait' and kind:
        personal = before.get('society', {})
        references.update(r['id'] for section in ('agreements', 'proposals')
                          for r in personal.get(section, []) if r['kind'] == kind)
    for proposal in society.get('proposals', []):
        if proposal['id'] in references and proposal.get('agreement'):
            references.add(proposal['agreement'])
    deadlines = [g['due'] for g in society.get('agreements', [])
                 if g['id'] in references and g.get('due') is not None]
    if due is not None: deadlines.append(due)
    due = max(deadlines, default=None)
    return (max(1, due-before['at']), due) if due is not None else (fallback, None)


def personal_endviews(runtime):
    """Use a cloned mind to augment visited places without modifying cognition."""
    from .mind_v55 import Mind
    result = {}
    for actor in sorted(runtime.minds):
        context = runtime.context(actor); mind = Mind.load(runtime.minds[actor].dump()); mind.observe(context)
        result[actor] = context['observation']
    return result


def rollout(runtime, *, decisions=96, seconds=DAY, horizon=None, wall_seconds=60.):
    """Bounded actual event execution. Decision/wall caps never silently fill time."""
    from .policy_v55 import goal_features
    if not 1 <= decisions <= 100000 or not 1 <= seconds <= 365*DAY or wall_seconds <= 0:
        raise ValueError('invalid bounded rollout')
    initial_save = runtime.checkpoint(); start = runtime.world.state['now']; end = start+seconds
    event_start = len(runtime.world.state['events'])
    horizon = seconds if horizon is None else horizon
    if not 1 <= horizon <= 365*DAY: raise ValueError('invalid outcome horizon')
    groups = []; rows = []; captured = []; profiles = []; wall = perf_counter(); calls = []

    def collect(context, mind, candidates, x, scores, index):
        captured.append(dict(x=np.asarray(x, np.float32).tolist(), selected=int(index),
                             before=deepcopy(context['observation']), state=mind.dump(),
                             action_logp=float(getattr(runtime.scorer, 'action_logp', 0.)),
                             goal_logp=float(getattr(runtime.scorer, 'goal_logp', 0.))))
    previous = getattr(runtime, 'collect', None); runtime.collect = collect
    stop = 'time_window'
    try:
        while runtime.world.state['now'] < end and len(rows) < decisions:
            if perf_counter()-wall >= wall_seconds: stop = 'wall_budget'; break
            # One decision at a time bounds wall-budget overshoot and rechecks deadlines.
            remaining = end-runtime.world.state['now']; before_at = runtime.world.state['now']
            batch = list(runtime.iter_run(1, remaining)); calls.append([1, remaining])
            for row in batch:
                if 'action' not in row: continue
                cap = captured.pop(0); first = row['mind_decision']['trace'][0]; final = row['mind_decision']['trace'][-1]
                goals = first['options']; gi = next(i for i, g in enumerate(goals) if g['id'] == first['selected_goal'])
                if final['selected'] != cap['selected'] or final['options'][cap['selected']]['action'] != row['action']:
                    raise ValueError('offered/selected/executed candidate mismatch')
                # Feature reconstruction needs the PRE-decision mind, not record()'s result.
                from .mind_v55 import Mind
                gx = goal_features(row['context'], Mind.load(cap['state']), goals)
                group = dict(x=cap['x'], selected=cap['selected'], behavior_logp=cap['action_logp'],
                             goal_x=gx.tolist(), goal_selected=gi, goal_behavior_logp=cap['goal_logp'],
                             before=cap['before'], state=cap['state'], goal=deepcopy(goals[gi]),
                             work_after=deepcopy(row.get('work_after')),
                             execution=compact(row), offered=[dict(key=r['key'], goal_id=r['goal_id'], action=r['action'],
                                                                  operation=r.get('operation'), source=r.get('source', r.get('domain')))
                                                               for r in final['options']],
                             offered_goals=[g['id'] for g in goals])
                groups.append(group); rows.append(compact(row)); profiles.append(row['profile_ms'])
            if runtime.world.state['now'] == before_at and not batch:
                stop = 'boundary_budget' if runtime.last_run.get('boundary_budget_exhausted') else 'no_progress'; break
        if runtime.world.state['now'] < end and len(rows) >= decisions: stop = 'decision_cap'
    finally:
        if previous is None: del runtime.collect
        else: runtime.collect = previous
    # Checkpoint includes these actual observations and is reproduced by replay().
    endviews = personal_endviews(runtime)
    for group in groups:
        view = endviews[group['before']['actor']]
        observed_horizon, due = outcome_horizon(group, view, horizon)
        group.update(labels(group['before'], view, group['goal'], group['execution']['receipt'] or {},
                            horizon=observed_horizon, state=group['state']))
        group['censor']['work_due'] = due
        group['censor']['horizon_source'] = 'actual_work_due' if due is not None else 'declared_window'
        group['endview_sha256'] = digest(view)
    runtime.world.validate(); final_save = runtime.checkpoint()
    return dict(schema='mind-trajectory/0.5.5', initial=initial_save, final=final_save,
                initial_sha256=digest(initial_save), final_sha256=digest(final_save),
                groups=groups, executions=rows, endviews=endviews, calls=calls,
                behavior=dict(source=runtime.scorer.source, identity=runtime.scorer.identity,
                              provenance=getattr(runtime.scorer, 'provenance', {})),
                cap=dict(decisions=decisions, seconds=seconds, wall_seconds=wall_seconds,
                         elapsed_seconds=runtime.world.state['now']-start, stop=stop,
                         horizon_seconds=horizon, passive_tail=False),
                elapsed_seconds=runtime.world.state['now']-start,
                wall_seconds=perf_counter()-wall, profiles=profiles,
                effective_coverage=effective_coverage(groups),
                events=dict(Counter(e['kind'] for e in runtime.world.state['events'][event_start:])),
                trace_sha256=digest(rows))


def root_choices(saved, behavior, *, root_goal=None, goal_index=None):
    """Resolve a ready root on a disposable complete runtime and fresh own K."""
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    from .policy_v55 import choose
    probe = MindRuntime.restore(deepcopy(saved), behavior)
    probe._wake_deliveries()
    actor = min(probe.reviews, key=lambda a: (probe.reviews[a], a))
    now = probe.world.state['now']
    if probe.reviews[actor] > now: raise ValueError('semantic branch requires a decision-ready checkpoint')
    probe.last_review[actor] = now; probe.reviews[actor] = now+60
    context = probe.context(actor); mind = probe.minds[actor]; mind.observe(context)
    context['mind'] = mind.dump()
    goals = [g for g in mind.state['personal_goals'] if g['status'] not in ('abandoned', 'completed')]
    if not goals: goals = list(mind.state['personal_goals'])
    if root_goal is not None:
        matches = [i for i, g in enumerate(goals) if g['objective'] == root_goal]
        if not matches: raise ValueError('requested root goal unavailable: '+root_goal)
        goal_index = matches[0]
    if goal_index is None: raise ValueError('controlled root needs an explicit goal')
    if not 0 <= goal_index < len(goals): raise ValueError('root goal index out of range')
    _, trace = choose(context, mind, RootBehavior(behavior, goal_index, 0),
                      new_interactions=probe.new_interactions)
    return dict(actor=actor, goal=deepcopy(goals[goal_index]), goal_index=goal_index,
                candidates=deepcopy(trace[-1]['options']))


def collect_branch(saved, behavior, *, goal_index=None, action_index=None, action_rule=None,
                   root_goal=None, root_verb=None, root_action=None, **budgets):
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    resolved = None
    if root_goal is not None or root_verb is not None or root_action is not None:
        resolved = root_choices(saved, behavior, root_goal=root_goal, goal_index=goal_index)
        goal_index = resolved['goal_index']; candidates = resolved['candidates']
        if root_action is not None or root_verb is not None:
            verb = 'society_respond' if root_verb == 'accept' else root_verb
            matches = [i for i, r in enumerate(candidates)
                       if (r['action'] == root_action if root_action is not None else
                           r['action']['verb'] == verb and not r.get('operation')
                           and (verb != 'society_respond' or r['action']['terms'].get('decision') == 'accept'))]
            if not matches: raise ValueError('requested actual root action unavailable')
            action_index = matches[0]; action_rule = None
    scorer = RootBehavior(behavior, goal_index, action_index, action_rule)
    runtime = MindRuntime.restore(deepcopy(saved), scorer)
    if runtime.checkpoint() != saved: raise AssertionError('checkpoint clone mismatch')
    trajectory = rollout(runtime, **budgets)
    intervention = any(v is not None for v in (goal_index, action_index, action_rule))
    trajectory['branch'] = dict(restored_sha256=digest(saved), goal_index=goal_index,
                                action_index=action_index, action_rule=action_rule,
                                controlled_intervention=intervention,
                                stratum='controlled_intervention' if intervention else 'natural',
                                root_goal=root_goal, root_verb=root_verb, root_action=root_action,
                                continuation='independent exploratory Teacher; no scripted responses after root')
    if resolved and trajectory['groups']:
        root = trajectory['groups'][0]
        if root['goal']['id'] != resolved['goal']['id'] or (action_index is not None and root['selected'] != action_index):
            raise AssertionError('semantic root resolution differs from actual execution')
    return trajectory


def collect_pair(saved, behavior, *, root_goal, root_verb, **budgets):
    """Same checkpoint, goal and offered plans; deterministic wait vs actual act."""
    result = [collect_branch(saved, behavior, root_goal=root_goal, root_verb=verb, **budgets)
              for verb in ('wait', root_verb)]
    left, right = [t['groups'][0] for t in result]
    if (left['goal'] != right['goal'] or left['offered'] != right['offered']
            or left['x'] != right['x'] or left['goal_x'] != right['goal_x']):
        raise AssertionError('paired roots differ beyond declared intervention')
    pair_id = digest(dict(checkpoint=digest(saved), goal=left['goal']['id'], verb=root_verb))
    for trajectory in result: trajectory['branch']['pair_id'] = pair_id
    return result


def replay(trajectory):
    """Reexecute the event runtime, checking every offered input and actual receipt."""
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    groups = trajectory['groups']
    class Recorded:
        source = trajectory['behavior']['source']; identity = trajectory['behavior']['identity']
        cursor = 0
        def begin_decision(self, actor, cursor):
            group = groups[self.cursor]
            if actor != group['before']['actor'] or cursor != group['state']['random_cursor']:
                raise AssertionError('personal sampling cursor replay')
        def score_goals(self, x):
            group = groups[self.cursor]
            if array_sha(x) != array_sha(group['goal_x']): raise AssertionError('goal input replay')
            y = np.zeros(len(x), np.float32); y[group['goal_selected']] = 1; return y
        def score(self, x):
            group = groups[self.cursor]
            if array_sha(x) != array_sha(group['x']): raise AssertionError('candidate input replay')
            y = np.zeros(len(x), np.float32); y[group['selected']] = 1; self.cursor += 1; return y
    scorer = Recorded(); runtime = MindRuntime.restore(trajectory['initial'], scorer); rows = []
    if runtime.checkpoint() != trajectory['initial']: raise AssertionError('initial restore differs')
    def check_person(context, mind, candidates, x, scores, selected):
        group = groups[scorer.cursor-1]
        if context['observation'] != group['before'] or mind.dump() != group['state'] or selected != group['selected']:
            raise AssertionError('personal input/state replay')
    runtime.collect = check_person
    for turns, seconds in trajectory['calls']:
        for row in runtime.iter_run(turns, seconds):
            if 'action' not in row: continue
            group = groups[len(rows)]
            goals = row['mind_decision']['trace'][0]
            goal = next(g for g in goals['options'] if g['id'] == goals['selected_goal'])
            if goal != group['goal'] or row.get('work_after') != group.get('work_after'):
                raise AssertionError('actual goal/work replay')
            rows.append(compact(row))
    endviews = personal_endviews(runtime); runtime.world.validate()
    if (scorer.cursor != len(groups) or rows != trajectory['executions'] or endviews != trajectory['endviews']
            or runtime.checkpoint() != trajectory['final']):
        raise AssertionError('v55 command/endview/checkpoint replay differs')
    for group in groups:
        view = endviews[group['before']['actor']]
        horizon, due = outcome_horizon(group, view, trajectory['cap']['horizon_seconds'])
        expected = labels(group['before'], view, group['goal'], group['execution']['receipt'] or {},
                          horizon=horizon, state=group['state'])
        expected['censor'].update(work_due=due, horizon_source='actual_work_due' if due is not None else 'declared_window')
        if any(group[key] != value for key, value in expected.items()) or digest(view) != group['endview_sha256']:
            raise AssertionError('actual outcome label replay differs')
    return dict(exact=True, checkpoint_restore=True, trace_sha256=digest(rows),
                initial_sha256=digest(trajectory['initial']), final_sha256=digest(runtime.checkpoint()))


def pack(groups):
    if not groups: raise ValueError('empty actual course')
    x = np.concatenate([np.asarray(g['x'], np.float32) for g in groups])
    gx = np.concatenate([np.asarray(g['goal_x'], np.float32) for g in groups])
    offsets = np.cumsum([0]+[len(g['x']) for g in groups], dtype=np.int64)
    go = np.cumsum([0]+[len(g['goal_x']) for g in groups], dtype=np.int64)
    selected = np.asarray([g['selected'] for g in groups], np.int64)
    absolute = offsets[:-1]+selected
    data = dict(x=x, offsets=offsets, selected=selected, goal_x=gx, goal_offsets=go,
                goal_selected=np.asarray([g['goal_selected'] for g in groups], np.int64))
    for name, width in (('probability', 2), ('continuous', 8)):
        data[name] = np.zeros((len(x), width), np.float32)
        data[name+'_mask'] = np.zeros((len(x), width), bool)
        data[name][absolute] = np.asarray([g[name] for g in groups], np.float32)
        data[name+'_mask'][absolute] = np.asarray([g[name+'_mask'] for g in groups], bool)
    for prefix in ('', 'goal_'):
        data[prefix+'returns'] = np.asarray([g['returns'] for g in groups], np.float32)
        data[prefix+'return_mask'] = np.asarray([g['return_mask'] for g in groups], bool)
        data[prefix+'behavior_logp'] = np.asarray([g[prefix+'behavior_logp'] for g in groups], np.float32)
    return data


def branch_roots(saved, behavior, profile, branches):
    """Natural worlds stay unforced; controlled comparisons keep one goal."""
    if profile == 'natural': return [{}], None
    objective = PURPOSES[profile]
    try:
        root = root_choices(saved, behavior, root_goal=objective)
    except ValueError as error:
        if not str(error).startswith('requested root goal unavailable'): raise
        return [{}], str(error)
    candidates = root['candidates']
    waits = [r for r in candidates if r['action']['verb'] == 'wait' and not r.get('operation')]
    acts = [r for r in candidates if r['action']['verb'] not in ('wait', 'inquire', 'inform')]
    preferred = ('society_work' if profile.endswith('_accepted') else
                 'society_respond' if profile.endswith('_offer') else
                 {'teaching': 'society_exit', 'cooperation': 'society_exit',
                  'travel': 'cancel', 'gather': 'cancel', 'organization': 'organization_leave',
                  'legacy_growth': 'cancel', 'loan_due': 'repay', 'service': 'cancel_service'}[profile])
    acts = [r for r in acts if r['action']['verb'] == preferred
            and (preferred != 'society_respond' or r['action']['terms'].get('decision') == 'accept')]
    if not waits or not acts: return [{}], 'no appropriate same-goal actual nonwait candidate'
    forced_budget = branches-1 if branches >= 3 else branches
    chosen = ([waits[0]]+acts)[:forced_budget] if branches > 1 else acts[:1]
    plans = [dict(root_goal=objective, root_action=deepcopy(r['action'])) for r in chosen]
    if branches >= 3: plans.insert(0, {})
    return plans, None


def prepare(output, *, train_seeds=SEEDS['train'], dev_seeds=SEEDS['dev'], decisions=96,
            seconds=30*DAY, count=8, branches=2, profiles=PROFILES, wall_seconds=60.,
            behavior_manifest=None):
    """Freeze final bindings first, then collect CPU train/dev actual branch groups."""
    from . import model_v55 as model
    from .train_v55 import validate_arrays
    splits = dict(train=tuple(train_seeds), dev=tuple(dev_seeds)); check_splits(splits)
    if not 1 <= branches <= 4 or not profiles or len(set(profiles)) != len(profiles) or any(p not in PROFILES for p in profiles):
        raise ValueError('finite unique profiles and 1..4 actual branches required')
    if count < 2 or count > 32: raise ValueError('course population must be 2..32')
    neural = model.Scorer(behavior_manifest) if behavior_manifest is not None else None
    behavior_info = (NeuralBehavior(behavior_manifest, 0, scorer=neural).provenance
                     if neural is not None else BootstrapBehavior(0).provenance)
    sources = model.bindings()  # Missing arriving sources prevent collection.
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    freeze = dict(schema='mind-source-freeze/0.5.5', sources=sources,
                  feature_sha256=model.feature_sha(), producer_sha256=sha(__file__),
                  behavior=behavior_info,
                  splits={k: list(v) for k, v in splits.items()}, blind_seeds=list(BLIND_SEEDS))
    write_json(root/'source-freeze.json', freeze)
    summaries = {}
    for split, seeds in splits.items():
        groups = []; trajectories = {}; coverage = []; natural = Counter(); controlled = Counter()
        effective = {name: effective_coverage([]) for name in ('natural', 'controlled')}
        for seed in seeds:
            for profile in profiles:
                behavior = (NeuralBehavior(behavior_manifest, seed, scorer=neural)
                            if neural is not None else BootstrapBehavior(seed))
                runtime, preparation = initial(seed, profile, count, scorer=behavior)
                saved = runtime.checkpoint(); window = min(seconds, preparation['window_seconds'] or seconds)
                roots, unavailable = branch_roots(saved, behavior, profile, branches)
                paired_input = None
                for branch, intervention in enumerate(roots):
                    trajectory = collect_branch(saved, behavior, **intervention,
                                                decisions=decisions, seconds=window, horizon=window-1 if window > 1 else 1,
                                                wall_seconds=wall_seconds)
                    if intervention and trajectory['groups']:
                        g = trajectory['groups'][0]
                        inputs = digest(dict(x=g['x'], goal_x=g['goal_x'], offered=g['offered'], goal=g['goal']))
                        if paired_input is not None and paired_input != inputs: raise AssertionError('paired root inputs differ')
                        paired_input = inputs
                        trajectory['branch']['pair_id'] = digest(dict(checkpoint=digest(saved), inputs=inputs))
                    if preparation['controlled'] and not trajectory['branch']['controlled_intervention']:
                        trajectory['branch']['stratum'] = 'controlled_preparation'
                    trajectory['branch']['pair_unavailable'] = unavailable
                    trajectory['preparation'] = preparation
                    trajectory['replay'] = replay(trajectory)
                    stratum = 'controlled' if preparation['controlled'] or trajectory['branch']['controlled_intervention'] else 'natural'
                    merge_coverage(effective[stratum], trajectory['effective_coverage'])
                    name = f'{split}-{seed}-{profile}-branch{branch}.json.gz'
                    # Context/504D matrices live in NPZ; traces retain their hashes and
                    # selected labels. Replay can reattach matrices using group extents.
                    start = len(groups)
                    numeric = ('x', 'selected', 'behavior_logp', 'goal_x', 'goal_selected', 'goal_behavior_logp',
                               'probability', 'probability_mask', 'continuous', 'continuous_mask', 'returns', 'return_mask')
                    groups.extend({k: np.asarray(g[k], np.float32) if k in ('x', 'goal_x') else g[k]
                                   for k in numeric} for g in trajectory['groups'])
                    trajectory['array_extent'] = [start, len(groups)]
                    for g in trajectory['groups']:
                        g['x_sha256'] = array_sha(g.pop('x')); g['goal_x_sha256'] = array_sha(g.pop('goal_x'))
                        # Dense candidate data remain in groups for packing below.
                    coverage.append(dict(seed=seed, profile=profile, branch=branch, cap=trajectory['cap'],
                                         groups=len(trajectory['groups']), replay=trajectory['replay'],
                                         intervention=trajectory['branch'], effective_coverage=trajectory['effective_coverage']))
                    (controlled if stratum == 'controlled' else natural).update(trajectory['events'])
                    write_gzip(root/name, trajectory); trajectories[name] = sha(root/name)
                    print(json.dumps(dict(split=split, seed=seed, profile=profile, branch=branch,
                                          groups=len(trajectory['groups']), cap=trajectory['cap'],
                                          effective_coverage=trajectory['effective_coverage'])), flush=True)
        data = pack(groups); validate_arrays(data)
        np.savez_compressed(root/f'{split}.npz', **data)
        meta = dict(schema='mind-dataset/0.5.5', feature_sha256=model.feature_sha(), sources=sources,
                    npz_sha256=sha(root/f'{split}.npz'), probability_names=list(model.PROBABILITY_NAMES),
                    continuous_names=list(model.CONTINUOUS_NAMES), continuous_scales=list(model.CONTINUOUS_SCALES),
                    provenance=dict(description='Actual restored runtime branches; selected factual outcomes only. '
                                                'Controlled consents/work preparations separate from natural behavior; finite endpoint utility, censored cutoffs.',
                                    trajectories=trajectories, source_freeze_sha256=sha(root/'source-freeze.json'),
                                    producer_sha256=sha(__file__), worlds=list(seeds), coverage=coverage,
                                    behavior=behavior_info, effective_coverage=effective,
                                    natural_occurrences=dict(natural), controlled_occurrences=dict(controlled)))
        write_json(root/f'{split}.json', meta)
        summaries[split] = dict(groups=len(groups), trajectories=len(trajectories), worlds=list(seeds),
                                effective_coverage=effective,
                                natural_occurrences=dict(natural), controlled_occurrences=dict(controlled))
    if model.bindings() != sources or sha(__file__) != freeze['producer_sha256']:
        raise ValueError('sources changed during collection; dataset not finalized')
    if neural is not None and (sha(behavior_info['manifest']) != behavior_info['manifest_sha256']
            or sha(Path(behavior_info['manifest']).parent/neural.metadata['checkpoint']) != behavior_info['checkpoint_sha256']):
        raise ValueError('neural behavior artifact changed during collection')
    result = dict(schema='mind-course/0.5.5', splits=summaries, sources=sources, caps=dict(decisions=decisions,
                  seconds=seconds, branches=branches, wall_seconds=wall_seconds), blind_seeds=list(BLIND_SEEDS),
                  behavior=behavior_info)
    write_json(root/'manifest.json', result); return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    build = sub.add_parser('prepare'); build.add_argument('--output', required=True)
    build.add_argument('--train-seeds', type=int, nargs='+', default=SEEDS['train'])
    build.add_argument('--dev-seeds', type=int, nargs='+', default=SEEDS['dev'])
    build.add_argument('--decisions', type=int, default=96); build.add_argument('--seconds', type=int, default=30*DAY)
    build.add_argument('--count', type=int, default=8); build.add_argument('--branches', type=int, default=2)
    build.add_argument('--profiles', nargs='+', choices=PROFILES, default=PROFILES)
    build.add_argument('--wall-seconds', type=float, default=60.)
    build.add_argument('--behavior-manifest', help='Actual v55 neural Scorer manifest for fresh sampled neural courses')
    verify = sub.add_parser('verify'); verify.add_argument('--dataset', required=True)
    args = vars(p.parse_args(argv)); command = args.pop('command')
    if command == 'prepare': print(json.dumps(prepare(**args), ensure_ascii=False))
    else:
        from .train_v55 import load_dataset
        data, meta, _ = load_dataset(args['dataset'])
        root = Path(args['dataset']).parent
        for name in meta['provenance']['trajectories']:
            trajectory = read_gzip(root/name); start, end = trajectory['array_extent']
            for i, group in zip(range(start, end), trajectory['groups']):
                group['x'] = data['x'][data['offsets'][i]:data['offsets'][i+1]].tolist()
                group['goal_x'] = data['goal_x'][data['goal_offsets'][i]:data['goal_offsets'][i+1]].tolist()
                if array_sha(group['x']) != group['x_sha256'] or array_sha(group['goal_x']) != group['goal_x_sha256']:
                    raise ValueError('trajectory matrix binding')
            replay(trajectory)
        print('Actual trajectory, trainer dataset contract and exact replay verified')


if __name__ == '__main__': main()
