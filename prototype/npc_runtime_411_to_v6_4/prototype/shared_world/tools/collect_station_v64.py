"""Controlled local aid station starting conditions."""

from ..cultivation_runtime_v64_stations import SocialWorld
from .collect_experience_v59 import Commands


FOUNDER, PARTNER, VISITOR = 'actor.0', 'actor.1', 'actor.2'


def fixture(seed=31, *, pair=False):
    world = SocialWorld.fixture(count=4, seed=seed)
    commands = Commands(world, 'station.fixture')
    for actor in (FOUNDER, PARTNER, VISITOR):
        commands.move(actor, 'guild')
    if pair:
        peer = 'actor.3'
        commands.move(peer, 'guild')
        for leader, member in ((FOUNDER, PARTNER), (VISITOR, peer)):
            commands.submit(leader, 'station_propose', to=member)
            key = world.observe(leader)['local_station_v64']['groups'][0]['id']
            commands.submit(member, 'station_reply', station=key, decision='accept')
            if leader == VISITOR:
                commands.submit(leader, 'station_fund', station=key, amount=2)
    return world
