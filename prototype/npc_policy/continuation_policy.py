"""Explicit K-only rule baseline for new goals; no claim of neural coverage."""
import copy
from prototype.shared_world.continuation import DAY,CAP,TARGET

SOURCE='RULE_CONTINUATION_READING'

def choose(view,preference,plan):
    now=view['at'];p=copy.deepcopy(plan);info=view['continuation'];actor=view['actor']
    job=info['ongoing']
    if job:
        if job['price']>1+preference['preparation']//25:
            return ('cancel',{}),now+1,dict(p,status='interrupt_after_budget_reassessment',goal='reconsider_theory_access')
        return None,job['due'],dict(p,status='reading',goal='understand_foundation_theory')
    busy=bool(view['attempt'] or view['preparation']['ongoing'] or view['preparation']['recovery_active'] or view['supply']['ongoing'] or view['information']['ongoing'])
    # The owner can post consent without being a qualified teacher.
    owned=[b for b in info['copies'] if b['owner']==actor and b['holder']==actor]
    posted={o['copy'] for o in info['offers'] if o['status']=='open' and o['expires']>now}
    if owned and owned[0]['id'] not in posted and not busy:
        return ('post_reading',dict(copy=owned[0]['id'],price=2,expires=now+60*DAY)),now+1,dict(p,goal='offer_theory_access',status='posting')
    me=view['self']
    if me['stage']!=TARGET or busy:return None,now+DAY,dict(p,status='other_goal_running')
    remaining=info['required_theory_seconds']-info['theory_seconds']
    if remaining<=0:return None,now+DAY,dict(p,goal='seek_practice_and_assessment',status='theory_understood_practice_not_implemented')
    # Explicit engineering preference, not a physical or moral ban.
    ceiling=1+preference['preparation']//25
    offers=[o for o in info['offers'] if o['owner']!=actor and o['status']=='open' and o['expires']>now and o['price']<=min(ceiling,me['money'])]
    seconds=min(CAP-info['today_seconds'],remaining,DAY-now%DAY)
    p.update(goal='understand_foundation_theory',status='waiting_copy_or_budget')
    if offers and seconds>0:
        offer=min(offers,key=lambda o:(o['price'],o['id']))
        return ('accept_reading',dict(offer=offer['id'],seconds=seconds)),now+seconds,dict(p,status='accept_reading')
    return None,(now//DAY+1)*DAY,p
