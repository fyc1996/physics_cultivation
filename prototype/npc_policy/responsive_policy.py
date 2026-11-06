"""K-only self-study, real asset funding and delivered-notice scheduling."""
import copy
from . import continuation_policy as previous
from prototype.shared_world.continuation import DAY,CAP,TARGET
from prototype.shared_world.g1_execution import MEDIUM,FOCUS,GUARD

SOURCE='RULE_RESPONSIVE_CONTINUATION'

def busy(v):
    return bool(v['continuation']['ongoing'] or v['attempt'] or v['preparation']['ongoing'] or v['preparation']['recovery_active'] or v['supply']['ongoing'] or v['information']['ongoing'])

def choose(view,pref,plan):
    p=copy.deepcopy(plan);now=view['at'];c=view['continuation'];me=view['self'];actor=view['actor']
    if not me['alive']:return None,now+365*DAY,dict(p,status='inactive')
    receipt=p.get('last_receipt');pending=p.get('pending_auxiliary_offer');avoided=p.setdefault('avoided_auxiliary',{})
    if pending and receipt and receipt.get('command_id')!=p.get('processed_auxiliary_receipt'):
        if not receipt['accepted'] and receipt['reason'] in ('offer_closed','seller_stock_changed','not_counterparty'):
            avoided[pending]=dict(until=now+7*DAY,reason=receipt['reason'],command_id=receipt['command_id'])
        p['processed_auxiliary_receipt']=receipt.get('command_id');p['pending_auxiliary_offer']=None
    p['avoided_auxiliary']={key:value for key,value in avoided.items() if value['until']>now}
    if c['ongoing']:return previous.choose(view,pref,p)
    if busy(view):return None,now+DAY,dict(p,status='other_goal_running')
    remaining=c['required_theory_seconds']-c['theory_seconds'];seconds=min(CAP-c['today_seconds'],remaining,DAY-now%DAY)
    owned=[b for b in c['copies'] if b['owner']==actor]
    own=[b for b in owned if b['holder']==actor]
    if me['stage']==TARGET and not view['attempt'] and own and seconds>0:
        return ('self_study',dict(copy=own[0]['id'],seconds=seconds)),now+seconds,dict(p,goal='understand_own_foundation_copy',status='self_study')
    if me['stage']==TARGET and remaining>0 and not owned:
        # An estimate, not guaranteed future prices/income; keep two coins for
        # future cultivation obligations rather than ordinary living needs.
        known=[o['price'] for o in c['offers'] if o['owner']!=actor]
        price=min(known,default=2);needed=((remaining+CAP-1)//CAP)*price+2
        posted={o['lot'] for o in view['offers'] if o['maker']==actor and o['status']=='open'}
        if me['money']<needed:
            unused=[l for l in view['inventory'] if l['item'] in (FOCUS,GUARD) and l['quantity']>0 and l['id'] not in posted]
            if unused:
                lot=min(unused,key=lambda l:l['id'])
                return ('sell',dict(lot=lot['id'],quantity=1,price=2)),now+1,dict(p,goal='fund_theory_from_owned_assets',status='offer_actual_spare_aid')
    if me['stage']!=TARGET and me['progress']==10000:
        held={item:sum(l['quantity'] for l in view['inventory'] if l['item']==item) for item in (FOCUS,GUARD,MEDIUM)}
        if not held[FOCUS] and not held[GUARD] and held[MEDIUM]>=4:
            ceiling=1+pref['preparation']//25
            offers=[o for o in view['offers'] if o['maker']!=actor and o['status']=='open' and o['item'] in (FOCUS,GUARD) and o['quantity']==1 and o['price']<=min(ceiling,me['money']) and o['id'] not in p['avoided_auxiliary']]
            if offers:
                o=min(offers,key=lambda o:(o['price'],o['id']))
                p['pending_auxiliary_offer']=o['id']
                return ('accept',dict(offer=o['id'])),now+1,dict(p,goal='prepare_owned_breakthrough_aid',status='buy_actual_auxiliary')
    action,review,p=previous.choose(view,pref,p)
    if action and action[0]=='accept_reading':
        offer=next(o for o in c['offers'] if o['id']==action[1]['offer'])
        if offer['price']>0 and action[1]['seconds']<min(CAP,remaining):
            return None,(now//DAY+1)*DAY,dict(p,status='wait_for_full_price_session')
    return action,review,p

def watch_kinds(view,action=None,receipt=None):
    """Subscriptions from last own K and an actual accepted body commitment."""
    if not view['self']['alive'] or busy(view):return []
    body=('start','start_with_lots','cultivate','train_control','breathe','recover','resume','make','tend','sow','harvest','draw_water','self_study','accept_reading')
    if action and receipt and receipt['accepted'] and action[0] in body:return []
    c=view['continuation'];actor=view['actor'];kinds=['payment_feedback']
    if any(b['owner']==actor for b in c['copies']):kinds.append('copy_available')
    if view['self']['stage']==TARGET:
        if c['theory_seconds']<c['required_theory_seconds'] and c['today_seconds']<CAP:kinds+=['reading_offer','copy_available']
    else:
        if view['supply']['role']!='consumer' or view['self']['progress']==10000:kinds.append('sale_offer')
    return sorted(set(kinds))

def deliver_wakes(world,plans,reviews,enabled):
    """Consume only actual per-person deliveries. No World truth in policy."""
    now=world.state['now'];wakes=[];r=world.state['responsive']
    for actor in sorted(plans):
        cursor=plans[actor].get('notice_cursor',0)
        messages=[r['notices'][m['notice']] for m in r['inboxes'][actor]
                 if m['received_at'] is not None and r['notices'][m['notice']]['order']>cursor]
        arrived=[n['order'] for n in messages]
        if not arrived:continue
        plans[actor]['notice_cursor']=max(arrived)
        watched=plans[actor].get('watch_kinds')
        relevant=watched is None or any(n['payload']['kind'] in watched for n in messages)
        if enabled and relevant:
            reviews[actor]=min(reviews[actor],now);wakes.append(dict(actor=actor,at=now,cursor=max(arrived)))
    return wakes
