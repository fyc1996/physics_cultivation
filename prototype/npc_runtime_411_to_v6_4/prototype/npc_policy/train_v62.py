"""Fit personal plan-outcome heads using source-bound world experience."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import isfinite
from pathlib import Path
import random

import torch
from torch.nn import functional as F

from .brain_v62 import FEATURES, OUTCOMES
from .checkpoint_v62 import PARENT, SCHEMA, file_hash, load
from prototype.shared_world.cultivation_runtime_v62 import binding
from prototype.shared_world.tools import collect_experience_v62 as collector
from prototype.shared_world.tools.evaluate_cultivation_v57 import experience_source, write_json


SPLITS = ('train', 'dev', 'holdout')


def read_split(path, split, driver):
    provenance = json.loads(path.with_name('report.json').read_text(encoding='utf-8'))
    recorded = provenance.get('splits', {}).get(split, {})
    source = provenance.get('source', {})
    if (provenance.get('schema') != collector.SCHEMA or provenance.get('physical_only')
            or provenance.get('driver') != driver or recorded.get('file') != path.name
            or recorded.get('sha256') != file_hash(path)
            or source.get('collector_sha256') != file_hash(Path(collector.__file__))
            or source.get('experience_source_sha256') != experience_source()):
        raise ValueError(f'{path}: collection provenance mismatch')
    with gzip.open(path, 'rt', encoding='utf-8') as file:
        payload = json.load(file)
    if (not isinstance(payload, dict) or payload.get('split') != split
            or payload.get('schema') != collector.SCHEMA or payload.get('driver') != driver):
        raise ValueError(f'{path}: wrong split or execution source')
    rows = payload['rows']
    roots = set()
    groups = set()
    usable = []
    for row in rows:
        values = row['features']
        if len(values) != FEATURES or not all(type(v) in (int, float) and isfinite(v) for v in values):
            raise ValueError(f'{path}: invalid plan features')
        if not isinstance(row['episode'], str) or not row['episode']:
            raise ValueError(f'{path}: invalid episode')
        roots.add(row['episode'])
        if row.get('group'):
            groups.add(row['group'])
        labels = row['labels']
        if set(labels) != set(OUTCOMES) or any(
                v is not None and (type(v) not in (int, float) or not isfinite(v) or not 0 <= v <= 1)
                for v in labels.values()):
            raise ValueError(f'{path}: invalid outcome labels')
        if any(value is not None for value in labels.values()):
            usable.append(row)
    if not usable:
        raise ValueError(f'{path}: no observed outcomes')
    return usable, roots | groups | {case['world_sha256'] for case in recorded['cases']}


def _condition(model, values, device):
    data = {k: torch.as_tensor(v, dtype=torch.float32, device=device) for k, v in values.items()}
    data['entities'] = data['entities'].reshape(-1, 24)
    with torch.no_grad():
        return model.condition(data).reshape(-1)


def prepare(scorer, rows):
    by_episode = defaultdict(list)
    for row in rows:
        latent = _condition(scorer.model, row['context'], scorer.device)
        labels = [row['labels'][name] for name in OUTCOMES]
        flags = [value is not None for value in labels]
        by_episode[row['episode']].append((latent, row['features'], labels, flags, row))
    return dict(by_episode)


def _logits(model, rows, device):
    # Each plan remains conditioned on the observation from its own decision.
    return torch.cat([model(latent, torch.as_tensor([features], dtype=torch.float32, device=device))
                      for latent, features, _, _, _ in rows], dim=0)


def _loss(logits, labels, mask):
    binary = F.binary_cross_entropy_with_logits(logits[:, :2], labels[:, :2], reduction='none')
    continuous = F.smooth_l1_loss(logits[:, 2:].sigmoid(), labels[:, 2:], reduction='none', beta=.1)
    losses = torch.cat((binary, continuous), dim=1)
    return ((losses * mask).sum(0) / mask.sum(0).clamp_min(1)).sum() / (mask.any(0).sum().clamp_min(1))


def _targets(rows, device):
    labels = torch.tensor([[0. if v is None else v for v in row[2]] for row in rows],
                          dtype=torch.float32, device=device)
    mask = torch.tensor([row[3] for row in rows], dtype=torch.bool, device=device)
    return labels, mask


@torch.no_grad()
def evaluate(model, episodes, device):
    rows = [row for items in episodes.values() for row in items]
    logits = _logits(model, rows, device)
    labels, mask = _targets(rows, device)
    predictions = logits.sigmoid()
    error = (predictions-labels).abs()
    brier = (predictions-labels).square()
    fields = {}
    for i, name in enumerate(OUTCOMES):
        known = mask[:, i]
        fields[name] = dict(observed=int(known.sum().item()),
                            mae=float(error[known, i].mean()) if known.any() else None,
                            brier=float(brier[known, i].mean()) if known.any() and i < 2 else None)
    by_family = Counter(row[-1]['family'] for row in rows)
    per_family = {}
    for family in by_family:
        indexes = torch.tensor([row[-1]['family'] == family for row in rows], device=device)
        seen = mask & indexes[:, None]
        per_family[family] = {
            name: dict(observed=int(seen[:, i].sum().item()),
                       mae=float(error[seen[:, i], i].mean()) if seen[:, i].any() else None)
            for i, name in enumerate(OUTCOMES)
        }
    return dict(loss=float(_loss(logits, labels, mask)), rows=len(rows), episodes=len(episodes),
                fields=fields, rows_by_family=by_family, by_family=per_family)


def run(args):
    torch.set_num_threads(1)
    driver = binding()['sha256']
    splits = {name: read_split(getattr(args, name), name, driver) for name in ('train', 'dev')}
    if splits['train'][1] & splits['dev'][1]:
        raise ValueError('overlapping v62 training worlds')
    data_hashes = {name: file_hash(getattr(args, name)) for name in SPLITS}
    scorer = load(args.model, warm_start=args.warm_start, seed=args.seed, device=args.device)
    datasets = {name: prepare(scorer, split[0]) for name, split in splits.items()}
    model = scorer.head
    initialization = {name: evaluate(model, datasets[name], scorer.device) for name in ('train', 'dev')}
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    rng = random.Random(args.seed)
    train = datasets['train']
    order = list(train)
    rng.shuffle(order)
    batch_start = 0
    audits = []
    for update in range(1, args.updates+1):
        if batch_start >= len(order):
            rng.shuffle(order)
            batch_start = 0
        batch = [rng.choice(train[episode]) for episode in order[batch_start:batch_start+args.batch_size]]
        batch_start += args.batch_size
        optimizer.zero_grad(set_to_none=True)
        model.train()
        labels, mask = _targets(batch, scorer.device)
        loss = _loss(_logits(model, batch, scorer.device), labels, mask)
        if not torch.isfinite(loss).item():
            raise ValueError('non-finite v62 training loss')
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optimizer.step()
        if update % 24 == 0 or update == args.updates:
            model.eval()
            dev = evaluate(model, datasets['dev'], scorer.device)
            audits.append(dict(updates=update, loss=float(loss.detach()), dev=dev['loss']))
            print(audits[-1], flush=True)
    if (driver != binding()['sha256'] or any(data_hashes[name] != file_hash(getattr(args, name)) for name in SPLITS)
            or any(parameter.grad is not None for parameter in scorer.model.parameters())):
        raise ValueError('v62 driver/data changed or parent was updated')
    args.output.mkdir(parents=True, exist_ok=False)
    weights = args.output/'heads.pt'
    torch.save(model.state_dict(), weights)
    manifest = dict(schema=SCHEMA, driver=driver, parent=scorer.parent.identity,
                    warm_start=str(args.warm_start), width=96, seed=args.seed, updates=args.updates,
                    weights=weights.name, weights_sha256=file_hash(weights),
                    trainer_sha256=file_hash(Path(__file__)), dataset=data_hashes)
    write_json(args.output/'manifest.json', manifest)
    checkpoint = load(args.model, args.output/'manifest.json', device=args.device)
    current = {name: evaluate(checkpoint.head, datasets[name], scorer.device) for name in ('train', 'dev')}
    write_json(args.output/'report.json', dict(identity=checkpoint.identity, initial=initialization, current=current,
                                              audits=audits, holdout_accessed=False, manifest=manifest))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--warm-start', type=Path, default=PARENT)
    parser.add_argument('--weights', type=Path, help='evaluate this frozen checkpoint on the holdout split')
    parser.add_argument('--output', type=Path, required=True)
    for split in SPLITS:
        parser.add_argument('--'+split, type=Path, required=True)
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--seed', type=int, default=62006)
    parser.add_argument('--updates', type=int, choices=(48, 144), default=48)
    parser.add_argument('--batch-size', type=int, default=12)
    parser.add_argument('--learning-rate', type=float, default=.001)
    args = parser.parse_args(argv)
    if args.batch_size < 1 or not 0 < args.learning_rate < 1:
        parser.error('invalid optimization parameters')
    if args.weights:
        torch.set_num_threads(1)
        driver = binding()['sha256']
        checkpoint = load(args.model, args.weights, device=args.device)
        manifest = json.loads(args.weights.read_text(encoding='utf-8'))
        if manifest['dataset'] != {name: file_hash(getattr(args, name)) for name in SPLITS}:
            raise ValueError('holdout not recorded by selected training manifest')
        rows, roots = read_split(args.holdout, 'holdout', driver)
        if any(roots & read_split(getattr(args, name), name, driver)[1] for name in ('train', 'dev')):
            raise ValueError('holdout overlaps training or development worlds')
        initial = load(args.model, warm_start=manifest['warm_start'], seed=manifest['seed'], device=args.device)
        data = prepare(initial, rows)
        write_json(args.output, dict(identity=checkpoint.identity, initial=evaluate(initial.head, data, initial.device),
                                    trained=evaluate(checkpoint.head, data, checkpoint.device)))
    else:
        run(args)


if __name__ == '__main__':
    main()
