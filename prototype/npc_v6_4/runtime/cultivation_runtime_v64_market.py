"""Compose local market and cash authority over a source-bound runtime."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_regional_market import MarketRanker
from . import cultivation_runtime_v64_cash as parent
from . import regional_trade_v64 as market
from .market_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-market'


class SocialWorld(market.RegionalTradeWorldMixin, parent.SocialWorld):
    pass


def binding():
    paths = ('prototype/shared_world/cultivation_runtime_v64_market.py',
             'prototype/shared_world/market_decision_v64.py',
             'prototype/shared_world/regional_trade_v64.py',
             'prototype/shared_world/regional_market_v64.py',
             'prototype/npc_policy/policy_v64_regional_market.py')
    root = Path(__file__).resolve().parents[2]
    sources = dict(parent.binding()['sources'])
    sources.update({path: sha256((root / path).read_bytes()).hexdigest() for path in paths})
    return dict(schema='npc-event-driver/0.6.4-market', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, market_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    if market_weights is None:
        return scorer
    path = Path(market_weights)
    artifact = path.with_name('weights.pt')
    identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                    weights=sha256(artifact.read_bytes()).hexdigest())
    if identity != json.loads(path.read_text(encoding='utf-8'))['identity']:
        raise ValueError('market weight identity mismatch')
    head = MarketRanker().to(scorer.device)
    head.load_state_dict(torch.load(artifact, weights_only=True, map_location=scorer.device))
    scorer.market_model = head.eval()
    scorer.identity = digest(identity)
    scorer.source = 'TRAINED_V64_REGIONAL_MARKET'
    scorer.training_manifest = str(path)
    return scorer


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    return [*(market.options(context['observation']) if new_interactions else []), *rows], audit


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        if not hasattr(self.scorer, 'market_model'):
            return super()._decide(actor)
        return decide(self, actor)

    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['regional_trade_v64'] = deepcopy(view['regional_trade_v64'])
        return context

    def submit_player(self, verb, **terms):
        if self.player is not None and self.new_interactions:
            view = self.world.observe(self.player)
            action = dict(verb=verb, terms=terms)
            if any(row['action'] == action for row in market.options(view)):
                return self._submit(view, action)
        return super().submit_player(verb, **terms)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid market checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
