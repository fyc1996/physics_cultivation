"""Source-bound estate preferences over the existing dispute world authority."""

from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_estate import EstateRanker, choose
from . import cultivation_runtime_v64_dispute as parent
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-estate'
SocialWorld = parent.SocialWorld
options = parent.options


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_estate.py',
                 'prototype/npc_policy/policy_v64_estate.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-estate', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, estate_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    if estate_weights is None:
        return scorer
    if not hasattr(scorer, 'dispute_model'):
        raise ValueError('estate weights require their trained dispute parent')
    path = Path(estate_weights)
    artifact = path.with_name('weights.pt')
    identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                    weights=sha256(artifact.read_bytes()).hexdigest())
    if identity != json.loads(path.read_text(encoding='utf-8'))['identity']:
        raise ValueError('estate weight identity mismatch')
    model = EstateRanker().to(scorer.device)
    model.load_state_dict(torch.load(artifact, weights_only=True, map_location=scorer.device))
    scorer.estate_model = model.eval()
    scorer.identity = digest(identity)
    scorer.source = 'TRAINED_V64_ESTATE'
    scorer.training_manifest = str(path)
    return scorer


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        if not hasattr(self.scorer, 'estate_model'):
            return super()._decide(actor)
        return decide(self, actor, choose)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid estate checkpoint binding')
        return super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
