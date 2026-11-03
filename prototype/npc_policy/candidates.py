"""Finite strategy/term variants from personal K. No World or preference input."""
from .contracts import Candidate, STRATEGIES

RECIPE = (1000, 100, 1)
TERMS = ('id','maker','kind','item','quantity','price','status','expires','declined_by_me')
PROFILES=('legacy-v1','coverage-v1','materials-v1','prices-v1')


def _representatives(offers,limit,field):
    groups={}
    for offer in offers:groups.setdefault(offer[field],[]).append(offer)
    keys=sorted(groups)
    if field=='price' and len(keys)>2:keys=[keys[0],keys[-1]]+keys[1:-1]
    selected=set()
    while len(selected)<limit:
        added=False
        for key in keys:
            if groups[key]:
                selected.add(groups[key].pop(0)['id']);added=True
                if len(selected)==limit:break
        if not added:break
    return selected


def build_candidates(view,*,profile='legacy-v1'):
    if profile not in PROFILES:raise ValueError('unknown candidate profile')
    me, at = view['self'], view['at']
    if not me['alive']:
        return ()
    actor, bag, cash = me['id'], me['inventory'], me['money']
    options = []

    def add(strategy, steps, terms=None):
        options.append(Candidate(len(options), strategy, STRATEGIES[strategy][1], steps,
                                 {'cash': min(cash,12), 'seconds': 172800}, terms))

    if me['busy']:
        add('continue_plan', [{'verb':'continue'}])
        add('interrupt_plan', [{'verb':'cancel'}])
        return tuple(options)
    offers = [o for o in view.get('offers',()) if o['status']=='open' and o['expires']>at]
    mine = [o for o in offers if o['maker']==actor]
    known = me.get('knows_ink')
    can_post_ink=not any(o['kind']=='sell' and o['item']==3 for o in mine)
    have = all(bag[i] is not None and bag[i]>=q for i,q in enumerate(RECIPE))
    seats = view.get('seats',{})
    occupied, capacity = seats.get('occupied'), seats.get('capacity')
    if me.get('progress',0)<10000 and (occupied is None or capacity is None or occupied<capacity):
        add('cultivate',[{'verb':'cultivate'}])
    free = view.get('workstation_busy') is not True
    if have and known is not False and free and can_post_ink:
        for price in (5,8):
            add('make_and_sell',[{'verb':'process'},{'verb':'sell','item':3,'quantity':200,'price':price}])
    if have and not any(o['kind']=='commission' for o in mine):
        for price in (2,4):
            if price<=min(cash,12):
                add('commission',[{'verb':'commission','price':price}])
    if known is not False and not any(o['kind']=='teach' for o in mine):
        for price in (1,3):
            add('offer_teaching',[{'verb':'teach','price':price}])
    if known is not False and not have and free and can_post_ink:
        missing = [{'verb':'gather','item':i,'quantity':q-(bag[i] or 0)}
                   for i,q in enumerate(RECIPE) if bag[i] is None or bag[i]<q]
        stock=view.get('stock',[None]*4)
        if missing and all(stock[s['item']] is None or stock[s['item']]>=s['quantity'] for s in missing):
            add('gather_and_make', missing+[{'verb':'process'}, {'verb':'sell','item':3,'quantity':200,'price':6}])
    for i,full in enumerate((*RECIPE,200)):
        if bag[i] is None or bag[i]<=0 or any(o['kind']=='sell' and o['item']==i for o in mine):
            continue
        for quantity in sorted({min(bag[i],full),max(1,min(bag[i],full)//2)}):
            for price in ((3,6) if i==3 else (1,3)):
                add('sell_ink' if i==3 else 'sell_material',
                    [{'verb':'sell','item':i,'quantity':quantity,'price':price}])
    unavailable=set(view.get('known_closed_offers',{}))|set(view.get('known_declined_offers',{}))
    other=[o for o in offers if o['maker']!=actor and not o['declined_by_me'] and str(o['id']) not in unavailable]
    # Attribute ordering, never numeric actor-ID rotation. Exact semantic ties
    # may bind distinct targets; their neural rows are identical absent history.
    def semantic(o):
        experience=view.get('experiences',{}).get(str(o['maker']),{})
        return (o['kind'],o['item'],o['price'], -o['quantity'],o['expires'],
                experience.get('CancelledByPartner',0))
    other.sort(key=semantic)
    material_coverage=profile in ('coverage-v1','materials-v1')
    price_coverage=profile in ('coverage-v1','prices-v1')
    sell_limit=4 if material_coverage else 3
    selected={}
    if material_coverage or price_coverage:
        sell=[o for o in other if o['kind']=='sell' and o['price']<=min(cash,12) and
              (bag[o['item']] is None or bag[o['item']]<(*RECIPE,200)[o['item']])]
        teach=[o for o in other if o['kind']=='teach' and known is not True and o['price']<=min(cash,12)]
        commission=[o for o in other if o['kind']=='commission' and known is not False and free]
        if material_coverage:selected['sell']=_representatives(sell,4,'item')
        if price_coverage:
            selected['teach']=_representatives(teach,2,'price')
            selected['commission']=_representatives(commission,2,'price')
    count={'sell':0,'commission':0,'teach':0,'decline':0}
    for o in other:
        terms={k:o[k] for k in TERMS}
        eligible=o['kind'] not in selected or o['id'] in selected[o['kind']]
        if o['kind']=='sell' and eligible and o['price']<=min(cash,12) and count['sell']<sell_limit:
            i=o['item']
            if bag[i] is None or bag[i]<((*RECIPE,200)[i]):
                add('buy_ink' if i==3 else 'buy_material',[{'verb':'accept','target':o['id']}],terms)
                count['sell']+=1
        elif o['kind']=='commission' and eligible and known is not False and free and count['commission']<2:
            add('accept_commission',[{'verb':'accept','target':o['id']}],terms)
            count['commission']+=1
        elif o['kind']=='teach' and eligible and known is not True and o['price']<=min(cash,12) and count['teach']<2:
            add('seek_teaching',[{'verb':'accept','target':o['id']}],terms)
            count['teach']+=1
        if count['decline']<2:
            add('decline',[{'verb':'decline','target':o['id']}],terms)
            count['decline']+=1
    for seconds in (3600,10800):
        add('wait',[{'verb':'wait','quantity':seconds}])
    return tuple(options)
