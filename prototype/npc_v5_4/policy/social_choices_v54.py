"""Compose proposals from personal facts; no access to the authoritative world."""
from copy import deepcopy
from functools import lru_cache
from .mind_v5 import digest

DAY=86400


@lru_cache(maxsize=1)
def recipes():
    from prototype.shared_world.supply_rules import SupplyRules
    rules=SupplyRules()
    return {k:deepcopy(v) for k,v in rules.recipes.items()}


def social_options(context,mind):
    v=context['observation'];inter=v.get('interactions',{});actor=v['actor'];now=v['at'];cash=v['self']['money']
    ended={other for pair in inter.get('ended_contacts',[]) for other in pair if other!=actor}
    contacts=[a for a in v['social']['contacts'] if a not in ended]
    # Deterministic bounded retrieval by personally supported relation and seeded identity hash.
    contacts=sorted(contacts,key=lambda a:(-mind.state['relations'].get(a,{}).get('affinity',0),digest((mind.state['random_seed'],a))))[:12]
    proposals=inter.get('proposals',[]);obligations=inter.get('obligations',[]);events=inter.get('events',[])
    evidence=inter.get('evidence',[]);stock=sum(r['quantity'] for r in v['inventory'] if r['item']=='res.medium_g1')
    gap=max(0,v['routes']['material_count']-stock);busy=v.get('active_work') is not None;rows=[]

    def add(domain,objective,route,peer,verb,terms,**facts):
        action=dict(verb=verb,terms=terms)
        pending=0.
        if verb=='social_propose':
            pending=float(any(p['status']=='open' and p['expires']>now and p['roles']['initiator']==actor
                and p['roles']['recipient']==peer and p['kind']==terms['kind'] and p['terms']==terms['terms'] for p in proposals))
        facts.setdefault('already_pending',pending)
        rows.append(dict(domain=domain,goal={'information':'relationships','property':'resources','service':'resources',
            'cooperation':'relationships','relationship':'relationships','dispute':'relationships','agreement':'relationships',
            'facility':'learning','self':'resources'}.get(domain,'relationships'),objective=objective,route=route,target=peer or 'self',
            contact=peer,key=digest((objective,action)),action=action,facts54=facts,effects={},dependencies=[]))

    def propose(peer,kind,terms,domain='property',**facts):
        if 'amount' in terms:facts.setdefault('cash_gap',max(0,terms['amount']-cash)/40)
        add(domain,domain+'.'+kind,kind,peer,'social_propose',dict(to=peer,kind=kind,terms=terms,ttl=7*DAY),propose=1.,**facts)

    for peer in contacts:
        known={e['topic']:e for e in evidence if e['subject']==peer and e['to']==actor and now-e['at']<2*DAY}
        for topic in ('inventory','skills','work','money'):
            unanswered=any(e['kind']=='SocialInquiry' and e['actor']==actor and e['other']==peer and e['topic']==topic
                and now-e['at']<DAY for e in events)
            need=(gap>0 and topic in ('inventory','skills')) or (cash<10 and topic=='money') or (busy and topic=='work')
            verified=known.get(topic,{}).get('source')=='verified_personal_snapshot'
            factor=(.05 if verified else .45) if topic in known else 1.
            add('information','information.'+topic,'inquire',peer,'inquire',dict(to=peer,topic=topic),ask=1.,
                information=(.65 if need else .08)*factor,time=.03,claim_verified=float(verified),
                already_pending=float(unanswered),uncertainty=.35 if topic in known and not verified else .1)
        # Needs affect evaluation, never permission to express a legal intent.
        # A proposal is not an immediate transfer: consent and funding are
        # independently checked by the authority when it is accepted.
        for amount in (8,16):
            propose(peer,'borrow',dict(amount=amount,duration=7*DAY),income=amount/40,commitment=.6,risk=.15,
                prerequisite=min(1,max(0,12-cash)/12),own_need=-min(1,max(0,12-cash)/12))
        propose(peer,'gift',dict(amount=2),help=.25,cost=.05,commitment=.05,own_need=max(0,12-cash)/12)
        propose(peer,'loan',dict(amount=8,duration=7*DAY),help=.6,cost=.2,risk=.25,commitment=.2,
            own_need=max(0,12-cash)/12)
        if stock>0:
            lot=next(r for r in v['inventory'] if r['item']=='res.medium_g1' and r['quantity']>0)
            propose(peer,'gift',dict(lot=lot['id'],quantity=1),help=.5,cost=.15,
                own_need=float(stock<=v['routes']['material_count']))
        for topic in ('inventory','skills','work','money'):
            add('information','information.disclose','inform',peer,'inform',dict(to=peer,topic=topic),
                inform=1.,help=.1,disclosure=1.,privacy=.5,time=.02)
        for value in sorted({0,cash,min(1000000,cash+20)}):
            add('information','information.disclose','claim',peer,'claim',dict(to=peer,topic='money',value=value),
                inform=1.,disclosure=.4,privacy=.7,time=.02,honesty=float(value!=cash),risk=.2 if value!=cash else .05)
        for verb,repair in (('thanks',.05),('apology',.03),('end_contact',-.2)):
            add('relationship','relationship.'+verb,verb,peer,verb,dict(to=peer),relation_repair=repair,
                exit=float(verb=='end_contact'),time=.02,observed_failure=0.)
        inventory=known.get('inventory',{}).get('value',[])
        if isinstance(inventory,list):
            desired=next((r for r in inventory if r.get('item')=='res.medium_g1' and r.get('quantity',0)>0),None)
            offered=next((r for r in v['inventory'] if r['item']!='res.medium_g1' and r['quantity']>0),None)
            if desired and offered:
                propose(peer,'barter',dict(give=[dict(lot=offered['id'],quantity=1)],take=[dict(lot=desired['id'],quantity=1)]),progress=.6 if gap else .1,cost=.1,uncertainty=.2)
        skills=known.get('skills',{}).get('value',{})
        if isinstance(skills,dict):
            for recipe in sorted(set(skills.get('recipes',[])) & {'proc.medium1','proc.binder'}):
                for fee in (2,8):
                    for heat in ('stove','controlled'):
                        propose(peer,'service',dict(recipe=recipe,heat=heat,fee=fee,duration=7*DAY),
                            domain='service',progress=.8 if gap and recipe=='proc.medium1' else .1,
                            cost=fee/40,commitment=.2,uncertainty=.2,known_service=1.,prerequisite=.8 if gap else .1)
                propose(peer,'help',dict(recipe=recipe,heat='stove',duration=7*DAY),domain='cooperation',
                    progress=.7 if gap and recipe=='proc.medium1' else .1,commitment=.3,uncertainty=.4)
        books=[b for b in v['continuation']['offers'] if b['owner']==peer]
        for book in books[:2]:
            propose(peer,'permission',dict(copy=book['copy'],seconds=28800,price=0,duration=30*DAY),
                domain='facility',progress=.6 if v['continuation']['theory_seconds']<v['continuation']['required_theory_seconds'] else .05,
                commitment=.1,prerequisite=.7)

    answered={e.get('inquiry') for e in events if e['kind'] in ('SocialInformed','SocialRefused')}
    for event in events:
        if event['kind']=='SocialInquiry' and event['other']==actor:
            inquiry='social-event.'+str(event['sequence'])
            if inquiry in answered or event['actor'] in ended:continue
            peer=event['actor'];topic=event['topic']
            add('information','information.respond','inform',peer,'inform',dict(to=peer,topic=topic,inquiry=inquiry),
                inform=1.,help=.5,disclosure=1.,privacy=.5,information=.05,time=.02,requested=1.)
            add('information','information.respond','refuse',peer,'refuse',dict(to=peer,inquiry=inquiry),refuse=1.,privacy=1.,time=.01,requested=1.)
            if topic=='money':
                for value in sorted({0,cash,min(1000000,cash+20)}):
                    add('information','information.disclose','claim',peer,'claim',dict(to=peer,topic=topic,value=value),
                        inform=1.,disclosure=.4,privacy=.7,help=.1,time=.02,honesty=float(value!=cash),risk=.2 if value!=cash else .05)

    for p in proposals:
        if p['author']==actor and p['status']=='open' and p['expires']>now:
            add('agreement','agreement.withdraw','withdraw',p['to'],'withdraw_proposal',dict(proposal=p['id'],version=p['version']),
                exit=1.,time=.02,fulfillment=-.1)
        if p['to']!=actor or p['status']!='open' or p['expires']<=now:continue
        peer=p['author'];kind=p['kind'];t=p['terms'];initiator=p['roles']['initiator'];recipient=p['roles']['recipient']
        domain='service' if kind=='service' else 'cooperation' if kind=='help' else 'facility' if kind in ('permission','resource_use') else 'agreement' if kind in ('extend','settlement','compensation') else 'property'
        base=dict(proposal=p['id'],version=p['version'])
        facts=dict(accept=1.,requested=1.,time=.02,deadline=max(0,1-(p['expires']-now)/DAY))
        if kind in ('gift','loan','borrow'):
            receiving=(kind=='borrow' and actor==initiator) or (kind!='borrow' and actor==recipient)
            amount=t.get('amount',6)/40
            facts.update(income=amount if receiving else 0.,cost=0. if receiving else amount,
                help=0. if receiving else .6,commitment=.4 if kind in ('loan','borrow') else .05,risk=.2 if kind in ('loan','borrow') else 0.)
        elif kind in ('service','help'):
            worker=actor==recipient;fee=t.get('fee',0)
            facts.update(income=fee/40 if worker else 0.,cost=0. if worker else fee/40,
                help=.65 if worker else 0.,progress=.8 if not worker and gap else 0.,
                time=.35 if worker else .05,commitment=.7,own_need=.4 if worker and gap else 0.,risk=.12)
        elif kind in ('permission','resource_use'):
            provider=actor==recipient
            facts.update(income=t['price']/40 if provider else 0.,cost=0. if provider else t['price']/40,
                help=.6 if provider else 0.,progress=.7 if not provider else 0.,commitment=.25)
        elif kind=='barter':facts.update(progress=.7 if gap else .15,cost=.15,uncertainty=.15)
        else:facts.update(fulfillment=.7,help=.4,commitment=.2)
        add(domain,domain+'.respond','accept',peer,'social_respond',dict(base,decision='accept'),**facts)
        add(domain,domain+'.respond','decline',peer,'social_respond',dict(base,decision='decline'),refuse=1.,time=.01,requested=1.)
        replacement=deepcopy(t)
        if kind=='service':replacement['fee']=min(10000,t['fee']+2) if actor==recipient else max(0,t['fee']-2)
        elif kind in ('loan','borrow'):replacement['duration']=min(360*DAY,t['duration']+DAY)
        elif kind in ('permission','resource_use'):replacement['price']=min(10000,t['price']+1) if actor==recipient else max(0,t['price']-1)
        else:continue
        if replacement!=t:add(domain,domain+'.respond','counter',peer,'social_respond',dict(base,decision='counter',terms=replacement),
                             **dict(facts,accept=0.,counter=1.,terms_revision=1.,uncertainty=.4))

    for o in obligations:
        peer=o['creditor'] if o['debtor']==actor else o['debtor'];kind=o['kind'];remaining=o['remaining']
        if o['status'] in ('settled','failed','cancelled','released'):continue
        if actor==o['debtor'] and remaining>0:
            for amount in sorted({min(cash,remaining),min(cash,max(1,remaining//2))}):
                if amount>0:add('agreement','agreement.fulfill','repay',peer,'repay',dict(obligation=o['id'],amount=amount),
                    repay=1.,cost=amount/40,fulfillment=amount/max(1,remaining),deadline=float(now>=o['due']),time=.01)
            if cash>0:
                propose(peer,'settlement',dict(obligation=o['id'],amount=min(cash,remaining)),domain='dispute',
                    fulfillment=.6,cost=min(cash,remaining)/40,commitment=.1,uncertainty=.15)
            duration=max(7*DAY,o['due']-now+DAY)
            if duration<=360*DAY:
                propose(peer,'extend',dict(obligation=o['id'],duration=duration),domain='agreement',help=.1,fulfillment=.2,commitment=.2)
        if kind=='service' and o['creditor']==actor and o['status']=='accepted':
            if not busy:
                add('service','service.perform','perform',peer,'service_work',dict(obligation=o['id']),
                    perform=1.,income=o['terms'].get('fee',0)/40,help=.7,fulfillment=.85,time=.3,commitment=.5,risk=.1)
            add('agreement','agreement.exit','cancel_service',peer,'cancel_service',dict(obligation=o['id']),
                exit=1.,fulfillment=-.8,time=.01,own_need=-.3 if gap else 0.)
        if remaining>0:
            add('dispute','dispute.remedy','remind',peer,'remind',dict(obligation=o['id']),remind=1.,information=.1,fulfillment=.15,time=.03)

    for event in events[-24:]:
        peer=event.get('actor')
        if event.get('other')!=actor or peer==actor or peer in ended:continue
        if event['kind'] in ('SocialWorkCompleted','SocialRepaid','SocialTransfer'):
            add('relationship','relationship.reciprocate','thanks',peer,'thanks',dict(to=peer),repair=1.,help=.15,relation_repair=.4,time=.02)
        elif event['kind'] in ('SocialReminder','SocialOverdue'):
            add('relationship','relationship.repair','apology',peer,'apology',dict(to=peer),repair=1.,relation_repair=.5,time=.02)
        elif event['kind']=='SocialWorkFailed':
            add('relationship','relationship.exit','end_contact',peer,'end_contact',dict(to=peer),exit=1.,privacy=.2,risk=.05)
    personal=context.get('personal_view',v);supply=personal.get('supply',{})
    inventory={}
    for lot in v['inventory']:inventory[lot['item']]=inventory.get(lot['item'],0)+lot['quantity']
    # Existing industrial domain actions expose prerequisites rather than silently preparing them.
    for recipe in supply.get('recipes',[]):
        definition=recipes()[recipe];missing=[r for r in definition['inputs'] if inventory.get(r['resource_ref'],0)<r['quantity']]
        if not busy and not missing:
            for heat in ('stove','controlled'):
                add('self','self.produce','make',None,'make',dict(recipe=recipe,heat=heat),perform=1.,
                    progress=.65 if recipe=='proc.medium1' and gap else .12,income=.1,time=.25,risk=.15,prerequisite=.7)
        for resource in definition['inputs']:
            item=resource['resource_ref'];needed=inventory.get(item,0)<resource['quantity']
            amount=max(1,resource['quantity']-inventory.get(item,0))
            if item=='res.clean_water' and not busy:
                add('self','self.prepare','draw_water',None,'draw_water',dict(quantity=min(2000,max(1,amount))),
                    progress=.2 if needed else .01,time=.03,prerequisite=.7 if needed else .05)
            for peer in contacts:
                for price in (2,8):
                    add('property','property.acquire','buy_inputs',peer,'buy_request',
                        dict(to=peer,item=item,quantity=amount,price=price,ttl=7*DAY),propose=1.,cost=price/40,
                        progress=.25 if needed else .02,uncertainty=.5,prerequisite=.8 if needed else .05,
                        cash_gap=max(0,price-cash)/40)
    if not busy:
        for plant in supply.get('plants',[]):
            if plant['alive'] and plant['herb_ready']:
                add('self','self.harvest','harvest',None,'harvest',dict(plant=plant['id'],product='herb'),
                    perform=1.,progress=.25,income=.15,time=.05)
        if any(p['alive'] for p in supply.get('plants',[])):
            warning=any(p['alive'] and p.get('deficit_warning') for p in supply['plants'])
            add('self','self.prepare','tend',None,'tend',dict(days=7),perform=1.,progress=.15 if warning else .01,time=.7,prerequisite=.6 if warning else .05)
    unique={digest((r['objective'],r['action'])):r for r in rows}
    return list(unique.values())
