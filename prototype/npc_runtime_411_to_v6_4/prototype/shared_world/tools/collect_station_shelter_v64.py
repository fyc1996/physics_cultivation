"""Seed an established station with a fundable duty and an unprotected visitor."""

from ..cultivation_runtime_v64_station_shelter import SocialWorld
from .collect_experience_v59 import Commands


VISITOR = 'actor.2'


def fixture(seed=31):
    steward, guard = 'actor.0', 'actor.1'
    world = SocialWorld.fixture(count=4, seed=seed)
    commands = Commands(world, 'station-shelter.fixture')
    for actor in (steward, guard, VISITOR):
        commands.move(actor, 'guild')
    commands.submit(steward, 'station_propose', to=guard)
    key = world.observe(steward)['local_station_v64']['groups'][0]['id']
    commands.submit(guard, 'station_reply', station=key, decision='accept')
    commands.submit(steward, 'station_fund', station=key, amount=2)
    return world
