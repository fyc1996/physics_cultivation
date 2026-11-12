"""Personal interaction outcomes retained by subject and domain."""
from .mind_v60 import Mind as Previous


class Mind(Previous):
    def _observe_outcomes(self, view):
        super()._observe_outcomes(view)
        actor = view['actor']
        for section, key, topic in (
            ('interaction_v60', 'agreements', 'journey'),
            ('life_v60', 'contests', 'contest'),
        ):
            for case in view.get(section, {}).get(key, ()):
                parties = case.get('parties', case.get('players', ()))
                if actor not in parties:
                    continue
                events = view.get(section, {}).get('events', ())
                relevant = [e for e in events if e.get('case') == case['id']
                            or e.get('result', {}).get('contest') == case['id']]
                outcome = 'accepted' if case['status'] == 'active' else case['status']
                responders = set()
                for event in relevant:
                    decision = event.get('result', {}).get('decision')
                    verb = event.get('verb')
                    kind = event.get('kind', '')
                    if ((outcome == 'accepted' and (decision == 'accept' or verb == 'life_accept_contest'))
                            or (outcome == 'declined' and (decision == 'decline' or verb == 'life_decline_contest'))
                            or (outcome == 'cancelled' and kind.endswith('JourneyExited'))
                            or (outcome == 'withdrawn' and kind.endswith('JourneyWithdrawn'))):
                        responders.add(event['actor'])
                for peer in parties:
                    contributed = (peer in case.get('contributions', {})
                                   or any(peer in r.get('moves', {}) for r in case.get('rounds', ())))
                    if peer != actor and (peer in responders or outcome == 'completed' and contributed):
                        self._remember(peer, 'interaction', topic,
                                       case['id'] + '/' + outcome, outcome,
                                       observed_at=view['at'], amount=case.get('quantity'),
                                       destination=case.get('destination'))

