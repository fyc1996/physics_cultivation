"""Independent copy-knowledge feature protocol; old144/checkpoint411 unchanged."""
import hashlib,json
import numpy as np
from . import unified_policy_v3 as previous
from . import learning_access_policy as access
from prototype.shared_world.continuation import DAY

SCHEMA='unified-candidate-features/0.4'
# Times are relative world days clipped to [0,4], with separate known masks.
EXTRA=('learning_copy_known','copy_known_busy','release_signal_known','release_signal_age_days')
FEATURES=previous.FEATURES+EXTRA
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()
MAX_CANDIDATES=previous.MAX_CANDIDATES
options=previous.options;select=previous.select;feedback=previous.feedback;initial_plan=previous.initial_plan
digest=previous.digest;NEW_VERBS=previous.NEW_VERBS;targets=access.targets

def encode(view,pref,plans,candidates):
    base=previous.encode(view,pref,plans,candidates);extra=[]
    for q in candidates:
        f=access.facts(view,q);release=f['latest_release_at']
        extra.append([f['copy_known'],f['occupancy']=='KNOWN_BUSY',release is not None,
            (view['at']-release)/DAY if release is not None else 0])
    result=np.concatenate((base,np.clip(np.asarray(extra,np.float32),0,4)),axis=1)
    if result.shape!=(len(candidates),len(FEATURES)) or not np.isfinite(result).all():raise ValueError('access feature protocol')
    return result
