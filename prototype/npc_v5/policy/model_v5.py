"""Strict v5 checkpoint loading and function-preserving inheritance from 511."""

import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from .model import CandidateScorer
from .policy_v5 import WIDTH, SCHEMA, FEATURE_SHA


PARENT = Path('prototype/npc_policy/checkpoints/unified-access-v1/64x32-seed511.manifest.json')
SOURCE_FILES = ('prototype/npc_policy/mind_v5.py', 'prototype/npc_policy/policy_v5.py',
                'prototype/npc_policy/model_v5.py', 'prototype/npc_policy/dataset_v5.py',
                'prototype/npc_policy/train_v5.py', 'prototype/shared_world/mind_runtime.py',
                'prototype/npc_policy/model.py', 'prototype/policy_learning/round2/gpu/optimizer.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bindings():
    return {path: sha(path) for path in SOURCE_FILES}


def inherit(hidden, seed):
    from .unified_backend_v4 import Scorer as ParentScorer

    parent = ParentScorer(PARENT)
    torch.manual_seed(seed)
    model = CandidateScorer(WIDTH, hidden)
    original = parent.model.state_dict()
    current = model.state_dict()
    for key, value in original.items():
        target = current[key]
        if target.ndim == 2:
            if target.shape[0] < value.shape[0] or target.shape[1] < value.shape[1]:
                raise ValueError('inheritance would truncate old capacity')
            target[:value.shape[0], :] = 0
            target[:value.shape[0], :value.shape[1]] = value
        else:
            target[:len(value)] = value
    model.load_state_dict(current)
    return model, dict(parent_manifest=str(PARENT), parent_manifest_sha256=sha(PARENT),
                       parent_checkpoint_sha256=parent.metadata['checkpoint_sha256'],
                       migration='preserve old neurons and output; initialize new feature columns to zero')


class Scorer:
    source = 'NEURAL_INDIVIDUAL_MIND_V5'

    def __init__(self, manifest, device='cpu'):
        path = Path(manifest)
        metadata = json.loads(path.read_text(encoding='utf-8'))
        if (metadata.get('schema') != 'mind-checkpoint/0.5' or metadata.get('feature_schema') != SCHEMA
                or metadata.get('feature_sha256') != FEATURE_SHA or metadata.get('width') != WIDTH):
            raise ValueError('mind checkpoint feature protocol')
        if metadata['sources'] != bindings():
            raise ValueError('mind checkpoint source mismatch')
        if sha(metadata['parent_manifest']) != metadata['parent_manifest_sha256']:
            raise ValueError('mind checkpoint parent mismatch')
        weights = path.parent / metadata['checkpoint']
        if sha(weights) != metadata['checkpoint_sha256']:
            raise ValueError('mind checkpoint checksum')
        payload = torch.load(weights, map_location='cpu', weights_only=True)
        if (payload['schema'] != 'mind-checkpoint/0.5' or payload['feature_sha256'] != FEATURE_SHA
                or payload['dataset_sha256'] != metadata['dataset_sha256']):
            raise ValueError('mind checkpoint payload mismatch')
        self.model = CandidateScorer(WIDTH, metadata['hidden']).eval()
        self.model.load_state_dict(payload['state_dict'])
        self.model.to(device)
        self.device = device
        self.metadata = metadata
        self.identity = sha(path)

    def score(self, values):
        array = np.asarray(values, np.float32)
        if array.ndim != 2 or array.shape[1] != WIDTH or not np.isfinite(array).all():
            raise ValueError('mind feature shape')
        with torch.no_grad():
            result = self.model(torch.from_numpy(array).to(self.device)).cpu().numpy()
        if result.shape != (len(array),) or not np.isfinite(result).all():
            raise ValueError('mind nonfinite prediction')
        return result
