"""Shared authority for the current interaction and institutional rules."""
from .interaction_world_v60 import InteractionWorld, options as interaction_options
from .interaction_world_v60 import SOCIAL_VERBS as INTERACTION_VERBS
from .life_world_v60 import LifeWorldMixin, options as life_options
from .life_world_v60 import SOCIAL_VERBS as LIFE_VERBS

# These also include moves that are legal precisely because the actor is
# already occupied by its own active contest.
SOCIAL_VERBS = INTERACTION_VERBS | LIFE_VERBS | {'life_play_contest', 'life_retreat_contest'}


class SocialWorld(LifeWorldMixin, InteractionWorld):
    pass


def options(view):
    return [*interaction_options(view), *life_options(view)]
