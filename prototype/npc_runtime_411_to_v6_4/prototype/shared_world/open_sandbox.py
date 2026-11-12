"""Initial conditions only; no objectives, scheduled encounters or scripted interventions."""

import random

from .g1_execution import MEDIUM
from .open_social import OpenWorld


PROFILES = ('mature', 'mixed', 'ready', 'scarce')


def sandbox(seed, profile):
    if profile not in PROFILES:
        raise ValueError('unknown sandbox profile')
    rng = random.Random(seed)
    people = rng.sample([f'actor.{index}' for index in range(4)], 4) if profile in ('ready', 'scarce') else []
    world = OpenWorld.fixture(count=4, seed=seed, rooms=2, practice_source=True, notice_delay=300,
                              redistribute=True,
                              owner='actor.2' if profile == 'mature' else f'actor.{rng.randrange(4)}')
    if profile == 'scarce':
        _redistribute_initial_medium(world, dict(zip(people[:2], people[2:])))
    if profile == 'mixed':
        for actor in rng.sample(sorted(world.state['actors']), 2):
            world.state['actors'][actor]['progress'] = rng.randrange(6000, 9500)
        world.validate()
    return world


def _redistribute_initial_medium(world, destinations):
    state = world.state
    if state['receipts'] or state['events']:
        raise ValueError('initial medium distribution requires an untouched world')
    information = state['information']
    for lot in state['lots'].values():
        source, lot_id = lot['owner'], lot['id']
        if lot['item'] != MEDIUM or source not in destinations:
            continue
        target = destinations[source]
        lot['owner'] = information['initial_holders'][lot_id] = target
        for name in ('initial_labels', 'labels'):
            ledger = information[name]
            ledger[target][lot_id] = ledger[source].pop(lot_id)
    information['initial_declaration_sha256'] = world._initial_digest(information)
    world.validate()
