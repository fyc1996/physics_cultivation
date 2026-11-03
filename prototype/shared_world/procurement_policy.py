"""Serializable personal procurement plans. Inputs are K, never the World."""
import copy

from .g1_execution import MEDIUM
from .tools.validate_supply import configured_choose as supply_choose, quantity, sell_own

SCHEMA = 'g1-procurement-plan/0.2'


def basket(view, missing, budget, avoided=()):
    """Whole-offer minimum cost cover, capped at the small known deficit."""
    shelf = view['supply']['label_shelf_days'][MEDIUM]*86400
    offers = [o for o in view['offers'] if o['status']=='open' and o['maker']!=view['actor'] and
              o['item']==MEDIUM and o['quantity']>0 and o['label_made_at'] is not None and
              0<=view['at']-o['label_made_at']<shelf and o['price']<=budget and o['id'] not in avoided]
    offers.sort(key=lambda o:(-o['label_made_at'],o['id']))
    dp = {0:(0,())}
    for o in offers:
        for held,(cost,ids) in list(dp.items()):
            if len(ids)>=16: continue
            new = min(missing,held+o['quantity'])
            candidate = (cost+o['price'],ids+(o['id'],))
            if candidate[0]<=budget and (new not in dp or candidate<dp[new]): dp[new]=candidate
    return offers, dp.get(missing)


def _receipt(plan, now, day):
    p, receipt = plan.get('procurement'), plan.get('last_receipt')
    if p and p.get('schema')!=SCHEMA: raise ValueError('procurement plan schema')
    if not p or not p['pending'] or not receipt: return
    pending = p['pending']
    cid = receipt.get('command_id')
    if not cid or cid==pending['previous_command'] or cid in p['processed_receipts']: return
    if receipt['accepted']:
        if pending['verb']=='accept_set': p['spent']+=pending['price']
    else:
        p['blocked']+=1
        p['reason']=receipt['reason']
        if receipt['reason'] in ('offer_closed','seller_stock_changed','not_counterparty'):
            for offer in pending['offers']:
                # A set-level failure does not prove each member is invalid.
                # Temporarily try alternatives, without inspecting W stock.
                p['avoided_offers'][offer]=dict(until=now+7*day,reason=receipt['reason'],
                    evidence='member_of_failed_request_not_individually_disproved')
    p['processed_receipts'].append(cid)
    p['pending']=None


def choose(view, pref, plan, day):
    now, me = view['at'],view['self']
    _receipt(plan,now,day)
    # Keep producer actions, real recovery, accumulation and attempt execution.
    if (view['supply']['role']!='consumer' or not me['alive'] or
        me['stage']=='realm.foundation.early' or view['supply']['ongoing'] or
        view['preparation']['ongoing'] or view['preparation']['recovery_active'] or
        view['attempt'] or view['backlash_present'] or me['progress']<10000 or
        me['mana']<(me['mana_capacity']*4+4)//5):
        return supply_choose(view,pref,plan,day)
    held = quantity(view,MEDIUM)
    cycle = next((e['attempt'] for e in reversed(view['events']) if e['kind']=='SettlingStarted'),None)
    p = plan.get('procurement')
    if p and p.get('schema')!=SCHEMA: raise ValueError('procurement plan schema')
    if held>=4 and not p:
        return supply_choose(view,pref,plan,day)
    if p is None or p['cycle']!=cycle:
        p = dict(schema=SCHEMA,cycle=cycle,started=now,deadline=now+90*day,
                 mode='complete_set' if pref['preparation']>=50 else 'incremental',
                 target=4,budget=min(me['money'],12),spent=0,processed_receipts=[],pending=None,
                 blocked=0,phase='collecting',reason='',avoided_offers={},last_known_quantity=held,missing=max(0,4-held))
        plan['procurement']=p
    p['last_known_quantity'],p['missing']=held,max(0,4-held)
    plan.setdefault('t0',now)
    plan['goal']='prepare_owned_complete_set_with_budget_and_deadline'
    if p['phase'] in ('liquidating','exited') or (held<4 and (now>=p['deadline'] or p['spent']>=p['budget'])):
        p['phase']='liquidating'
        p['reason']=p['reason'] or ('deadline' if now>=p['deadline'] else 'budget')
        post = sell_own(view,MEDIUM,2,minimum_born=plan['t0'])
        if post:
            p['pending']=dict(verb='sell',price=0,offers=[],previous_command=(plan.get('last_receipt') or {}).get('command_id'))
            return post,now+1,'liquidate_actual_partial_stock'
        p['phase']='exited'
        return None,now+30*day,'procurement_exited_without_guaranteed_sale'
    if held>=4:
        p['phase']='ready'
        return supply_choose(view,pref,plan,day)
    p['phase']='collecting'
    available = min(me['money'],p['budget']-p['spent'])
    p['avoided_offers']={oid:e for oid,e in p['avoided_offers'].items() if e['until']>now}
    offers, selected = basket(view,p['missing'],available,p['avoided_offers'])
    if p['mode']=='incremental' and offers:
        offer = min(offers,key=lambda o:(o['price'],-o['label_made_at'],o['id']))
        selected = offer['price'],(offer['id'],)
    if selected:
        price,ids=selected
        p['pending']=dict(verb='accept_set',price=price,offers=list(ids),
                          previous_command=(plan.get('last_receipt') or {}).get('command_id'))
        return ('accept_set',dict(offers=list(ids))),now+1,'buy_complete_set' if p['mode']=='complete_set' else 'continue_incremental_collection'
    return None,min(now+day,p['deadline']),'wait_for_affordable_complete_set' if p['mode']=='complete_set' else 'wait_for_known_supply'
