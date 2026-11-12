"""Reusable offline v55 trainer. Importing this module never collects or trains.

The dataset contract lives in docs/technical/validation/data/v55-model-work.md.
Only recorded choices receive outcome labels. Importance-weighted policy losses
use recorded behavior probabilities; repeated updates are explicitly offline.
"""
import argparse
import hashlib
import json
from pathlib import Path
import warnings

import numpy as np
import torch

from . import model_v55 as architecture
from .learning_v55 import outcome_loss
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW

DATA_SCHEMA = 'mind-dataset/0.5.5'


def validate_arrays(data):
    required = {'x', 'offsets', 'selected', 'returns', 'return_mask', 'behavior_logp',
                'probability', 'probability_mask', 'continuous', 'continuous_mask',
                'goal_x', 'goal_offsets', 'goal_selected', 'goal_returns',
                'goal_return_mask', 'goal_behavior_logp'}
    if not required.issubset(data):
        raise ValueError('mind55 missing dataset arrays: ' + str(sorted(required - set(data))))
    x = np.asarray(data['x']); gx = np.asarray(data['goal_x'])
    for name, values, width in (('x', x, architecture.WIDTH), ('goal_x', gx, architecture.GOAL_WIDTH)):
        if values.ndim != 2 or values.shape[1] != width or not len(values) or values.dtype.kind != 'f' or not np.isfinite(values).all():
            raise ValueError('mind55 finite float feature matrix: ' + name)
    groups = len(data['offsets']) - 1
    if groups < 1:
        raise ValueError('mind55 empty groups')
    chosen_rows = None
    for prefix, count in (('', len(x)), ('goal_', len(gx))):
        offsets = np.asarray(data[prefix + 'offsets'])
        selected = np.asarray(data[prefix + 'selected'])
        if (offsets.shape != (groups + 1,) or offsets.dtype.kind not in 'iu'
                or offsets[0] != 0 or offsets[-1] != count or np.any(offsets[1:] <= offsets[:-1])):
            raise ValueError('mind55 ragged offsets: ' + prefix)
        if (selected.shape != (groups,) or selected.dtype.kind not in 'iu'
                or np.any(selected < 0) or np.any(selected >= np.diff(offsets))):
            raise ValueError('mind55 local selected index: ' + prefix)
        returns, mask, logp = (np.asarray(data[prefix + key]) for key in ('returns', 'return_mask', 'behavior_logp'))
        if any(a.shape != (groups,) for a in (returns, mask, logp)) or mask.dtype != np.bool_:
            raise ValueError('mind55 return shapes/masks: ' + prefix)
        if not np.isfinite(returns[mask]).all() or not np.isfinite(logp).all() or np.any(logp > 0):
            raise ValueError('mind55 observed return/behavior probability: ' + prefix)
        if prefix == '':
            chosen_rows = offsets[:-1] + selected
    selected_mask = np.zeros(len(x), bool); selected_mask[chosen_rows] = True
    for name, columns in (('probability', len(architecture.PROBABILITY_NAMES)),
                          ('continuous', len(architecture.CONTINUOUS_NAMES))):
        target, mask = np.asarray(data[name]), np.asarray(data[name + '_mask'])
        if target.shape != (len(x), columns) or mask.shape != target.shape or mask.dtype != np.bool_:
            raise ValueError('mind55 outcome shapes/masks: ' + name)
        if mask[~selected_mask].any():
            raise ValueError('mind55 unexecuted counterfactual label: ' + name)
        if not np.isfinite(target[mask]).all():
            raise ValueError('mind55 nonfinite observed outcome: ' + name)
        if name == 'probability' and np.any((target[mask] != 0) & (target[mask] != 1)):
            raise ValueError('mind55 binary probability labels required')
    for start, end in zip(data['offsets'][:-1], data['offsets'][1:]):
        if not np.all(x[start:end, 280:344] == x[start, 280:344]):
            raise ValueError('mind55 candidate-dependent personal state value input')
    return data


def _json_sha(value):
    return architecture.identity_sha(value)


def load_dataset(dataset_path):
    path = architecture.resolve(dataset_path)
    metadata_path = path.with_suffix('.json')
    meta = json.loads(metadata_path.read_text(encoding='utf-8'))
    if (meta.get('schema') != DATA_SCHEMA or meta.get('feature_sha256') != architecture.feature_sha()
            or meta.get('sources') != architecture.bindings()
            or meta.get('npz_sha256') != architecture.sha(path)
            or meta.get('probability_names') != list(architecture.PROBABILITY_NAMES)
            or meta.get('continuous_names') != list(architecture.CONTINUOUS_NAMES)
            or meta.get('continuous_scales') != list(architecture.CONTINUOUS_SCALES)):
        raise ValueError('mind55 dataset protocol/source/hash mismatch')
    provenance = meta.get('provenance', {})
    if not isinstance(provenance, dict):
        raise ValueError('mind55 actual trajectory provenance required')
    # course.prepare writes one shared freeze beside each split's NPZ/JSON.
    # Hash and parse the same bytes; trusting only the recorded hash is insufficient.
    freeze_path = metadata_path.parent / 'source-freeze.json'
    try:
        freeze_bytes = freeze_path.read_bytes()
    except OSError as error:
        raise ValueError('mind55 source-freeze artifact required') from error
    if provenance.get('source_freeze_sha256') != hashlib.sha256(freeze_bytes).hexdigest():
        raise ValueError('mind55 source-freeze hash mismatch')
    try:
        freeze = json.loads(freeze_bytes)
    except (ValueError, UnicodeError) as error:
        raise ValueError('mind55 source-freeze JSON required') from error
    if (not isinstance(freeze, dict) or freeze.get('schema') != 'mind-source-freeze/0.5.5'
            or freeze.get('sources') != meta['sources']
            or freeze.get('feature_sha256') != meta['feature_sha256']):
        raise ValueError('mind55 source-freeze schema/source/feature mismatch')
    producer = architecture.sha('prototype/npc_policy/course_v55.py')
    if freeze.get('producer_sha256') != producer:
        raise ValueError('mind55 source-freeze producer mismatch')
    if provenance.get('producer_sha256') != producer:
        raise ValueError('mind55 dataset provenance producer mismatch')
    trajectories = provenance.get('trajectories')
    if not provenance.get('description') or not isinstance(trajectories, dict) or not trajectories:
        raise ValueError('mind55 actual trajectory provenance required')
    for name, digest in trajectories.items():
        file = Path(name)
        if not file.is_absolute():
            file = metadata_path.parent / file
        if architecture.sha(file) != digest:
            raise ValueError('mind55 actual trajectory hash mismatch: ' + name)
    with np.load(path, allow_pickle=False) as npz:
        data = {key: npz[key] for key in npz.files}
    validate_arrays(data)
    return data, meta, dict(dataset_sha256=architecture.sha(path),
                           dataset_metadata_sha256=architecture.sha(metadata_path))


def _tensor(array, device, *, boolean=False):
    return torch.from_numpy(np.asarray(array, dtype=np.bool_ if boolean else np.float32)).to(device)


def _batch(data, ids, device, prefix='', width=504):
    groups = [data[prefix + 'x'][data[prefix + 'offsets'][i]:data[prefix + 'offsets'][i+1]] for i in ids]
    x = np.zeros((len(ids), max(map(len, groups)), width), np.float32)
    valid = np.zeros(x.shape[:2], bool)
    chosen = np.zeros(x.shape[:2], np.float32)
    for j, (i, group) in enumerate(zip(ids, groups)):
        x[j, :len(group)] = group; valid[j, :len(group)] = True
        chosen[j, data[prefix + 'selected'][i]] = 1
    return _tensor(x, device), _tensor(valid, device), _tensor(chosen, device)


def _observed_mean(values, mask):
    return (values * mask).sum() / mask.sum().clamp_min(1)


def _policy_value(logits, baseline, valid, chosen, returns, observed, behavior_logp):
    # Dense selection supports DirectML backward; no gather/scatter fallback.
    logp = torch.log_softmax(logits + (1 - valid) * -1e9, dim=-1)
    selected_logp = (chosen * logp).sum(-1)
    clean = torch.where(observed.to(torch.bool), returns, torch.zeros_like(returns))
    advantage = (clean - baseline).detach()
    ratio = torch.exp((selected_logp - behavior_logp).clamp(-20, 20)).detach().clamp(max=2.)
    policy = -_observed_mean(ratio * selected_logp * advantage, observed)
    value = _observed_mean((baseline - clean).square(), observed)
    # Every censored row is excluded, even within a partially observed batch.
    entropy = _observed_mean(-(logp.exp() * valid * logp).sum(-1), observed)
    return policy + .5 * value - .01 * entropy, dict(policy=policy.detach(), value=value.detach())


def batch_loss(model, data, ids, device):
    """Pure optimization objective; does not execute the world or create labels."""
    x, valid, chosen = _batch(data, ids, device)
    logits, info = model.parts(x)
    baseline = (info['value'] * valid).sum(-1) / valid.sum(-1)
    returns, observed, behavior = (_tensor(data[key][ids], device) for key in ('returns', 'return_mask', 'behavior_logp'))
    action_loss, action_stats = _policy_value(logits, baseline, valid, chosen, returns, observed, behavior)
    absolute = data['offsets'][ids] + data['selected'][ids]
    p = (info['probability_logits'] * chosen[..., None]).sum(1)
    c = (info['continuous'] * chosen[..., None]).sum(1)
    forecast, outcome_stats = outcome_loss(p, c,
        _tensor(data['probability'][absolute], device), _tensor(data['continuous'][absolute], device),
        _tensor(data['probability_mask'][absolute], device, boolean=True),
        _tensor(data['continuous_mask'][absolute], device, boolean=True))
    gx, goal_valid, goal_chosen = _batch(data, ids, device, prefix='goal_', width=32)
    goal_logits = model.score_goals(gx)
    gr, gm, gb = (_tensor(data['goal_' + key][ids], device) for key in ('returns', 'return_mask', 'behavior_logp'))
    goal_loss, goal_stats = _policy_value(goal_logits, baseline, goal_valid, goal_chosen, gr, gm, gb)
    # Goal-conditioned values regress only the actually selected goal's return.
    state = model.state_encoder(x[:, 0, 280:344])
    selected_goal = (gx * goal_chosen[..., None]).sum(1)
    goal_hidden = model.goal_encoder(selected_goal)
    goal_value = model.goal_value(torch.cat((state, goal_hidden), dim=-1)).squeeze(-1)
    clean_gr = torch.where(gm.to(torch.bool), gr, torch.zeros_like(gr))
    goal_value_loss = _observed_mean((goal_value - clean_gr).square(), gm)
    loss = action_loss + goal_loss + .5 * goal_value_loss + .25 * forecast
    stats = dict(action_policy=action_stats['policy'], state_value=action_stats['value'],
                 goal_policy=goal_stats['policy'], goal_value=goal_value_loss.detach(), **outcome_stats)
    return loss, stats


def residency(model, optimizer, device):
    expected = str(device)
    parameters = sorted({str(p.device) for p in model.parameters()})
    gradients = sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None})
    states = sorted({str(value.device) for state in optimizer.state.values() for value in state.values()
                     if isinstance(value, torch.Tensor)})
    if parameters != [expected] or gradients != parameters or states != parameters:
        raise RuntimeError('mind55 parameter/gradient/optimizer residency mismatch')
    return dict(parameter_devices=parameters, gradient_devices=gradients, optimizer_devices=states)


def select_device(device='auto'):
    if str(device) in ('auto', 'directml', 'dml'):
        try:
            import torch_directml
        except ImportError:
            if str(device) != 'auto':
                raise RuntimeError('mind55 DirectML unavailable') from None
        else:
            if torch_directml.device_count():
                return torch_directml.device(0), torch_directml.device_name(0).rstrip('\x00')
            if str(device) != 'auto':
                raise RuntimeError('mind55 no DirectML adapter')
        if torch.cuda.is_available():
            return torch.device('cuda:0'), torch.cuda.get_device_name(0)
        raise RuntimeError('mind55 no GPU; CPU training requires explicit device=cpu')
    selected = torch.device(device)
    if selected.type == 'cuda':
        return selected, torch.cuda.get_device_name(selected)
    if selected.type == 'cpu':
        return selected, 'CPU (explicit)'
    raise ValueError('mind55 device must be auto/directml/cuda/cpu')


def write_checkpoint(model, output_dir, metadata):
    """Save an explicit artifact, without implying it was trained or accepted."""
    root = architecture.resolve(output_dir); root.mkdir(parents=True, exist_ok=True)
    checkpoint, manifest_path = root / 'model.pt', root / 'model.manifest.json'
    if checkpoint.exists() or manifest_path.exists():
        raise FileExistsError('mind55 refuses to overwrite checkpoint')
    sources = architecture.bindings()
    meta = dict(metadata)
    meta.update(schema=architecture.SCHEMA, width=architecture.WIDTH, hidden_width=model.width,
                feature_sha256=architecture.feature_sha(), sources=sources, sources_sha256=_json_sha(sources),
                probability_names=list(architecture.PROBABILITY_NAMES),
                continuous_names=list(architecture.CONTINUOUS_NAMES),
                continuous_scales=list(architecture.CONTINUOUS_SCALES),
                parent_frozen=True, **model.parent_identity)
    for key in ('dataset_sha256', 'dataset_metadata_sha256'):
        if not meta.get(key):
            raise ValueError('mind55 missing artifact dataset identity')
    payload = {key: meta[key] for key in ('schema', 'feature_sha256', 'dataset_sha256', 'dataset_metadata_sha256',
                                         'parent_manifest_sha256', 'parent_checkpoint_sha256', 'sources_sha256')}
    payload['state_dict'] = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    torch.save(payload, checkpoint)
    meta.update(checkpoint=checkpoint.name, checkpoint_sha256=architecture.sha(checkpoint))
    manifest_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    return manifest_path


def initialize_model(width=96, seed=618, initial_manifest=None):
    """Inherit v54, optionally copying a strictly validated v55 stage's full state."""
    model, _ = architecture.inherit(width, seed)
    if initial_manifest is None:
        return model, {}
    path = architecture.resolve(initial_manifest).resolve()
    scorer = architecture.Scorer(path)
    if scorer.model.width != width:
        raise ValueError('mind55 initial model hidden width mismatch')
    model.load_state_dict(scorer.model.state_dict())
    identity = dict(initial_manifest=str(path), initial_manifest_sha256=scorer.identity,
                    initial_checkpoint=str(path.parent / scorer.metadata['checkpoint']),
                    initial_checkpoint_sha256=scorer.metadata['checkpoint_sha256'])
    return model, identity


def train(dataset_path, output_dir, seed=618, width=96, updates=100, device='auto', initial_manifest=None):
    """Train only an explicitly supplied, identity-bound actual trajectory dataset.

    Returns a manifest dict with artifact path. This function is not invoked by
    tests; objective/backward/residency tests do not constitute a training run.
    Parent weights remain frozen throughout. No world collection occurs here.
    An optional source-bound v55 stage initializes all new encoders and heads;
    without it, initialization remains the selected actual v54 inheritance.
    """
    if type(updates) is not int or updates < 1:
        raise ValueError('mind55 positive update count required')
    data, dataset_meta, data_identity = load_dataset(dataset_path)
    chosen = data['offsets'][:-1] + data['selected']
    supervision = (data['return_mask'] | data['goal_return_mask']
                   | data['probability_mask'][chosen].any(-1) | data['continuous_mask'][chosen].any(-1))
    supervised_ids = np.flatnonzero(supervision)
    if not len(supervised_ids):
        raise ValueError('mind55 no observed supervision')
    root = architecture.resolve(output_dir)
    if root.exists():
        raise FileExistsError(root)
    sources = architecture.bindings()
    selected_device, device_name = select_device(device)
    torch.set_num_threads(1)
    model, initial_identity = initialize_model(width, seed, initial_manifest)
    model.to(selected_device); model.train()
    optimizer = TensorAdamW([p for p in model.parameters() if p.requires_grad], lr=.0005, weight_decay=.0001)
    initial = {key: p.detach().cpu().clone() for key, p in model.named_parameters() if p.requires_grad}
    rng = np.random.default_rng(seed)
    history = []
    with warnings.catch_warnings():
        warnings.filterwarnings('error', message='.*[Ff]all.*')
        warnings.filterwarnings('error', message='.*not currently supported.*')
        for update in range(updates):
            ids = rng.choice(supervised_ids, size=min(32, len(supervised_ids)))
            optimizer.zero_grad(set_to_none=True)
            loss, stats = batch_loss(model, data, ids, selected_device)
            if not np.isfinite(float(loss.detach().cpu())):
                raise RuntimeError('mind55 nonfinite training loss')
            loss.backward()
            for parameter in model.parameters():
                if parameter.grad is not None and not torch.isfinite(parameter.grad).all().item():
                    raise RuntimeError('mind55 nonfinite training gradient')
            optimizer.step()
            report = residency(model, optimizer, selected_device)
            history.append(dict(update=update + 1, loss=float(loss.detach().cpu()),
                                **{key: float(value.cpu()) for key, value in stats.items()}))
    changes = {key: float((p.detach().cpu() - initial[key]).abs().max())
               for key, p in model.named_parameters() if key in initial}
    if not all(np.isfinite(value) for value in changes.values()) or max(changes.values()) <= 0:
        raise RuntimeError('mind55 no finite parameter update')
    # Check both inference parity and frozen ancestry before claiming a GPU run.
    probe = _tensor(data['x'][:64], selected_device)
    with torch.no_grad():
        device_scores = model(probe).cpu().numpy()
    model.cpu().eval()
    with torch.no_grad():
        cpu_scores = model(probe.cpu()).numpy()
    if not np.allclose(device_scores, cpu_scores, atol=3e-4, rtol=3e-4):
        raise RuntimeError('mind55 CPU/device parity failed')
    expected_parent, _ = architecture.selected_parent()
    if any(not torch.equal(value, expected_parent.state_dict()[key]) for key, value in model.parent.state_dict().items()):
        raise RuntimeError('mind55 frozen parent changed during training')
    _, final_meta, final_identity = load_dataset(dataset_path)
    if final_identity != data_identity or final_meta != dataset_meta or architecture.bindings() != sources:
        raise ValueError('mind55 source/data changed during training')
    if initial_identity and (
            architecture.sha(initial_identity['initial_manifest']) != initial_identity['initial_manifest_sha256']
            or architecture.sha(initial_identity['initial_checkpoint']) != initial_identity['initial_checkpoint_sha256']):
        raise ValueError('mind55 initial artifact changed during training')
    root.mkdir(parents=True, exist_ok=False)
    metadata = dict(**data_identity, **initial_identity, seed=seed, updates=updates, device=str(selected_device), device_name=device_name,
                    training_mode='offline importance weighted actual choices, capped ratio 2',
                    history=history, parameter_max_changes=changes, **report,
                    inference_parity_error=float(np.max(np.abs(device_scores - cpu_scores))),
                    provenance=dataset_meta['provenance'], accepted=False, default_replaced=False)
    path = write_checkpoint(model, root, metadata)
    restored = architecture.Scorer(path)
    np.testing.assert_allclose(restored.score(data['x'][:64]), cpu_scores, atol=1e-6, rtol=1e-6)
    result = json.loads(path.read_text(encoding='utf-8')); result['manifest'] = str(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-path', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--seed', type=int, default=618)
    parser.add_argument('--width', type=int, default=96)
    parser.add_argument('--updates', type=int, default=100)
    parser.add_argument('--device', default='auto')
    parser.add_argument('--initial-manifest', default=None,
                        help='Source-bound v55 checkpoint to initialize a followup stage (same hidden width)')
    result = train(**vars(parser.parse_args()))
    print(json.dumps(dict(manifest=result['manifest'], accepted=result['accepted'])))


if __name__ == '__main__':
    main()
