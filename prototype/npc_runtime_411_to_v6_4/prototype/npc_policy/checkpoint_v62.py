"""Strict loading for v6.2 outcome heads and their exact v6.1 parent."""
import json
from pathlib import Path

import torch

from .brain_v62 import OutcomeModel, Scorer
from .checkpoint_v61 import file_hash, load as load_v61
from .mind_v5 import digest


SCHEMA = 'npc-brain-weights/0.6.2'
TRAINED = 'TRAINED_PLAN_BRAIN_V62'
PARENT = Path('prototype/npc_policy/checkpoints/npc-v61-commitment-small/manifest.json')


def load(manifest, weights=None, *, warm_start=None, width=96, seed=62006, device='cpu'):
    from prototype.shared_world.cultivation_runtime_v62 import binding

    if width != 96:
        raise ValueError('v62 requires the inherited 96-wide encoder')
    if weights is not None:
        weights = Path(weights)
        payload = json.loads(weights.read_text(encoding='utf-8'))
        filename = payload.get('weights')
        if (payload.get('schema') != SCHEMA or payload.get('driver') != binding()['sha256']
                or payload.get('width') != width or type(payload.get('seed')) is not int
                or not isinstance(filename, str) or Path(filename).name != filename
                or type(payload.get('updates')) is not int or payload['updates'] <= 0
                or file_hash(weights.with_name(filename)) != payload.get('weights_sha256')):
            raise ValueError('invalid v62 checkpoint or execution source')
        seed = payload['seed']
        warm_start = warm_start or payload['warm_start']
    parent = load_v61(manifest, warm_start or PARENT, device=device)
    parent.model.requires_grad_(False).eval()
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        head = OutcomeModel(width).to(device)
    identity = digest(dict(schema=SCHEMA, parent=parent.identity, seed=seed))
    if weights is None:
        return Scorer(parent, head, identity)
    if payload.get('parent') != parent.identity:
        raise ValueError('v62 parent identity mismatch')
    saved = torch.load(weights.with_name(filename), map_location='cpu', weights_only=True)
    expected = head.state_dict()
    if (set(saved) != set(expected) or any(
            not isinstance(saved[k], torch.Tensor) or saved[k].shape != v.shape
            or saved[k].dtype != v.dtype or not torch.isfinite(saved[k]).all().item()
            for k, v in expected.items())):
        raise ValueError('invalid v62 outcome parameters')
    head.load_state_dict(saved)
    scorer = Scorer(parent, head, digest(payload))
    scorer.source = TRAINED
    scorer.training_manifest = str(weights)
    return scorer
