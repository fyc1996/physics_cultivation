"""Load and identify a trained v59 residual and its verified inherited scorer."""
import hashlib
import json
from pathlib import Path

import torch

from .brain_v59 import Scorer
from .mind_v5 import digest

SCHEMA = 'npc-brain-weights/0.5.9'
TRAINED = 'TRAINED_RELATIONAL_BRAIN_V59'


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def parameters(model):
    return {key: param for key, param in model.named_parameters() if param.requires_grad}


def load(manifest, weights=None, *, width=96, seed=56006, device='cpu'):
    if weights is None:
        return Scorer(manifest, width=width, seed=seed, device=device)
    from prototype.shared_world.cultivation_runtime_v59 import binding
    weights = Path(weights)
    payload = json.loads(weights.read_text(encoding='utf-8'))
    filename = payload.get('weights')
    if (payload.get('schema') != SCHEMA or payload.get('driver') != binding()['sha256']
            or not isinstance(filename, str) or Path(filename).name != filename
            or file_hash(weights.with_name(filename)) != payload.get('weights_sha256')
            or type(payload.get('updates')) is not int or payload['updates'] <= 0):
        raise ValueError('v59 checkpoint or execution source mismatch')
    scorer = Scorer(manifest, width=payload['width'], seed=payload['seed'], device=device)
    if scorer.identity != payload.get('parent'):
        raise ValueError('v59 inherited parameter identity mismatch')
    saved = torch.load(weights.with_name(filename), map_location='cpu', weights_only=True)
    expected = parameters(scorer.model)
    if set(saved) != set(expected):
        raise ValueError('v59 unexpected trainable parameters')
    with torch.no_grad():
        for name, target in expected.items():
            tensor = saved[name]
            if (not isinstance(tensor, torch.Tensor) or tensor.shape != target.shape
                    or tensor.dtype != target.dtype or not torch.isfinite(tensor).all().item()):
                raise ValueError('v59 malformed parameter '+name)
            target.copy_(tensor)
    scorer.model.eval()
    scorer.source = TRAINED
    scorer.identity = digest(payload)
    scorer.training_manifest = str(weights)
    return scorer
