"""Versioned personal fee estimates and relational consent preferences."""
import hashlib,json
import numpy as np
from . import unified_policy_v2 as prior
from . import learning_budget_policy as budget
from prototype.shared_world.continuation import CAP

SCHEMA='unified-candidate-features/0.3'
EXTRA=('fee_known','completion_cost_known','completion_cost','after_choice_cost','completion_funds_gap',
       'budget_trap','can_wait_full','paid_short','permission_preference_known','permission_preference_match')
FEATURES=prior.FEATURES+EXTRA
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()
MAX_CANDIDATES=prior.MAX_CANDIDATES
options=prior.options;select=prior.select;feedback=prior.feedback;initial_plan=prior.initial_plan
digest=prior.digest;NEW_VERBS=prior.NEW_VERBS;targets=budget.targets


def encode(view,pref,plans,candidates):
    x=prior.encode(view,pref,plans,candidates);extra=[]
    remaining=max(0,view['continuation']['required_theory_seconds']-view['continuation']['theory_seconds'])
    for q in candidates:
        f=budget.facts(view,q);action=q['action'];verb,terms=action if action else (None,{})
        permission=verb in ('grant_access','post_reading') and type(pref.get('standing_access')) is bool
        known=f['estimate_known']
        extra.append([f['fee_known'],known,(f['completion_cost']/40 if known else 0),
            (f['after_choice_cost']/40 if known else 0),
            (max(0,f['completion_cost']-view['self']['money'])/40 if known else 0),
            f['short_fee_trap'],f['can_wait_for_full_segment'],
            bool(f['fee_known'] and f['price']>0 and 0<terms.get('seconds',0)<min(CAP,remaining)),
            permission,permission and (verb=='grant_access')==pref['standing_access']])
    result=np.concatenate((x,np.clip(np.asarray(extra,np.float32),-4,4)),axis=1)
    if result.shape!=(len(candidates),len(FEATURES)) or not np.isfinite(result).all():raise ValueError('budget feature protocol')
    return result
