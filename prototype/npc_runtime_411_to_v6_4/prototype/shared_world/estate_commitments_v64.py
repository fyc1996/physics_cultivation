"""Private estate records with a distinct voluntary acknowledgment."""
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import ESTATE
from .social_v54 import _hash
from .social_world_v59 import _Ledger


EVENT = 'EstateCommitmentsChanged'
VERBS = {'estate_read_commitments', 'estate_reply_commitment'}


class _Archive:
    def __init__(self, world, through):
        self.world = world
        self.social = _Ledger(world.state)
        self.estates = {}
        self.reads = {}
        self.responses = {}
        self.events = []
        self.commands = set()
        for event in world.state['events'][:through]:
            if event['kind'] == ESTATE and event['result']['outcome'] == 'transferred':
                estate = event['result']
                owner = estate['owner']
                obligations = world.state['social_v54']['obligations']
                entries = []
                for key, remaining in sorted(self.social.remaining.items()):
                    row = obligations[key]
                    if remaining > 0 and owner in (row['creditor'], row['debtor']):
                        entries.append(dict(id=key, kind=row['kind'], creditor=row['creditor'],
                                            debtor=row['debtor'], remaining=remaining))
                self.estates[estate['will']] = dict(estate, commitments=entries)
            elif event['kind'] == EVENT:
                self.accept_event(event)
            self.social.ingest(event)

    def result(self, actor, verb, terms, seq, at):
        need(actor in self.world.state['actors'] and actor not in self.social.dead, 'estate_reader_unavailable')
        if verb == 'estate_read_commitments':
            will = terms.get('will')
            estate = self.estates.get(will) if isinstance(will, str) else None
            need(set(terms) == {'will'} and estate and estate['heir'] == actor and will not in self.reads,
                 'estate_archive_unavailable')
            return dict(id=f'estate-archive.{seq}', will=will, inherited_from=estate['owner'],
                        recorded_at=estate['at'], commitments=deepcopy(estate['commitments']))
        will, obligation = terms.get('will'), terms.get('obligation')
        known = self.reads.get(will) if isinstance(will, str) else None
        decision = terms.get('decision')
        need(set(terms) == {'will', 'obligation', 'decision'} and isinstance(obligation, str) and known
             and self.estates[will]['heir'] == actor
             and any(row['id'] == obligation for row in known['commitments'])
             and (will, obligation) not in self.responses and decision in ('acknowledge', 'decline'),
             'estate_reply_unavailable')
        return dict(id=f'estate-archive.{seq}', will=will, obligation=obligation, decision=decision)

    def accept_event(self, event):
        actor, verb, terms, cid = (event[k] for k in ('actor', 'verb', 'terms', 'command_id'))
        need(verb in VERBS and cid not in self.commands and event['audience'] == [actor]
             and event['other'] is None, 'estate_commitments_origin')
        data = self.result(actor, verb, terms, event['sequence'], event['at'])
        need(event['result'] == data, 'estate_commitment_data')
        self.world._command_origin(cid, actor, (verb,), terms, data['id'], event['at'])
        if verb == 'estate_read_commitments':
            self.reads[data['will']] = data
        else:
            self.responses[(data['will'], data['obligation'])] = data
        self.commands.add(cid)
        self.events.append(event)

    def view(self, actor, through):
        records = [r for r in self.reads.values() if self.estates[r['will']]['heir'] == actor]
        replies = [r for r in self.responses.values() if self.estates[r['will']]['heir'] == actor]
        available = [key for key, record in self.estates.items()
                     if record['heir'] == actor and key not in self.reads]
        events = [{k: v for k, v in e.items() if k != 'command_id'} for e in self.events if e['actor'] == actor]
        return deepcopy(dict(through=through, available=available, records=records, replies=replies, events=events))


class EstateCommitmentsWorldMixin:
    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        sequence = self.state['sequence']
        record = _Archive(self, sequence).result(actor, verb, terms, sequence+1, self.state['now'])
        self._event(EVENT, actor, audience=[actor], verb=verb, terms=terms, result=record,
                    command_id=self._pending_command[0])
        return record['id']

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = _Archive(self, through).view(actor, through)
            view['estate_commitments_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                upto = self.state['sequence']
                history = {upto: _Archive(self, upto)}
                need(all(cid in history[upto].commands for cid, receipt in self.state['receipts'].items()
                         if receipt['request']['verb'] in VERBS and receipt['receipt']['accepted']),
                     'estate_commitments_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('estate_commitments_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'estate_commitments_projection_missing')
                        continue
                    through = layer['through']
                    need(integer(through, 0, upto) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= view['at']),
                         'estate_commitments_view_origin')
                    if through not in history:
                        history[through] = _Archive(self, through)
                    need(events == layer['events'] and layer == history[through].view(actor, through),
                         'estate_commitments_private_projection')
            except (Rejected, KeyError, IndexError, TypeError, AttributeError) as error:
                raise ValueError('estate commitments checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('estate_commitments_v64')
    if not layer or not view['self']['alive']:
        return []
    rows = []

    def action(verb, target, refs, **terms):
        request = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(request), action=request, target=target, route=verb, domain='estate',
                         objective='agreement.resolve', evidence_refs=refs))

    for key in layer['available']:
        action('estate_read_commitments', view['actor'], [key], will=key)
    replied = {(r['will'], r['obligation']) for r in layer['replies']}
    for record in layer['records']:
        for item in record['commitments']:
            if (record['will'], item['id']) not in replied:
                for answer in ('acknowledge', 'decline'):
                    action('estate_reply_commitment', view['actor'], [record['id'], item['id']],
                           will=record['will'], obligation=item['id'], decision=answer)
    return rows
