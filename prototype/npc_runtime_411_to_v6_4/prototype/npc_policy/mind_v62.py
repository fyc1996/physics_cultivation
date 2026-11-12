"""Keep received consent, actual fulfilment, and verification distinct."""
from .mind_v61 import Mind as Inherited


class Mind(Inherited):
    def _observe_outcomes(self, view):
        super()._observe_outcomes(view)
        actor = view['actor']
        society = view.get('society', {})
        for proposal in society.get('proposals', ()):
            if proposal.get('kind') != 'teaching' or proposal.get('author') != actor:
                continue
            result = proposal.get('status')
            if result in ('accepted', 'declined', 'superseded'):
                self._remember(proposal['to'], 'response', 'teaching', proposal['id'],
                               'countered' if result == 'superseded' else result,
                               at=proposal.get('responded_at'), recipe=proposal['terms']['recipe'],
                               fee=proposal['terms']['fee'])
        for agreement in society.get('agreements', ()):
            roles = agreement.get('roles', {})
            if agreement.get('kind') != 'teaching' or actor not in roles.values():
                continue
            status = agreement.get('status')
            if status == 'completed':
                peer = next(key for key in roles.values() if key != actor)
                self._remember(peer, 'fulfilment', 'teaching', agreement['id'], status,
                               at=agreement.get('ended'), recipe=agreement['terms']['recipe'],
                               work=agreement.get('work_s'))
