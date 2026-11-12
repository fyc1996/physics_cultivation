"""A participant's observed stages, linked across offers, work and consequences."""
from copy import deepcopy

TERMINAL = frozenset(('cancelled', 'completed', 'declined', 'expired', 'failed', 'fulfilled',
                      'offer_closed', 'payment_observed', 'released', 'settled', 'withdrawn',
                      'superseded', 'answered', 'retreated', 'interrupted'))


def _record(affair_id, kind, role, state, deadline=None, participants=(), **basis):
    return dict(id=affair_id, kind=kind, role=role, state=state, deadline=deadline,
                participants=sorted({p for p in participants if isinstance(p, str)}),
                basis=basis)


def terminal(row):
    return row['state'] in TERMINAL or row['kind'] == 'proposal' and row['state'] == 'accepted'


def snapshot(view):
    actor = view['actor']
    interactions = view.get('interactions', {})
    society = view.get('society', {})
    newer = view.get('interaction_v60', {})
    result = {}
    proposals = {}
    for section in (interactions, society, newer):
        for proposal in section.get('proposals', ()):
            sender, recipient = proposal.get('author'), proposal.get('to')
            if actor not in (sender, recipient):
                continue
            reference = proposal['id']
            proposals[reference] = proposal
            result[reference] = _record(
                reference, 'proposal', 'offerer' if sender == actor else 'recipient',
                proposal['status'], proposal.get('expires'), (sender, recipient),
                subject=proposal.get('kind'), parent=proposal.get('parent'),
                agreement=proposal.get('agreement') or proposal.get('obligation'),
                version=proposal.get('version'))
    for section in (society, newer):
        for agreement in section.get('agreements', ()):
            people = agreement.get('roles', {})
            participants = list(people.values()) if isinstance(people, dict) else []
            participants.extend(agreement.get('parties', ()))
            if actor not in participants:
                continue
            reference = agreement['id']
            role = next((key for key, value in people.items() if value == actor), 'participant')
            if agreement.get('kind') == 'journey':
                role = 'initiator' if agreement['parties'][0] == actor else 'partner'
            result[reference] = _record(
                reference, 'agreement', role, agreement.get('status', agreement.get('state')),
                agreement.get('due'), participants, subject=agreement.get('kind'),
                proposal=agreement.get('proposal'), ready=agreement.get('ready', ()),
                work=agreement.get('work'), outcome=agreement.get('outcome'),
                stage=agreement.get('stage'), reference=agreement.get('event_id'),
                destination=agreement.get('destination'), own_work=agreement.get('contributions', {}).get(actor),
                resume_after=agreement.get('resume_after', {}).get(actor))
    for inquiry in newer.get('inquiries', ()):
        parties = inquiry['parties']
        if actor in parties:
            reference = inquiry['id']
            result[reference] = _record(
                reference, 'inquiry', 'asker' if parties[0] == actor else 'recipient',
                inquiry['status'], inquiry['due'], parties, subject='place_news',
                place=inquiry['place'], reference=inquiry.get('event_id'))
    for contest in view.get('life_v60', {}).get('contests', ()):
        players = contest.get('players', ())
        if actor in players:
            reference = contest['id']
            result[reference] = _record(
                reference, 'contest', 'challenger' if actor == players[0] else 'respondent',
                contest['status'], contest.get('due') or contest.get('expires'), players,
                completed_rounds=len(contest.get('rounds', ())), winner=contest.get('winner'))
    for debt in interactions.get('obligations', ()):
        participants = (debt.get('debtor'), debt.get('creditor'))
        if actor not in participants:
            continue
        reference = debt['id']
        result[reference] = _record(
            reference, 'obligation', 'debtor' if actor == debt['debtor'] else 'creditor',
            debt['status'], debt.get('due'), participants, subject=debt.get('kind'),
            remaining=debt.get('remaining'), paid=debt.get('paid'),
            work=debt.get('work'), proposal=debt.get('proposal'),
            delivered=bool(debt.get('outputs')))
    for case in view.get('social_rules', {}).get('cases', ()):
        actors = {role: case.get(role) for role in ('debtor', 'creditor', 'mediator')}
        role = next((key for key, value in actors.items() if value == actor), None)
        if role is None:
            continue
        consent, review, payment = (case.get(key) or {} for key in ('consent', 'review', 'payment'))
        offer_status = case['offer_status']
        if payment and review:
            state = 'payment_observed'
        elif consent.get('decision') == 'decline':
            state = 'declined'
        elif payment:
            state = 'payment_awaiting_review'
        elif consent.get('decision') == 'accept' and not review:
            state = 'awaiting_review'
        elif offer_status != 'open':
            state = 'offer_closed'
        elif not consent:
            state = 'awaiting_consent'
        else:
            state = 'awaiting_payment'
        proposal = case['proposal']
        result[case['id']] = _record(
            case['id'], 'mediation', role, state,
            proposals.get(proposal, {}).get('expires') or case.get('expires'), actors.values(),
            obligation=case['obligation'], proposal=proposal, consent=consent.get('decision'),
            review=review.get('outcome'), payment=payment.get('id'),
            remaining=payment.get('remaining'), initiator=case.get('debtor'))
    resolved = [key for key, row in result.items() if terminal(row)]
    for key in resolved[:-96]:
        del result[key]
    return result


def update(prior, current):
    """Age out old terminal entries. A missing projection leaves last knowledge intact."""
    changes = []
    merged = dict(prior)
    for key, row in current.items():
        before = prior.get(key)
        if before != row:
            changes.append(dict(id=key, before=before, after=row))
            merged.pop(key, None)
            merged[key] = row
    # Keep every active affair. Limit only completed examples kept for review.
    resolved = [key for key, row in merged.items() if terminal(row)]
    for key in resolved[:-96]:
        del merged[key]
    return deepcopy(merged), deepcopy(changes)


def audience(event):
    normal = {event.get('actor'), event.get('other')}
    return tuple(dict.fromkeys(who for who in event.get('audience', ())
                               if isinstance(who, str) and who not in normal))
