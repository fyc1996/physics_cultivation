"""Correction cohort: visible requirements and consent, same bound actions.

The physical protocol and v1 evidence remain immutable. Requirements are
encoded only after the actor has understood this volume; never read World.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from . import unified_policy as base
from prototype.shared_world.continuation import DAY

CONTENT=Path('docs/game_content/packages/data/ability_library_v0.6.json')
CONTROL_MIN=json.loads(CONTENT.read_text(encoding='utf-8'))['control_training']['normal_growth_min']
SCHEMA='unified-candidate-features/0.2'
EXTRA=('growth_control_requirement_known','growth_control_deficit','growth_control_requirement_met',
       'consent_terms_known','repeatable_access','consent_horizon','ordinary_seat_free')
FEATURES=base.FEATURES+EXTRA
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()
MAX_CANDIDATES=base.MAX_CANDIDATES
options=base.options
select=base.select
feedback=base.feedback
initial_plan=base.initial_plan
digest=base.digest
NEW_VERBS=base.NEW_VERBS


def known_requirement(view):
    c=view['continuation']
    return bool(view['self']['chapter_learned'] or c['theory_seconds']>=c['required_theory_seconds'])


def encode(view,pref,plans,candidates):
    x=base.encode(view,pref,plans,candidates);extra=[];known=known_requirement(view)
    control=view['self']['control'];prep=view['preparation'];now=view['at']
    for q in candidates:
        verb,terms=q['action'] if q['action'] else (None,{})
        consent=verb in ('grant_access','post_reading');repeat=verb=='grant_access';expires=terms.get('expires',now)
        if verb in ('use_access','accept_reading'):
            rows=view['practice']['access'] if verb=='use_access' else view['continuation']['offers']
            key='access' if verb=='use_access' else 'offer'
            offer=next((r for r in rows if r['id']==terms.get(key)),None)
            if offer is not None:consent=True;repeat=verb=='use_access';expires=offer['expires']
        extra.append([float(known),max(0.,(CONTROL_MIN-control)/CONTROL_MIN) if known else 0.,
            float(control>=CONTROL_MIN) if known else 0.,float(consent),float(repeat) if consent else 0.,
            float(np.clip((expires-now)/(360*DAY),0,1)) if consent else 0.,
            max(0.,(prep['ordinary_capacity']-prep['ordinary_occupied'])/max(1,prep['ordinary_capacity']))])
    return np.concatenate((x,np.asarray(extra,np.float32)),axis=1)


def targets(view,pref,plans,candidates):
    p,_=base.targets(view,pref,plans,candidates)
    scores=np.log(np.maximum(p,1e-30))*.25
    # A published full room is a reason to wait, not a physical prohibition.
    # Candidate remains available and World still adjudicates the attempt.
    if view['preparation']['ordinary_occupied']>=view['preparation']['ordinary_capacity']:
        for i,q in enumerate(candidates):
            if q['action'] and q['action'][0] in ('cultivate','breathe','train_control','practice_foundation'):
                scores[i]-=3
    ok=scores>=scores.max()-.4;p=np.exp((scores-scores.max())/.25);p/=p.sum()
    return p.astype(np.float32),ok
