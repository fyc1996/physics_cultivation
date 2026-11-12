"""Load and identify a trained v60 residual and its verified inherited scorer."""
import hashlib
import json
from pathlib import Path

import torch

from .brain_v60 import Scorer
from .mind_v5 import digest

SCHEMA = 'npc-brain-weights/0.6.0'
TRAINED = 'TRAINED_RELATIONAL_BRAIN_V60'


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def parameters(model):
    return {key: param for key, param in model.named_parameters() if param.requires_grad}


def initialize(manifest, width, seed, device, warm_start):
    scorer = Scorer(manifest, width=width, seed=seed, device=device)
    if warm_start is None:
        return scorer
    from .checkpoint_v59 import load as previous
    inherited = previous(manifest, warm_start)
    shared = parameters(inherited.model)
    transferred = []
    with torch.no_grad():
        for name, target in parameters(scorer.model).items():
            item = shared.get(name)
            if item is not None and target.shape == item.shape and target.dtype == item.dtype:
                target.copy_(item)
                transferred.append(name)
    if not transferred:
        raise ValueError('v60 no shape-compatible v59 heads')
    scorer.identity = digest(dict(initial=scorer.identity, warm_start=inherited.identity, transferred=transferred))
    scorer.source = 'WARM_STARTED_RELATIONAL_BRAIN_V60'
    return scorer


def load(manifest, weights=None, *, width=96, seed=56006, device='cpu', warm_start=None):
    if weights is None:
        return initialize(manifest, width, seed, device, warm_start)
    from prototype.shared_world.cultivation_runtime_v60 import binding
    weights = Path(weights)
    payload = json.loads(weights.read_text(encoding='utf-8'))
    filename = payload.get('weights')
    if (payload.get('schema') != SCHEMA or payload.get('driver') != binding()['sha256']
            or not isinstance(filename, str) or Path(filename).name != filename
            or file_hash(weights.with_name(filename)) != payload.get('weights_sha256')
            or type(payload.get('updates')) is not int or payload['updates'] <= 0):
        raise ValueError('v60 checkpoint or execution source mismatch')
    warm_start = payload.get('warm_start') if warm_start is None else warm_start
    scorer = initialize(manifest, payload['width'], payload['seed'], device, warm_start)
    if scorer.identity != payload.get('parent'):
        raise ValueError('v60 inherited parameter identity mismatch')
    saved = torch.load(weights.with_name(filename), map_location='cpu', weights_only=True)
    expected = parameters(scorer.model)
    if set(saved) != set(expected):
        raise ValueError('v60 unexpected trainable parameters')
    with torch.no_grad():
        for name, target in expected.items():
            tensor = saved[name]
            if (not isinstance(tensor, torch.Tensor) or tensor.shape != target.shape
                    or tensor.dtype != target.dtype or not torch.isfinite(tensor).all().item()):
                raise ValueError('v60 malformed parameter '+name)
            target.copy_(tensor)
    scorer.model.eval()
    scorer.source = TRAINED
    scorer.identity = digest(payload)
    scorer.training_manifest = str(weights)
    return scorer
