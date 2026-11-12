"""Evidence-aware staged decisions with route coverage before final comparison."""

from copy import deepcopy
from time import perf_counter

import numpy as np

from . import policy_v5 as old
from .mind_v5 import digest,read_message

SCHEMA='mind-choice-features/0.5.1'
NEW=('evidence_unknown','evidence_positive','evidence_negative','evidence_conflict','evidence_stale',
     'evidence_age','evidence_amount','urgency','goal_progress','goal_age','goal_effort','goal_failures',
     'budget_remaining','goal_active','goal_suspended','stagnation','disclosure','privacy','visibility',
     'assertion','rejection_history','self_need_cost','honest_disclosure','progress_possible',
     'defer','abandon','work_wait','pending','response_pending','opportunity','route_negotiate')
FEATURES=old.FEATURES+NEW
WIDTH=len(FEATURES)
FEATURE_SHA=digest(FEATURES)
MAX_FINAL=96


class DecisionSpace(old.DecisionSpace):
    def __init__(self,context,mind):
        super().__init__(context,mind)
        if self.learning:self.gap=0
        self.medium_need=0 if self.learning else self.view['routes']['material_count']

    def _routes(self,goal):
        routes=super()._routes(goal)
        if goal=='resources' and self.stock>self.medium_need and self.contacts and not self.busy and 'sell' not in routes:
            routes.append('sell')
        if goal in ('resources','relationships') and any(r['to']==self.context['actor'] and r['status']=='open'
                                                         for r in self.view['social']['proposals']):
            routes.append('negotiate')
        current=self.mind.goal(goal)
        if current is not None:
            routes+=['defer','abandon']
        return routes

    def _targets(self,goal,route):
        if route=='negotiate':return [r['id'] for r in self.view['social']['proposals']
                                     if r['to']==self.context['actor'] and r['status']=='open'][-old.MAX_OPTIONS:]
        return super()._targets(goal,route)

    def _terms(self,goal,route,target):
        if route in ('defer','abandon'):
            return [dict(operation=route,action=dict(verb='wait',terms=dict(seconds=86400)))]
        if route=='negotiate':
            proposal=next(r for r in self.view['social']['proposals'] if r['id']==target)
            is_seller=proposal['seller']==self.context['actor']
            actions=[dict(action=dict(verb='respond',terms=dict(proposal=target,decision='decline')),contact=proposal['author'])]
            own_lot=next((r for r in self.inventory if r['id']==proposal['lot']),None)
            own_ok=bool(own_lot and own_lot['quantity']>=proposal['quantity']) if is_seller else proposal['price']<=self.view['self']['money']
            if not self.busy and own_ok:
                actions.append(dict(action=dict(verb='respond',terms=dict(proposal=target,decision='accept')),contact=proposal['author']))
            price=proposal['price']+4 if is_seller else max(0,proposal['price']-4)
            if price!=proposal['price']:
                actions.append(dict(action=dict(verb='respond',terms=dict(proposal=target,decision='counter',price=price)),contact=proposal['author']))
            return actions
        return super()._terms(goal,route,target)

    def urgency(self,goal):
        if goal=='resources':return .95 if self.gap else .15 if self.stock>self.medium_need else .02
        if goal=='learning':
            needed=self.view['continuation']['theory_seconds']<self.view['continuation']['required_theory_seconds'] or self.mind.progress(self.view,'learning')<1.
            return .95 if self.learning and needed else .03
        if goal=='growth':return .95 if not self.view['routes']['blockers'] else .15
        if goal=='relationships':return .6 if self.mind.state['questions'] else .1
        return max(.02,1-self.view['self']['mana']/max(1,self.view['self']['mana_capacity']))

    def decorate(self,goal,route,target,row,stage):
        option=super().decorate(goal,route,target,row,stage)
        f=option['effects'];n=dict.fromkeys(NEW,0.)
        topic='stock' if goal=='resources' else 'learning'
        evidence=self.mind.evidence_for(target,topic,self.now)
        n['evidence_'+evidence['state']]=1.
        n['evidence_age']=min(4.,(evidence['age'] or 0)/86400)
        n['evidence_amount']=min(2.,(evidence['value'] or 0)/4)
        option['evidence_refs']=evidence['references']
        n['urgency']=self.urgency(goal)
        agenda=self.mind.goal(goal)
        if agenda:
            n.update(goal_progress=agenda['progress'],goal_age=min(4.,(self.now-agenda['since'])/86400),
                     goal_effort=min(2.,agenda['decisions']/16),goal_failures=min(2.,agenda['failures']/4),
                     budget_remaining=max(-2.,1-max(agenda['money_spent']/agenda['budget']['money'],
                                                   agenda['elapsed']/agenda['budget']['seconds'])),
                     goal_active=float(agenda['status']=='active'),goal_suspended=float(agenda['status']=='suspended'),
                     stagnation=min(4.,(self.now-agenda['last_progress'])/86400))
        else:n['budget_remaining']=1.
        f.update(progress=0.,information=0.,help=0.,income=0.,cost=0.,time=.05,risk=0.,uncertainty=0.,waiting=0.,legacy_value=0.)
        pending=[r for r in self.view['social']['buy_requests'] if r['buyer']==self.context['actor'] and r['to']==target and r['status']=='open']
        n['pending']=float(bool(pending))
        if route=='buy' and any(r['to']==self.context['actor'] and r['author']==target and r['status']=='open'
                               for r in self.view['social']['proposals']):n['pending']=1.
        if route=='ask':
            useful=n['urgency']>.5
            fresh=evidence['state'] in ('positive','negative')
            f.update(information=float(useful and not fresh)*.85,progress=.15 if useful and not fresh else 0.,uncertainty=.1)
            n['assertion']=.1
        elif route=='buy':
            known=evidence['state']
            f.update(progress={'positive':.95,'unknown':.3,'stale':.2,'conflict':.12,'negative':0.}[known],
                     uncertainty={'positive':.15,'unknown':.7,'stale':.8,'conflict':.9,'negative':.95}[known],cost=.2)
            n['assertion']=.4
            f['repeat']=max(f['repeat'],n['pending'])
        elif route=='sell':f.update(income=.3,progress=.3,risk=.1)
        elif route=='answer':f.update(help=.8,progress=.35)
        elif route=='respond':f.update(help=.6,income=.3,progress=.5)
        elif route=='negotiate':f.update(progress=.6,uncertainty=.05);n['route_negotiate']=1.
        elif route=='start':f.update(progress=1.,risk=.2,time=.3)
        elif route in ('defer','abandon'):
            n[route]=1.;f['waiting']=1.
        else:f['waiting']=1.
        action=option.get('action')
        if action:
            verb,terms=action['verb'],action['terms']
            if route=='legacy':
                f.update(waiting=0.,progress=0.)
                if verb in ('start_with_lots','start','resume'):f.update(progress=.95,risk=.2,time=.3)
                elif verb in ('accept_reading','self_study','use_access','practice_foundation','read','practice'):
                    f.update(progress=1.,time=.25)
                    if verb=='use_access':
                        offer=next(a for a in self.view['practice']['access'] if a['id']==terms['access'])
                        f['cost']=offer['price']/max(1,self.view['self']['money'])
                    elif verb=='accept_reading':
                        offer=next(a for a in self.view['continuation']['offers'] if a['id']==terms['offer'])
                        f['cost']=offer['price']/max(1,self.view['self']['money'])
                    if option.get('base'):
                        known=dict(zip(old.legacy.FEATURES,option['base']))
                        f['risk']=.7*known.get('copy_known_busy',0.)+.5*known.get('budget_trap',0.)
                        if known.get('copy_known_busy',0.):f['progress']=.05
                elif verb=='cultivate':f.update(progress=.75,time=.3)
                elif verb in ('recover','continue_recovery','breathe'):
                    f.update(progress=max(.02,1-self.view['self']['mana']/max(1,self.view['self']['mana_capacity'])),time=.2)
                elif verb=='train_control':f.update(progress=max(.02,1-self.view['self']['control']/100),time=.25)
                elif verb in ('tend','sow','harvest'):f.update(progress=.25 if self.gap else .08,time=.35,risk=.1)
                elif verb in ('grant_access','post_reading','publish_practice'):
                    relevant=any(q['topic']=='learning' for q in self.mind.state['questions'].values())
                    f.update(help=.95 if relevant else .18,progress=.35 if relevant else .05,time=.1)
                    if verb in ('grant_access','post_reading'):f['income']=.15
                    n.update(visibility=.7,disclosure=.5,privacy=.3)
                elif verb=='read_label':
                    f.update(information=0. if terms['lot'] in self.context['decision_facts']['verified_labels'] else .6,time=.1)
                elif verb in ('revoke_access','withdraw_reading','unpublish_practice','cancel','pause_recovery'):
                    f.update(progress=-.1,risk=.4,time=.1)
                elif verb in ('buy','accept','sell'):f.update(progress=.65 if self.gap else .1,time=.1)
            if verb=='wait':
                f.update(progress=0.,waiting=1.,time=.12,repeat=0.)
                n['work_wait']=float(self.busy)
            if route=='buy':f['cost']=terms.get('price',0)/max(1,self.view['self']['money'])
            if route=='sell':f['income']=terms['price']/40
            if verb=='say':
                payload=read_message(terms.get('text')) or {}
                if payload.get('kind')=='inform':n.update(disclosure=1.,privacy=.35,honest_disclosure=1.)
                elif payload.get('kind')=='decline':f.update(help=0.,progress=0.)
                elif payload.get('kind')=='ask':n['assertion']=.2
            if verb=='buy_respond':
                request=next(r for r in self.view['social']['buy_requests'] if r['id']==terms['request'])
                n['response_pending']=1.
                if terms['decision']=='decline':f.update(help=0.,income=0.,progress=0.)
                else:
                    f['income']=terms.get('price',request['price'])/40
                    n['self_need_cost']=max(0.,self.medium_need-(self.stock-request['quantity']))/4
                    n['assertion']=float(terms['decision']=='counter')
                    f['commitment']=.25 if terms['decision']=='counter' else 0.
                    if terms['decision']=='counter':f['progress']=.25
                option['contact']=request['buyer']
            if verb=='respond':
                proposal=next(r for r in self.view['social']['proposals'] if r['id']==terms['proposal'])
                selling=proposal['seller']==self.context['actor']
                f.update(income=0.,cost=0.,help=0.,progress=0.)
                if terms['decision']!='decline':
                    price=terms.get('price',proposal['price'])
                    f['income' if selling else 'cost']=price/max(40,self.view['self']['money'])
                    f['progress']=.45 if terms['decision']=='counter' else .95 if self.gap and not selling else .4
                    f['help']=.4
                    n['assertion']=float(terms['decision']=='counter')
                    if selling:n['self_need_cost']=max(0.,self.medium_need-(self.stock-proposal['quantity']))/4
                option['contact']=proposal['author']
            if route=='answer':
                option['contact']=self.mind.state['questions'][target]['speaker']
            if route=='sell':n['self_need_cost']=max(0.,self.medium_need-(self.stock-terms['quantity']))/4
        n['rejection_history']=min(2.,self.mind.state['relations'].get(option.get('contact',target),{}).get('declines',0)/2)
        n['progress_possible']=float(f['progress']>.2)
        n['opportunity']=n['urgency']*f['progress']
        if stage=='goal':
            f.update(progress=n['urgency'],waiting=0.,information=0.,time=.05)
        option['new_effects']=n
        return option


def encode(context,mind,options):
    base=old.encode(context,mind,options)
    active=next((g['kind'] for g in mind.state['goals'] if g['status']=='active'),None)
    base[:,old.FEATURES.index('same_goal')]=[o['goal']==active for o in options]
    return np.concatenate((base,np.asarray([[o['new_effects'][k] for k in NEW] for o in options],np.float32)),axis=1)


def teacher(values):
    x=np.asarray(values,np.float32)
    names=old.EXTRA+NEW
    f={name:x[:,148+i] for i,name in enumerate(names)}
    motive=(.35+1.4*f['value_cultivation'])*f['goal_growth']+(.5+f['interest_learning'])*f['goal_learning']
    motive+=(.35+f['value_wealth'])*f['goal_resources']+(.2+f['value_affiliation'])*f['goal_relationships']
    motive+=(.3+f['value_survival'])*f['goal_recovery']
    score=4*motive*f['urgency']*f['progress']
    score+=(.7+1.2*f['trait_caution']+f['trait_suspicion'])*f['information']
    score+=(.1+1.2*f['trait_sociability']+1.4*f['value_reciprocity'])*f['help']
    score+=(.5+3*f['value_wealth'])*f['income']-(.4+2*f['value_wealth'])*f['cost']
    score-=(.4+2*f['trait_caution']+f['value_survival'])*f['risk']
    score-=(.15+f['trait_suspicion'])*f['uncertainty']
    score-=(.4+1.5*f['value_cultivation'])*f['self_need_cost']
    score+=(.1+f['value_integrity'])*f['honest_disclosure']+.7*f['value_reputation']*f['visibility']
    score-=(.1+1.5*f['value_autonomy'])*f['privacy']
    score+=(f['trait_assertiveness']-.5)*f['assertion']
    score-=2*f['trait_resentment']*f['rejection_history']*(f['disclosure']+f['route_buy']+f['help'])
    score-=(1.3-f['trait_patience'])*f['time']+6*f['repeat']+2*f['pending']
    score+=.25*f['goal_active']*(1-f['goal_progress'])
    exhausted=np.maximum(0.,-f['budget_remaining'])
    score-=exhausted*(.5+f['value_autonomy'])*(f['cost']+f['uncertainty'])
    score+=f['waiting']*(.05+.2*f['trait_patience'])+1.7*f['work_wait']
    score+=f['defer']*(.2+.3*f['trait_patience']+.3*f['stagnation']+.2*exhausted-1.5*f['progress_possible'])
    score+=f['abandon']*(.3*f['goal_failures']+.3*f['stagnation']+.3*exhausted-.8*f['trait_assertiveness']-1)
    return score.astype(np.float32)


def choose(context,mind,scorer,beam=2,collect=None,profile=None):
    started=perf_counter();space=DecisionSpace(context,mind);trace=[];frontier=[()]
    inference=0.;samples=0
    def score(options):
        nonlocal inference,samples
        values=encode(context,mind,options);start=perf_counter()
        result=np.asarray(scorer.score(values),np.float32);inference+=perf_counter()-start;samples+=len(options)
        if result.shape!=(len(options),) or not np.isfinite(result).all():raise ValueError('mind51 invalid prediction')
        return result
    for stage in range(4):
        groups=[(prefix,space.options(prefix)) for prefix in frontier]
        groups=[(prefix,opts) for prefix,opts in groups if opts]
        scores=score([o for _,opts in groups for o in opts]);offset=0;next_frontier=[]
        for prefix,options in groups:
            local=scores[offset:offset+len(options)];offset+=len(options)
            order=sorted(range(len(options)),key=lambda i:(-float(local[i]),options[i]['key']))
            retained=order if stage<2 else order[:beam]
            trace.append(dict(stage=old.STAGES[stage],prefix=list(prefix),options=options,scores=local.tolist(),
                              retained=retained,truncated=len(options)-len(retained),
                              coverage_policy='all_goals_and_routes' if stage<2 else 'model_top_children'))
            if collect:collect(context,mind,options)
            for i in retained:next_frontier.append(options[i] if stage==3 else prefix+(options[i]['key'],))
        frontier=next_frontier
    # Bound final work without dropping an entire available goal/route family.
    if len(frontier)>MAX_FINAL:
        scores=score(frontier);families={}
        order=sorted(range(len(frontier)),key=lambda i:(-float(scores[i]),frontier[i]['key']))
        for i in order:families.setdefault((frontier[i]['goal'],frontier[i]['route']),i)
        keep=list(families.values());keep+= [i for i in order if i not in keep][:MAX_FINAL-len(keep)]
        frontier=[frontier[i] for i in keep]
    final=[dict(o,stage='final') for o in frontier]
    scores=score(final);selected=min(range(len(final)),key=lambda i:(-float(scores[i]),final[i]['key']))
    trace.append(dict(stage='final',options=final,scores=scores.tolist(),selected=selected,
                      route_coverage=sorted({o['route'] for o in final})))
    if collect:collect(context,mind,final)
    if profile is not None:profile.update(choice_ms=(perf_counter()-started)*1000,inference_ms=inference*1000,
                                        options_encoded=samples,final_options=len(final))
    return final[selected],trace
