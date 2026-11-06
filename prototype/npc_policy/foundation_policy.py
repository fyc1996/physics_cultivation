"""Personal-K reference policy for bounded D7.2B; not a trained new goal."""
import copy
from . import responsive_policy as previous
from prototype.shared_world.continuation import DAY,CAP,TARGET

SOURCE='RULE_FOUNDATION_PRACTICE'


def choose(view,pref,plan):
    p=copy.deepcopy(plan);now=view['at'];me=view['self'];actor=view['actor'];c=view['continuation'];q=view['practice']
    if not me['alive']:return None,now+365*DAY,dict(p,status='inactive')
    if q['ongoing']:return None,q['ongoing']['due'],dict(p,goal='practice_current_chapter',status='actual_practice_running')
    if previous.busy(view):
        if c['ongoing']:return previous.choose(view,pref,p)
        job=view['preparation']['ongoing']
        return None,job['due'] if job else now+DAY,dict(p,status='other_goal_running')
    owned_sources=[source for source in q['sources'] if source['owner']==actor and not source['published']]
    if owned_sources and pref['preparation']>=30:
        return ('publish_practice',dict(source=owned_sources[0]['id'])),now+1,dict(p,goal='open_finite_self_study_facility',status='publish_owned_procedure')
    owned=[b for b in c['copies'] if b['owner']==actor and b['holder']==actor]
    licensed={a['copy'] for a in q['access'] if a['revoked_at'] is None and a['expires']>now}
    if owned and owned[0]['id'] not in licensed and pref.get('standing_access',False):
        return ('grant_access',dict(copy=owned[0]['id'],price=2,expires=now+360*DAY)),now+1,dict(p,goal='rent_owned_copy_with_preconsent',status='grant_standing_access')
    if me['stage']!=TARGET or view['attempt']:return previous.choose(view,pref,p)
    remaining=c['required_theory_seconds']-c['theory_seconds'];seconds=min(q['available_seconds'],remaining)
    if remaining>0:
        if not owned and seconds>0:
            ceiling=1+pref['preparation']//25
            offers=[a for a in q['access'] if a['owner']!=actor and a['revoked_at'] is None and a['expires']>now and a['price']<=min(ceiling,me['money'])]
            if offers:
                a=min(offers,key=lambda a:(a['price'],a['id']))
                if a['price']==0 or seconds>=min(CAP,remaining):
                    return ('use_access',dict(access=a['id'],seconds=seconds)),now+seconds,dict(p,goal='understand_foundation_theory',status='accept_standing_segment')
        return previous.choose(view,pref,p)
    if me['chapter_learned'] and me['control']>=20:
        if me['progress']>=10000:return None,now+30*DAY,dict(p,goal='seek_next_actual_gate',status='next_gate_not_bound')
        return ('cultivate',dict(seconds=30*DAY)),now+30*DAY,dict(p,goal='accumulate_current_realm',status='actual_native_growth')
    sources=[s for s in q['sources'] if s['published']]
    if not sources:return None,now+DAY,dict(p,goal='seek_real_practice_source',status='operational_source_unavailable')
    seconds=q['available_seconds']
    if seconds<=0:return None,(now//DAY+1)*DAY,dict(p,status='daily_learning_budget_spent')
    if q['tool_occupied']>=q['tool_capacity']:return None,now+DAY,dict(p,status='wait_for_real_calibrator')
    if view['preparation']['ordinary_occupied']>=view['preparation']['ordinary_capacity']:return None,now+DAY,dict(p,status='wait_for_real_seat')
    if (pref['preparation']<50 or me['chapter_learned']) and me['control']<20:
        return ('train_control',dict(seconds=seconds)),now+seconds,dict(p,goal='train_current_realm_control',status='guided_control')
    if me['mana']<3:
        return ('breathe',dict(seconds=8*3600)),now+8*3600,dict(p,goal='restore_actual_mana_for_practice',status='actual_recovery_not_practice')
    exercises=q.get('procedure',{});missing=[e for e in exercises if e not in q['evidence']]
    exercise=missing[0] if missing else sorted(exercises)[(q['progress_seconds']//CAP)%len(exercises)]
    definition=exercises[exercise];remaining=q['required_practice_seconds']-q['progress_seconds']
    seconds=min(seconds,max(3600,remaining))
    return ('practice_foundation',dict(source=sources[0]['id'],exercise=exercise,seconds=seconds,pulse=definition['pulse'],route=definition['route'],vent=True)),now+seconds,dict(p,goal='learn_current_realm_operations',status='actual_guided_practice')


def watch_kinds(view,action=None,receipt=None):
    if view['practice']['ongoing'] or previous.busy(view):return []
    if action and receipt and receipt['accepted'] and action[0] in ('practice_foundation','train_control','use_access'):return []
    kinds=previous.watch_kinds(view,action,receipt)
    if not view['self']['alive'] or not kinds:return kinds
    if view['self']['stage']==TARGET and not view['self']['chapter_learned']:
        kinds+=['practice_source','practice_tool_available']
        if view['continuation']['theory_seconds']<view['continuation']['required_theory_seconds']:kinds+=['access_offer','access_closed']
    return sorted(set(kinds))

deliver_wakes=previous.deliver_wakes
