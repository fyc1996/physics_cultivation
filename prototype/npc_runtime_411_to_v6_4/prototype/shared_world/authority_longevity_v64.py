"""Private succession records layered over the existing life and loan rules.

A steward may file their own loan for a later steward to read at the guild.
Recognition records a successor's decision. The native loan and estate keep
their original parties, balances and settlement rules.
"""

from collections import defaultdict
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .interaction_world_v61 import InteractionWorld
from .life_world_v60 import LifeWorldMixin, _Life


LAYER = 'authority_longevity_v64'
EVENT = 'AuthoritySuccessionRecord'
TERMS = {
    'authority_file_loan': {'obligation'},
    'authority_read_record': {'record'},
    'authority_review_record': {'record', 'decision'},
}


class _Archive:
    def __init__(self, world, through):
        state = world.state
        self.life = _Life(state)
        self.loans = {}
        self.files = {}
        self.filed_loans = set()
        self.reads = defaultdict(dict)
        self.reviews = defaultdict(dict)
        self.commands = set()
        for event in state['events'][:through]:
            kind = event['kind']
            if kind == 'SocialResponded' and event['decision'] == 'accept':
                proposal = state['social_v54']['proposals'][event['proposal']]
                if proposal['kind'] in ('loan', 'borrow'):
                    key = proposal['obligation']
                    loan = state['social_v54']['obligations'][key]
                    self.loans[key] = dict(obligation=key, proposal=proposal['id'],
                                           debtor=loan['debtor'], creditor=loan['creditor'],
                                           due=event['at'] + proposal['terms']['duration'],
                                           remaining=proposal['terms']['amount'], status='active')
            elif kind in ('SocialRepaid', 'SocialExtended', 'SocialOverdue'):
                self.update_loan(event)
            elif kind == EVENT:
                self.ingest(world, event)
            world._journal_event(self.life, event)

    def update_loan(self, event):
        loan = self.loans.get(event['obligation'])
        if loan is None:
            return
        if event['kind'] == 'SocialRepaid':
            loan['remaining'] -= event['amount']
            if loan['remaining'] == 0:
                loan['status'] = 'settled'
        elif event['kind'] == 'SocialExtended':
            loan.update(due=event['due'], status='active')
        else:
            loan['status'] = 'overdue'

    def has_access(self, actor):
        return self.life.holder() == actor and self.life.local(actor)

    def successor(self, actor, record):
        return (self.has_access(actor) and actor != record['filed_by']
                and self.life.office['id'] != record['office'])

    def result(self, actor, verb, terms, at, sequence):
        need(set(terms) == TERMS[verb] and all(isinstance(value, str) for value in terms.values()),
             'authority_record_terms')
        need(self.has_access(actor) and not self.life.busy(actor), 'authority_office_required')
        result = dict(id=f'authority-record.{sequence}', at=at, office=self.life.office['id'])
        if verb == 'authority_file_loan':
            key = terms['obligation']
            loan = self.loans.get(key)
            need(loan and loan['debtor'] == actor and loan['remaining'] > 0
                 and key not in self.filed_loans, 'authority_loan_unavailable')
            return dict(result, filed_by=actor, obligation=key)

        key = terms['record']
        record = self.files.get(key)
        need(record and self.successor(actor, record), 'authority_record_unavailable')
        loan = self.loans[record['obligation']]
        read = self.reads.get(actor, {}).get(key)
        if verb == 'authority_read_record':
            need(read is None, 'authority_record_already_read')
            return dict(result, record=key, **loan)

        need(read and key not in self.reviews.get(actor, {}) and loan['remaining'] > 0,
             'authority_record_unavailable')
        need(terms['decision'] in ('recognize', 'decline'), 'authority_review_decision')
        return dict(result, record=key, read=read['id'], decision=terms['decision'],
                    obligation=loan['obligation'], remaining=loan['remaining'])

    def ingest(self, world, event):
        actor, at, sequence = (event[key] for key in ('actor', 'at', 'sequence'))
        cid, verb, terms = (event[key] for key in ('command_id', 'verb', 'terms'))
        need(cid not in self.commands and verb in TERMS and event['other'] is None
             and event['audience'] == [actor], 'authority_event_origin')
        result = self.result(actor, verb, terms, at, sequence)
        need(result == event['result'], 'authority_event_payload')
        world._command_origin(cid, actor, (verb,), terms, result['id'], at)
        self.commands.add(cid)
        if verb == 'authority_file_loan':
            self.files[result['id']] = result
            self.filed_loans.add(result['obligation'])
        elif verb == 'authority_read_record':
            self.reads[actor][result['record']] = result
        else:
            self.reviews[actor][result['record']] = result

    def view(self, actor, through):
        reads = self.reads.get(actor, {})
        return dict(through=through,
                    available_records=[key for key, record in self.files.items()
                                       if key not in reads and self.successor(actor, record)],
                    records=list(reads.values()), reviews=list(self.reviews.get(actor, {}).values()))


class AuthorityWorld(LifeWorldMixin, InteractionWorld):
    """Standalone authority and longevity slice on the canonical world clock."""

    def _apply(self, actor, verb, terms):
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        person = self.state['actors'].get(actor)
        need(person and person['alive'], 'actor_unavailable')
        at, through = self.state['now'], self.state['sequence']
        result = _Archive(self, through).result(actor, verb, terms, at, through + 1)
        need(not self._busy(actor), 'actor_busy')
        self._event(EVENT, actor, audience=[actor], verb=verb, terms=deepcopy(terms),
                    result=result, command_id=self._pending_command[0])
        return result['id']

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            # The inherited list follows source-map insertion order. A JSON
            # restore sorts map keys, so canonicalize the standalone view.
            sources = view['interaction_v60']['known_sources']
            sources.sort(key=lambda source: source['id'])
            known = self.state['actors'][actor]['K']
            known['interaction_v60']['known_sources'] = deepcopy(sources)
            through = self.state['sequence']
            view[LAYER] = _Archive(self, through).view(actor, through)
            known[LAYER] = deepcopy(view[LAYER])
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                through = self.state['sequence']
                histories = {through: _Archive(self, through)}
                need(all(cid in histories[through].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']),
                     'authority_event_missing')
                for actor, person in self.state['actors'].items():
                    known = person['K'] or {}
                    if LAYER not in known:
                        continue
                    view = known[LAYER]
                    cut = view['through']
                    need(integer(cut, 0, through) and (cut == 0 or self.state['events'][cut - 1]['at'] <= known['at']),
                         'authority_view_time')
                    if cut not in histories:
                        histories[cut] = _Archive(self, cut)
                    need(view == histories[cut].view(actor, cut), 'authority_private_record')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError(f'authority longevity save: {error}') from error
