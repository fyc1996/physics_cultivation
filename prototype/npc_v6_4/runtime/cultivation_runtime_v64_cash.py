"""Use the shared expansion strategy in a world with locked cash custody."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_cash import CashRanker
from . import cultivation_runtime_v64_expansion as parent
from . import organization_cash_v64 as cash
from .cash_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-cash'


class SocialWorld(cash.OrganizationCashWorldMixin, parent.SocialWorld):
    pass


def binding():
    root = Path(__file__).resolve().parents[2]
    sources = dict(parent.binding()['sources'])
    for path in ('prototype/shared_world/cultivation_runtime_v64_cash.py',
                 'prototype/shared_world/organization_cash_v64.py',
                 'prototype/shared_world/cash_decision_v64.py',
                 'prototype/npc_policy/policy_v64_cash.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-cash', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, cash_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    if cash_weights is None:
        return scorer
    path = Path(cash_weights)
    checkpoint = path.with_name('weights.pt')
    identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                    weights=sha256(checkpoint.read_bytes()).hexdigest())
    if identity != json.loads(path.read_text(encoding='utf-8'))['identity']:
        raise ValueError('cash weight identity mismatch')
    model = CashRanker().to(scorer.device)
    model.load_state_dict(torch.load(checkpoint, weights_only=True, map_location=scorer.device))
    scorer.cash_model = model.eval()
    scorer.identity = digest(identity)
    scorer.source = 'TRAINED_V64_CASH'
    scorer.training_manifest = str(path)
    return scorer


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    return [*(cash.options(context['observation']) if new_interactions else []), *rows], audit


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        if not hasattr(self.scorer, 'cash_model'):
            return super()._decide(actor)
        return decide(self, actor)

    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['organization_cash_v64'] = deepcopy(view['organization_cash_v64'])
        return context

    def submit_player(self, verb, **terms):
        if verb not in cash.TERMS and verb != 'social_respond':
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in cash.options(view)):
            if verb == 'social_respond':
                return super().submit_player(verb, **terms)
            raise ValueError('action is not available in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid cash world checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
