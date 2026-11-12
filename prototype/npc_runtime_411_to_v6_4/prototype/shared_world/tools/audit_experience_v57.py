"""Check split isolation, causal labels and finite gradients with frozen weights."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import torch

from prototype.npc_policy.brain_v57 import Scorer
from prototype.npc_policy.experience_v57 import coverage, training_loss
from .evaluate_cultivation_v57 import experience_source, write_json


def load_split(paths, split, label_source):
    records, files, seeds = [], [], set()
    for root in paths:
        metadata = json.loads((root/'report.json').read_text(encoding='utf-8'))
        if metadata['split'] != split or metadata['experience_source_sha256'] != label_source:
            raise ValueError('dataset split or source mismatch: ' + str(root))
        seeds.add(metadata['seed'])
        names = [b['branch']+'.json.gz' for b in metadata['branches']] if 'branches' in metadata else ['experience.json.gz']
        for name in names:
            path = root/name
            with gzip.open(path, 'rt', encoding='utf-8') as stream:
                record = json.load(stream)
            if record['experience_source_sha256'] != label_source:
                raise ValueError('experience source mismatch: ' + str(path))
            records.append(record)
            files.append(dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    return records, files, seeds


def audit(scorer, splits):
    label_source = experience_source()
    used_seeds = set()
    before = {key: x.detach().clone() for key, x in scorer.model.state_dict().items()}
    result = {}
    for split, paths in splits.items():
        records, files, seeds = load_split(paths, split, label_source)
        if used_seeds & seeds:
            raise ValueError('world seed reused between splits')
        used_seeds.update(seeds)
        with torch.set_grad_enabled(split == 'train'):
            loss, metrics = training_loss(scorer.model, records)
        if not torch.isfinite(loss).item():
            raise ValueError('nonfinite objective')
        result[split] = dict(coverage=coverage(records), files=files, seeds=sorted(seeds),
                             objective_probe=metrics, loss=float(loss.detach()))
        if split == 'train':
            loss.backward()
            grads = {key: p.grad for key, p in scorer.model.named_parameters() if p.grad is not None}
            result[split]['gradient_probe'] = dict(parameter_tensors=len(grads),
                nonzero_tensors=sum(torch.count_nonzero(v).item() > 0 for v in grads.values()),
                inherited_tensors=sum(key.startswith('inherited.') for key in grads),
                finite=all(torch.isfinite(v).all().item() for v in grads.values()))
            scorer.model.zero_grad(set_to_none=True)
    if any(not torch.equal(value, scorer.model.state_dict()[key]) for key, value in before.items()):
        raise ValueError('gradient probe modified model parameters')
    return dict(model=scorer.identity, experience_source_sha256=label_source, weights_equal=True, splits=result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    for name in ('train', 'dev', 'holdout'):
        parser.add_argument('--'+name, type=Path, nargs='+', required=True)
    args = parser.parse_args(argv)
    result = audit(Scorer(args.model), {name: getattr(args, name) for name in ('train', 'dev', 'holdout')})
    write_json(args.output, result)
    print(json.dumps({name: {k: row[k] for k in ('objective_probe', 'loss')}
                      for name, row in result['splits'].items()}, allow_nan=False))


if __name__ == '__main__':
    main()
