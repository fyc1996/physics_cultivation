"""An unregulated field with two registered mutual-aid stations nearby."""

from ..cultivation_runtime_v64_field_stewardship import SocialWorld
from .collect_experience_v59 import Commands


FOUNDER = 'actor.0'
APPLICANT = 'actor.4'


def fixture(seed=31, *, divided=False, transfer=False, appeal=False):
    world = SocialWorld.fixture(count=6 if transfer or appeal else 4, seed=seed)
    commands = Commands(world, 'field.fixture')
    for actor in world.state['actors']:
        commands.move(actor, 'guild')
    stations = {}
    pairs = [(FOUNDER, 'actor.1'), ('actor.2', 'actor.3')]
    if transfer:
        pairs.append(('actor.4', 'actor.5'))
    for leader, member in pairs:
        commands.submit(leader, 'station_propose', to=member)
        key = world.observe(leader)['local_station_v64']['groups'][0]['id']
        stations[leader] = key
        commands.submit(member, 'station_reply', station=key, decision='accept')
        if leader == FOUNDER or divided or transfer and leader == 'actor.2':
            commands.submit(leader, 'station_fund', station=key, amount=2)
    charters = []
    if transfer:
        charters.append((FOUNDER, 'actor.4', 'rice_fields'))
    elif appeal:
        charters.append((FOUNDER, 'actor.2', 'rice_fields'))
    elif divided:
        charters.extend(((FOUNDER, 'actor.2', 'rice_fields'), ('actor.2', FOUNDER, 'dew.spring_bank')))
    for owner, reviewer, district in charters:
        commands.submit(owner, 'field_propose', station=stations[owner], reviewer=stations[reviewer],
                        district=district, seconds=1800, capacity=1)
        key = world.observe(owner)['field_stewardship_v64']['charters'][-1]['id']
        commands.submit(reviewer, 'field_reply', charter=key, decision='accept')
        if appeal:
            commands.move(APPLICANT, 'valley')
            commands.submit(APPLICANT, 'field_request_pass', charter=key)
            commands.submit(owner, 'field_answer_pass', charter=key, to=APPLICANT, decision='decline')
    return world
