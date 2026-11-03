"""Versioned K-only strategy candidates. No World or model/teacher imports."""
import copy
import hashlib
import json

import numpy as np
from prototype.shared_world import procurement_policy as procurement
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.tools.validate_supply import quantity

SCHEMA='g1-candidate-policy/0.2'
DAY=86400
KINDS=('advance','complete','incremental','exit','wait_short','wait_long','continue','cancel','terminal')
VERBS=('none','start','recover','pause_recovery','resume','cancel','cultivate','breathe','train_control',
       'tend','harvest','sow','draw_water','make','sell','accept','accept_set')
BASE=('progress','control','mana_ratio','money','owned_fresh','owned_unknown_date','owned_label_known',
      'own_remaining_days','own_remaining_known','room_free','preference','budget_left','deadline_left',
      'plan_known','backlash','busy','grower','maker','consumer','market_quantity','market_min_price',
      'market_price_known','last_receipt_known','last_rejected','blocked','collecting','liquidating','exited','ready',
      'mode_complete','mode_incremental')
TAIL=('buy_quantity','buy_cost','covers_deficit','review_days','selected_complete','selected_incremental',
      'selected_remaining_days','selected_date_known')
FEATURES=BASE+tuple('kind_'+x for x in KINDS)+tuple('verb_'+x for x in VERBS)+TAIL
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()


def normalized(plan,at):
    result=copy.deepcopy(plan)
    procurement._receipt(result,at,DAY)
    result.setdefault('t0',at)
    return result


def project(view,erase_dates=False):
    """Declared input-erasure stress profile; raw World.K is separately kept.

    The fixed actor/lot hash removes observations only, never adds W facts.
    This is training/validation augmentation, not a finished perception model.
    """
    if not erase_dates:return view
    result=copy.deepcopy(view)
    for row in result['inventory']+result['offers']:
        lot=row.get('lot',row['id'])
        if row['item']==MEDIUM and hashlib.sha256((view['actor']+'/'+lot).encode()).digest()[0]%5==0:
            row['label_made_at']=None;row['label_evidence']='explicit_observation_erasure'
    result['evidence']['date_projection']='declared_erasure_not_hidden_truth'
    return result


def _candidate(kind,action,review,status,plan):
    result=copy.deepcopy(plan);result['status']=status
    return dict(kind=kind,action=action,review=review,status=status,plan=result)


def options(view,pref,plan):
    """Create proposals in isolation. Only caller's selected plan is committed."""
    now=view['at'];me=view['self'];base=normalized(plan,now)
    proposed=copy.deepcopy(base)
    action,review,status=procurement.choose(view,pref,proposed,DAY)
    if not me['alive'] or (me['stage']=='realm.foundation.early' and not view['attempt']):
        return [_candidate('terminal',action,review,status,proposed)]
    if view['attempt'] and view['attempt']['phase']=='paused':
        result=[]
        if view['rooms']['occupied']<view['rooms']['capacity']:
            result.append(_candidate('advance',('resume',{}),now+1,'model_resume_stabilization',base))
        return result+[_candidate('wait_short',None,now+DAY,'model_wait_short',base),
                       _candidate('wait_long',None,now+7*DAY,'model_wait_long',base)]
    busy=bool(view['supply']['ongoing'] or view['preparation']['ongoing'] or
              view['preparation']['recovery_active'] or view['attempt'])
    if busy:
        verb='pause_recovery' if view['preparation']['recovery_active'] else 'cancel'
        return [_candidate('continue',action,review,status,proposed),
                _candidate('cancel',(verb,{}),now+1,'model_interrupt',base)]
    result=[]
    eligible=(view['supply']['role']=='consumer' and not view['backlash_present'] and me['progress']==10000 and
              me['mana']>=(me['mana_capacity']*4+4)//5 and quantity(view,MEDIUM)<4)
    p=proposed.get('procurement')
    if eligible and p and p['phase'] not in ('liquidating','exited'):
        template=copy.deepcopy(proposed)
        # The first proposal may have reserved an UNISSUED purchase. Discard
        # only that proposal, keeping already processed real receipts.
        template['procurement']['pending']=None
        for kind,mode in (('complete','complete_set'),('incremental','incremental')):
            branch=copy.deepcopy(template);branch['procurement']['mode']=mode
            a,r,s=procurement.choose(view,pref,branch,DAY)
            result.append(_candidate(kind,a,r,s,branch))
        if quantity(view,MEDIUM)>0:
            branch=copy.deepcopy(template);branch['procurement'].update(phase='liquidating',reason='strategy_exit')
            a,r,s=procurement.choose(view,pref,branch,DAY)
            result.append(_candidate('exit',a,r,s,branch))
    elif action is not None or (p and p['phase'] in ('liquidating','exited')):
        result.append(_candidate('advance',action,review,status,proposed))
    result.extend([_candidate('wait_short',None,now+DAY,'model_wait_short',base),
                   _candidate('wait_long',None,now+7*DAY,'model_wait_long',base)])
    return result


def facts(view,candidate):
    action=candidate['action'];verb=action[0] if action else 'none'
    ids=action[1]['offers'] if verb=='accept_set' else [action[1]['offer']] if verb=='accept' else []
    by_id={o['id']:o for o in view['offers']}
    selected=[by_id[key] for key in ids]
    dates=[o['label_made_at'] for o in selected if o['label_made_at'] is not None]
    return dict(verb=verb,quantity=sum(o['quantity'] for o in selected if o['item']==MEDIUM),
                cost=sum(o['price'] for o in selected),date_known=bool(selected) and len(dates)==len(selected),
                remaining=min((180-(view['at']-date)/DAY for date in dates),default=0))


def encode(view,pref,plan,candidates):
    me=view['self'];now=view['at'];own=[l for l in view['inventory'] if l['item']==MEDIUM and l['quantity']>0]
    fresh=quantity(view,MEDIUM);dates=[l['label_made_at'] for l in own if l['label_made_at'] is not None]
    public=[o for o in view['offers'] if o['status']=='open' and o['maker']!=view['actor'] and
            o['item']==MEDIUM and o['label_made_at'] is not None and 0<=now-o['label_made_at']<180*DAY]
    personal=normalized(plan,now).get('procurement') or {}
    receipt=plan.get('last_receipt');role=view['supply']['role']
    c=dict(progress=me['progress']/10000,control=me['control']/100,mana_ratio=me['mana']/max(1,me['mana_capacity']),
        money=me['money']/40,owned_fresh=fresh/4,owned_unknown_date=sum(l['quantity'] for l in own if l['label_made_at'] is None)/4,
        owned_label_known=len(dates)==len(own),own_remaining_days=min((180-(now-d)/DAY for d in dates),default=0)/180,
        own_remaining_known=bool(dates),room_free=(view['rooms']['capacity']-view['rooms']['occupied'])/max(1,view['rooms']['capacity']),
        preference=pref['preparation']/100,budget_left=(personal.get('budget',min(me['money'],12))-personal.get('spent',0))/12,
        deadline_left=(personal.get('deadline',now)-now)/(90*DAY),plan_known=bool(personal),
        backlash=view['backlash_present'],busy=bool(view['supply']['ongoing'] or view['preparation']['ongoing'] or view['attempt'] or view['preparation']['recovery_active']),
        grower=role=='grower',maker=role=='maker',consumer=role=='consumer',market_quantity=sum(o['quantity'] for o in public)/16,
        market_min_price=min((o['price']/o['quantity'] for o in public),default=0)/12,market_price_known=bool(public),
        last_receipt_known=receipt is not None,last_rejected=receipt is not None and not receipt['accepted'],blocked=personal.get('blocked',0)/10,
        **{phase:personal.get('phase')==phase for phase in ('collecting','liquidating','exited','ready')},
        mode_complete=personal.get('mode')=='complete_set',mode_incremental=personal.get('mode')=='incremental')
    result=[]
    for candidate in candidates:
        f=facts(view,candidate);p=candidate['plan'].get('procurement') or {}
        values={**c,**{'kind_'+kind:candidate['kind']==kind for kind in KINDS},
                **{'verb_'+verb:f['verb']==verb for verb in VERBS},
                'buy_quantity':f['quantity']/4,'buy_cost':f['cost']/12,
                'covers_deficit':f['quantity']>=max(1,4-fresh),
                'review_days':(candidate['review']-now)/(30*DAY),
                'selected_complete':p.get('mode')=='complete_set','selected_incremental':p.get('mode')=='incremental',
                'selected_remaining_days':f['remaining']/180,'selected_date_known':f['date_known']}
        result.append([max(-4,min(4,float(values[name]))) for name in FEATURES])
    x=np.asarray(result,dtype=np.float32)
    if x.shape!=(len(candidates),len(FEATURES)) or not np.isfinite(x).all():raise ValueError('G1 feature shape/nonfinite')
    return x
