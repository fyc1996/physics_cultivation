"""K-only current-quote estimates, not guarantees or physical restrictions.

This is a separate teacher/analysis module. Existing v2 checkpoints, features,
candidate IDs and World execution are immutable; deployment needs a new course.
"""
import math
import numpy as np
from . import unified_policy_v2 as prior
from prototype.shared_world.continuation import CAP,DAY

SCHEMA='personal-learning-budget/0.1'


def facts(view,candidate):
    result=dict(fee_known=False,price=None,estimate_known=False,completion_cost=None,
        after_choice_cost=None,short_fee_trap=False,can_wait_for_full_segment=False,
        estimate_basis=None)
    action=candidate.get('action')
    if not action:return result
    verb,terms=action
    if verb not in ('self_study','use_access','accept_reading'):return result
    remaining=max(0,view['continuation']['required_theory_seconds']-view['continuation']['theory_seconds'])
    seconds=terms['seconds'];repeat=False;expiry=None
    if verb=='self_study':
        if not any(b['id']==terms['copy'] and b['owner']==view['actor'] and b['holder']==view['actor'] for b in view['continuation']['copies']):return result
        price=0;repeat=True
    else:
        rows=view['practice']['access'] if verb=='use_access' else view['continuation']['offers']
        ref=terms['access' if verb=='use_access' else 'offer']
        quote=next((r for r in rows if r['id']==ref),None)
        if quote is None:return result
        price=quote['price'];expiry=quote['expires']
        repeat=verb=='use_access' and quote.get('revoked_at') is None and expiry>view['at']
    result.update(fee_known=True,price=price)
    if not repeat:return result
    cost=math.ceil(remaining/CAP)*price
    after=(price if remaining else 0)+math.ceil(max(0,remaining-seconds)/CAP)*price
    next_slot=(view['at']//DAY+1)*DAY
    can_wait=bool(expiry is not None and expiry>=next_slot+min(CAP,remaining))
    result.update(estimate_known=True,completion_cost=cost,after_choice_cost=after,
        short_fee_trap=bool(0<seconds<min(CAP,remaining) and cost<=view['self']['money']<after),
        can_wait_for_full_segment=can_wait,estimate_basis='remaining complete daily segments at current known quote; availability not guaranteed')
    return result


def targets(view,pref,plans,candidates):
    p,_=prior.targets(view,pref,plans,candidates)
    scores=np.log(np.maximum(p,1e-30))*.25
    for i,candidate in enumerate(candidates):
        f=facts(view,candidate)
        if f['short_fee_trap'] and f['can_wait_for_full_segment']:scores[i]-=3
    acceptable=scores>=scores.max()-.4
    p=np.exp((scores-scores.max())/.25);p/=p.sum()
    return p.astype(np.float32),acceptable
