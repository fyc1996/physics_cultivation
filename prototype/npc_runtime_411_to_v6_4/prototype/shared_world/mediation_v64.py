"""Standalone Stage C guild mediation on the v5.9 world and payment ledger.

Use MediationWorld.command for decisions and cases/options on each actor's
observation. The inherited save contains the offer, consent, review, receipts
and transfers. Cases and options are derived afresh from that history.
"""

from .g1_execution import need
from .social_world_v59 import REPAIR, SocialWorld, options as social_options


class MediationWorld(SocialWorld):
    """Require review before accepting a filed offer through this entry point."""

    def _apply(self, actor, verb, terms):
        if verb == 'social_respond' and terms.get('decision') == 'accept':
            offer_id = terms.get('proposal')
            if isinstance(offer_id, str):
                offer = self.state['social_v54']['proposals'].get(offer_id)
                if (offer and offer['kind'] in REPAIR and offer['to'] == actor
                        and offer['version'] == terms.get('version') and offer['status'] == 'open'
                        and offer['expires'] > self.state['now']):
                    ledger = self._social_ledger()
                    if offer_id in ledger.filed:
                        case = next(c for c in ledger.cases.values() if c['proposal'] == offer_id)
                        need(case['review'] and case['review']['outcome'] == 'offer_confirmed',
                             'mediation_review_required')
        return super()._apply(actor, verb, terms)


def cases(view):
    """Give the observer actionable case states using only their own information."""
    debts = {d['id']: d for d in view['interactions']['obligations']}
    rows = []
    for case in view['social_rules']['cases']:
        offer, consent, review = (case[k] for k in ('offer_status', 'consent', 'review'))
        debt = debts.get(case['obligation'])
        if case['resolution']:
            status = 'resolved'
        elif case['payment']:
            # A v5.9 save may contain a consented payment followed by review.
            status = 'awaiting_review'
        elif offer != 'open':
            status = offer
        elif consent and consent['decision'] == 'decline':
            status = 'mediation_declined'
        elif ((debt and debt['remaining'] < case['amount'])
              or (review and review['outcome'] == 'offer_changed')):
            status = 'offer_changed'
        elif review:
            status = 'awaiting_payment'
        elif consent:
            status = 'awaiting_review'
        else:
            status = 'awaiting_consent'
        rows.append(dict(case, status=status))
    return rows


def options(view):
    """Return executable mediation and alternative debt-repair candidates."""
    if not view['self']['alive']:
        return []

    rows = []
    actor = view['actor']
    visible = view['interactions']
    filed = {c['proposal']: c for c in cases(view)}
    debts = {d['id']: d for d in visible['obligations']}
    ended = {other for pair in visible['ended_contacts'] for other in pair if other != actor}
    for row in social_options(view):
        verb, terms = row['action']['verb'], row['action']['terms']
        if verb == 'social_respond':
            case = filed.get(terms['proposal'])
            if case and case['status'] != 'awaiting_payment':
                continue
        elif verb == 'social_propose':
            row = dict(row, action=dict(verb=verb, terms=dict(terms, kind='settlement')))
        elif verb not in ('repay', 'social_request_mediation', 'social_consent_mediation', 'social_mediate'):
            continue
        rows.append(row)

    def add(verb, target, route, terms, **facts):
        rows.append(dict(action=dict(verb=verb, terms=terms), target=target, route=route,
                         objective='agreement.resolve', domain='social_rules', facts54=facts))

    for offer in visible['proposals']:
        if (offer['kind'] not in REPAIR or offer['status'] != 'open'
                or offer['expires'] <= view['at']):
            continue
        key = offer['id']
        reply = dict(proposal=key, version=offer['version'])
        if offer['author'] == actor:
            add('withdraw_proposal', key, 'withdraw', reply, exit=1.)
            continue
        if offer['author'] in ended:
            continue
        add('social_respond', key, 'refuse', dict(reply, decision='decline'), exit=1.)
        debt = debts[offer['terms']['obligation']]
        maximum = min(debt['remaining'], 10000)
        # Raising a small offer or reducing a full offer both require the other
        # party's independent answer to the new version.
        amount = maximum if maximum != offer['terms']['amount'] else maximum // 2
        if amount > 0:
            add('social_respond', key, 'counter', dict(
                reply, decision='counter', terms=dict(obligation=debt['id'], amount=amount)),
                repair=1.)
    return rows
