"""Private guild invitations backed by the organization's native membership."""
from copy import deepcopy

from .cultivation_world_v57 import SECT
from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import DAY, _hash


EVENT = 'OrganizationMembershipInvitation'
TERMS = {
    'org_membership_invite': {'to', 'seconds'},
    'org_membership_reply': {'invitation', 'decision'},
}


class _Invitations:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.invitations = {}
        self.commands = set()
        self.events = []
        self.previous = None
        for event in world.state['events'][:through]:
            if event['kind'] == EVENT:
                self.record(event)
            world._journal_event(self.life, event)
            self.previous = event

    def office(self):
        holder = self.life.holder()
        return (holder, self.life.office['id']) if holder is not None else (None, None)

    def status(self, row, now):
        if 'decision' in row:
            return 'accepted' if row['decision'] == 'accept' else 'declined'
        if now >= row['due']:
            return 'expired'
        if (self.office() != (row['steward'], row['office']) or row['to'] in self.life.members
                or row['to'] in self.life.dead):
            return 'unavailable'
        return 'open'

    def allow_invite(self, actor, other, now):
        need(actor == self.office()[0] and other in self.life.places and other != actor
             and other not in self.life.members and other not in self.life.dead
             and self.life.local(actor) and self.life.local(other)
             and frozenset((actor, other)) not in self.life.ended_contacts, 'membership_invitation_unavailable')
        need(not any(row['to'] == other and self.status(row, now) == 'open'
                     for row in self.invitations.values()), 'membership_invitation_pending')

    def check_reply(self, row, actor, now, decision):
        need(row and row['to'] == actor and self.status(row, now) == 'open',
             'membership_invitation_unavailable')
        need(decision in ('accept', 'decline'), 'membership_invitation_reply')
        if decision == 'accept':
            need(self.life.local(actor), 'membership_invitation_not_local')

    def record(self, event):
        actor, other, now = event['actor'], event['other'], event['at']
        verb, terms, cid, ref = (event[k] for k in ('verb', 'terms', 'command_id', 'invitation'))
        need(verb in TERMS and set(terms) == TERMS[verb] and cid not in self.commands
             and event['audience'] == sorted({actor, other}), 'membership_invitation_origin')
        if verb == 'org_membership_invite':
            self.allow_invite(actor, other, now)
            office = self.office()[1]
            need(terms['to'] == other and event['office'] == office and integer(terms['seconds'], 1, DAY)
                 and ref == f'org-invite.{event["sequence"]}', 'membership_invitation_terms')
            self.invitations[ref] = dict(id=ref, steward=actor, to=other, office=office,
                                         due=now+terms['seconds'])
        else:
            row = self.invitations[ref]
            decision = terms['decision']
            need(terms['invitation'] == ref and row['steward'] == other and row['to'] == actor
                 and event['office'] == row['office'] and 'decision' not in row and now < row['due']
                 and self.office() == (other, row['office']), 'membership_invitation_unavailable')
            if decision == 'accept':
                previous = self.previous
                native_terms = dict(organization=SECT)
                native = 'v54.native.' + _hash([cid, ref, actor, 'organization_join', native_terms])
                need(previous is not None and previous['kind'] == 'SocietyOrganization'
                     and previous['actor'] == actor and previous['verb'] == 'organization_join'
                     and previous['organization'] == SECT and previous['at'] == now
                     and previous['command_id'] == native and self.life.local(actor),
                     'membership_invitation_join_missing')
                self.world._command_origin(native, actor, ('organization_join',), native_terms, SECT, now)
            else:
                self.check_reply(row, actor, now, decision)
            row['decision'] = decision
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        self.commands.add(cid)
        self.events.append(event)

    def projection(self, actor, now, through):
        rows = [dict(row, status=self.status(row, now)) for row in self.invitations.values()
                if actor in (row['steward'], row['to'])]
        events = [{k: v for k, v in event.items() if k != 'command_id'} for event in self.events
                  if actor in event['audience']]
        peers = []
        if self.office()[0] == actor and self.life.local(actor):
            peers = [other for other in sorted(self.life.places) if other not in self.life.members
                     and other not in self.life.dead and self.life.local(other)
                     and frozenset((actor, other)) not in self.life.ended_contacts
                     and not any(row['to'] == other and row['status'] == 'open' for row in rows)]
        return deepcopy(dict(through=through, invitations=rows, events=events, candidates=peers,
                             can_accept=self.life.local(actor) and actor not in self.life.members
                             and actor not in self.life.dead))


class MembershipWorldMixin:
    def _invitations(self, through=None):
        return _Invitations(self, self.state['sequence'] if through is None else through)

    def _apply(self, actor, verb, terms):
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        need(set(terms) == TERMS[verb] and self.state['actors'].get(actor, {}).get('alive'),
             'membership_invitation_terms')
        journal = self._invitations()
        now = self.state['now']
        if verb == 'org_membership_invite':
            other = terms['to']
            need(isinstance(other, str), 'membership_invitation_terms')
            journal.allow_invite(actor, other, now)
            ref = f'org-invite.{self.state["sequence"]+1}'
        else:
            ref, decision = terms['invitation'], terms['decision']
            need(isinstance(ref, str), 'membership_invitation_terms')
            row = journal.invitations.get(ref)
            journal.check_reply(row, actor, now, decision)
            other = row['steward']
            if decision == 'accept':
                self._native_command(actor, 'organization_join', dict(organization=SECT), ref)
                journal = self._invitations()
        fields = dict(verb=verb, terms=terms, invitation=ref, office=journal.office()[1],
                      command_id=self._pending_command[0], audience=sorted({actor, other}))
        journal.record(dict(kind=EVENT, actor=actor, other=other, at=now,
                            sequence=self.state['sequence']+1, **fields))
        self._event(EVENT, actor, other, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = self._invitations(through).projection(actor, view['at'], through)
            view['organization_membership_v64'] = layer
            view['events'] = sorted([event for event in view['events'] if event['kind'] != EVENT]
                                    + layer['events'], key=lambda event: event['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                through = self.state['sequence']
                journal = self._invitations()
                need(all(cid in journal.commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']),
                     'membership_invitation_missing')
                history = {through: journal}
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('organization_membership_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'membership_projection_missing')
                        continue
                    cut, at = layer['through'], view['at']
                    need(integer(cut, 0, through) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not cut or self.state['events'][cut-1]['at'] <= at), 'membership_projection_origin')
                    if cut not in history:
                        history[cut] = self._invitations(cut)
                    need(layer == history[cut].projection(actor, at, cut) and events == layer['events'],
                         'membership_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('organization membership save: ' + str(error)) from error


def options(view):
    layer = view.get('organization_membership_v64')
    if not layer or not view['self']['alive']:
        return []
    rows = []

    def add(verb, terms, target, evidence):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         objective='organization.belong', domain='organization', evidence_refs=evidence))

    for peer in layer['candidates']:
        add('org_membership_invite', dict(to=peer, seconds=3600), peer, [])
    for row in layer['invitations']:
        if row['to'] == view['actor'] and row['status'] == 'open':
            for decision in ('accept', 'decline') if layer['can_accept'] else ('decline',):
                add('org_membership_reply', dict(invitation=row['id'], decision=decision),
                    row['steward'], [row['id']])
    return rows
