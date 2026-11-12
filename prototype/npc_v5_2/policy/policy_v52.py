"""Multi-objective transactions with shared action facts and staged lookahead."""

from time import perf_counter

import numpy as np

from . import policy_v51 as previous
from . import policy_v5 as base
from .mind_v5 import digest,message,read_message
from .mind_v52 import OBJECTIVES

SCHEMA='mind-choice-features/0.5.2'
NEW=tuple('objective_'+key for key in OBJECTIVES)+('present','incoming','deadline_soon','peer_attempts','peer_expired',
    'peer_settled','availability_known','availability_delay','spare','quantity','price','ttl_days','resolves','prospect','reply_due','failed_known','bargain_rounds','known_empty_before','wait_days')
FEATURES=previous.FEATURES+NEW
WIDTH=len(FEATURES);FEATURE_SHA=digest(FEATURES);MAX_FINAL=96


class DecisionSpace(previous.DecisionSpace):
    def __init__(self,context,mind,optimized=True):
        super().__init__(context,mind);self.optimized=optimized;self.cache={}
        self.requests={r['id']:r for r in self.view['social']['buy_requests']}
        self.proposals={r['id']:r for r in self.view['social']['proposals']}
        self.incoming=[r for r in self.requests.values() if r['to']==context['actor'] and r['status']=='open']
        self.legacy_by_key={r['key']:r for r in self.legacy}

    def routes(self,objective):
        kind=objective.split('.')[0];routes=super()._routes(kind)
        if kind=='resources' and self.incoming and 'respond' not in routes:routes.append('respond')
        if kind in ('learning','resources') and self.mind.state['questions'] and 'answer' not in routes:routes.append('answer')
        if objective=='resources.money':routes=[r for r in routes if r not in ('buy','ask')]
        if objective=='learning.practice':routes=[r for r in routes if r!='ask']
        return routes

    def targets(self,objective,route):return super()._targets(objective.split('.')[0],route)

    def terms(self,objective,route,target):
        kind=objective.split('.')[0]
        if route in ('wait','defer') and not self.busy:
            return [dict(operation='defer' if route=='defer' else 'continue',action=dict(verb='wait',terms=dict(seconds=days*86400))) for days in (1,7,30)]
        if route=='buy':
            return [dict(action=dict(verb='buy_request',terms=dict(to=target,item='res.medium_g1',quantity=q,price=p,ttl=ttl)))
                for q in sorted({1,self.gap}) if q>0 for p in (4,12,20) if p<=self.view['self']['money'] for ttl in (86400,7*86400)]
        rows=super()._terms(kind,route,target)
        if route=='answer':
            due=self.view.get('active_work',{}).get('due') if self.busy else self.now
            for i,row in enumerate(rows):
                payload=read_message(row['action']['terms']['text'])
                if payload['kind']=='inform' and due is not None:
                    row=dict(row,action=dict(row['action'],terms=dict(row['action']['terms'],text=message('inform',payload['topic'],
                        value=payload['value'],reply_to=payload['reply_to'],busy_until=due))))
                rows[i]=row
        return rows

    def option(self,objective,route,target,row,stage):
        kind=objective.split('.')[0]
        plan=row.get('legacy_plan');light={k:v for k,v in row.items() if k!='legacy_plan'}
        cache_key=(kind,route,target,stage,digest(light.get('action')))
        cached=self.cache.get(cache_key) if self.optimized else None
        if cached is None:
            cached=super().decorate(kind,route,target,light,stage)
            if self.optimized:self.cache[cache_key]=cached
        option=dict(cached,effects=dict(cached['effects']),new_effects=dict(cached['new_effects']),objective=objective)
        if plan is not None:option['legacy_plan']=plan
        f=option['effects'];n=option['new_effects'];x=dict.fromkeys(NEW,0.);x['present']=1.;x['objective_'+objective]=1.
        actor=self.context['actor'];action=option.get('action');peer=option.get('contact')
        if peer is None and route in ('buy','ask','sell'):peer=target
        record=self.requests.get(target) if route=='respond' else self.proposals.get(target) if route=='negotiate' else None
        if record:
            peer=record.get('buyer',record.get('author'));option['contact']=peer
            selling=route=='respond' or record['seller']==actor
            x.update(reply_due=1.,deadline_soon=max(0,1-(record['expires']-self.now)/86400))
            f['income' if selling else 'cost']=record['price']/40;f['progress']=0.
            if selling:n['self_need_cost']=max(0,(0 if self.busy else self.medium_need)-(self.stock-record['quantity']))/4
        stats=self.mind.peer_stats(peer);attempts=stats['attempts']
        x.update(peer_attempts=min(2,attempts/8),peer_expired=stats['expired']/max(1,attempts),
                 peer_settled=stats['settled']/max(1,attempts),spare=max(0,self.stock-(0 if self.busy else self.medium_need))/4)
        available=self.mind.availability(peer,self.now)
        x.update(availability_known=float(available['known']),availability_delay=min(4,max(0,(available['until'] or self.now)-self.now)/86400))
        topic='stock' if kind=='resources' else 'learning'
        prior=next((e for e in reversed(self.mind.state['evidence']) if e['speaker']==peer and e['topic']==topic),None)
        x['known_empty_before']=float(bool(prior and prior.get('value')==0))
        if route=='ask':
            f['progress']=0.
            if x['known_empty_before']:f['information']*=.1
        agenda=self.mind.goal(kind,objective)
        n.update(goal_active=float(bool(agenda and agenda['status']=='active')),goal_suspended=float(bool(agenda and agenda['status']=='suspended')))
        if agenda:
            n.update(goal_progress=agenda['progress'],goal_effort=min(2,agenda['decisions']/16),
                     stagnation=min(4,(self.now-agenda['last_progress'])/86400),
                     budget_remaining=max(-2,1-max(agenda['money_spent']/agenda['budget']['money'],agenda['elapsed']/agenda['budget']['seconds'])))
        else:n.update(goal_progress=0.,goal_effort=0.,goal_failures=0.,goal_age=0.,stagnation=0.,budget_remaining=1.)
        if objective=='resources.money':n['urgency']=.25+.45*self.mind.state['values']['wealth']/100+.2*bool(self.incoming)
        elif objective=='relationships.exchange':n['urgency']=.2+.5*bool(self.incoming or self.mind.state['questions'])
        elif objective=='learning.practice':n['urgency']=.8 if self.learning and self.view['continuation']['theory_seconds']>=self.view['continuation']['required_theory_seconds'] else .05
        x['incoming']=min(1,len(self.incoming)/3)
        if route=='buy':
            e=self.mind.evidence_for(peer,'stock',self.now)
            prospect={'positive':.45,'unknown':.15,'negative':0.,'conflict':.08,'stale':.08}[e['state']]
            prospect*= (stats['settled']+1)/(stats['expired']+stats['declined']+stats['settled']+1)
            if x['availability_delay']>0:prospect*=.15
            f['progress']=0.;x['prospect']=prospect
        if action:
            verb,terms=action['verb'],action['terms']
            x.update(quantity=min(2,terms.get('quantity',0)/4),price=terms.get('price',0)/40,ttl_days=terms.get('ttl',0)/86400)
            if verb=='wait':x['wait_days']=terms.get('seconds',0)/86400
            if verb in ('respond','buy_respond'):
                record=self.requests[terms['request']] if verb=='buy_respond' else self.proposals[terms['proposal']]
                x.update(resolves=1.,reply_due=1.,deadline_soon=max(0,1-(record['expires']-self.now)/86400))
                f['progress']=0.
                if terms['decision']!='decline':
                    selling=verb=='buy_respond' or record['seller']==actor
                    price=terms.get('price',record['price']);quantity=terms.get('quantity',record['quantity'])
                    f['income' if selling else 'cost']=price/40
                    if selling:n['self_need_cost']=max(0,(0 if self.busy else self.medium_need)-(self.stock-quantity))/4
                    x['prospect']=.9 if terms['decision']=='accept' else .4
                    if selling:f['income']*=x['prospect']
                    if terms['decision']=='counter':x['resolves']=.25
                    if not selling and objective=='resources.materials':x['quantity']=min(1,quantity/max(1,self.gap))
                n['pending']=0.
                if verb=='respond':
                    x['failed_known']=float(self.mind.feedback(record['author'],record['lot'],self.now) is not None)
                    chain=record
                    while chain.get('parent') in self.proposals:
                        x['bargain_rounds']+=1;chain=self.proposals[chain['parent']]
                    if terms['decision']=='counter':f['repeat']=float(self.mind.repeated(action,self.now))
                    if terms['decision']=='decline':x['failed_known']=0.
            if route=='answer':x['resolves']=.6 if (read_message(terms.get('text')) or {}).get('kind') in ('inform','decline') else 0.
            if verb in ('use_access','accept_reading'):
                section=self.view['practice']['access'] if verb=='use_access' else self.view['continuation']['offers']
                key=terms['access'] if verb=='use_access' else terms['offer']
                source=next((s for s in section if s['id']==key),None)
                if source:x['failed_known']=float(self.mind.feedback(source['owner'],source['copy'],self.now) is not None)
            if verb=='wait':f['repeat']=0.
        option['v52_effects']=x
        return option


def encode(context,mind,options,optimized=True):
    if not optimized:
        prefix=previous.encode(context,mind,options)
    else:
        prefix=np.zeros((len(options),237),np.float32);state=mind.state;view=context['observation']
        static=dict(**{'trait_'+k:state['traits'][k]/100 for k in base.TRAITS},
                    **{'value_'+k:state['values'][k]/100 for k in base.VALUES},busy=float(view.get('active_work') is not None),
                    money=min(2,view['self']['money']/40),frustration=state['emotions']['frustration']/100,
                    gratitude=state['emotions']['gratitude']/100,interest_learning=state['interests']['learning']/100,
                    interest_growth=state['interests']['growth']/100)
        index={name:i for i,name in enumerate(previous.FEATURES)}
        for name,value in static.items():prefix[:,index[name]]=value
        active=next((g['kind'] for g in state['goals'] if g['status']=='active'),None)
        for i,o in enumerate(options):
            if 'base' in o:prefix[i,:148]=o['base']
            relation=state['relations'].get(o.get('contact',o['target']),{})
            for name,value in (('goal_'+o['goal'],1),('route_'+o['route'],1),('stage_'+o['stage'],1),
                    ('same_goal',float(o['goal']==active)),('fulfillment_known',float(relation.get('fulfillment') is not None)),
                    ('fulfillment',(relation.get('fulfillment') or 0)/100),('affinity',relation.get('affinity',0)/100)):
                if name in index:prefix[i,index[name]]=value
            for name,value in o['effects'].items():prefix[i,index[name]]=value
            for name,value in o['new_effects'].items():prefix[i,index[name]]=value
    return np.concatenate((prefix,np.asarray([[o['v52_effects'][k] for k in NEW] for o in options],np.float32)),axis=1)


def teacher(values):
    x=np.asarray(values,np.float32);f={k:x[:,i] for i,k in enumerate(FEATURES)}
    score=previous.teacher(x[:,:237])
    score+=4*(.3+f['value_wealth'])*f['income']-1.5*f['value_wealth']*f['cost']
    score+=f['resolves']*(.2+.6*f['trait_sociability']+.5*f['value_integrity']+.4*f['value_reciprocity'])
    score+=4*f['prospect']*f['urgency']*(f['objective_resources.materials']*(.5+f['value_cultivation'])*np.maximum(.25,np.minimum(1,f['quantity']))
               +f['objective_resources.money']*(.5+f['value_wealth']))
    score-=2*f['peer_expired']*f['route_buy']+.5*f['availability_delay']*f['route_buy']
    score+=.2*f['deadline_soon']*f['resolves']-.4*f['reply_due']*f['waiting']
    score-=6*f['failed_known']+.3*f['bargain_rounds']*f['assertion']
    idle=f['waiting']*(1-f['busy'])*(1-f['incoming'])*(1-f['pending'])
    score+=idle*(.65-.08*np.abs(np.log(np.maximum(.01,f['wait_days'])/7)))
    return score.astype(np.float32)


def choose(context,mind,scorer,beam=2,collect=None,profile=None,optimized=True):
    if hasattr(scorer,'begin'):scorer.begin(context,mind)
    started=perf_counter();space=DecisionSpace(context,mind,optimized);groups=[];inference=0.;encoded=0
    def evaluate(options):
        nonlocal inference,encoded
        values=encode(context,mind,options,optimized);encoded+=len(options);at=perf_counter()
        if hasattr(scorer,'evaluate'):scores,predictions=scorer.evaluate(values)
        else:scores,predictions=scorer.score(values),None
        inference+=perf_counter()-at;scores=np.asarray(scores,np.float32)
        if scores.shape!=(len(options),) or not np.isfinite(scores).all():raise ValueError('mind52 invalid prediction')
        return scores,predictions
    for objective in OBJECTIVES:
        for route in space.routes(objective):
            options=[space.option(objective,route,t,dict(key=t),'object') for t in space.targets(objective,route)]
            if options:groups.append((objective,route,options))
    object_scores,_=evaluate([o for _,_,options in groups for o in options]);offset=0;trace=[];full=[];term_groups=[]
    for objective,route,options in groups:
        scores=object_scores[offset:offset+len(options)];offset+=len(options)
        retained=sorted(range(len(options)),key=lambda i:(-float(scores[i]),options[i]['key']))[:beam]
        trace.append(dict(stage='object',prefix=[objective,route],options=options,scores=scores.tolist(),retained=retained,truncated=len(options)-len(retained)))
        if collect:collect(context,mind,options,stage='object',prefix=[objective,route])
        for i in retained:
            target=options[i]['target'];terms=[space.option(objective,route,target,row,'final') for row in space.terms(objective,route,target)]
            if terms:term_groups.append((objective,route,target,len(full),len(full)+len(terms)));full.extend(terms)
    scores,predictions=evaluate(full)
    for objective,route,target,a,b in term_groups:
        if collect:collect(context,mind,full[a:b],stage='terms',prefix=[objective,route,target])
    order=sorted(range(len(full)),key=lambda i:(-float(scores[i]),full[i]['key'],full[i]['objective']))
    families={}
    for i in order:families.setdefault((full[i]['objective'],full[i]['route']),i)
    kept=list(families.values());kept += [i for i in order if i not in kept][:MAX_FINAL-len(kept)]
    kept=sorted(kept,key=lambda i:(full[i]['objective'],full[i]['route'],full[i]['target'],full[i]['key']))
    final=[full[i] for i in kept];final_scores=scores[kept]
    selected=min(range(len(final)),key=lambda i:(-float(final_scores[i]),final[i]['key'],final[i]['objective']))
    trace.append(dict(stage='final',options=final,scores=final_scores.tolist(),selected=selected,
        route_coverage=sorted({o['route'] for o in final}),objective_scores={g:max((float(scores[i]) for i in kept if full[i]['objective']==g),default=None) for g in OBJECTIVES},
        forecast=predictions[kept[selected]].tolist() if predictions is not None else None))
    if collect:collect(context,mind,final,stage='final',prefix=[],selected=selected)
    if profile is not None:profile.update(choice_ms=(perf_counter()-started)*1000,inference_ms=inference*1000,
                                         options_encoded=encoded,final_options=len(final))
    return final[selected],trace
