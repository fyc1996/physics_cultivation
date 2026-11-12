"""Run the shared, object-bound scorer before submitting an NPC command."""

from functools import partial
from hashlib import sha256
from pathlib import Path

import torch

from prototype.npc_policy import bound_policy_v64 as policy, policy_v64_cash, policy_v64_commitments
from prototype.npc_policy import policy_v64_dispute, policy_v64_estate, policy_v64_expansion, policy_v64_regional_market
from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_outposts as parent
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-bound'
SocialWorld = parent.SocialWorld
options = parent.options
INHERITED = (('commitment_model', policy_v64_commitments.choose), ('estate_model', policy_v64_estate.choose),
             ('dispute_model', policy_v64_dispute.choose), ('market_model', policy_v64_regional_market.choose),
             ('cash_model', policy_v64_cash.choose))


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for source in (Path(__file__), Path(policy.__file__)):
        sources[source.resolve().relative_to(root).as_posix()] = sha256(source.read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-bound', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, bound_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    identity = dict(parent=scorer.identity, driver=binding()['sha256'], schema=policy.SCHEMA)
    scorer.bound_parent = scorer.identity
    if bound_weights is None:
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(6408)
            head = policy.BoundHead()
        scorer.source = 'INITIAL_BOUND_POLICY_V64'
    else:
        head = policy.load(bound_weights, parent=scorer.identity, driver=identity['driver'])
        identity['weights'] = sha256(Path(bound_weights).with_name('weights.pt').read_bytes()).hexdigest()
        scorer.source = 'TRAINED_BOUND_POLICY_V64'
    scorer.bound_head = head.to(scorer.device).eval()
    scorer.identity = digest(identity)
    return scorer


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        inherited = next((choose for attr, choose in INHERITED if hasattr(self.scorer, attr)),
                         policy_v64_expansion.choose)
        return decide(self, actor, partial(policy.choose, menu=options, inherited=inherited))

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid bound policy checkpoint binding')
        return super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
