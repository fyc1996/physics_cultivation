"""Estimate personal benefit and opportunity costs using received evidence only."""


def tendency(mind, key):
    scope = mind.state['traits'] if key in mind.state['traits'] else mind.state['values']
    return scope[key] / 100.


def response_estimate(view, mind, peer, topic):
    records = mind.state['relation_facets'].get(peer, {}).get('topics', {}).get('interaction', {}).get(topic, ())
    positive = sum(row['outcome'] in ('accepted', 'completed', 'answered') for row in records)
    negative = sum(row['outcome'] in ('declined', 'cancelled', 'expired') for row in records)
    return (1. + positive) / (2. + positive + negative)


def adjust(view, mind, goal, action, target, profile, *, spec=None):
    time, cost, risk, progress, relevance, quality, urgency, linked = profile
    verb, terms = action['verb'], action['terms']
    social = tendency(mind, 'sociability')
    caution = tendency(mind, 'caution')
    autonomy = tendency(mind, 'autonomy')
    reciprocal = tendency(mind, 'reciprocity')
    occupied = bool(view.get('active_work') or view.get('life_v60', {}).get('busy'))
    recent_contacts = sum(ep.get('at', -1000000) >= view['at']-600
                          and ep.get('action', {}).get('verb') in ('life_invite_contest', 'journey_propose', 'inquire')
                          for ep in mind.state.get('episodes', ()))
    if verb.startswith('life_') and 'contest' in verb:
        case = next((c for c in view.get('life_v60', {}).get('contests', ())
                     if c['id'] == terms.get('contest')), {})
        peer = terms.get('to') or next((p for p in case.get('players', ()) if p != view['actor']), target)
        willingness = response_estimate(view, mind, peer, 'contest')
        personal_value = social * .45 + reciprocal * .25 + (1-autonomy) * .15
        if verb == 'life_invite_contest':
            relevance = personal_value * willingness if goal['objective'] == 'relationships.exchange' else .02
            progress = .08 * willingness
            risk = max(risk, .15 + .55*(1-willingness) + .2*caution + .2*occupied + .08*recent_contacts)
            time = max(time, 180/86400)
        elif verb == 'life_accept_contest':
            relevance = personal_value if goal['objective'] == 'relationships.exchange' else .08
            progress = personal_value * .4
            risk = max(risk, caution*.35 + occupied*.6)
        elif verb == 'life_decline_contest':
            relevance = max(0., .25 + autonomy*.2 + caution*.15 - social*.25)
            progress = .05
    if verb in ('journey_propose', 'journey_respond') and terms.get('decision') != 'decline':
        peer = terms.get('to', target)
        willingness = response_estimate(view, mind, peer, 'journey')
        risk = min(1., risk + (1-willingness)*.25)
        quality = min(quality, .4 + willingness*.5)
    if verb in ('journey_pause', 'journey_exit'):
        case = next((entry for entry in view.get('interaction_v60', {}).get('agreements', ())
                     if entry['id'] == terms.get('agreement')), {})
        active_work = view.get('active_work') or {}
        destination = case.get('destination')
        work_towards_agreement = (active_work.get('kind') == 'travel'
                                  and any(job.get('id') == active_work.get('id')
                                          and job.get('terms', {}).get('place') == destination
                                          for job in view.get('society', {}).get('jobs', ())))
        remaining = case.get('due', view['at']) - view['at']
        travel_or_gather = 300 if view.get('society', {}).get('location') == destination else 600
        if case.get('status') == 'accepted' and remaining > travel_or_gather:
            # Releasing a viable commitment loses its opportunity and any
            # travel already invested. Time pressure and genuine conflicts
            # reduce that cost, so the option can still compete.
            feasible = not occupied or work_towards_agreement
            if feasible:
                cost = max(cost, .4 + .4*reciprocal + .2*work_towards_agreement)
                relevance *= .4
                linked = 0.
            if verb == 'journey_pause':
                time = max(time, 120 / 86400.)
    if spec is not None or verb.startswith('society_'):
        fixed = spec['fixed'] if spec else terms.get('terms', {})
        kind = spec['kind'] if spec else terms.get('kind')
        if kind == 'teaching' and fixed.get('teacher') == view['actor']:
            relevance = max(relevance, .35*reciprocal + .25*social)
            cost = max(cost, fixed.get('seconds', 3600)/86400 * (.5+autonomy))
        if terms.get('decision') == 'decline':
            progress = 0.
    locality = view.get('local_v61', {})
    charters = [c for c in locality.get('charters', ()) if c.get('status') == 'active']
    permits = {p['charter'] for p in locality.get('passes', ()) if p.get('status') == 'active'}
    destination = terms.get('place')
    if verb == 'travel' and view.get('society', {}).get('location') == 'valley':
        if any(c['destination'] == destination and c['id'] not in permits for c in charters):
            risk = 1.
            progress = 0.
    if verb == 'local_pass':
        charter = next((c for c in charters if c['id'] == terms['charter']), {})
        needed = charter.get('destination') not in mind.state.get('visited_places', ())
        relevance = max(relevance, .8 if needed and goal['objective'] == 'exploration.discover' else .1)
        progress = .45 if needed else .1
    return (time, cost, min(1., risk), min(1., progress), min(1., relevance), quality, urgency, linked)
