"""Collect native alternatives and autonomous sequences, then compare three joint-training arms."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy import joint_training_v64 as learning
from prototype.npc_policy.mind_v5 import digest
from .. import cultivation_runtime_v64_joint as runtime
from . import train_bound_values_v64 as tradeoffs
from .train_interaction_outcomes_v64 import scenes, settlement


HORIZON = 900
MODES = ('frozen', 'last', 'full')
TERMS = {'to', 'teacher', 'guard', 'request', 'case', 'agreement', 'charter', 'post',
         'slot', 'care', 'order', 'lot', 'proposal', 'source', 'station', 'place', 'destination'}


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')


def save_corpus(path, sequences):
    with gzip.open(path, 'wt', encoding='utf-8') as stream:
        for sequence, records in sequences:
            entries = []
            for (step, labels), prior in zip(sequence, records, strict=True):
                encoded = {key: dict(shape=list(tensor.shape), values=tensor.tolist())
                           for key, tensor in step.observation.items()}
                entries.append(dict(prior, labels=labels, tensor_input=dict(
                    actor=step.actor, at=step.at, observation=encoded, candidates=step.candidates.tolist(),
                    factors=step.factors.tolist(), goal_indices=step.goal_indices.tolist())))
            stream.write(json.dumps(entries, ensure_ascii=False)+'\n')


def load_corpus(path):
    sequences = []
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        for line in stream:
            steps, records = [], []
            for entry in json.loads(line):
                raw = entry.pop('tensor_input')
                observation = {key: torch.tensor(item['values'], dtype=torch.float32).reshape(item['shape'])
                               for key, item in raw['observation'].items()}
                step = learning.DecisionStep(raw['actor'], raw['at'], observation,
                                             torch.tensor(raw['candidates']), torch.tensor(raw['factors']),
                                             torch.tensor(raw['goal_indices'], dtype=torch.long))
                steps.append((step, entry.pop('labels')))
                records.append(entry)
            sequences.append((steps, records))
    return sequences


def with_labels(step, rows, *, choice=None, **labels):
    if choice is not None:
        action = rows[choice]['action']
        subject = {k: v for k, v in action['terms'].items() if k in TERMS}
        same_verb = [row['action']['verb'] == action['verb'] for row in rows]
        same_object = [matches and {k: v for k, v in row['action']['terms'].items() if k in TERMS} == subject
                       for matches, row in zip(same_verb, rows)]
        labels.update(goal=int(step.goal_indices[choice]), preferred=choice,
                      groups=[same_verb, same_object, [row['action'] == action for row in rows]])
    return step, labels


def view_menu(world, actor, scorer, injected=(), profile=None):
    engine = runtime.MindRuntime(world, scorer)
    mind = engine.minds[actor]
    if profile is not None:
        mind.state['values'].update(profile)
    context = engine.context(actor)
    mind.observe(context)
    view = context['observation']
    rows, _ = runtime.options(context, mind, new_interactions=True)
    by_action = {digest(r['action']): r for r in rows}
    for row in injected:
        by_action.setdefault(digest(row['action']), row)
    wait = dict(verb='wait', terms=dict(seconds=300))
    by_action.setdefault(digest(wait), dict(action=wait, target='self'))
    rows = list(by_action.values())
    goals = mind.state['personal_goals']
    step = learning.prepare_step(view, mind, engine.brains[actor], goals, rows, scorer.device)
    return step, rows, view, goals


def factual(scorer, seed, *, retain=False):
    sequences = []
    for phase, world, actor, options, verbs in scenes(seed):
        view = world.observe(actor)
        alternatives = [r for r in options(view) if r['action']['verb'] in verbs]
        step, rows, view, goals = view_menu(world, actor, scorer, alternatives)
        observed = {digest(row['action']) for row in alternatives}
        accepted, settled, branches = [None]*len(rows), [None]*len(rows), []
        for index, row in enumerate(rows):
            action = row['action']
            if digest(action) not in observed and action != dict(verb='wait', terms=dict(seconds=300)):
                continue
            branch = runtime.SocialWorld(deepcopy(world.state), world.native)
            cut = branch.state['sequence']
            is_wait = action['verb'] == 'wait'
            receipt = None if is_wait else branch.command('joint.complete', actor, action['verb'], **action['terms'])
            window = HORIZON
            branch.advance(window)
            own_events = [e for e in branch.state['events'][cut:] if settlement(e, actor)]
            accepted[index] = None if receipt is None else receipt['accepted']
            settled[index] = bool(own_events)
            branches.append(dict(index=index, receipt=receipt, settlement=own_events, horizon=window,
                                 continuation='world_clock_only'))
        natural_completion = next((float(bool(b['settlement'])) for b in branches
                                   if rows[b['index']]['action']['verb'] == 'wait'), None)
        labels = dict(accepted=accepted, settled=settled)
        if retain and phase in ('lesson-completion', 'care-continue'):
            labels['continuation'] = natural_completion
        sequences.append(([with_labels(step, rows, **labels)],
                          [record(seed, phase, world, rows, view, goals, branches=branches)]))
    return sequences


def value_pairs(scorer, seed):
    sequences = []
    for domain, setup in (('teaching', tradeoffs.teaching_pair), ('water', tradeoffs.water_pair)):
        world, actor, actions, facts = setup(seed)
        for profile in tradeoffs.PROFILES[domain]:
            branch = runtime.SocialWorld(deepcopy(world.state), world.native)
            step, rows, view, goals = view_menu(branch, actor, scorer, profile=profile)
            action = actions[int(tradeoffs.preference(domain, profile, facts) < 0)]
            preferred = next(i for i, row in enumerate(rows) if row['action'] == action)
            sequences.append(([with_labels(step, rows, choice=preferred)],
                              [record(seed, domain, branch, rows, view, goals, profile=profile,
                                      comparison=actions, measured=facts,
                                      preference_source='designer_utility_over_native_branches')]))
    return sequences


def record(seed, phase, world, rows, view, goals, **fields):
    return dict(seed=seed, phase=phase, snapshot=digest(world.state), observation=view,
                candidates=rows, goals=goals, **fields)


def autonomous(scorer, seed, turns, *, execution=runtime, imitation=True):
    engine = execution.MindRuntime(execution.SocialWorld.fixture(count=4, seed=seed), scorer)
    engine.capture_experience = True
    by_actor = defaultdict(list)
    for row in engine.iter_run(turns, 1800):
        if 'mind_decision' not in row:
            continue
        stage = next(s for s in row['mind_decision']['trace'] if s['stage'] == 'joint_policy')
        actor, at = row['actor'], row['at']
        obs = {key: torch.tensor(values, dtype=torch.float32) for key, values in stage['observation'].items()}
        for key in ('entities', 'goals', 'plans'):
            if obs[key].ndim == 1 and obs[key].numel() == 0:
                from prototype.npc_policy.brain_features_v56 import TOKEN_WIDTH
                obs[key] = obs[key].reshape(0, TOKEN_WIDTH)
        step = learning.DecisionStep(actor, at, obs, torch.tensor(stage['encoded_candidates']),
                                     torch.tensor(stage['factors']), torch.tensor(stage['goal_indices']))
        candidate = stage['candidates']
        index = stage['selected_index']
        labels = [None]*len(candidate)
        receipt = row.get('receipt')
        labels[index] = receipt['accepted'] if receipt else None
        # Preserve demonstrated actions as replay, never treat a rejected command as a preference.
        chosen = index if imitation and receipt and receipt['accepted'] else None
        observed = dict(seed=seed, phase='autonomous_replay', actor=actor, at=at,
                        observation=row['context']['observation'], candidates=candidate, goals=stage['goals'],
                        selected=row['action'], receipt=receipt, events=row['world_events'],
                        next_review=engine.reviews.get(actor))
        reward = float(any(settlement(event, actor) for event in row['world_events']))
        by_actor[actor].append((with_labels(step, candidate, choice=chosen, accepted=labels,
                                            observed_reward=reward), observed))
    return [(list(steps), list(records)) for sequence in by_actor.values()
            for steps, records in [zip(*sequence)]]


def collect(scorer, seeds, turns, *, retain=False):
    data = []
    for seed in seeds:
        data.extend(factual(scorer, seed, retain=retain))
        data.extend(value_pairs(scorer, seed))
        data.extend(autonomous(scorer, seed, turns))
        print(f'collected {seed}: {len(data)} sequences', flush=True)
    return data


def batch_loss(model, sample, *, reference=None):
    sequence, _ = sample
    outputs = model([step for step, _ in sequence])
    values = defaultdict(list)
    for i, (prediction, (step, labels)) in enumerate(zip(outputs, sequence)):
        labels = dict(labels)
        reward = labels.pop('observed_reward', None)
        if reward is not None and i+1 < len(sequence):
            delay = max(1, sequence[i+1][0].at-step.at)
            labels['continuation'] = reward + (.95 ** (delay/300)) * outputs[i+1]['continuation'].detach().item()
        for name, loss in learning.supervised_losses(prediction, **labels).items():
            values[name].append(loss)
        if reference is not None:
            prior = reference[i]['choice'].softmax(0)
            current = prediction['choice'].log_softmax(0)
            values['retention'].append(torch.nn.functional.kl_div(current, prior, reduction='sum'))
    weights = dict(receipt=1., settlement=1., choice=1., goal=.3, verb=.2, object=.2, terms=.2,
                   continuation=.3, retention=4.)
    return {name: torch.stack(losses).mean()*weights[name] for name, losses in values.items()}


@torch.no_grad()
def evaluate(model, data):
    totals, counts = Counter(), Counter()
    for sample in data:
        for key, loss in batch_loss(model, sample).items():
            totals[key] += float(loss)
            counts[key] += 1
    return {name: totals[name]/counts[name] for name in sorted(counts)}


def train(scorer, train_data, dev, updates, mode, *, retain=False):
    torch.manual_seed(6451)
    model = learning.JointTrainingModel(scorer, mode)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001)
    generator = torch.Generator().manual_seed(6453)
    gradient = Counter()
    priors = {}
    groups = defaultdict(list)
    if retain:
        with torch.no_grad():
            for i, (sequence, records) in enumerate(train_data):
                if records[0]['phase'] == 'autonomous_replay':
                    priors[i] = scorer.joint_model([step for step, _ in sequence])
                    groups['replay'].append(i)
                elif 'preference_source' in records[0]:
                    groups['preferences'].append(i)
                else:
                    groups['outcomes'].append(i)
    for _ in range(updates):
        optimizer.zero_grad()
        if retain:
            ids = [group[int(torch.randint(len(group), (), generator=generator))]
                   for name, count in (('replay', 2), ('preferences', 1), ('outcomes', 2))
                   if (group := groups[name]) for _ in range(count)]
        else:
            ids = torch.randint(len(train_data), (4,), generator=generator).tolist()
        losses = [sum(batch_loss(model, train_data[i], reference=priors.get(i)).values())
                  for i in ids]
        torch.stack(losses).mean().backward()
        for key, parameter in model.named_parameters():
            if parameter.grad is not None and parameter.grad.abs().max().item() > 0:
                gradient[key.split('.')[0] + ('.'+key.split('.')[1] if key.startswith('backbone.') else '')] += 1
        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.)
        optimizer.step()
    stats = evaluate(model, dev)
    return model, dict(development=stats, loss=sum(stats.values()), gradients=dict(gradient))


def open_trial(scorer, seeds, turns, *, execution=runtime):
    result = []
    for seed in seeds:
        world = execution.SocialWorld.fixture(count=4, seed=seed)
        driver = execution.MindRuntime(world, scorer)
        begin = world.state['now']
        cut = world.state['sequence']
        moves = Counter()
        chosen, rejects, waits = 0, 0, 0
        for row in driver.iter_run(turns, 1800):
            if 'action' in row:
                chosen += 1
                moves[row['action']['verb']] += 1
                receipt = row.get('receipt')
                rejects += int(receipt is not None and not receipt['accepted'])
                waits += int(row['action']['verb'] == 'wait')
        elapsed = world.state['now'] - begin
        result.append(dict(seed=seed, simulated_seconds=elapsed, full_horizon=elapsed >= 1800,
                           decisions=chosen, rejected=rejects, waits=waits, actions=dict(moves),
                           events=dict(Counter(e['kind'] for e in world.state['events'][cut:]))))
    return result


def run(args):
    torch.set_num_threads(1)
    scorer = runtime.load(args.model, args.parent_weights, bound_weights=args.bound_weights)
    args.output.mkdir(parents=True, exist_ok=False)
    split = dict(train=args.train_seeds, development=args.dev_seeds, heldout=args.heldout_seeds)
    all_seeds = sum(split.values(), [])
    if len(set(all_seeds)) != len(all_seeds):
        raise ValueError('split seeds must be disjoint')
    data = {}
    for name, seeds in split.items():
        filename = f'{name}.jsonl.gz'
        if args.corpus is None:
            sequences = collect(scorer, seeds, args.rollout_turns, retain=args.retain)
        else:
            provenance_path = args.corpus/'corpus.json'
            provenance = json.loads(provenance_path.read_text(encoding='utf-8'))
            if (provenance['split'] != split or provenance['driver'] != runtime.binding()['sha256']
                    or provenance['parent'] != scorer.joint_parent or provenance['retain'] != args.retain
                    or provenance['data'][name] != sha(args.corpus/filename)):
                raise ValueError('saved joint training corpus binding mismatch')
            sequences = load_corpus(args.corpus/filename)
        save_corpus(args.output/filename, sequences)
        data[name] = sequences
    write(args.output/'corpus.json', dict(parent=scorer.joint_parent, driver=runtime.binding()['sha256'],
          split=split, retain=args.retain, data={name: sha(args.output/f'{name}.jsonl.gz') for name in data}))
    trained = {}
    for mode in MODES:
        model, stats = train(scorer, data['train'], data['development'], args.updates, mode, retain=args.retain)
        target = args.output/mode
        target.mkdir()
        filename = target/'weights.pt'
        torch.save(model.state_dict(), filename)
        metadata = dict(schema=runtime.SCHEMA,
                        identity=dict(parent=scorer.joint_parent, driver=runtime.binding()['sha256'],
                                      weights=sha(filename)), mode=mode, updates=args.updates, split=split,
                        retention_replay=args.retain,
                        data={name: sha(args.output/f'{name}.jsonl.gz') for name in split})
        write(target/'manifest.json', metadata)
        trained[mode] = stats
        print(mode, stats, flush=True)
    best = min(trained, key=lambda mode: trained[mode]['loss'])
    selected = runtime.load(args.model, args.parent_weights, bound_weights=args.bound_weights,
                            joint_weights=args.output/best/'manifest.json')
    write(args.output/'report.json', dict(best=best, modes=trained,
          heldout=evaluate(selected.joint_model, data['heldout']),
          sequences={name: len(rows) for name, rows in data.items()},
          decision_steps={name: sum(len(sequence) for sequence, _ in rows) for name, rows in data.items()},
          open_world=dict(baseline=open_trial(scorer, args.heldout_seeds, args.rollout_turns),
                          trained=open_trial(selected, args.heldout_seeds, args.rollout_turns))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'parent-weights', 'bound-weights', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--train-seeds', type=int, nargs='+', default=[101, 102, 103])
    parser.add_argument('--dev-seeds', type=int, nargs='+', default=[111])
    parser.add_argument('--heldout-seeds', type=int, nargs='+', default=[121, 122])
    parser.add_argument('--updates', type=int, default=48)
    parser.add_argument('--rollout-turns', type=int, default=20)
    parser.add_argument('--retain', action='store_true', help='distill replay rankings and train current work continuation')
    parser.add_argument('--corpus', type=Path, help='reuse a source-bound joint training corpus')
    args = parser.parse_args()
    if min(args.updates, args.rollout_turns) < 1:
        parser.error('updates and rollout turns must be positive')
    run(args)


if __name__ == '__main__':
    main()
