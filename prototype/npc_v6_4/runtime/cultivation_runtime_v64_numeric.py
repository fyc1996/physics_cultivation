"""Optional numeric generation feeding the existing joint choice policy."""

from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy import joint_training_v64 as joint, numeric_terms_v64 as numeric
from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_joint as parent
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-numeric'
SocialWorld = parent.SocialWorld
options = parent.options


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in (Path(__file__), Path(numeric.__file__)):
        sources[path.resolve().relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()
    return dict(schema=SCHEMA, sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, numeric_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    scorer.numeric_parent = scorer.identity
    identity = dict(parent=scorer.identity, driver=binding()['sha256'])
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(6480)
        head = numeric.NumericDecoder().eval()
    if numeric_weights is not None:
        path = Path(numeric_weights)
        meta = json.loads(path.read_text(encoding='utf-8'))
        weights_file = path.with_name('weights.pt')
        identity['weights'] = sha256(weights_file.read_bytes()).hexdigest()
        if meta['schema'] != SCHEMA or meta['identity'] != identity:
            raise ValueError('numeric policy checkpoint binding mismatch')
        head.load_state_dict(torch.load(weights_file, weights_only=True, map_location='cpu'))
    scorer.numeric_decoder = head.to(scorer.device)
    scorer.identity = digest(identity)
    scorer.source = 'TRAINED_NUMERIC_TERMS_V64' if numeric_weights else 'INITIAL_NUMERIC_TERMS_V64'
    return scorer


def encoded_context(view, mind, brain, scorer, goals):
    inputs = joint.brain_v61.inputs(view, mind, brain, goals)
    tensors = {key: torch.as_tensor(value, device=scorer.device) for key, value in inputs.items()}
    return scorer.joint_model.backbone.condition(tensors)


def generate(context, mind, brain, scorer, goals, rows):
    view = context['observation']
    allowed, _ = options(context, mind, new_interactions=True)
    applicable = numeric.sources(view, mind, allowed)
    if not applicable:
        return []
    seen = {digest(row['action']) for row in rows}
    proposed = []
    with torch.inference_mode():
        latent = encoded_context(view, mind, brain, scorer, goals)
        for source in applicable:
            row = scorer.numeric_decoder.proposal(latent, source)
            if row is not None and row['key'] not in seen:
                proposed.append(row)
                seen.add(row['key'])
    return proposed


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        inherited = next((policy for attr, policy in parent.parent.INHERITED if hasattr(self.scorer, attr)),
                         parent.inherited_default)
        return decide(self, actor, partial(parent.choose, inherited=inherited, expand=generate))

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid numeric policy checkpoint binding')
        return super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
