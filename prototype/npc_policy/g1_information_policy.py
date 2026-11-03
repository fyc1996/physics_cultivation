"""K-only information choices and explicit lots, layered on frozen D5 primitives."""
import copy
import hashlib
import json
import numpy as np
from . import g1_contract as old
from .g1_labels import utilities as old_utilities
from prototype.shared_world.g1_execution import MEDIUM

SCHEMA='g1-information-policy/0.1'
EXTRA=('own_total','readable_unknown_count','label_read_once_count','failed_combinations','info_busy',
       'kind_read','kind_risk','verb_read','verb_explicit','selected_units','selected_unknown_units',
       'selected_suspect_units','selected_expired_units')
FEATURES=old.FEATURES+EXTRA
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()
DAY=old.DAY


def held(view):return [l for l in view['inventory'] if l['item']==MEDIUM and l['quantity']>0]
def fresh(view,lot):return lot['label_made_at'] is not None and 0<=view['at']-lot['label_made_at']<180*DAY
def suspects(view):return {e['lot'] for failure in view['information']['failures'] for e in failure['inputs']}


def select_inputs(view,known_only=False):
    bad=suspects(view)
    lots=[l for l in held(view) if not known_only or fresh(view,l)]
    lots.sort(key=lambda l:(l['id'] in bad,0 if fresh(view,l) else 1 if l['label_made_at'] is None else 2,
                            -(l['label_made_at'] or 0),l['id']))
    result=[];need=4
    for lot in lots:
        take=min(need,lot['quantity']);result.append(dict(lot=lot['id'],quantity=take));need-=take
        if not need:return result
    return None


def readable(view):
    labels=view['information']['labels']
    return [l for l in held(view) if l['label_made_at'] is None and labels.get(l['id'],{}).get('source')!='mark_read']


def options(view,pref,plan):
    now=view['at'];base=old.normalized(plan,now);job=view['information']['ongoing']
    if job:
        return [old._candidate('continue',None,job['due'],'reading_mark',base),
                old._candidate('cancel',('cancel',{}),now+1,'cancel_mark_read',base)]
    result=[]
    for candidate in old.options(view,pref,base):
        c=copy.deepcopy(candidate);action=c['action']
        if action and action[0]=='start':
            chosen=select_inputs(view,True)
            if chosen is None:continue
            c['action']=('start_with_lots',dict(inputs=chosen,**action[1]))
        result.append(c)
    me=view['self']
    busy=bool(view['supply']['ongoing'] or view['preparation']['ongoing'] or view['attempt'] or view['preparation']['recovery_active'])
    if busy or not me['alive'] or me['stage']=='realm.foundation.early':return result
    if view['supply']['role']!='consumer':return result
    additions=[]
    read=readable(view)
    if read:
        additions.append(old._candidate('read',('read_label',dict(lot=read[0]['id'])),now+1,'inspect_actual_mark',base))
    ready=(not view['backlash_present'] and me['progress']==10000 and me['chapter_learned'] and me['control']>=40 and
           me['mana']>=(me['mana_capacity']*4+4)//5 and view['rooms']['occupied']<view['rooms']['capacity'])
    chosen=select_inputs(view)
    if ready and chosen and not any(c['action'] and c['action'][0]=='start_with_lots' and
                                   c['action'][1]['inputs']==chosen for c in result):
        additions.append(old._candidate('risk',('start_with_lots',dict(inputs=chosen)),now+1,'attempt_uncertain_chosen_material',base))
    # Keep a small representative shortlist, never remove read/risk or all
    # waiting choices. This limits recall, not physical permissions.
    result=additions+result
    if len(result)>5:result=[c for c in result if c['kind']!='wait_long']
    if len(result)>5:result=[c for c in result if not(c['kind']=='incremental' and c['action'] is None)]
    if len(result)>5:result=[c for c in result if c['kind']!='exit']
    if len(result)>5:raise ValueError('informed candidate cap')
    return result


def details(view,candidate):
    action=candidate['action'];entries=action[1]['inputs'] if action and action[0]=='start_with_lots' else []
    inventory={l['id']:l for l in view['inventory']};bad=suspects(view)
    return dict(units=sum(e['quantity'] for e in entries),
        unknown=sum(e['quantity'] for e in entries if inventory[e['lot']]['label_made_at'] is None),
        suspect=sum(e['quantity'] for e in entries if e['lot'] in bad),
        expired=sum(e['quantity'] for e in entries if inventory[e['lot']]['label_made_at'] is not None and not fresh(view,inventory[e['lot']])))


def encode(view,pref,plan,candidates):
    x=old.encode(view,pref,plan,candidates);labels=view['information']['labels'];rows=[]
    for candidate in candidates:
        d=details(view,candidate);action=candidate['action']
        row=[sum(l['quantity'] for l in held(view))/4,len(readable(view))/4,
             sum(r['source']=='mark_read' for r in labels.values())/4,len(view['information']['failures'])/4,
             bool(view['information']['ongoing']),candidate['kind']=='read',candidate['kind']=='risk',
             bool(action and action[0]=='read_label'),bool(action and action[0]=='start_with_lots'),
             d['units']/4,d['unknown']/4,d['suspect']/4,d['expired']/4]
        rows.append(row)
    return np.concatenate([x,np.clip(np.asarray(rows,np.float32),-4,4)],axis=1)


def targets(view,pref,plan,candidates):
    score=old_utilities(view,pref,plan,candidates)
    for i,candidate in enumerate(candidates):
        action=candidate['action'];d=details(view,candidate)
        if action and action[0]=='read_label':score[i]=1.45 if select_inputs(view,True) is None else .5
        if action and action[0]=='start_with_lots':
            score[i]=(1.65 if not d['unknown'] and not d['expired'] else .75+.5*pref['preparation']/100)
            score[i]-=2.2*d['suspect']/4+1.5*d['expired']/4
    acceptable=score>=score.max()-.35
    p=np.exp((score-score.max())/.25);p/=p.sum()
    return p.astype(np.float32),acceptable


def rule_choose(view,pref,plan):
    c=options(view,pref,plan);p,_=targets(view,pref,plan,c)
    return c[int(np.argmax(p))]
