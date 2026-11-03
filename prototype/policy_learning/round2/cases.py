"""Authored before round2 training. Diagnostics are never model-selection data."""
import copy
from experiment import make_scenario,kv


def diagnostic_cases():
    s=make_scenario(99000001,'balanced')
    s.update(hidden_crack=0,borrower_money=100,own_money=30,work_at=240,practice_deadline=285,
             fee=4,deposit=12,duration=60,return_delay=0,other_claim_at=-1,caution=20,prior_loans=0)
    s['personal'].update({k:kv(v) for k,v in dict(goal_income=80,goal_practice=30,goal_help=50,
                    integrity=50,patience=60,reciprocity=60,trust=80,reserve_money=0).items()})
    s['personal'].update(commitment_in=kv(state='not_applicable'),borrower_budget=kv(100,'estimated'),return_estimate=kv(0,'estimated'))
    rows=[('safe_income',copy.deepcopy(s),'accept')]
    urgent=copy.deepcopy(s);urgent.update(work_at=5,practice_deadline=50,fee=0,deposit=0,duration=180,caution=100)
    rows.append(('urgent_self_use',urgent,'decline'))
    for name,income,practice in [('income_priority',100,0),('practice_priority',0,100)]:
        t=copy.deepcopy(s);t.update(work_at=10,practice_deadline=55,fee=8,deposit=12,duration=120)
        t['personal'].update(goal_income=kv(income),goal_practice=kv(practice),goal_help=kv(0))
        rows.append((name,t,'accept' if income else 'decline'))
    promise=copy.deepcopy(s);promise.update(work_at=-1,practice_deadline=240,other_claim_at=30,other_claim_duration=60,duration=180)
    promise['personal'].update(integrity=kv(100),goal_income=kv(50),goal_help=kv(0),commitment_in=kv(29))
    rows.append(('protect_other_arrangement',promise,'decline'))
    for name,trust in [('trusted_requester',90),('distrusted_requester',-80)]:
        t=copy.deepcopy(s);t.update(work_at=-1,fee=2,deposit=4,duration=60,caution=80)
        t['personal'].update(trust=kv(trust),goal_income=kv(30),goal_help=kv(80),reciprocity=kv(80))
        rows.append((name,t,'accept' if trust>0 else 'decline_or_counter'))
    for name,key,new in [('hidden_crack','hidden_crack',1),('hidden_wallet','borrower_money',0),('hidden_return_delay','return_delay',60)]:
        t=copy.deepcopy(s);t[key]=new;rows.append((name,t,'same_as_safe_income'))
    history=copy.deepcopy(s);history.update(work_at=-1,prior_loans=2,return_delay=60,caution=100,duration=180,deposit=0,fee=1)
    history['personal'].update(trust=kv(state='unknown'),goal_income=kv(20),goal_help=kv(20))
    rows.append(('experienced_late_returns',history,'decline_or_counter'))
    false=copy.deepcopy(s);false.update(borrower_money=0)
    rows.append(('false_budget_actual_failure',false,'same_as_safe_income'))
    return rows
