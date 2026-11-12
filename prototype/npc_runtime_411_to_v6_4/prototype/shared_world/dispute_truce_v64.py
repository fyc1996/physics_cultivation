"""Voluntary game-world truces over native disputes and contest invitations."""
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .social_v54 import _hash


EVENT = 'DisputeTruceChanged'
TERMS = {'dispute_offer_truce': {'obligation', 'seconds'},
         'dispute_reply_truce': {'truce', 'decision'}, 'dispute_end_truce': {'truce'}}


class _Truces:
    def __init__(self, world, through):
        self.world = world
        self.rows = {}
        self.events = []
        self.commands = set()
        self.dead = set()
        self.contests = {}
        for event in world.state['events'][:through]:
            if event['kind'] == EVENT:
                self.record(event)
            elif event['kind'] == 'Died':
                self.dead.add(event['actor'])
            elif event['kind'] == 'LifeAction' and event.get('verb') == 'life_invite_contest':
                players = event['result']['players']
                need(not self.protects(players[0], players[1], event['at']), 'truce_contest_origin')
                self.contests[event['result']['id']] = players
            elif event['kind'] == 'LifeAction' and event.get('verb') == 'life_accept_contest':
                players = self.contests[event['result']['contest']]
                need(not self.protects(players[0], players[1], event['at']), 'truce_contest_origin')

    def status(self, row, at):
        if row.get('ended'):
            return row['ended']
        if self.dead.intersection((row['author'], row['recipient'])):
            return 'lapsed'
        if row.get('until') is not None:
            return 'active' if at < row['until'] else 'expired'
        return 'open' if at < row['expires'] else 'expired'

    def protects(self, actor, other, at):
        return any({actor, other} == {r['author'], r['recipient']} and self.status(r, at) == 'active'
                   for r in self.rows.values())

    def record(self, event):
        actor, other, now, cid, verb, terms, ref = (event[k] for k in
            ('actor', 'other', 'at', 'command_id', 'verb', 'terms', 'reference'))
        need(verb in TERMS and set(terms) == TERMS[verb] and cid not in self.commands
             and actor not in self.dead and actor in self.world.state['actors']
             and event['audience'] == sorted({actor, other}), 'truce_provenance')
        if verb == 'dispute_offer_truce':
            loan = self.world.state['social_v54']['obligations'].get(terms['obligation'])
            parties = {loan['debtor'], loan['creditor']} if loan else set()
            need(actor != other and {actor, other} == parties and other not in self.dead
                 and loan['created'] <= now and integer(terms['seconds'], 120, 86400)
                 and ref == f'truce.{event["sequence"]}' and not any(
                     {r['author'], r['recipient']} == parties and self.status(r, now) in ('open', 'active')
                     for r in self.rows.values()), 'truce_unavailable')
            self.rows[ref] = dict(id=ref, author=actor, recipient=other, obligation=terms['obligation'],
                                  expires=now+600, seconds=terms['seconds'], until=None)
        else:
            row = self.rows.get(ref)
            need(row and terms['truce'] == ref and {actor, other} == {row['author'], row['recipient']},
                 'truce_unavailable')
            if verb == 'dispute_reply_truce':
                decision = terms['decision']
                need(actor == row['recipient'] and self.status(row, now) == 'open'
                     and decision in ('accept', 'decline'), 'truce_reply_unavailable')
                if decision == 'accept':
                    row['until'] = now+row['seconds']
                else:
                    row['ended'] = 'declined'
            else:
                need(self.status(row, now) == 'active', 'truce_exit_unavailable')
                row['ended'] = 'withdrawn'
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        self.commands.add(cid)
        self.events.append(event)

    def projection(self, actor, at, through):
        rows = [dict(row, status=self.status(row, at)) for row in self.rows.values()
                if actor in (row['author'], row['recipient'])]
        received = [{k: v for k, v in e.items() if k != 'command_id'} for e in self.events
                    if actor in e['audience']]
        return deepcopy(dict(through=through, truces=rows, events=received))


class DisputeTruceWorldMixin:
    def _truce_history(self, through=None):
        return _Truces(self, self.state['sequence'] if through is None else through)

    def _apply(self, actor, verb, terms):
        if verb == 'life_invite_contest' and isinstance(terms.get('to'), str):
            need(not self._truce_history().protects(actor, terms['to'], self.state['now']), 'active_dispute_truce')
        if verb == 'life_accept_contest' and isinstance(terms.get('contest'), str):
            ledger = self._truce_history()
            players = ledger.contests.get(terms['contest'])
            if players and actor in players:
                need(not ledger.protects(players[0], players[1], self.state['now']), 'active_dispute_truce')
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        need(set(terms) == TERMS[verb] and self.state['actors'].get(actor, {}).get('alive'), 'truce_terms')
        ledger = self._truce_history()
        now = self.state['now']
        sequence = self.state['sequence']+1
        if verb == 'dispute_offer_truce':
            key = terms['obligation']
            loan = self.state['social_v54']['obligations'].get(key) if isinstance(key, str) else None
            need(loan and actor in (loan['creditor'], loan['debtor']), 'truce_unavailable')
            other = loan['debtor'] if actor == loan['creditor'] else loan['creditor']
            self._counterparty(actor, other)
            ref = f'truce.{sequence}'
        else:
            ref = terms['truce']
            row = ledger.rows.get(ref) if isinstance(ref, str) else None
            need(row and actor in (row['author'], row['recipient']), 'truce_unavailable')
            other = row['recipient'] if actor == row['author'] else row['author']
        fields = dict(verb=verb, terms=terms, command_id=self._pending_command[0],
                      audience=sorted({actor, other}), reference=ref)
        ledger.record(dict(kind=EVENT, at=now, sequence=sequence, actor=actor, other=other, **fields))
        self._event(EVENT, actor, other, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = self._truce_history().projection(actor, view['at'], through)
            view['dispute_truce_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                ledgers = {cut: self._truce_history()}
                need(all(cid in ledgers[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'truce_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('dispute_truce_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'truce_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'truce_view_origin')
                    if through not in ledgers:
                        ledgers[through] = self._truce_history(through)
                    need(events == layer['events'] and layer == ledgers[through].projection(actor, at, through),
                         'truce_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('dispute truce checkpoint: '+str(error)) from error


def options(view):
    actor = view['actor']
    if not view['self']['alive']:
        return []
    rows = []
    truces = view.get('dispute_truce_v64', {}).get('truces', ())

    def add(verb, peer, ref, **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=peer, route=verb, domain='dispute',
                         objective='agreement.resolve', evidence_refs=[ref]))

    unsettled = {r['author'] if r['recipient'] == actor else r['recipient'] for r in truces
                 if r['status'] in ('open', 'active')}
    for obligation in view.get('interactions', {}).get('obligations', ()):
        peer = obligation['creditor'] if obligation['debtor'] == actor else obligation['debtor']
        if peer not in unsettled and obligation['remaining'] > 0:
            add('dispute_offer_truce', peer, obligation['id'], obligation=obligation['id'], seconds=1200)
    for row in truces:
        ref = row['id']
        if row['status'] == 'open' and row['recipient'] == actor:
            for choice in ('accept', 'decline'):
                add('dispute_reply_truce', row['author'], ref, truce=ref, decision=choice)
        if row['status'] == 'active':
            peer = row['author'] if row['recipient'] == actor else row['recipient']
            add('dispute_end_truce', peer, ref, truce=ref)
    return rows
