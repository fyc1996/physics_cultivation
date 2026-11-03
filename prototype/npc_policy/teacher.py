"""Auditable K-only heuristic proposal, not human gold or hindsight oracle."""
import math
import random
import time
from dataclasses import asdict, dataclass

from .contracts import DecisionRequest
from .encoding import project_request

CURRENT_RUBRIC='npc-policy-rubric/0.3'


@dataclass(frozen=True)
class Annotation:
    probabilities: tuple
    utilities: tuple
    acceptable: tuple
    source: str = 'heuristic_k_only_unreviewed'
    rubric: str = CURRENT_RUBRIC
    review: str = 'automatic_proposal'

    def to_dict(self):
        return asdict(self)


def annotate(request:DecisionRequest,rubric=None)->Annotation:
    if not isinstance(request,DecisionRequest):
        raise ValueError('teacher only accepts scoped DecisionRequest')
    rubric=rubric or CURRENT_RUBRIC
    if rubric not in ('npc-policy-rubric/0.2',CURRENT_RUBRIC):
        raise ValueError('unknown teacher rubric')
    p={k:request.preferences.get(k,0)/100 for k in ('growth','wealth','learning','autonomy','patience')}
    g,w,l,a,t=(p[k] for k in ('growth','wealth','learning','autonomy','patience'))
    cash=request.fact('self.money').value
    cash=40 if cash is None else cash
    values=[]
    blocked=request.plan.get('blocked_reason') if request.plan and request.plan['status']=='blocked' else None
    recent=max(0.,1-(request.at-request.plan['created_at'])/(12*3600)) if blocked else 0.
    for c in request.candidates:
        price=(c.terms or {}).get('price',sum(s.get('price',0) for s in c.steps))
        fee=price/max(1,cash)
        s=c.strategy
        if s=='cultivate': u=1.8*g-.12*t
        elif s=='make_and_sell': u=w*(.9+price/16)+.2*l-.12*g
        elif s=='gather_and_make': u=.9*w+.15*l-.25*g-.08*a
        elif s=='commission': u=.25*l+.25*w-.7*w*fee-.12*a
        elif s=='offer_teaching': u=(.65+price/12)*w+.6*l-.15*g-.1*a
        elif s=='accept_commission': u=(.8+price/6)*w+.15*l-.1*g
        elif s=='seek_teaching': u=2.1*l-.8*w*fee-.2*g-.15*a
        elif s=='buy_material': u=.6*w+.4*l-.8*w*fee-.12*a
        elif s=='buy_ink': u=.35*l+.15*w-.9*w*fee-.1*a
        elif s in ('sell_ink','sell_material'):
            u=(.55+price/8)*w-(.2*l if s=='sell_material' else 0)-.04*a
        elif s=='decline':
            bad=sum(m['count'] for m in request.memories if c.terms and
                    m['subject_ref']==f"npc-{c.terms['maker']}" and m['kind']=='CancelledByPartner')
            u=.45*a+.15*t+.15*min(bad,3)
        elif s=='continue_plan': u=.8*(g+w+l)+.25*t+.15*bool(request.agreements)
        elif s=='interrupt_plan':
            cost=.2*sum(j['kind'] in ('process','learn') for j in request.ongoing)
            u=.9*a-.25*(g+w+l)-cost*w
        else: u=.2*t-.03*sum(st.get('quantity',0)/3600 for st in c.steps if st['verb']=='wait')
        # Relevant personally known refusal/cancellation may warrant avoiding a partner.
        if c.terms and s not in ('decline',):
            bad=sum(m['count'] for m in request.memories if m['subject_ref']==f"npc-{c.terms['maker']}"
                    and m['kind']=='CancelledByPartner')
            u-=min(bad,4)*(.1+.15*a)
            busy=sum(m['count'] for m in request.memories if m['subject_ref']==f"npc-{c.terms['maker']}"
                     and m['kind']=='Rejected' and request.at-m['known_at']<86400)
            u-=min(busy,6)*(.35+.1*a)
        if request.goal and request.goal['kind']==c.goal and s not in ('wait','continue_plan'):
            u+=.12  # bounded continuity preference, not a physical lock
        if rubric==CURRENT_RUBRIC and recent:
            # Only a personally recorded failed plan: no other person's real
            # busy flag, future stock, or a uniform morality penalty.
            if blocked=='workstation_full' and s in ('make_and_sell','gather_and_make','accept_commission'):
                u-=recent*(.8+.4*t)*(.6 if s=='gather_and_make' else 1.)
            if blocked=='environment_full' and s=='cultivate':u-=recent*(.45+.2*t)
            if blocked in ('workstation_full','environment_full','teacher_busy') and s=='wait':
                hours=c.steps[0]['quantity']/3600
                u+=recent*t*.24*min(hours,3)/3
        values.append(float(u))
    top=max(values)
    weights=[math.exp((v-top)/.35) for v in values]
    total=sum(weights)
    return Annotation(tuple(v/total for v in weights),tuple(values),
                      tuple(i for i,v in enumerate(values) if v>=top-.4),rubric=rubric)


class HeuristicBackend:
    name='rule'

    def __init__(self,seed=1,explore=False):
        self.seed,self.explore=seed,explore
        self.world_ref='unspecified'

    def choose_person(self,person,options):
        started=time.perf_counter()
        req=project_request(person['K'],person['preferences'],
            f"{self.world_ref}:{person['id']}:{person['K']['version']}",options,
            person.get('goal'),person.get('plan'))
        annotation=annotate(req)
        if self.explore:
            # Independent per-person/version exploration, not a shared hidden memory.
            rng=random.Random(f'{self.seed}/{req.actor_id}/{req.k_version}')
            weights=[.9*x+.1/len(req.candidates) for x in annotation.probabilities]
            choice=rng.choices(range(len(weights)),weights=weights)[0]
        else:
            choice=max(range(len(req.candidates)),key=lambda i:annotation.utilities[i])
        return {'choice':choice,'source':'RULE_BASELINE','backend_kind':'rule',
                'model_id':'heuristic-k/'+CURRENT_RUBRIC.rsplit('/',1)[-1],'request_id':req.request_id,
                'elapsed_ms':(time.perf_counter()-started)*1000,'error':None,
                'request':req.to_dict(),'response':{'choice':choice}}

    def choose_many(self,people_and_options):
        return [self.choose_person(p,c) for p,c in people_and_options]
