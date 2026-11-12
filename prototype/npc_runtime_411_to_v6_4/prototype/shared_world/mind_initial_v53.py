"""Stage coverage prepared only through auditable world commands.

Prepared profiles are controlled training fixtures, never natural-world results.
"""
from copy import deepcopy
from .mind_initial_v52 import world as previous,PROFILES as NATURAL
from .continuation import DAY,THEORY
from .g1_execution import TARGET

PROFILES=NATURAL+('near_theory','fresh_practice','near_practice')


def world(seed,profile):
    if profile in NATURAL:return previous(seed,profile)
    if profile not in PROFILES:raise ValueError('unknown mind53 initial profile')
    failures=[]
    for offset in range(16):
        w=previous(seed+100000*offset,'surplus')
        if any(p['stage']==TARGET for p in w.state['actors'].values()):break
        failures.append(deepcopy(w.state))
    else:raise ValueError('no actual stable body in bounded stage sampling')
    w.mind53_preparation=dict(group_seed=seed,physical_seed=w.state['seed'],rejected_worlds=failures,
        controlled=True,reason='condition only on actual stable foundation, never policy behavior')
    serial=0
    def command(actor,verb,**terms):
        nonlocal serial
        serial+=1;r=w.command(f'initial53.{serial}',actor,verb,**terms)
        if not r['accepted']:raise ValueError(f'stage preparation {actor} {verb}: {r}')
        return r
    stable=[a for a in sorted(w.state['actors']) if w.state['actors'][a]['stage']==TARGET]
    if not stable:raise ValueError('no actual stable body for stage preparation')
    copy=next(iter(w.state['continuation']['copies'].values()));actor=copy['owner'] if copy['owner'] in stable else stable[0]
    source=next(iter(w.state['practice']['sources'].values()))
    command(source['owner'],'publish_practice',source=source['id'])
    access=None
    if actor!=copy['owner']:
        access=command(copy['owner'],'grant_access',copy=copy['id'],price=0,expires=w.state['now']+360*DAY)['reference']
    target=THEORY-28800 if profile=='near_theory' else THEORY
    while w.state['continuation']['theory'][actor]<target:
        left=w._learning_left(actor)
        if left<=0:w.advance(DAY-w.state['now']%DAY);continue
        seconds=min(left,target-w.state['continuation']['theory'][actor])
        command(actor,'use_access' if access else 'self_study',**(dict(access=access,seconds=seconds) if access else dict(copy=copy['id'],seconds=seconds)))
        w.advance(seconds)
    if profile=='near_practice':
        while w.state['practice']['progress'][actor]<480*3600-28800:
            left=w._learning_left(actor)
            if left<=0:w.advance(DAY-w.state['now']%DAY);continue
            if w.state['actors'][actor]['mana']<w.practice_rules['start_mana']:
                command(actor,'breathe',seconds=7*DAY);w.advance(7*DAY);continue
            evidence=w.state['practice']['evidence'][actor]
            exercise=next((k for k in w.practice_rules['exercises'] if k not in evidence),next(iter(w.practice_rules['exercises'])))
            definition=w.practice_rules['exercises'][exercise];seconds=min(left,480*3600-28800-w.state['practice']['progress'][actor])
            command(actor,'practice_foundation',source=source['id'],exercise=exercise,seconds=seconds,
                    pulse=definition['pulse'],route=definition['route'],vent=True);w.advance(seconds)
    if w._learning_left(actor)<=0:w.advance(DAY-w.state['now']%DAY)
    w.validate();return w
