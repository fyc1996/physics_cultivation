"""Controlled starting conditions for evacuation acceptance and replay."""

from ..cultivation_runtime_v64_evacuation import SocialWorld
from .collect_experience_v59 import Commands


REQUESTER, HELPER, WITNESS = 'actor.0', 'actor.1', 'actor.2'


def fixture(seed=31):
    world = SocialWorld.fixture(count=4, seed=seed)
    commands = Commands(world, 'evacuation.fixture')
    commands.move(REQUESTER, 'fields')
    commands.move(HELPER, 'guild')
    return world
