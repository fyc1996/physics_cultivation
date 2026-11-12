"""Prepare a native wound without prescribing either participant's response."""

from ..cultivation_runtime_v64_assisted_recovery import SocialWorld
from ..open_routes import allocations
from .collect_experience_v59 import Commands


PATIENT, HELPER = 'actor.0', 'actor.1'


def fixture(seed=31):
    world = SocialWorld.fixture(count=4, seed=seed)
    world.state['actors'][PATIENT]['recovery_learned'] = False
    commands = Commands(world, 'assisted_recovery.fixture')
    commands.move(PATIENT, 'valley')
    commands.move(HELPER, 'valley')
    lots = {lot['id']: lot['quantity'] for lot in world.observe(PATIENT)['inventory']
            if lot['item'] == 'res.medium_g1'}
    commands.submit(PATIENT, 'start_with_lots', inputs=next(allocations(lots, 4)), assistance='guard.0')
    world.advance(30*86400)
    commands.submit(PATIENT, 'cancel')
    return world
