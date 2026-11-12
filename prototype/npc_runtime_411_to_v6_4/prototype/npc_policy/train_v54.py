"""Inherited DirectML bootstrap, then fresh on-policy REINFORCE/value learning.

Never installs dependencies, substitutes a CPU training device, selects on blind
worlds, replaces a default, or starts without an explicit frozen source file.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch

from . import course_v54 as course
from .model_v54 import inherit, bindings, WIDTH, OUTCOMES, PARENT
from .model_v52 import sha
from .policy_v54 import FEATURE_SHA
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW


def masked_mse(prediction, target, observed):
    weight = observed.to(dtype=prediction.dtype)
    return (((prediction-target)**2)*weight).sum()/weight.sum().clamp_min(1)


def on_policy_loss(logits, values, valid, selected, returns, *, entropy_weight=.01, value_weight=.5, temperature=1.):
    """Ragged REINFORCE; the state baseline cannot depend on sampled action."""
    mask = valid.to(dtype=logits.dtype)
    logp = torch.log_softmax(logits/temperature + (1-mask)*-1e9, dim=-1)
    probabilities = logp.exp()*mask
    baseline = (values*mask).sum(-1)/mask.sum(-1).clamp_min(1)
    # DirectML's gather backward rejects partial scatter dimensions. A dense
    # selection mask has the same derivative and uses supported tensor ops.
    indices = torch.arange(logits.shape[-1], device=logits.device)
    chosen_mask = (indices[None, :] == selected[:, None]).to(logits.dtype)
    chosen = (logp*chosen_mask).sum(-1)
    advantage = returns-baseline.detach()
    policy = -(chosen*advantage.detach()).mean()
    value = ((baseline-returns.detach())**2).mean()
    entropy = -(probabilities*logp).sum(-1).mean()
    loss = policy + value_weight*value - entropy_weight*entropy
    return loss, dict(policy_loss=float(policy.detach().cpu()), value_loss=float(value.detach().cpu()),
                      entropy=float(entropy.detach().cpu()), advantage=float(advantage.detach().mean().cpu()))


def preference_loss(logits, preference, valid):
    mask = valid.to(dtype=logits.dtype)
    return -(preference*torch.log_softmax(logits+(1-mask)*-1e9, dim=-1)).sum(-1).mean()


class NeuralBehavior:
    """Sample exactly softmax(current neural logits); no teacher in stage two."""
    source = 'ON_POLICY_NEURAL_V54'

    def __init__(self, model, device, seed, temperature=1.):
        self.model, self.device, self.temperature = model, device, temperature
        self.rng = np.random.default_rng(seed)
        self.identity = f'on-policy-v54:{seed}'

    def score(self, x):
        with torch.no_grad():
            scores, values, _ = self.model.parts(torch.from_numpy(np.asarray(x, np.float32)).to(self.device))
        self.logits = scores.detach().cpu().numpy()
        self.probabilities = course.softmax(self.logits, self.temperature)
        index = int(self.rng.choice(len(x), p=self.probabilities))
        choice = np.zeros(len(x), np.float32);choice[index] = 1.
        return choice


def _tensors(device, *arrays):
    return tuple(torch.from_numpy(np.asarray(a)).to(device) for a in arrays)


def _rehearsal(old, ids):
    from .course_v53 import batch
    old_x, _, valid, _, _, _ = batch(old, ids)
    x = np.zeros((*old_x.shape[:2], WIDTH), np.float32)
    x[:, :, :280] = old_x
    x[:, :, 344] = valid.astype(np.float32)
    return x, valid


def _old_targets(parent, x, valid):
    with torch.no_grad():scores = parent(torch.from_numpy(x[:, :, :280])).numpy()
    scores = np.where(valid, scores, -1e9)
    p = np.exp(scores-scores.max(-1, keepdims=True))*valid
    return (p/p.sum(-1, keepdims=True)).astype(np.float32), scores.argmax(-1)


def context_rehearsal(data, ids):
    """Retain full real personal/action features, restricted to old candidates."""
    groups = []
    for i in ids:
        a, b = data['offsets'][i:i+2]
        choices = data['x'][a:b]
        legacy = choices[choices[:,344] == 1]
        if len(legacy) < 2:raise ValueError('rehearsal needs competing real legacy choices')
        groups.append(legacy)
    x = np.zeros((len(groups), max(map(len,groups)), WIDTH), np.float32)
    valid = np.zeros(x.shape[:2],bool)
    for i, group in enumerate(groups):x[i,:len(group)] = group;valid[i,:len(group)] = True
    return x,valid


def context_legacy_ids(data):
    return np.asarray([i for i,(a,b) in enumerate(zip(data['offsets'][:-1],data['offsets'][1:]))
                       if np.count_nonzero(data['x'][a:b,344] == 1) >= 2], np.int64)


def context_retention(model, data, parent, ids, device, *, batch_size=16):
    hits = 0;divergence = 0.;total = 0
    for start in range(0,len(ids),batch_size):
        x,valid = context_rehearsal(data,ids[start:start+batch_size])
        target,selected = _old_targets(parent,x,valid)
        with torch.no_grad():logits = model(torch.from_numpy(x).to(device)).cpu().numpy()
        hits += int((np.where(valid,logits,-1e9).argmax(-1) == selected).sum())
        for row,p,mask in zip(logits,target,valid):
            q = course.softmax(row[mask]);a = p[mask]
            divergence += float((a*(np.log(a+1e-30)-np.log(q+1e-30))).sum())
        total += len(x)
    if total == 0:raise ValueError('no meaningful contextual retention groups')
    return dict(groups=total,parent_top1_agreement=hits/total,parent_kl=divergence/total,
                scope='actual v54 personal contexts and all competing legacy action features')


def old_metrics(model, old, parent, ids, device, *, batch_size=16):
    hits = 0;kl = 0.;total = 0
    for start in range(0, len(ids), batch_size):
        x, valid = _rehearsal(old, ids[start:start+batch_size])
        p, target = _old_targets(parent, x, valid)
        with torch.no_grad():logits = model(torch.from_numpy(x).to(device)).cpu().numpy()
        probs = np.asarray([course.softmax(s[m]) for s, m in zip(logits, valid)], dtype=object)
        for j, m in enumerate(valid):
            q = np.asarray(probs[j], np.float64);a = p[j, m]
            kl += float((a*(np.log(a+1e-30)-np.log(q+1e-30))).sum())
        hits += int((np.where(valid, logits, -1e9).argmax(-1) == target).sum())
        total += len(x)
    return dict(groups=total, parent_top1_agreement=hits/total, parent_kl=kl/total,
                scope='fixed seed sample of legacy validation groups, recorded indices')


def development_metrics(model, root, meta, device, *, turns=96, seed=615):
    """Actual dev executions; no teacher rank or blind score used for selection."""
    from prototype.shared_world.mind_runtime_v54 import MindRuntime
    entries = []
    for world_seed in meta['splits']['dev']['worlds']:
        for profile in ('natural', 'service_accepted'):
            runtime, prep = course.initial(world_seed, profile, variant=0)
            runtime.scorer = NeuralBehavior(model, device, seed+world_seed)
            trajectory = course.rollout(runtime, turns=turns, preparation=prep)
            name = f'dev-{world_seed}-{profile}.json.gz'
            course.save_trajectory(Path(root)/name, trajectory)
            course.replay(trajectory)
            values = [g['reward'] for g in trajectory['groups']]
            entries.append(dict(seed=world_seed, profile=profile, file=name, decisions=len(values),
                                utility_sum=float(sum(values)), utility_mean=float(np.mean(values)),
                                elapsed_seconds=trajectory['final']['runtime']['world']['now']-trajectory['initial']['runtime']['world']['now']))
    return dict(worlds=meta['splits']['dev']['worlds'], runs=entries,
                utility_mean=float(np.mean([r['utility_mean'] for r in entries])),
                definition='mean per-decision realized preference-weighted utility; engineering reward, stochastic paired dev runs')


def _returns(trajectory, model, device, gamma):
    from .policy_v54 import options, encode
    from .mind_v54 import Mind
    groups = trajectory['groups'];by_actor = defaultdict(list)
    result = np.zeros(len(groups), np.float32)
    for i, group in enumerate(groups):by_actor[group['context']['actor']].append(i)
    for actor, ids in by_actor.items():
        last = groups[ids[-1]];terminal = last['terminal']
        bootstrap = 0.
        if not terminal:
            context = trajectory['final_contexts'][actor]
            mind = Mind.load(trajectory['final']['minds'][actor]);mind.observe(context)
            rows, _ = options(context, mind)
            x = encode(context, mind, rows)
            with torch.no_grad():bootstrap = float(model.parts(torch.from_numpy(x).to(device))[1].mean().cpu())
        timed = [course.timed_reward(groups[i]['reward_immediate'],groups[i]['reward_observed'],
                                     groups[i]['duration'],gamma=gamma) for i in ids]
        for i,reward in zip(ids,timed):groups[i]['discounted_interval_reward'] = reward
        result[ids] = course.time_returns(timed, [groups[i]['duration'] for i in ids],
                                         gamma=gamma, bootstrap=bootstrap, terminal=terminal)
        last['return_bootstrap'] = bootstrap
    return result


def _gpu_residency(model, optimizer, device):
    pd = sorted({str(p.device) for p in model.parameters()})
    gd = sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None})
    od = sorted({str(v.device) for s in optimizer.state.values() for v in s.values() if isinstance(v, torch.Tensor)})
    if pd != [str(device)] or gd != pd or od != pd:raise RuntimeError('DirectML tensor residency failed')
    return dict(parameter_devices=pd, gradient_devices=gd, optimizer_devices=od)


def run(dataset, output, *, frozen_sources, seeds=(615,616,617), widths=(64,96),
        pretrain_updates=300, rounds=12, rollout_turns=160, worlds_per_round=3,
        batch_size=8, learning_rate=.0005, gamma=.97, rehearsal_groups=16,
        parent_course=course.PARENT_COURSE, dev_turns=96, old_check_groups=1024,
        proof=False):
    """Six experiments by default. Each policy round has one optimizer update.

    A fixed current model generates fresh trajectories. Chunked backwards
    accumulate the exact mean gradient before a single update; trajectories
    are never reused for policy-gradient epochs after the behavior changes.
    """
    import torch_directml
    if not seeds or not widths or any(w not in (64,96) for w in widths):raise ValueError('v54 widths 64/96 required')
    if min(pretrain_updates, rounds, rollout_turns, batch_size, rehearsal_groups, worlds_per_round, dev_turns, old_check_groups) < 1:
        raise ValueError('positive bounded training configuration required')
    if rollout_turns > 1000:raise ValueError('rollout turns exceed runtime cap')
    if not proof and (tuple(seeds) != (615,616,617) or tuple(widths) != (64,96)):
        raise ValueError('final run requires all six width/seed experiments; use --proof for small verification')
    sources = course.assert_frozen(frozen_sources)
    scorer_sources = bindings()
    train, meta = course.load(dataset, 'train', replay_all=True)
    dev, _ = course.load(dataset, 'dev', replay_all=True)
    from .course_v53 import load as old_load
    from .model_v53 import Scorer as ParentScorer
    old_train, old_meta = old_load(parent_course, 'train')
    old_val, _ = old_load(parent_course, 'validation')
    parent = ParentScorer(PARENT).model.eval()
    data_sha = sha(Path(dataset)/'manifest.json')
    parent_data_sha = sha(Path(parent_course)/'manifest.json')
    root = Path(output);root.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    device = torch_directml.device(0)
    device_name = torch_directml.device_name(0).rstrip('\x00')
    if not any(name in device_name.lower() for name in ('amd', 'radeon')):raise RuntimeError('AMD DirectML adapter required')
    old_ids = np.random.default_rng(54615).choice(len(old_val['offsets'])-1,
        min(old_check_groups, len(old_val['offsets'])-1), replace=False)
    contextual_train = context_legacy_ids(train)
    contextual_dev = context_legacy_ids(dev)
    if not len(contextual_train) or not len(contextual_dev):raise ValueError('no real contextual legacy rehearsal')
    experiments = []
    for width in widths:
        for seed in seeds:
            course.assert_frozen(frozen_sources)
            started = time.perf_counter();name = f'context{width}-seed{seed}'
            run_root = root/name;run_root.mkdir()
            model, parent_meta = inherit(width, seed)
            # Keep inherited representations intact; learn residuals and use
            # full old-choice distillation to control residual interference.
            for parameter in model.parent.parameters():parameter.requires_grad_(False)
            initial_policy = model.policy.weight.detach().clone()
            model.to(device)
            optimizer = TensorAdamW([p for p in model.parameters() if p.requires_grad], lr=learning_rate, weight_decay=.0001)
            rng = np.random.default_rng(seed+540000)
            history = []
            baseline = old_metrics(model, old_val, parent, old_ids, device)
            retention_baseline = context_retention(model,dev,parent,contextual_dev,device)
            def distill():
                ids = rng.integers(0, len(old_train['offsets'])-1, rehearsal_groups)
                x, valid = _rehearsal(old_train, ids)
                p, _ = _old_targets(parent, x, valid)
                tx, tp, tv = _tensors(device, x, p, valid)
                old_loss = preference_loss(model(tx), tp, tv)
                context_ids = rng.choice(contextual_train,rehearsal_groups)
                x,valid = context_rehearsal(train,context_ids)
                p,_ = _old_targets(parent,x,valid)
                tx,tp,tv = _tensors(device,x,p,valid)
                return .25*old_loss + .75*preference_loss(model(tx),tp,tv)

            # Unsupported operations are fatal, including one-time warnings.
            # No implicit CPU fallback is accepted as a successful GPU run.
            with warnings.catch_warnings():
                warnings.filterwarnings('error', message='.*[Ff]all.*')
                warnings.filterwarnings('error', message='.*not currently supported.*')
                for update in range(pretrain_updates):
                    ids = rng.integers(0, len(train['offsets'])-1, batch_size)
                    x, p, valid, selected, y, observed = course.batch(train, ids)
                    tx, tp, tv, ts, ty, to = _tensors(device, x, p, valid, selected, y, observed.astype(np.float32))
                    optimizer.zero_grad(set_to_none=True)
                    scores, _, pred = model.parts(tx)
                    preference = preference_loss(scores, tp, tv)
                    selected_prediction = pred.gather(1, ts[:,None,None].expand(-1,1,8)).squeeze(1)
                    forecast = masked_mse(selected_prediction, ty, to)
                    rehearsal = distill()
                    loss = preference + .25*forecast + .5*rehearsal
                    loss.backward();optimizer.step()
                    if update == 0 or (update+1) % 50 == 0 or update+1 == pretrain_updates:
                        record = dict(stage='bootstrap', update=update+1, loss=float(loss.detach().cpu()),
                                      preference_loss=float(preference.detach().cpu()), outcome_loss=float(forecast.detach().cpu()),
                                      rehearsal_loss=float(rehearsal.detach().cpu()))
                        history.append(record);print(name+' '+json.dumps(record), flush=True)
                before_improvement = old_metrics(model, old_val, parent, old_ids, device)
                for iteration in range(rounds):
                    trajectories = [];all_groups = [];all_returns = []
                    train_seeds = meta['splits']['train']['worlds']
                    for j in range(worlds_per_round):
                        ordinal = iteration*worlds_per_round+j
                        world_seed = train_seeds[ordinal % len(train_seeds)]
                        profile = course.PROFILES[(ordinal//len(train_seeds)+ordinal) % len(course.PROFILES)]
                        runtime, prep = course.initial(world_seed, profile, variant=iteration % 3)
                        runtime.scorer = NeuralBehavior(model, device, seed*100000+ordinal)
                        trajectory = course.rollout(runtime, turns=rollout_turns, preparation=prep)
                        returns = _returns(trajectory, model, device, gamma)
                        filename = f'policy-round{iteration:03d}-world{world_seed}-{j}.json.gz'
                        course.save_trajectory(run_root/filename, trajectory)
                        course.replay(trajectory)
                        trajectories.append(dict(file=filename, sha256=sha(run_root/filename),
                                                 seed=world_seed, profile=profile, decisions=len(returns)))
                        all_groups.extend(trajectory['groups']);all_returns.extend(returns)
                    n = len(all_groups)
                    if not n:raise ValueError('on-policy phase has no real execution')
                    # No teacher targets are constructed or consumed here.
                    data = dict(x=np.concatenate([g['x'] for g in all_groups]),
                                offsets=np.cumsum([0]+[len(g['x']) for g in all_groups], dtype=np.int64),
                                p=np.zeros(sum(len(g['x']) for g in all_groups), np.float32),
                                selected=np.asarray([g['selected'] for g in all_groups], np.int64),
                                y=np.asarray([g['outcome'] for g in all_groups], np.float32),
                                observed=np.asarray([g['observed'] for g in all_groups], bool))
                    optimizer.zero_grad(set_to_none=True)
                    aggregate = defaultdict(float)
                    for start in range(0, n, batch_size):
                        ids = np.arange(start, min(start+batch_size, n))
                        x, _, valid, selected, y, observed = course.batch(data, ids)
                        tx, tv, ts, ty, to, tr = _tensors(device, x, valid, selected, y, observed.astype(np.float32),
                                                       np.asarray(all_returns, np.float32)[ids])
                        scores, values, predictions = model.parts(tx)
                        # Verify collected probabilities came from this exact
                        # current policy, rather than stale or teacher scores.
                        current = torch.log_softmax(scores+(1-tv.to(scores.dtype))*-1e9, -1).detach().cpu().numpy()
                        for j, k in enumerate(ids):
                            selected_logp = np.log(all_groups[k]['probabilities'][all_groups[k]['selected']])
                            if abs(float(current[j, selected[j]])-selected_logp) > .003:raise ValueError('stale/off-policy trajectory')
                        loss, stats = on_policy_loss(scores, values, tv, ts, tr)
                        forecast = masked_mse(predictions.gather(1, ts[:,None,None].expand(-1,1,8)).squeeze(1), ty, to)
                        scale = len(ids)/n
                        ((loss+.25*forecast)*scale).backward()
                        for key, value in stats.items():aggregate[key] += scale*value
                        aggregate['outcome_loss'] += scale*float(forecast.detach().cpu())
                    rehearsal = distill();(.5*rehearsal).backward()
                    optimizer.step()
                    record = dict(stage='on_policy', round=iteration+1, **aggregate,
                                  rehearsal_loss=float(rehearsal.detach().cpu()), trajectories=trajectories,
                                  utility_mean=float(np.mean([g['reward'] for g in all_groups])),
                                  actual_decisions=n, updates_per_behavior=1)
                    history.append(record);print(name+' '+json.dumps({k:v for k,v in record.items() if k != 'trajectories'}), flush=True)
                    course.assert_frozen(frozen_sources)
            residency = _gpu_residency(model, optimizer, device)
            old = old_metrics(model, old_val, parent, old_ids, device)
            contextual_retention = context_retention(model,dev,parent,contextual_dev,device)
            policy_change = float((model.policy.weight.detach().cpu()-initial_policy).abs().max())
            if policy_change <= 0 or not np.isfinite(policy_change):raise RuntimeError('GPU training made no finite policy update')
            development = development_metrics(model, run_root, meta, device, turns=dev_turns, seed=seed)
            probe = train['x'][:min(64,len(train['x']))]
            with torch.no_grad():gpu_prediction = model(torch.from_numpy(probe).to(device)).cpu().numpy()
            state = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
            cpu_model = deepcopy(model).cpu().eval()
            with torch.no_grad():cpu_prediction = cpu_model(torch.from_numpy(probe)).numpy()
            parity = float(np.max(np.abs(gpu_prediction-cpu_prediction)))
            if not np.allclose(gpu_prediction, cpu_prediction, atol=3e-4, rtol=3e-4):raise RuntimeError('GPU/CPU parity failed')
            weights = root/(name+'.pt')
            torch.save(dict(schema='mind-checkpoint/0.5.4', state_dict=state, feature_sha256=FEATURE_SHA,
                            dataset_sha256=data_sha, frozen_sources_sha256=sha(frozen_sources)), weights)
            gate = contextual_retention['parent_top1_agreement'] >= retention_baseline['parent_top1_agreement']-.03
            manifest = dict(schema='mind-checkpoint/0.5.4', width=WIDTH, context_hidden=width, feature_sha256=FEATURE_SHA,
                checkpoint=weights.name, checkpoint_sha256=sha(weights), dataset_sha256=data_sha,
                sources=scorer_sources, frozen_sources=sources, frozen_sources_sha256=sha(frozen_sources),
                **parent_meta, parent_course=str(parent_course), parent_course_sha256=parent_data_sha,
                initialization_seed=seed, device=str(device), device_name=device_name, **residency,
                pretrain_updates=pretrain_updates, on_policy_rounds=rounds, behavior_updates_per_round=1,
                batch_size=batch_size, learning_rate=learning_rate, gamma_per_day=gamma,
                parent_frozen=True, rehearsal_groups_per_update=rehearsal_groups,
                baseline=baseline, after_bootstrap=before_improvement, old_metrics=old,
                retention_baseline=retention_baseline, contextual_retention=contextual_retention,
                retention_gate_definition='all recorded dev groups with >=2 legacy choices, real full context/action features; max 3 percentage points parent top1 loss',
                old_check_indices=old_ids.tolist(), development=development, history=history,
                policy_weight_max_change=policy_change, inference_parity_error=parity,
                parameters=sum(p.numel() for p in model.parameters()), wall_seconds=time.perf_counter()-started,
                catastrophic_forgetting_gate_pass=gate, proof=proof, default_replaced=False,
                claims='actual DirectML updates and actual native trajectories; engineering utility, not full product acceptance')
            course.assert_frozen(frozen_sources)
            path = root/(name+'.manifest.json');course.write_json(path, manifest)
            experiments.append(dict(manifest=str(path), **manifest))
            course.write_json(root/'progress.json', dict(experiments=experiments, final=False))
    admitted = [e for e in experiments if e['catastrophic_forgetting_gate_pass']]
    selected = max(admitted, key=lambda e:(e['development']['utility_mean'], -e['parameters'])) if admitted and not proof else None
    result = dict(schema='mind-training/0.5.4', status='GPU_PROOF' if proof else ('COMPLETE' if selected else 'RETENTION_GATE_FAILED'),
                  dataset=str(dataset), dataset_sha256=data_sha, experiments=experiments,
                  selected_manifest=selected['manifest'] if selected else None,
                  blind_used_for_selection=False, default_replaced=False, frozen_sources_sha256=sha(frozen_sources))
    course.assert_frozen(frozen_sources)
    course.write_json(root/'registration.json', result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', required=True);p.add_argument('--output', required=True);p.add_argument('--frozen-sources', required=True)
    p.add_argument('--seeds', nargs='+', type=int, default=(615,616,617));p.add_argument('--widths', nargs='+', type=int, default=(64,96))
    p.add_argument('--pretrain-updates', type=int, default=300);p.add_argument('--rounds', type=int, default=12)
    p.add_argument('--rollout-turns', type=int, default=160);p.add_argument('--worlds-per-round', type=int, default=3)
    p.add_argument('--batch-size', type=int, default=8);p.add_argument('--learning-rate', type=float, default=.0005)
    p.add_argument('--gamma', type=float, default=.97);p.add_argument('--rehearsal-groups', type=int, default=16)
    p.add_argument('--parent-course', default=str(course.PARENT_COURSE));p.add_argument('--dev-turns', type=int, default=96)
    p.add_argument('--old-check-groups', type=int, default=1024);p.add_argument('--proof', action='store_true')
    result = run(**vars(p.parse_args()))
    print(json.dumps(dict(status=result['status'], selected_manifest=result['selected_manifest'])), flush=True)


if __name__ == '__main__':main()
