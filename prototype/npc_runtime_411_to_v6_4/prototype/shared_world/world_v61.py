"""Composition of cooperative, personal and local institutional authorities."""
from .interaction_world_v61 import InteractionWorld, options as interaction_options, SOCIAL_VERBS as INTERACTION_VERBS
from .life_world_v60 import LifeWorldMixin, options as life_options, SOCIAL_VERBS as LIFE_VERBS
from .local_world_v61 import LocalWorldMixin, options as local_options

SOCIAL_VERBS = INTERACTION_VERBS | LIFE_VERBS | {'life_play_contest', 'life_retreat_contest'}


class SocialWorld(LocalWorldMixin, LifeWorldMixin, InteractionWorld):
    pass


def options(view):
    return [*interaction_options(view), *life_options(view), *local_options(view)]
