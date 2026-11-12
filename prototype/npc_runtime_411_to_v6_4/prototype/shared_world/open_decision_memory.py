"""Personal action feedback for the open controller, separate from 511."""

from collections import deque
from copy import deepcopy
from hashlib import sha256


DAY = 86400
RELEASE_WINDOW = 900
STAGGER_WINDOW = 120
READ_ROUTES = {
    'use_access': ('practice', 'access', 'access'),
    'accept_reading': ('continuation', 'offers', 'offer'),
}
BUSY_REASONS = {'copy_unavailable', 'own_copy_unavailable'}


def copy_target(view, action):
    verb, terms = action
    if verb == 'self_study':
        return terms.get('copy')
    route = READ_ROUTES.get(verb)
    if route:
        section, rows, argument = route
        return next((row['copy'] for row in view.get(section, {}).get(rows, ())
                     if row['id'] == terms.get(argument)), None)
    return None


def release_evidence(view, target):
    return max(((notice['order'], notice['received_at']) for notice in view.get('responsive', {}).get('messages', ())
                if notice.get('kind') == 'copy_available' and notice.get('copy') == target
                and type(notice.get('received_at')) is int and notice['received_at'] <= view['at']),
               default=(0, 0))


class DecisionMemory:
    def __init__(self, actor):
        self.actor = actor
        self._recent = deque(maxlen=12)
        self._busy = {}

    def _check_actor(self, view):
        if view['actor'] != self.actor:
            raise ValueError('decision memory belongs to another actor')

    def record(self, view, action, receipt):
        self._check_actor(view)
        verb, terms = action
        copy = copy_target(view, action)
        if any(row['command_id'] == receipt['command_id'] for row in self._recent):
            return
        counterparty = terms.get('to')
        if verb == 'respond':
            counterparty = next((proposal['author'] for proposal in view.get('social', {}).get('proposals', ())
                                 if proposal['id'] == terms['proposal'] and proposal['to'] == self.actor), None)
        target = copy or next((terms[field] for field in ('proposal', 'lot', 'offer', 'access', 'to')
                               if field in terms), None)
        row = dict(verb=verb, terms=deepcopy(terms), target=target, counterparty=counterparty, at=view['at'],
                   command_id=receipt['command_id'], accepted=receipt['accepted'],
                   reason=receipt['reason'], reference=receipt.get('reference'))
        self._recent.append(row)
        if not copy:
            return
        if receipt['accepted']:
            self._busy.pop(copy, None)
        elif receipt['reason'] in BUSY_REASONS:
            failures = min(4, self._busy.get(copy, {}).get('failures', 0) + 1)
            self._busy[copy] = dict(target=copy, reason=receipt['reason'], at=view['at'],
                                      failures=failures, release_order=release_evidence(view, copy)[0],
                                      retry_at=view['at'] + DAY * (2 ** (failures - 1)))

    def _deferred(self, view, row):
        order, received_at = release_evidence(view, row['target'])
        retry_at = row['retry_at']
        if order > row['release_order'] and view['at'] - received_at <= RELEASE_WINDOW:
            stagger = 0
            if row['failures'] >= 2:
                key = f'{self.actor}/{row["target"]}/{order}'.encode('utf-8')
                stagger = 1 + int.from_bytes(sha256(key).digest()[:4], 'big') % STAGGER_WINDOW
            retry_at = min(retry_at, received_at + stagger)
        if view['at'] < retry_at:
            return dict(row, retry_at=retry_at)
        return None

    def deferred(self, view, action):
        self._check_actor(view)
        row = self._busy.get(copy_target(view, action))
        return self._deferred(view, row) if row else None

    def context(self, view):
        self._check_actor(view)
        return dict(recent=deepcopy(list(self._recent)),
                    deferred=[deferred for row in self._busy.values()
                              if (deferred := self._deferred(view, row)) is not None])
