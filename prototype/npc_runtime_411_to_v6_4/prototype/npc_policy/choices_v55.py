"""Bounded v55 choices composed solely from the acting person's observation.

Candidate proposals express intent; uncertainty remains explicit and the world
rechecks consent/resources. No candidate automatically accepts or readies work.
"""
from copy import deepcopy
from .mind_v5 import digest

DAY = 86400


def options(context, mind):
    v = context['observation']; society = v.get('society', {}); actor = v['actor']; now = v['at']
    rows = []
    # Parent actions are composed by policy_v55 once, using its full legacy
    # personal projection. This module contributes only the new world verbs.
    location = society.get('location', 'valley')
    jobs = society.get('jobs', [])
    busy = bool(jobs or v.get('active_work') or v.get('attempt') or v.get('backlash_present')
                or any(v.get(k, {}).get('ongoing') for k in ('supply', 'preparation', 'practice', 'continuation', 'information')))
    cash = v['self']['money']
    goals = mind.state.get('personal_goals', [])

    def budget(objective):
        goal = next((g for g in goals if g['objective'] == objective and g['status'] not in ('abandoned', 'completed')), {})
        b = goal.get('budget', {})
        return min(cash, b.get('money', cash)), min(28800, b.get('seconds', 28800))

    def add(objective, domain, verb, terms, target=None, **facts):
        action = dict(verb=verb, terms=deepcopy(terms))
        facts.setdefault('self_work_conflict', float(busy and verb in ('society_work', 'travel', 'gather')))
        rows.append(dict(key=digest((objective, action)), goal=objective.split('.')[0], objective=objective,
            route=terms.get('decision', verb), target=target or 'self', domain=domain, action=action,
            facts=dict(facts), facts54=dict(facts), contact=target if isinstance(target, str) and target.startswith('actor.') else None,
            effects={}, dependencies=[]))

    def propose(peer, kind, terms, **facts):
        if any(p['status'] == 'open' and p['roles'] == dict(initiator=actor, recipient=peer)
               and p['kind'] == kind and p['terms'] == terms for p in society.get('proposals', [])):
            return
        objective = 'learning.skill' if kind == 'teaching' else 'cooperation.produce'
        add(objective, 'cooperation', 'society_propose', dict(to=peer, kind=kind, terms=terms, ttl=DAY),
            peer, propose=1., commitment=.5, uncertainty=.3, **facts)

    inventory = v.get('inventory', [])
    owned = {r['id']: r for r in inventory}
    def basket(stock):
        result = []
        for item, count in (('res.rice', 2), ('res.clean_water', 1)):
            lot = next((r for r in stock if r['item'] == item and r['quantity'] >= count), None)
            if lot is None:
                return None
            result.append(dict(lot=lot['id'], quantity=count))
        return result
    ended = {other for pair in v.get('interactions', {}).get('ended_contacts', []) for other in pair if other != actor}
    contacts = sorted((a for a in v.get('social', {}).get('contacts', []) if a not in ended),
                      key=lambda a: digest((mind.state.get('random_seed', 0), a)))[:8]
    known = {}
    for e in v.get('interactions', {}).get('evidence', []):
        if e['to'] == actor and now-e['at'] <= 2*DAY:
            known[e['subject'], e['topic']] = e
    skills = society.get('skills', [])
    money_budget, time_budget = budget('learning.skill')
    if location == 'valley':
        for peer in contacts:
            skill_evidence = known.get((peer, 'skills'), {})
            peer_skills = skill_evidence.get('value', {}).get('recipes', [])
            for recipe, minimum in (('proc.binder', 1800), ('proc.medium1', 3600)):
                if minimum > time_budget:
                    continue
                teacher = actor if recipe in skills else peer if recipe in peer_skills else None
                if teacher is None:
                    continue
                if teacher == actor and recipe in peer_skills:
                    continue
                fees = (0, min(2, money_budget), min(8, money_budget)) if teacher == peer else (0, 2, 8)
                for fee in sorted(set(fees)):
                    for seconds in sorted({minimum, min(time_budget, minimum*2)}):
                        propose(peer, 'teaching', dict(teacher=teacher, recipe=recipe, seconds=seconds, fee=fee),
                            cost=fee/40 if teacher == peer else 0., income=fee/40 if teacher == actor else 0.,
                            progress=.7 if teacher == peer else .05, help=.6 if teacher == actor else .1, time=seconds/28800)
            own = basket(inventory)
            peer_inventory = known.get((peer, 'inventory'), {}).get('value', [])
            theirs = basket(peer_inventory) if isinstance(peer_inventory, list) else None
            if own and theirs and budget('cooperation.produce')[1] >= 600:
                for units in (1, 2, 3):
                    propose(peer, 'cooperation', dict(recipe='compost', seconds=600,
                        materials=dict(initiator=own, recipient=theirs), initiator_units=units),
                        contribution=.5, progress=units/4, help=(4-units)/4, time=600/28800)

    for p in society.get('proposals', []):
        if p['status'] != 'open' or p['expires'] <= now:
            continue
        objective = 'learning.skill' if p['kind'] == 'teaching' else 'cooperation.produce'
        base = dict(proposal=p['id'], version=p['version'])
        if p['author'] == actor:
            add(objective, 'agreement', 'society_withdraw', base, p['to'], exit=1., time=.01)
            continue
        if p['to'] != actor:
            continue
        t = p['terms']; peer = p['author']; own_budget, seconds_budget = budget(objective)
        affordable = t['seconds'] <= seconds_budget
        if p['kind'] == 'teaching':
            affordable &= actor == t['teacher'] or t['fee'] <= own_budget
        else:
            role = next(k for k, a in p['roles'].items() if a == actor)
            affordable &= all(owned.get(r['lot'], {}).get('quantity', 0) >= r['quantity'] for r in t['materials'][role])
        if affordable:
            add(objective, 'cooperation', 'society_respond', dict(base, decision='accept'), peer,
                accept=1., requested=1., commitment=.6, uncertainty=.2, time=t['seconds']/28800)
        add(objective, 'cooperation', 'society_respond', dict(base, decision='decline'), peer,
            refuse=1., requested=1., privacy=.2, time=.01)
        replacements = []
        if p['kind'] == 'teaching':
            for fee in sorted({0, min(own_budget, 2), min(10000, t['fee']+2) if actor == t['teacher'] else min(own_budget, t['fee'])}):
                replacement = dict(t, fee=fee)
                if replacement != t:
                    replacements.append(replacement)
        else:
            for units in (1, 2, 3):
                replacement = dict(t, initiator_units=units)
                if replacement != t:
                    replacements.append(replacement)
        for replacement in replacements:
            add(objective, 'cooperation', 'society_respond', dict(base, decision='counter', terms=replacement),
                peer, counter=1., terms_revision=1., commitment=.4, uncertainty=.3)

    for g in society.get('agreements', []):
        if g['status'] not in ('accepted', 'waiting', 'working'):
            continue
        objective = 'learning.skill' if g['kind'] == 'teaching' else 'cooperation.produce'
        peer = next(a for a in g['roles'].values() if a != actor)
        add(objective, 'agreement', 'society_exit', dict(agreement=g['id']), peer, exit=1., fulfillment=-.5)
        if not busy and actor not in g['ready'] and g['status'] != 'working' and location == 'valley':
            add(objective, 'cooperation', 'society_work', dict(agreement=g['id']), peer,
                perform=1., fulfillment=.5, contribution=.6, commitment=.7, time=g['terms']['seconds']/28800)
    if jobs:
        add('exploration.discover' if jobs[0]['verb'] == 'travel' else 'resources.materials', 'self', 'cancel', {}, exit=1.)
    if not busy:
        for opportunity in society.get('opportunities', []):
            if opportunity['kind'] == 'travel':
                add('exploration.discover', 'self', 'travel', dict(place=opportunity['place']), opportunity['place'],
                    progress=.3, time=300/28800)
        for source in society.get('sources', []):
            for quantity in sorted({1, min(5, source['stock']), min(10, source['stock'])}):
                if 0 < quantity <= source['stock']:
                    add('resources.materials', 'self', 'gather', dict(source=source['id'], quantity=quantity), source['id'],
                        perform=1., quantity=quantity/10, progress=quantity/10, time=300/28800)
        for org in society.get('organizations', []):
            key = org['id']
            if org['member']:
                add('organization.belong', 'organization', 'organization_leave', dict(organization=key), key, exit=1.)
                if org['place'] == location:
                    for lot in [r for r in inventory if r['quantity'] > 0][:8]:
                        for n in sorted({1, min(lot['quantity'], 3)}):
                            add('organization.belong', 'organization', 'organization_contribute',
                                dict(organization=key, lot=lot['id'], quantity=n), key,
                                contribution=n/10, cost=n/40, help=.4)
            elif org['place'] == location and org['vacancies'] > 0:
                add('organization.belong', 'organization', 'organization_join', dict(organization=key), key,
                    commitment=.2, progress=.5)
    add('resources.materials', 'self', 'wait', dict(seconds=300), wait=1., time=300/28800)
    unique = {}
    for row in rows:
        if location != 'valley' and row['action']['verb'] in (
                'make', 'draw_water', 'tend', 'sow', 'harvest', 'start', 'start_with_lots', 'resume', 'recover',
                'cultivate', 'train_control', 'breathe', 'service_work', 'practice_foundation', 'use_access', 'accept_reading'):
            continue
        row.setdefault('facts', deepcopy(row.get('facts54', row.get('effects', {}))))
        unique[digest(row['action'])] = row
    return list(unique.values())
