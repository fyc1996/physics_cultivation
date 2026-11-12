"""One personal pursuit record; it carries evidence, not a policy or extra permissions."""

from copy import deepcopy
from .open_buy import BUY_EVENTS


PRIVATE_SOCIAL = {'OpenMessage', 'OpenProposal', 'OpenResponse'} | BUY_EVENTS
OUTCOMES = {'LabelRead', 'ReadingEnded', 'PracticeEnded', 'Traded'}


def _received(view):
    return [event for event in view['events'] if event['other'] == view['actor'] and event['kind'] in PRIVATE_SOCIAL]


def _results(view):
    return [event for event in view['events'] if event['kind'] in OUTCOMES]


def _notices(view):
    return [notice for notice in view['responsive']['messages'] if notice.get('received_at') is not None]


def _same_goal(left, right):
    return left.strip().casefold() == right.strip().casefold()


class Pursuit:
    def __init__(self, actor):
        self.actor = actor
        self.previous = None
        self._event_cursor = 0
        self._notice_cursor = 0
        self._stock = None

    def input(self, view, facts):
        if view['actor'] != self.actor:
            raise ValueError('pursuit is personal')
        stock = facts['owned_stock']
        evidence = {}
        for name, rows in (('social', _received(view)), ('world', _results(view))):
            latest = [entry for entry in rows if entry['sequence'] > self._event_cursor][-3:]
            if latest:
                evidence[name] = latest
        notices = [{key: row[key] for key in ('kind', 'order', 'received_at', 'copy', 'offer', 'access') if key in row}
                   for row in _notices(view) if row['order'] > self._notice_cursor][-3:]
        if notices:
            evidence['notices'] = notices
        if self._stock is not None:
            changed = {key: [self._stock.get(key, 0), stock.get(key, 0)]
                       for key in sorted(set(stock) | set(self._stock)) if self._stock.get(key, 0) != stock.get(key, 0)}
            if changed:
                evidence['stock'] = dict(list(changed.items())[:4])
        return deepcopy(dict(previous=self.previous, new_evidence=evidence))

    def record(self, view, facts, row, next_review):
        action, goal, status = row['action'], row['goal'], row['status']
        receipt = row.get('receipt') or {}
        blocked = status == 'deferred' or receipt.get('accepted') is False
        reason = receipt.get('reason') or (row.get('feedback') or {}).get('reason')
        last = dict(at=row['at'], status='blocked' if blocked else status, verb=action['verb'])
        if reason:
            last['reason'] = reason
        if receipt.get('reference'):
            last['reference'] = receipt['reference']
        if status == 'waiting' and self.previous and _same_goal(goal, self.previous['goal']):
            approach, outcome = self.previous['approach'], self.previous['outcome']
        else:
            approach, outcome = action, last
        condition = {'seller_stock_changed': 'owned_stock_or_terms_change',
                     'duplicate_open_proposal': 'proposal_closes_or_terms_change',
                     'proposal_unavailable': 'fresh_incoming_proposal',
                     'copy_unavailable': 'new_release_or_retry_time',
                     'own_copy_unavailable': 'new_release_or_retry_time'}.get(outcome.get('reason'))
        if not condition:
            condition = 'personal_event_or_due' if receipt.get('accepted') else 'personal_event_or_review_time'
        self.previous = deepcopy(dict(goal=goal, approach=approach, outcome=outcome, last=last,
                                      review=dict(condition=condition, at=next_review)))
        self._event_cursor = max((event['sequence'] for event in view['events']), default=self._event_cursor)
        self._notice_cursor = max((row['order'] for row in _notices(view)), default=self._notice_cursor)
        self._stock = facts['owned_stock'].copy()
        return deepcopy(self.previous)
