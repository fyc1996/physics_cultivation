"""Bounded tensor inputs built exclusively from one NPC's observations and memory."""
from math import log1p

import numpy as np

from .mind_v5 import TRAITS, VALUES, digest
from .policy_v55 import goal_features

HIDDEN = 64
SELF_WIDTH = 36
TOKEN_WIDTH = 24
OPTION_WIDTH = 64
GOAL_CONTEXT_WIDTH = 16
DAY = 86400
TYPES = ('person', 'item', 'place', 'skill', 'commitment', 'evidence', 'memory', 'work')
STATUSES = ('open', 'accepted', 'waiting', 'working', 'completed', 'blocked', 'failed', 'deferred')
TOPICS = ('skills', 'inventory', 'money', 'work')


def scale(value, unit=1):
    return min(2., log1p(max(0, value or 0))/log1p(10*unit))


def token(kind, *, age=None, quantity=0, value=0, status=None, topic=None, confidence=None,
          relationship=(), flags=()):
    x = np.zeros(TOKEN_WIDTH, np.float32)
    x[TYPES.index(kind)] = 1
    if age is not None:
        x[8:10] = (scale(age, DAY), 1.)
    x[10:12] = (scale(quantity), scale(value, 40))
    if status in STATUSES:
        x[12] = (1+STATUSES.index(status))/len(STATUSES)
    if topic in TOPICS:
        x[13+TOPICS.index(topic)] = 1.
    if confidence is not None:
        x[17:19] = (confidence, 1.)
    x[19:19+len(relationship)] = relationship
    x[22:22+len(flags)] = flags
    return x


def person(peer, state, evidence, now):
    relationship = state['relations'].get(peer, {})
    facets = state['relation_facets'].get(peer, {})
    report = evidence.get(peer)
    return token('person', age=now-report['at'] if report else None,
                 topic=report.get('topic') if report else None,
                 confidence=float(report.get('source') == 'verified_personal_snapshot') if report else None,
                 relationship=(relationship.get('affinity', 0)/100, facets.get('reliability', 0),
                               facets.get('competence', 0)))


def evidence_by_peer(view):
    result = {}
    for record in view.get('interactions', {}).get('evidence', []):
        if record.get('to') == view['actor']:
            prior = result.get(record['subject'])
            if prior is None or record['at'] >= prior['at']:
                result[record['subject']] = record
    return result


def evidence_token(report, now):
    value = report.get('value')
    quantity = 0
    money = 0
    named_skill = False
    if report['topic'] == 'inventory' and isinstance(value, list):
        quantity = sum(row.get('quantity', 0) for row in value)
    elif report['topic'] == 'skills' and isinstance(value, dict):
        skills = value.get('recipes', [])
        quantity = len(skills)
        named_skill = 'proc.medium1' in skills
    elif report['topic'] == 'work' and isinstance(value, list):
        quantity = len(value)
    elif report['topic'] == 'money' and type(value) is int:
        money = value
    return token('evidence', age=now-report['at'], topic=report['topic'], quantity=quantity, value=money,
                 confidence=float(report.get('source') == 'verified_personal_snapshot'),
                 flags=(float(value is not None), float(named_skill)))


def relevant_peers(view, state, evidence, limit=32, preferred=()):
    peers = set(view.get('social', {}).get('contacts', []))
    ended = {other for pair in view.get('interactions', {}).get('ended_contacts', [])
             for other in pair if other != view['actor']}
    related = state['relations']
    relevant = set(preferred)
    return sorted(peers-ended, key=lambda peer: (peer not in relevant, peer not in evidence,
                  -evidence.get(peer, {}).get('at', 0), -related.get(peer, {}).get('affinity', 0),
                  digest((state.get('random_seed', 0), peer))))[:limit]


def inputs(view, mind, brain, goals=None):
    state = mind.state
    me = view['self']
    now = view['at']
    society = view.get('society', {})
    interactions = view.get('interactions', {})
    stock = view['inventory']
    work = view.get('active_work') or {}
    debt = sum(r.get('remaining') or 0 for r in state['responsibilities'] if r.get('debtor') == view['actor'])
    age, nominal = me.get('age_seconds'), me.get('nominal_lifespan_seconds')
    self_values = [
        scale(me['money'], 40), me['progress']/10000, me['control']/100,
        me['mana']/max(1, me['mana_capacity']), float(me['alive']), float(bool(work)),
        float(bool(view.get('backlash_present'))), scale(max(0, (work.get('due') or now)-now), DAY),
        scale(debt, 40), scale(len(stock)), scale(len(state['responsibilities'])),
        scale(age, DAY), scale(nominal, DAY), min(4., age/max(1, nominal)) if age is not None and nominal else 0.,
        float(age is not None and nominal is not None), scale(view['continuation']['theory_seconds'], DAY),
        scale(view['practice']['progress_seconds'], DAY), scale(len(society.get('skills', []))),
        float(me['chapter_learned']), float(me['recovery_learned']),
        float(society.get('location') == 'valley'), float(society.get('location') is not None),
    ]
    self_values += [state['traits'][k]/100 for k in TRAITS] + [state['values'][k]/100 for k in VALUES]
    evidence = evidence_by_peer(view)
    peers = relevant_peers(view, state, evidence, preferred=[p.get('target') for p in brain['plans'].values()])
    tokens = [person(peer, state, evidence, now) for peer in peers]
    tokens += [token('item', quantity=row['quantity'], flags=(1., float(row['item'] == 'res.medium_g1')))
               for row in sorted(stock, key=lambda row: (-row['quantity'], row['item'], row['id']))[:32]]
    known_places = set(society.get('known_places', []))
    tokens += [token('place', flags=(float(p['id'] in known_places),
                                   float(p['id'] == society.get('location'))))
               for p in society.get('places', [])[:16]]
    tokens += [token('skill', flags=(1., float(recipe == 'proc.medium1')))
               for recipe in sorted(society.get('skills', []))[:16]]
    commitments = list(state['responsibilities']) + society.get('agreements', [])
    deadlines = sorted(commitments, key=lambda row: (row.get('due') or 2**63, row['id']))
    tokens += [token('commitment', age=max(0, (row.get('due') or now)-now), quantity=row.get('remaining'),
                     status=row.get('status'), flags=(float(row.get('debtor') == view['actor']),
                                                      float(row.get('due') is not None)))
               for row in deadlines[:24]]
    known_reports = {(r['subject'], r['topic']): r for r in interactions.get('evidence', [])
                     if r.get('to') == view['actor']}
    reports = sorted(known_reports.values(), key=lambda r: (r['at'], r['subject'], r['topic']))[-24:]
    tokens += [evidence_token(row, now) for row in reports]
    tokens += [token('memory', age=now-row['at'], flags=(float(row['accepted'] is True),
                                                       float(row['accepted'] is False)))
               for row in state['episodes'][-16:]]
    if work:
        tokens.append(token('work', age=now-(work.get('started') or now), status='working'))
    purposes = goals if goals is not None else state['personal_goals']
    return dict(self_state=np.asarray(self_values, np.float32),
                entities=np.asarray(tokens, np.float32).reshape(-1, TOKEN_WIDTH),
                recurrent=np.asarray(brain['hidden'], np.float32),
                goals=goal_features(dict(observation=view), mind, purposes),
                plans=np.asarray([goal_context(p, brain['plans'].get(p['id']), mind, view)
                                  for p in purposes], np.float32).reshape(-1, GOAL_CONTEXT_WIDTH))


def plan_features(plan):
    phases = ('evidence', 'respond', 'ready', 'result', 'act', 'blocked', 'done')
    x = np.zeros(8, np.float32)
    if plan:
        x[phases.index(plan['phase'])] = 1.
        x[-1] = float(plan['target'] != 'self')
    return x


def goal_context(goal, plan, mind, view):
    episodes = [row for row in mind.state['episodes'][-64:] if row['goal_id'] == goal['id']][-8:]
    last = episodes[-1] if episodes else None
    budget = goal['budget']
    summary = [
        scale(budget['money'], 40), scale(budget['seconds'], DAY),
        scale(len(goal['dependencies'])), float(bool(goal['blocked_reason'])),
        scale(sum(row['accepted'] is True for row in episodes)),
        scale(sum(row['accepted'] is False for row in episodes)),
        scale(view['at']-last['at'], DAY) if last else 0., float(last is not None),
    ]
    return np.concatenate((plan_features(plan), np.asarray(summary, np.float32)))
