"""Reviewed engineering utility rubric on K; no W or model predictions."""
import numpy as np
from .g1_contract import DAY,facts
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.tools.validate_supply import quantity

SCHEMA='g1-multi-answer-rubric/0.1'


def utilities(view,pref,plan,candidates):
    held=quantity(view,MEDIUM);out=[]
    for candidate in candidates:
        kind=candidate['kind'];f=facts(view,candidate)
        if kind=='terminal':score=0.
        elif kind=='continue':score=2.
        elif kind=='cancel':score=-1.5
        elif kind=='wait_long':score=-.35
        elif kind=='wait_short':score=0.
        elif kind=='exit':
            dates=[l['label_made_at'] for l in view['inventory'] if l['item']==MEDIUM and l['quantity']>0 and l['label_made_at'] is not None]
            remaining=min((180-(view['at']-d)/DAY for d in dates),default=180)
            p=candidate['plan']['procurement']
            score=1.3 if remaining<10 or p['deadline']-view['at']<7*DAY else -.6
        elif f['verb']=='accept_set':
            fills=held+f['quantity']>=4
            score=(2. if fills else .35+.4*pref['preparation']/100)-.12*f['cost']/max(1,f['quantity'])
            if f['date_known'] and f['remaining']<7:score-=1.
        elif kind=='complete':score=.25  # real plan commitment while saving for a set
        elif kind=='incremental':score=.15
        elif f['verb'] in ('start','resume','recover','cultivate','breathe','tend','harvest','make','sow','draw_water','sell','accept'):
            score=1.65
        else:score=.1
        out.append(score)
    return np.asarray(out,dtype=np.float32)


def targets(view,pref,plan,candidates):
    score=utilities(view,pref,plan,candidates)
    acceptable=score>=score.max()-.35
    probability=np.exp((score-score.max())/.25);probability/=probability.sum()
    return probability.astype(np.float32),acceptable
