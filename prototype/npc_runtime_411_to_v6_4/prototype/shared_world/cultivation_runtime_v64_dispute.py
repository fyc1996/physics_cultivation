"""Combine the source-bound regional runtime with game-world truce authority."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_dispute import DisputeRanker, choose
from . import cultivation_runtime_v64_market as parent
from . import dispute_truce_v64 as truce
from . import estate_commitments_v64 as estate
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-dispute'


class SocialWorld(estate.EstateCommitmentsWorldMixin, truce.DisputeTruceWorldMixin, parent.SocialWorld):
    pass


def binding():
    paths = ('prototype/shared_world/cultivation_runtime_v64_dispute.py',
             'prototype/shared_world/dispute_truce_v64.py',
             'prototype/shared_world/estate_commitments_v64.py',
             'prototype/shared_world/domain_decision_v64.py',
             'prototype/npc_policy/policy_v64_dispute.py')
    root = Path(__file__).resolve().parents[2]
    sources = dict(parent.binding()['sources'])
    sources.update({path: sha256((root / path).read_bytes()).hexdigest() for path in paths})
    return dict(schema='npc-event-driver/0.6.4-dispute', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, dispute_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    if dispute_weights is None:
        return scorer
    path = Path(dispute_weights)
    artifact = path.with_name('weights.pt')
    identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                    weights=sha256(artifact.read_bytes()).hexdigest())
    if identity != json.loads(path.read_text(encoding='utf-8'))['identity']:
        raise ValueError('dispute weight identity mismatch')
    ranker = DisputeRanker().to(scorer.device)
    ranker.load_state_dict(torch.load(artifact, weights_only=True, map_location=scorer.device))
    scorer.dispute_model = ranker.eval()
    scorer.identity = digest(identity)
    scorer.source = 'TRAINED_V64_DISPUTE'
    scorer.training_manifest = str(path)
    return scorer


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        view = context['observation']
        rows = [*truce.options(view), *estate.options(view), *rows]
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        if not hasattr(self.scorer, 'dispute_model'):
            return super()._decide(actor)
        return decide(self, actor, choose)

    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            for key in ('dispute_truce_v64', 'estate_commitments_v64'):
                context[layer][key] = deepcopy(view[key])
        return context

    def submit_player(self, verb, **terms):
        if verb not in truce.TERMS and verb not in estate.VERBS:
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        allowed = truce.options(view) if verb in truce.TERMS else estate.options(view)
        if not any(row['action'] == action for row in allowed):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid dispute checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
