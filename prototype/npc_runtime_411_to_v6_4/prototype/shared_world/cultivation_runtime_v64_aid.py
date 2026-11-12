"""Version-bound runtime for the organization-aid development world."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64 import options as base_options
from prototype.npc_policy.policy_v64_aid import AidRanker
from prototype.npc_policy.policy_v64_membership import MembershipRanker

from . import cultivation_runtime_v64 as parent
from . import organization_aid_v64 as aid
from . import organization_membership_v64 as membership
from .aid_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-aid'


class SocialWorld(membership.MembershipWorldMixin, aid.OrganizationAidWorldMixin, parent.SocialWorld):
    pass


def binding():
    root = Path(__file__).resolve().parents[2]
    sources = dict(parent.binding()['sources'])
    for path in ('prototype/shared_world/cultivation_runtime_v64_aid.py',
                 'prototype/shared_world/organization_aid_v64.py',
                 'prototype/shared_world/aid_decision_v64.py',
                 'prototype/shared_world/organization_membership_v64.py',
                 'prototype/npc_policy/policy_v64_membership.py',
                 'prototype/npc_policy/policy_v64_aid.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-aid', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, aid_weights=None, membership_weights=None):
    scorer = parent.load(manifest, weights)
    for path, layer, model_class, source in (
        (aid_weights, 'aid_model', AidRanker, 'TRAINED_AID_RANKER_V64'),
        (membership_weights, 'membership_model', MembershipRanker, 'TRAINED_ORGANIZATION_RANKERS_V64'),
    ):
        if path is None:
            continue
        path = Path(path)
        info = json.loads(path.read_text(encoding='utf-8'))
        artifact = path.with_name('weights.pt')
        identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                        weights=sha256(artifact.read_bytes()).hexdigest())
        if identity != info['identity']:
            raise ValueError(f'{layer} weight identity mismatch')
        model = model_class().to(scorer.device)
        model.load_state_dict(torch.load(artifact, weights_only=True, map_location=scorer.device))
        setattr(scorer, layer, model.eval())
        scorer.identity = digest(identity)
        scorer.source = source
        scorer.training_manifest = str(path)
    return scorer


def options(context, mind, *, new_interactions=True):
    rows, audit = base_options(context, mind, new_interactions=new_interactions)
    if not new_interactions:
        return rows, audit
    view = context['observation']
    scoped = [*aid.options(view), *membership.options(view)]
    aid_proposals = {row['proposal'] for row in view['organization_aid_v64']['requests'] if 'proposal' in row}
    return [*scoped, *(row for row in rows if not (
        row['action']['verb'] == 'social_respond' and row['action']['terms'].get('proposal') in aid_proposals))], audit


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        if not any(hasattr(self.scorer, layer) for layer in ('aid_model', 'membership_model')):
            return super()._decide(actor)
        return decide(self, actor)

    def _context(self, view):
        context = super()._context(view)
        for key in ('observation', 'personal_view'):
            for layer in ('organization_aid_v64', 'organization_membership_v64'):
                context[key][layer] = deepcopy(view[layer])
        return context

    def submit_player(self, verb, **terms):
        if self.player is None or verb == 'wait':
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        context = self._context(view)
        mind = type(self.minds[self.player]).load(self.minds[self.player].dump())
        mind.observe(context)
        rows, _ = options(context, mind, new_interactions=self.new_interactions)
        if not any(row['action'] == dict(verb=verb, terms=terms) for row in rows):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, dict(verb=verb, terms=terms))

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or saved.get('execution_driver') != binding()):
            raise ValueError('invalid organization aid checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
