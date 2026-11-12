"""Versioned personal predicates shared by memory, training and observation."""
from .mind_v51 import Mind as Previous
from .mind_v52 import OBJECTIVES as PREVIOUS_OBJECTIVES

OBJECTIVES=PREVIOUS_OBJECTIVES+('learning.control',)

SCHEMA='npc-goals/0.5.3'


def stock(view):return sum(r['quantity'] for r in view['inventory'] if r['item']=='res.medium_g1')


def resolved(view):
    social=view['social']
    return sum(r['status']=='accepted' for r in social['proposals'])


def baseline(view):return dict(cash=view['self']['money'],resolved=resolved(view))


def origin_for(objective,view,mind):
    rows=[g for g in mind.get('goals',[]) if g['objective']==objective and g['status'] in ('active','suspended')]
    goal=next((g for g in rows if g['status']=='active'),rows[-1] if rows else None)
    return goal['predicate_baseline'] if goal and 'predicate_baseline' in goal else baseline(view)


def measure(objective,view,origin=None):
    origin=origin or baseline(view)
    if 'self' in origin:origin=baseline(origin)
    if objective=='resources.money':return max(0.,min(1.,(view['self']['money']-origin['cash'])/10))
    if objective=='resources.materials':
        return min(1.,stock(view)/max(1,view['routes']['material_count']))
    if objective=='learning.theory':
        c=view['continuation'];return min(1.,c['theory_seconds']/max(1,c['required_theory_seconds']))
    if objective=='learning.control':return min(1.,view['self']['control']/100)
    if objective=='learning.practice':
        p=view['practice'];return .6*min(1.,p['progress_seconds']/max(1,p['required_practice_seconds']))+.4*min(1.,len(p['evidence'])/3)
    if objective=='relationships.exchange':return min(1.,max(0,resolved(view)-origin['resolved']))
    if objective=='growth.advance':return Previous.progress(view,'growth')
    if objective=='recovery.restore':return Previous.progress(view,'recovery')
    raise ValueError('unknown goal predicate')
