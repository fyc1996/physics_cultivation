"""Explicit, non-gold K-only multi-answer rubric; no World or future values."""
import numpy as np
from . import g1_information_policy as legacy
from .unified_policy import candidate_facts
from prototype.shared_world.continuation import CAP,TARGET


def targets(view,pref,plans,candidates):
    scores=np.full(len(candidates),-.2,dtype=np.float32)
    ids=[i for i,c in enumerate(candidates) if c['domain']=='g1']
    if ids:
        subset=[dict(candidates[i],plan=candidates[i]['plan']['g1']) for i in ids]
        p,_=legacy.targets(view,pref,plans.get('g1',{}),subset)
        # Preserve the established G1 utility scale instead of treating one
        # old model's predicted logits as a new course label.
        from .g1_labels import utilities
        values=utilities(view,pref,plans.get('g1',{}),subset)
        for j,i in enumerate(ids):scores[i]=values[j]
        for j,i in enumerate(ids):
            verb=candidate_facts(view,candidates[i])['verb']
            if verb in ('read_label','start_with_lots'):scores[i]=float(np.log(max(1e-8,p[j]))*.25+1.7)
    me=view['self'];q=view['practice'];current=view['continuation']['ongoing']
    for i,c in enumerate(candidates):
        f=candidate_facts(view,c);verb=f['verb']
        if c['kind']=='terminal':scores[i]=0
        if c['kind']=='continue':scores[i]=2.4
        if c['kind']=='wait_short':scores[i]=0
        if c['kind']=='wait_long':scores[i]=-.2
        if c['kind']=='cancel':scores[i]=-1.5
        if c['domain']=='g1':continue
        if verb=='publish_practice':scores[i]=1.9
        elif verb=='unpublish_practice':scores[i]=-.5
        elif verb=='grant_access':scores[i]=2.1 if pref.get('standing_access') else .6
        elif verb=='post_reading':scores[i]=1.6 if not pref.get('standing_access') else .7
        elif verb=='revoke_access':scores[i]=-.7
        elif verb in ('self_study','use_access','accept_reading'):
            scores[i]=2.1-.12*f['price']
            ceiling=1+pref['preparation']//25
            if f['price']>ceiling:scores[i]-=.9*(f['price']-ceiling)
            remaining=view['continuation']['required_theory_seconds']-view['continuation']['theory_seconds']
            if f['price']>0 and f['seconds']<min(CAP,remaining):scores[i]-=2
        elif verb=='practice_foundation':
            scores[i]=1.9+.15*pref['preparation']/100+.2*f['new_assessment']
            if q['progress_seconds']==q['required_practice_seconds'] and not f['new_assessment']:scores[i]=-.5
            if me['mana']<3:scores[i]-=.6
        elif verb=='train_control':scores[i]=1.9+.15*(1-pref['preparation']/100) if me['control']<20 else .2
        elif verb=='breathe':scores[i]=2. if me['mana']<3 else .3
        elif verb=='cultivate':scores[i]=2.1
        elif verb in ('sell','accept'):scores[i]=1.5
        elif verb in ('cancel','pause_recovery') and current and current['price']>1+pref['preparation']//25:scores[i]=2.6
    from .unified_policy import current_goal
    goal=current_goal(plans)
    if goal is not None:
        for i,c in enumerate(candidates):
            if c['goal']==goal:scores[i]+=.25
    acceptable=scores>=scores.max()-.4
    p=np.exp((scores-scores.max())/.25);p/=p.sum()
    return p.astype(np.float32),acceptable
