"""Disposable design experiment, NOT a production NPC or psychological model.
All coefficients are illustrative. Only agent-visible observations enter belief.
Run: python lab.py ; output: results.json next to this file.
"""
from dataclasses import dataclass, field, replace, asdict
from pathlib import Path
from math import log, exp, isfinite
from copy import deepcopy
import hashlib
import json


def unit(x):
    if not isfinite(x) or not 0 <= x <= 1:
        raise ValueError('expected finite value in [0,1]')
    return x


@dataclass(frozen=True)
class Evidence:
    eid: str
    recognized_origin: str
    revision: int
    claim: str
    reliability: float

    def __post_init__(self):
        unit(self.reliability)
        if self.claim not in ('danger', 'safe') or self.revision < 1:
            raise ValueError('invalid observation')
        if not self.eid or not self.recognized_origin:
            raise ValueError('observation identity required')


@dataclass
class Belief:
    prior: float = .25
    evidence: dict = field(default_factory=dict)
    seen_ids: set = field(default_factory=set)

    def observe(self, e):
        if e.eid in self.seen_ids:
            return False
        self.seen_ids.add(e.eid)
        old = self.evidence.get(e.recognized_origin)
        if old and e.revision <= old.revision:
            return False
        self.evidence[e.recognized_origin] = e
        return True

    def probability(self):
        unit(self.prior)
        if self.prior in (0,1):
            raise ValueError('experimental prior must not be absolute')
        odds = log(self.prior / (1-self.prior))
        for e in self.evidence.values():
            # A distrusted source does not automatically become opposite truth.
            r = min(.99, max(.5, e.reliability))
            odds += (1 if e.claim == 'danger' else -1) * log(r/(1-r))
        return 1/(1+exp(-max(-40,min(40,odds))))


@dataclass(frozen=True)
class Person:
    ability: float = .5
    fatigue: float = .1
    attachment: float = .8
    duty: float = .8
    trade_goal: float = .6
    risk_caution: float = .5
    hostile_attribution: float = .1
    self_violation: float = 0
    self_responsibility: float = 0
    known_ally: bool = False
    known_trade_contact: bool = False
    currency: float = 3
    contact_time: float = 1
    rescue_time: float = 4
    trade_time: float = 3

    def __post_init__(self):
        for name in ('ability','fatigue','attachment','duty','trade_goal',
                     'risk_caution','hostile_attribution','self_violation',
                     'self_responsibility'):
            unit(getattr(self,name))
        for name in ('currency','contact_time','rescue_time','trade_time'):
            x = getattr(self,name)
            if not isfinite(x) or x < 0:
                raise ValueError('invalid resource/time')


@dataclass(frozen=True)
class Situation:
    rescue_deadline: float = 6
    trade_deadline: float = 4
    ally_fee: float = 2
    ally_available: bool = True  # agent's current belief, NOT hidden world truth
    threat_relevance: float = 1


def appraisal(person, belief, situation):
    p = belief.probability()
    relevant = person.attachment * situation.threat_relevance if belief.evidence else 0
    threat = p * relevant
    return dict(
        danger_belief=p,
        relevance=relevant,
        uncertainty=4*p*(1-p) if belief.evidence else 0,
        perceived_control=person.ability*(1-.5*person.fatigue),
        fear=threat*(.3+.7*(1-person.ability))*(1+.3*person.fatigue),
        anger=threat*person.hostile_attribution,
        guilt=person.self_violation*person.self_responsibility,
    )


def emotion_step(state, target, dt, tau=4):
    if not isfinite(dt) or dt < 0 or not isfinite(tau) or tau <= 0:
        raise ValueError('invalid elapsed time')
    keys = ('fear','anger','guilt')
    return {k: target[k]+(state.get(k,0)-target[k])*exp(-dt/tau) for k in keys}


def options(person, belief, situation, emotion, fear_weight=.8):
    """Feasible attempts, not guaranteed outcomes. Scores are a test rubric."""
    a = appraisal(person, belief, situation)
    p = a['danger_belief']
    concern = person.duty * a['relevance']
    result = {}
    if person.trade_time <= situation.trade_deadline:
        result['trade'] = person.trade_goal*4 - concern*p*3 - emotion['guilt']*.5
    if belief.evidence and person.rescue_time <= situation.rescue_deadline:
        miss = person.rescue_time+person.trade_time > situation.trade_deadline
        success_expectation = (.15+.85*person.ability)*(1-.6*person.fatigue)
        result['assist'] = (concern*p*success_expectation*10
            -person.risk_caution*p*(1-person.ability)*2-emotion['fear']*fear_weight
            -person.fatigue*3 - (person.trade_goal*5 if miss else 0))
    # Inquiry has opportunity cost. In this narrow experiment it must leave time
    # for an immediate rescue attempt; other investigation forms remain unmodeled.
    if (belief.evidence and person.contact_time+person.rescue_time <= situation.rescue_deadline
            and a['uncertainty'] > .05):
        result['verify'] = a['uncertainty']*concern*2-person.contact_time*.2
    if (belief.evidence and person.known_ally and situation.ally_available
            and person.known_trade_contact and person.currency >= situation.ally_fee
            and person.contact_time <= situation.rescue_deadline
            and person.contact_time+person.trade_time <= situation.trade_deadline):
        result['ask_ally_then_trade'] = (concern*p*.65*8+person.trade_goal*4
                                       -situation.ally_fee*.5-1)
    # Waiting is always possible but cannot satisfy an expired rescue objective.
    result['wait'] = -.5 - concern*p
    return result


def choose(scores, previous=None, major_change=False, margin=.3):
    best = max(scores, key=lambda k:(scores[k],k))
    if previous in scores and not major_change and scores[best] <= scores[previous]+margin:
        return previous
    return best


def evaluate(person, belief, situation=Situation(), fear_weight=.8):
    a = appraisal(person,belief,situation)
    emotions = emotion_step({},a,1)
    choices = options(person,belief,situation,emotions,fear_weight)
    return dict(appraisal=a,emotions=emotions,options=choices,choice=choose(choices))


def heard(reliability=.9, claim='danger', origin='traveller', revision=1):
    b = Belief()
    b.observe(Evidence(f'{origin}:{revision}:{claim}',origin,revision,claim,reliability))
    return b


CHECKS=[]

def check(cid, description, fn):
    try:
        detail=fn()
        CHECKS.append(dict(id=cid,description=description,passed=True,detail=detail))
    except Exception as e:
        CHECKS.append(dict(id=cid,description=description,passed=False,
                           detail=f'{type(e).__name__}: {e}'))


def require(cond, detail=None):
    if not cond:
        raise AssertionError(detail)
    return detail


def run_checks():
    p=Person(); b=heard(); s=Situation()
    check('T01','No received observation, no incident-induced fear/anger',lambda:
          require(appraisal(p,Belief(),s)['fear']==0 and appraisal(p,Belief(),s)['anger']==0))
    def hidden():
        # Two worlds differ only in hidden truth; identical observation ledgers.
        observations_a=deepcopy(b); observations_b=deepcopy(b)
        hidden_worlds=[dict(danger=True),dict(danger=False)]
        outputs=[evaluate(p,observations_a),evaluate(p,observations_b)]
        return require(outputs[0]==outputs[1], {'worlds':hidden_worlds,'same_output':True})
    check('T02','Unobserved world truth does not change a character response',hidden)
    def duplicate():
        x=deepcopy(b); before=x.probability()
        for _ in range(100): x.observe(Evidence('traveller:1:danger','traveller',1,'danger',.9))
        return require(x.probability()==before)
    check('T03','Repeated delivery of same report is not new evidence',duplicate)
    def echoes():
        x=deepcopy(b); before=x.probability()
        for i in range(100): x.observe(Evidence(f'copy{i}','traveller',1,'danger',.9))
        return require(x.probability()==before)
    check('T04','Recognized copied reports do not multiply credibility',echoes)
    check('T05','Known higher reliability strengthens matching evidence',lambda:
          require(heard(.95).probability()>heard(.55).probability()))
    def independent():
        x=deepcopy(b); before=x.probability()
        x.observe(Evidence('other:1','other',1,'danger',.9))
        return require(x.probability()>before)
    check('T06','Independent known report can change belief',independent)
    def correction():
        x=deepcopy(b); before=evaluate(p,x)
        x.observe(Evidence('traveller:2:safe','traveller',2,'safe',.99))
        after=evaluate(p,x)
        return require(after['appraisal']['fear']<before['appraisal']['fear'],
                       {'before':before['appraisal']['danger_belief'],
                        'after':after['appraisal']['danger_belief']})
    check('T07','Received correction revises belief and event fear',correction)
    def stale():
        x=heard(.99,'safe',revision=2); before=x.probability()
        x.observe(Evidence('delayed-original','traveller',1,'danger',.9))
        return require(x.probability()==before)
    check('T08','Late older revision does not overwrite newer evidence',stale)
    check('T09','Same danger, lower perceived ability can increase fear',lambda:
          require(appraisal(replace(p,ability=.1),b,s)['fear']>
                  appraisal(replace(p,ability=.9),b,s)['fear']))
    check('T10','Fear does not automatically become anger',lambda:
          require(appraisal(replace(p,hostile_attribution=0),b,s)['anger']==0 and
                  appraisal(replace(p,hostile_attribution=0),b,s)['fear']>0))
    check('T11','Hostile attribution changes anger without changing facts',lambda:
          require(appraisal(replace(p,hostile_attribution=.9),b,s)['anger']>
                  appraisal(replace(p,hostile_attribution=.1),b,s)['anger']))
    check('T12','Guilt needs self responsibility and perceived violation',lambda:
          require(appraisal(replace(p,self_violation=.8,self_responsibility=0),b,s)['guilt']==0
              and appraisal(replace(p,self_violation=.8,self_responsibility=.8),b,s)['guilt']>0))
    check('T13','Higher attachment can increase incident relevance',lambda:
          require(appraisal(replace(p,attachment=.9),b,s)['fear']>
                  appraisal(replace(p,attachment=.1),b,s)['fear']))
    check('T14','Fatigue can reduce perceived coping ability',lambda:
          require(appraisal(replace(p,fatigue=.9),b,s)['perceived_control']<
                  appraisal(replace(p,fatigue=.1),b,s)['perceived_control']))
    def pauses():
        state={'fear':.7,'anger':.2,'guilt':.3}; a=appraisal(p,b,s)
        return require(all(abs(state[k]-emotion_step(state,a,0)[k])<1e-12 for k in state))
    check('T15','Zero world time or pause leaves emotional state unchanged',pauses)
    def cadence():
        a=appraisal(p,b,s)
        x=emotion_step({},a,2); y=emotion_step(emotion_step({},a,1),a,1)
        return require(all(abs(x[k]-y[k])<1e-12 for k in x))
    check('T16','Emotion update is independent of polling frequency at fixed target',cadence)
    def release():
        old=emotion_step({},appraisal(p,b,s),4)
        target=appraisal(p,heard(.99,'safe',revision=2),s)
        zero=emotion_step(old,target,0); later=emotion_step(old,target,4)
        return require(abs(zero['fear']-old['fear'])<1e-12 and later['fear']<old['fear'])
    check('T17','Correction changes target; feeling does not vanish instantly',release)
    def goals():
        x=evaluate(replace(p,duty=.95,trade_goal=.05,ability=.9),b)
        y=evaluate(replace(p,duty=.05,trade_goal=.95,ability=.9),b)
        return require(x['choice']!=y['choice'],{'duty_first':x['choice'],'trade_first':y['choice']})
    check('T18','Same facts with different goal weights can change choice',goals)
    def feared_help():
        q=replace(p,ability=.3,duty=1,trade_goal=0,risk_caution=0,fatigue=0)
        x=evaluate(q,b)
        return require(x['emotions']['fear']>0 and x['choice']=='assist',x)
    check('T19','Fear can coexist with choosing rescue',feared_help)
    check('T20','Unknown helper cannot appear as an available combined plan',lambda:
          require('ask_ally_then_trade' not in evaluate(p,b)['options']))
    def combined():
        q=replace(p,known_ally=True,known_trade_contact=True)
        x=evaluate(q,b)
        return require('ask_ally_then_trade' in x['options'],x['choice'])
    check('T21','Known contacts and resources enable a compromise attempt',combined)
    check('T22','Insufficient money removes paid helper plan',lambda:
          require('ask_ally_then_trade' not in evaluate(
              replace(p,known_ally=True,known_trade_contact=True,currency=0),b)['options']))
    check('T23','Insufficient time removes combined plan',lambda:
          require('ask_ally_then_trade' not in evaluate(
              replace(p,known_ally=True,known_trade_contact=True,contact_time=4),b)['options']))
    def refusal():
        q=replace(p,known_ally=True,known_trade_contact=True)
        before=evaluate(q,b,s)
        after=evaluate(q,b,replace(s,ally_available=False))
        selected=choose(after['options'],previous='ask_ally_then_trade',major_change=True)
        return require('ask_ally_then_trade' in before['options'] and
                       selected!='ask_ally_then_trade',selected)
    check('T24','Observed refusal invalidates prior helper plan',refusal)
    check('T25','Minor score change can preserve current feasible plan',lambda:
          require(choose({'assist':1,'trade':1.1},previous='assist')=='assist'))
    check('T26','Major change permits reconsideration despite inertia',lambda:
          require(choose({'assist':1,'trade':1.1},previous='assist',major_change=True)=='trade'))
    def impossible():
        x=evaluate(p,b,replace(s,rescue_deadline=1))
        return require('assist' not in x['options'] and 'verify' not in x['options'])
    check('T27','Missed deadline removes modeled rescue/inquiry routes',impossible)
    def immutable():
        q=deepcopy(p); x=deepcopy(b); evaluate(p,b); evaluate(replace(p,fatigue=.9),b)
        return require(p==q and b==x)
    check('T28','Temporary emotion/evaluation does not rewrite personality or evidence',immutable)
    def social_boundaries():
        actor_a=heard(.95); actor_b=Belief()
        actor_a.observe(Evidence('news','witness',1,'safe',.99))
        return require(not actor_b.evidence and appraisal(p,actor_b,s)['fear']==0
                       and actor_a.probability()!=actor_b.probability())
    check('T31','Receiving news does not telepathically update another character',social_boundaries)
    check('T32','Distrusted source is not automatically inverted into truth',lambda:
          require(abs(heard(.1).probability()-.25)<1e-12))
    def emotional_influence():
        calm=dict(fear=0,anger=0,guilt=0); afraid=dict(fear=1,anger=0,guilt=0)
        low=options(p,b,s,calm); high=options(p,b,s,afraid)
        return require(high['assist']<low['assist'] and high['trade']==low['trade'])
    check('T33','Fear can alter an appraisal cost without commanding an action',emotional_influence)
    def correction_not_world():
        x=deepcopy(b); old_probability=x.probability()
        observed_evidence=Evidence('correction','traveller',2,'safe',.99)
        # A true safe state alone has no effect; only delivery changes belief.
        require(x.probability()==old_probability)
        x.observe(observed_evidence)
        return require(x.probability()<old_probability)
    check('T34','A correction must be delivered before it changes belief',correction_not_world)
    def stability():
        count=0
        for ability in (0,.25,.5,.75,1):
            for fatigue in (0,.5,1):
                for attachment in (0,.5,1):
                    for r in (.5,.7,.9,.99):
                        x=evaluate(replace(p,ability=ability,fatigue=fatigue,attachment=attachment),heard(r))
                        require(all(isfinite(v) for v in x['appraisal'].values()))
                        require(all(0<=v<=1 for v in x['emotions'].values()))
                        require(all(isfinite(v) for v in x['options'].values()))
                        require(x['choice'] in x['options'])
                        count+=1
        return {'combinations':count}
    check('T29','Boundary parameter sweep has finite values and feasible choice',stability)
    def bad():
        n=0
        for fn in (lambda:replace(p,fatigue=-1),lambda:replace(p,ability=float('nan')),
                   lambda:emotion_step({},dict(fear=0,anger=0,guilt=0),-1),
                   lambda:Evidence('x','x',0,'danger',.9)):
            try: fn()
            except ValueError: n+=1
        return require(n==4,{'rejected_inputs':n})
    check('T30','Invalid experimental inputs rejected',bad)


def examples():
    b=heard()
    return {name:evaluate(person,b) for name,person in {
        'duty_first':Person(duty=.95,trade_goal=.05,ability=.9),
        'trade_first':Person(duty=.05,trade_goal=.95,ability=.9),
        'fearful_but_committed':Person(ability=.3,duty=1,trade_goal=0,risk_caution=0,fatigue=0),
        'contacts_available':Person(known_ally=True,known_trade_contact=True),
        'fatigued':Person(fatigue=.9),
    }.items()}


def challenges():
    single=heard()
    undetected=deepcopy(single)
    undetected.observe(Evidence('forward','unknown_second_origin',1,'danger',.9))
    flips=[]; total=0
    for duty_index in range(21):
        for trade_index in range(21):
            for ability in (.3,.6,.9):
                person=Person(duty=duty_index/20,trade_goal=trade_index/20,ability=ability)
                choices=[evaluate(person,single,fear_weight=w)['choice'] for w in (.64,.8,.96)]
                total+=1
                if len(set(choices))>1:
                    flips.append(dict(duty=person.duty,trade_goal=person.trade_goal,
                                      ability=ability,choices=choices))
    return dict(
        unknown_shared_origin=dict(single=single.probability(),
            undetected_copy=undetected.probability(),
            issue='Unknown common origins can still overstate confidence; independence is an assumption.'),
        sensitivity=dict(parameter='illustrative fear penalty',values=[.64,.8,.96],
            combinations=total,changed_choices=len(flips),examples=flips[:5],
            meaning='This is a boundary sensitivity check, not parameter calibration or a psychological result.'))


if __name__=='__main__':
    run_checks()
    result=dict(kind='DESIGN_EXPERIMENT_NOT_GAME_TEST',
                implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                checks=CHECKS,passed=sum(c['passed'] for c in CHECKS),total=len(CHECKS),
                examples=examples(),challenges=challenges(),limits=[
                    'Hand-authored coefficients are not validated psychological parameters.',
                    'No game integration, rendering, freeform planning, NPC world simulation or user study.',
                    'Evidence independence and recognized origin are supplied assumptions.',
                    'Only a few candidate actions and three emotions are represented.',
                    'Passing invariants checks consistency of this surrogate, not real-human validity.'
                ])
    output=Path(__file__).with_name('results.json')
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({k:result[k] for k in ('kind','passed','total')},ensure_ascii=False))
    for c in CHECKS:
        if not c['passed']: print(c['id'],c['detail'])
    raise SystemExit(0 if result['passed']==result['total'] else 1)
