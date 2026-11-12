"""Personal observations about a particular learning copy; never World truth."""
import numpy as np
from . import unified_policy_v3 as previous

SCHEMA='personal-learning-copy-knowledge/0.1'
READ_VERBS=('self_study','use_access','accept_reading')

def timestamp(value):return type(value) is int and value>=0

def facts(view,candidate):
    result=dict(applicable=False,copy_known=False,copy_id=None,occupancy='NOT_APPLICABLE',evidence=[],
        visible_running_quote=False,own_reading_busy=False,owned_copy_away=False,busy_until=None,latest_release_at=None,release_notice=None)
    action=candidate.get('action')
    if not action or action[0] not in READ_VERBS:return result
    result.update(applicable=True,occupancy='UNKNOWN');verb,terms=action;now=view['at']
    if not timestamp(now):raise ValueError('personal access observation time')
    if verb=='self_study':
        book=next((b for b in view['continuation']['copies'] if b['id']==terms.get('copy')),None)
        copy_id=book['id'] if book else None
    else:
        rows=view['practice']['access'] if verb=='use_access' else view['continuation']['offers'];key='access' if verb=='use_access' else 'offer'
        quote=next((q for q in rows if q['id']==terms.get(key)),None);copy_id=quote.get('copy') if quote else None
    if not isinstance(copy_id,str) or not copy_id:return result
    result.update(copy_known=True,copy_id=copy_id)
    def evidence(kind,reference):result['evidence'].append(dict(kind=kind,reference=reference,observed_at=now))
    for quote in view['continuation']['offers']:
        # Expiry closes future acceptance; an accepted reading can continue.
        if quote['copy']==copy_id and quote['status']=='running':
            result['visible_running_quote']=True;evidence('observed_public_running_quote',quote['id'])
    job=view['continuation']['ongoing']
    if job and job['copy']==copy_id and timestamp(job.get('due')) and job['due']>now:
        result.update(own_reading_busy=True,busy_until=job['due']);evidence('own_ongoing_reading',job['id'])
    for book in view['continuation']['copies']:
        if book['id']==copy_id and book['owner']==view['actor'] and book['holder']!=book['owner']:
            result['owned_copy_away']=True;evidence('observed_owned_copy_away',book['id'])
    if result['evidence']:result['occupancy']='KNOWN_BUSY'
    signals=[m for m in view['responsive']['messages'] if m.get('kind')=='copy_available' and m.get('copy')==copy_id
        and timestamp(m.get('received_at')) and m['received_at']<=now]
    if signals:
        last=max(enumerate(signals),key=lambda pair:(pair[1]['received_at'],pair[0]))[1]
        result.update(latest_release_at=last['received_at'],release_notice=last['id'])
    return result

def targets(view,pref,plans,candidates):
    probability,acceptable=previous.targets(view,pref,plans,candidates)
    busy=[facts(view,q)['occupancy']=='KNOWN_BUSY' for q in candidates]
    if not any(busy):return probability.copy(),acceptable.copy()
    scores=np.log(np.maximum(probability,1e-30))*.25
    scores[np.asarray(busy,bool)]-=3
    acceptable=scores>=scores.max()-.4
    probability=np.exp((scores-scores.max())/.25);probability/=probability.sum()
    return probability.astype(np.float32),acceptable
