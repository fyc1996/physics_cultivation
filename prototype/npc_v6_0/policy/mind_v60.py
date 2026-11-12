"""Checkpoint-compatible personal goals and typed outcome memory."""
from copy import deepcopy

from . import goals_v60 as goals
from .mind_v54 import Mind as Legacy
from .mind_v55 import Mind as Previous
from .mind_v5 import digest


class Mind(Previous):
    def observe(self, context):
        Legacy.observe(self, context)
        state, view = self.state, context['observation']
        state['known_self']['stock'] = [list(row) for row in state['known_self']['stock']]
        state['visited_places'] = sorted(set(state['visited_places']) | goals.visited(view))
        for projection in (view, context.get('personal_view', view)):
            if 'society' in projection:
                projection['society']['known_places'] = list(state['visited_places'])
        self._observe_outcomes(view)
        goals.refresh(state, view)

    def _observe_outcomes(self, view):
        actor = view['actor']
        for row in goals._verified(view):
            if row['subject'] != actor:
                self._remember(row['subject'], 'verification', row['topic'], row['id'], row['outcome'],
                               claim=row['claim'], proof=row['proof'], source=row.get('source'),
                               observed_at=row.get('observed_at'), claim_at=row.get('claim_at'))
        for row in goals._conduct(view):
            if row.get('actor') not in (None, actor) and row.get('other', row.get('to')) == actor:
                self._remember(row['actor'], 'conduct', row.get('topic') or 'agreement', row['id'],
                               row.get('outcome'), obligation=row.get('obligation'), amount=row.get('amount'))
        for row in view.get('society', {}).get('events', ()):
            if row.get('kind') != 'SocietyWorkEnded' or row.get('at', view['at']) > view['at']:
                continue
            if row.get('other') == actor and row.get('actor') not in (None, actor) and row.get('work'):
                self._remember(row['actor'], 'conduct', 'work', row['work'], row.get('outcome'),
                               agreement=row.get('agreement'))

    def _remember(self, peer, family, topic, reference, outcome, **facts):
        if not isinstance(outcome, str):
            return
        facet = self.state['relation_facets'].setdefault(peer, dict(
            reliability=0., competence=0., benevolence=0., evidence=[]))
        topics = facet.setdefault('topics', {}).setdefault(family, {})
        records = topics.setdefault(topic, [])
        if any(r['reference'] == reference for r in records):
            return
        # Retain the authoritative reference and scope of each result. A snapshot
        # mismatch can be explained by elapsed time and never establishes intent.
        records.append(dict(reference=reference, outcome=outcome, **facts))
        del records[:-8]

    def record(self, context, selected, receipt):
        super().record(context, selected, receipt)
        goal = next(g for g in self.state['personal_goals'] if g['id'] == selected['goal_id'])
        view = context['observation']
        control = selected.get('control', selected.get('operation', 'replan'))
        evidence = deepcopy(selected.get('accounting', {}).get('plan_evidence', []))
        refs = goals.action_refs(selected['action'])
        reference = (receipt or {}).get('reference')
        phase = ('suspended' if control == 'defer' else 'abandoned' if control == 'abandon'
                 else 'reviewing' if selected['action']['verb'] == 'wait'
                 else 'rejected' if (receipt or {}).get('accepted') is False else 'submitted')
        commitment = dict(at=view['at'], control=control, status=phase, route=selected['route'],
                          target=selected.get('target'), references=sorted(refs), evidence=evidence,
                          receipt=reference)
        goal['commitment'] = commitment
        self.state['episodes'][-1]['commitment'] = deepcopy(commitment)
        self.state['goal_history'][-1]['commitment'] = deepcopy(commitment)
