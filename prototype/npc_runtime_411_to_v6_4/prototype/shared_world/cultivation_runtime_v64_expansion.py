"""Add the shared shelter authority without changing frozen v6.4 drivers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_expansion import ShelterRanker
from prototype.npc_policy.private_information_choice_v64 import InformationRanker
from . import cultivation_runtime_v64_aid as parent
from . import organization_shelter_v64 as shelter
from . import private_information_v64 as information
from .expansion_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-expansion'


class SocialWorld(information.PrivateInformationWorldMixin, shelter.ShelterWorldMixin, parent.SocialWorld):
    pass


def binding():
    root = Path(__file__).resolve().parents[2]
    paths = ('prototype/shared_world/cultivation_runtime_v64_expansion.py',
             'prototype/shared_world/expansion_decision_v64.py',
             'prototype/shared_world/organization_shelter_v64.py',
             'prototype/shared_world/private_information_v64.py',
             'prototype/npc_policy/private_information_choice_v64.py',
             'prototype/npc_policy/policy_v64_expansion.py')
    sources = dict(parent.binding()['sources'])
    sources.update({path: sha256((root / path).read_bytes()).hexdigest() for path in paths})
    return dict(schema='npc-event-driver/0.6.4-expansion', sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, shelter_weights=None, information_weights=None, **parents):
    scorer = parent.load(manifest, weights, **parents)
    for path, name, model_type, source in (
        (shelter_weights, 'shelter_model', ShelterRanker, 'TRAINED_ORGANIZATION_SHELTER_V64'),
        (information_weights, 'information_model', InformationRanker, 'TRAINED_V64_EXPANSION_INFORMATION'),
    ):
        if path is None:
            continue
        path = Path(path)
        artifact = path.with_name('weights.pt')
        identity = dict(parent=scorer.identity, driver=binding()['sha256'],
                        weights=sha256(artifact.read_bytes()).hexdigest())
        if identity != json.loads(path.read_text(encoding='utf-8'))['identity']:
            raise ValueError(f'{name} weight identity mismatch')
        model = model_type().to(scorer.device)
        model.load_state_dict(torch.load(artifact, weights_only=True, map_location=scorer.device))
        setattr(scorer, name, model.eval())
        scorer.identity = digest(identity)
        scorer.source = source
        scorer.training_manifest = str(path)
    return scorer


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    view = context['observation']
    return [*(shelter.options(view) if new_interactions else []),
            *(information.options(view) if new_interactions else []), *rows], audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for key in ('observation', 'personal_view'):
            for layer in ('organization_shelter_v64', 'private_information'):
                context[key][layer] = deepcopy(view[layer])
        return context

    def _decide(self, actor):
        return decide(self, actor)

    def submit_player(self, verb, **terms):
        if self.player is None or verb == 'wait':
            raise ValueError('player action unavailable')
        if verb not in shelter.TERMS and verb not in information.VERBS:
            return super().submit_player(verb, **terms)
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        candidates = (*shelter.options(view), *information.options(view))
        if not self.new_interactions or not any(row['action'] == action for row in candidates):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid expansion checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
