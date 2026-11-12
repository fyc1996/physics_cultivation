"""Frozen selected v54 brain with separate goal, experience and object modules.

No world access, label generation or language model is involved in inference.
Paths are repository-relative identities, resolved independently of process cwd.
"""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .model_v54 import Model as ParentModel


ROOT = Path(__file__).resolve().parents[2]
PARENT = Path('prototype/npc_policy/checkpoints/mind-v54-20261121-r8/context64-seed616.manifest.json')
PARENT_SHA256 = 'b983532887854c1dfcbb693484b6e3a98b306a03b4ac292007852021274e25ee'
PARENT_CHECKPOINT_SHA256 = '8370cdd4454b5f5c1db8fe9f425dfb305d46205d04e64b43354b8ead40e7166f'
WIDTH = 504
GOAL_WIDTH = MEMORY_WIDTH = OBJECT_WIDTH = 32
PROBABILITY_NAMES = ('goal_completed', 'failure')
CONTINUOUS_NAMES = ('net_assets', 'materials', 'theory', 'practice', 'control',
                    'goal_progress', 'debt_reduction', 'elapsed_days')
CONTINUOUS_SCALES = (40., 4., 576000., 1728000., 100., 1., 40., 1.)
OUTCOMES = PROBABILITY_NAMES + CONTINUOUS_NAMES
SCHEMA = 'mind-checkpoint/0.5.5'
SOURCE_FILES = tuple('prototype/npc_policy/' + name + '_v55.py' for name in
                     ('model', 'learning', 'train', 'policy', 'mind', 'goals', 'choices', 'course')) + (
    'prototype/shared_world/social_v55.py', 'prototype/shared_world/mind_runtime_v55.py',
    'prototype/policy_learning/round2/gpu/optimizer.py')


def resolve(path):
    path = Path(str(path).replace('\\', '/'))
    return path if path.is_absolute() else ROOT / path


def sha(path):
    return hashlib.sha256(resolve(path).read_bytes()).hexdigest()


def identity_sha(value):
    encoded = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def feature_sha():
    from .policy_v55 import FEATURE_SHA
    return FEATURE_SHA


def _dependencies(paths):
    """Selected local Python import closure, including function-local imports.

    Include the course/label producer explicitly, without globbing a directory:
    outputs and unrelated future versions must not invalidate a deployed identity.
    """
    pending = list(paths); found = set()
    while pending:
        path = pending.pop()
        if path in found:
            continue
        found.add(path)
        file = resolve(path)
        if not file.is_file():
            raise ValueError('mind55 missing source: ' + path)
        if file.suffix != '.py':
            continue
        package = '.'.join(Path(path).with_suffix('').parts[:-1])
        for node in ast.walk(ast.parse(file.read_text(encoding='utf-8-sig'))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                name = importlib.util.resolve_name('.' * node.level + (node.module or ''), package) if node.level else (node.module or '')
                names = [name] + [name + '.' + alias.name for alias in node.names]
            for name in names:
                if name.startswith('prototype.'):
                    dep = name.replace('.', '/') + '.py'
                    if resolve(dep).is_file() and dep not in found:
                        pending.append(dep)
    return found


def bindings():
    paths = _dependencies(SOURCE_FILES)
    # Binary physics and rule manifests are runtime dependencies, not outputs.
    parent = json.loads(resolve(PARENT).read_text(encoding='utf-8'))
    paths.update(p for p in parent['frozen_sources']
                 if p.startswith(('prototype/shared_world/build/', 'prototype/shared_world/build_g1math/')))
    return {p: sha(p) for p in sorted(paths)}


def selected_parent():
    """Validate the recorded frozen set, never v54's expanding directory glob."""
    if sha(PARENT) != PARENT_SHA256:
        raise ValueError('mind55 selected parent manifest identity')
    meta = json.loads(resolve(PARENT).read_text(encoding='utf-8'))
    if meta['schema'] != 'mind-checkpoint/0.5.4' or meta['width'] != 408 or meta['context_hidden'] != 64:
        raise ValueError('mind55 selected parent architecture')
    for path, expected in {**meta['sources'], **meta['frozen_sources']}.items():
        if sha(path) != expected:
            raise ValueError('mind55 frozen parent source: ' + path)
    if sha(meta['parent_manifest']) != meta['parent_manifest_sha256']:
        raise ValueError('mind55 parent ancestry')
    checkpoint = resolve(PARENT).parent / meta['checkpoint']
    if sha(checkpoint) != PARENT_CHECKPOINT_SHA256 or meta['checkpoint_sha256'] != PARENT_CHECKPOINT_SHA256:
        raise ValueError('mind55 selected parent weights')
    payload = torch.load(checkpoint, map_location='cpu', weights_only=True)
    if (payload.get('dataset_sha256') != meta['dataset_sha256']
            or payload.get('feature_sha256') != meta['feature_sha256']):
        raise ValueError('mind55 parent payload')
    parent = ParentModel(64)
    parent.load_state_dict(payload['state_dict'])
    parent.requires_grad_(False); parent.eval()
    identity = dict(parent_manifest=PARENT.as_posix(), parent_manifest_sha256=PARENT_SHA256,
                    parent_checkpoint_sha256=PARENT_CHECKPOINT_SHA256)
    return parent, identity


def _encoder(inputs, width):
    return nn.Sequential(nn.Linear(inputs, width), nn.Tanh())


class Model(nn.Module):
    def __init__(self, width=96):
        super().__init__()
        if type(width) is not int or width < 1:
            raise ValueError('mind55 positive hidden width required')
        self.width = width
        self.parent, self.parent_identity = selected_parent()
        self.state_encoder = _encoder(64, width)
        self.action_encoder = _encoder(64, width)
        self.goal_encoder = _encoder(GOAL_WIDTH, width)
        self.memory_encoder = _encoder(MEMORY_WIDTH, width)
        self.object_encoder = _encoder(OBJECT_WIDTH, width)
        self.joint = _encoder(5 * width, width)
        self.route_head = nn.Linear(width, 1)
        self.object_head = nn.Linear(2 * width, 1)
        self.terms_head = nn.Linear(2 * width, 1)
        self.state_value = nn.Linear(width, 1)
        self.goal_value = nn.Linear(2 * width, 1)
        self.goal_head = nn.Linear(width, 1)
        self.probability_head = nn.Linear(width, len(PROBABILITY_NAMES))
        self.continuous_head = nn.Linear(width, len(CONTINUOUS_NAMES))
        # Learn in normalized units; expose raw units to the unchanged loss/API.
        # A buffer follows .to(device/dtype) without optimizer state or gradients.
        self.register_buffer('continuous_scales', torch.tensor(CONTINUOUS_SCALES), persistent=False)
        for head in (self.route_head, self.object_head, self.terms_head):
            nn.init.zeros_(head.weight); nn.init.zeros_(head.bias)

    def score_goals(self, goals):
        return self.goal_head(self.goal_encoder(goals)).squeeze(-1)

    def parts(self, x):
        state = self.state_encoder(x[..., 280:344])
        action = self.action_encoder(x[..., 344:408])
        goal = self.goal_encoder(x[..., 408:440])
        memory = self.memory_encoder(x[..., 440:472])
        obj = self.object_encoder(x[..., 472:504])
        hidden = self.joint(torch.cat((state, action, goal, memory, obj), dim=-1))
        factors = dict(route=self.route_head(hidden).squeeze(-1),
                       object=self.object_head(torch.cat((hidden, obj), dim=-1)).squeeze(-1),
                       terms=self.terms_head(torch.cat((hidden, action), dim=-1)).squeeze(-1))
        score = self.parent(x[..., :408]) + factors['route'] + factors['object'] + factors['terms']
        return score, dict(value=self.state_value(state).squeeze(-1),
                           goal_value=self.goal_value(torch.cat((state, goal), dim=-1)).squeeze(-1),
                           probability_logits=self.probability_head(hidden),
                           continuous=self.continuous_head(hidden) * self.continuous_scales, factors=factors)

    def forward(self, x):
        return self.parts(x)[0]


def inherit(width=96, seed=618):
    torch.manual_seed(seed)
    model = Model(width)
    return model, dict(model.parent_identity)


def _input(values, width):
    values = np.asarray(values, dtype=np.float32)
    if values.ndim != 2 or values.shape[1] != width or not np.isfinite(values).all():
        raise ValueError('mind55 input shape/finite values')
    return torch.from_numpy(values)


class Scorer:
    source = 'NEURAL_INDIVIDUAL_MIND_V55'

    def __init__(self, manifest, device='cpu'):
        if str(device) == 'cpu':
            torch.set_num_threads(1)
        path = resolve(manifest)
        meta = json.loads(path.read_text(encoding='utf-8'))
        if (meta.get('schema') != SCHEMA or meta.get('width') != WIDTH
                or meta.get('feature_sha256') != feature_sha()
                or meta.get('probability_names') != list(PROBABILITY_NAMES)
                or meta.get('continuous_names') != list(CONTINUOUS_NAMES)
                or meta.get('continuous_scales') != list(CONTINUOUS_SCALES)):
            raise ValueError('mind55 feature/outcome protocol')
        if meta.get('sources') != bindings() or meta.get('sources_sha256') != identity_sha(meta.get('sources')):
            raise ValueError('mind55 sources')
        model = Model(meta['hidden_width'])
        if any(meta.get(k) != v for k, v in model.parent_identity.items()):
            raise ValueError('mind55 parent identity')
        if Path(meta['checkpoint']).name != meta['checkpoint']:
            raise ValueError('mind55 checkpoint basename required')
        weights = path.parent / meta['checkpoint']
        if sha(weights) != meta['checkpoint_sha256']:
            raise ValueError('mind55 weights')
        payload = torch.load(weights, map_location='cpu', weights_only=True)
        for key in ('schema', 'feature_sha256', 'dataset_sha256', 'dataset_metadata_sha256',
                    'parent_manifest_sha256', 'parent_checkpoint_sha256', 'sources_sha256'):
            if payload.get(key) != meta.get(key):
                raise ValueError('mind55 payload: ' + key)
        expected_parent = {key: value.clone() for key, value in model.parent.state_dict().items()}
        model.load_state_dict(payload['state_dict'])
        if any(not torch.equal(model.parent.state_dict()[k], v) for k, v in expected_parent.items()):
            raise ValueError('mind55 frozen parent changed')
        self.model = model.to(device).eval()
        self.device = device; self.metadata = meta; self.identity = sha(path)

    def evaluate(self, values):
        x = _input(values, WIDTH).to(self.device)
        with torch.no_grad():
            score, info = self.model.parts(x)
            outcomes = torch.cat((info['probability_logits'].sigmoid(), info['continuous']), dim=-1)
        result = dict(value=info['value'].cpu().numpy(), goal_value=info['goal_value'].cpu().numpy(),
                      outcomes=outcomes.cpu().numpy(), outcome_names=OUTCOMES,
                      factors={k: v.cpu().numpy() for k, v in info['factors'].items()})
        score = score.cpu().numpy()
        if not all(np.isfinite(a).all() for a in (score, result['value'], result['goal_value'], result['outcomes'], *result['factors'].values())):
            raise ValueError('mind55 nonfinite prediction')
        return score, result

    def score(self, values):
        return self.evaluate(values)[0]

    def score_goals(self, goals):
        with torch.no_grad():
            result = self.model.score_goals(_input(goals, GOAL_WIDTH).to(self.device)).cpu().numpy()
        if not np.isfinite(result).all():
            raise ValueError('mind55 nonfinite goal prediction')
        return result
