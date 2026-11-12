"""Prepare paired research worlds through the native command interface."""

from ..cultivation_runtime_v64_research import SocialWorld
from .collect_experience_v59 import Commands


A, B, C = 'actor.0', 'actor.1', 'actor.2'


def fixture(seed=31):
    world = SocialWorld.fixture(count=4, seed=seed)
    commands = Commands(world, 'research.setup')
    for actor in (A, B):
        commands.move(actor, 'valley')

    def lot(actor, item):
        return next(row['id'] for row in world.observe(actor)['inventory']
                    if row['item'] == item and row['quantity'])

    for item, quantity in (('res.rice', 2), ('res.clean_water', 1)):
        command = commands.submit(B, 'social_propose', to=A, kind='gift', ttl=60,
                                  terms=dict(lot=lot(B, item), quantity=quantity))
        commands.submit(A, 'social_respond', proposal=command, version=1, decision='accept')
    baskets = {role: [dict(lot=lot(actor, 'res.rice'), quantity=2),
                      dict(lot=lot(actor, 'res.clean_water'), quantity=1)]
               for role, actor in (('initiator', A), ('recipient', B))}
    proposal = commands.submit(A, 'society_propose', to=B, kind='cooperation', ttl=3600,
        terms=dict(recipe='compost', seconds=600, materials=baskets, initiator_units=2))
    commands.submit(B, 'society_respond', proposal=proposal, version=1, decision='accept')
    return world, world.state['social_v55']['proposals'][proposal]['agreement']
