"""Physical initial conditions, with no assigned conversations or decisions."""

from .open_sandbox import sandbox
from .open_routes import allocations

PROFILES=('scarce','mixed','ready','mature','surplus','no_supply')


def world(seed,profile):
    if profile in PROFILES[:4]:return sandbox(seed,profile)
    if profile not in PROFILES:raise ValueError('unknown mind52 initial profile')
    result=sandbox(seed,'scarce' if profile=='surplus' else 'ready')
    for actor in sorted(result.state['actors']):
        view=result.observe(actor);lots={r['id']:r['quantity'] for r in view['inventory'] if r['item']=='res.medium_g1'}
        inputs=next(allocations(lots,result.rules.gate['material_quantity']),None)
        if not inputs:continue
        if view['rooms']['occupied']>=view['rooms']['capacity']:result.advance(125*86400)
        result.command('initial52.start.'+actor,actor,'start_with_lots',inputs=inputs)
    result.advance(125*86400)
    for actor in sorted(result.state['actors']):
        view=result.observe(actor)
        if view['self']['mana']<view['self']['mana_capacity'] and not result._busy(actor):
            receipt=result.command('initial52.breath.'+actor,actor,'breathe',seconds=7*86400)
            if receipt['accepted']:result.advance(7*86400)
    return result
