"""Project one actor's active work; opening a review never changes a job."""

from .g1_execution import ROOM_PHASES


PHYSICAL_VERBS = frozenset({'read_label', 'self_study', 'accept_reading', 'use_access',
                            'grant_access', 'post_reading', 'cultivate', 'start_with_lots', 'resume'})
WORK_EVENTS = frozenset({'PreparationStarted', 'PreparationEnded', 'ReadLabelStarted', 'ReadLabelEnded',
                         'ReadingStarted', 'ReadingEnded', 'PracticeStarted', 'PracticeEnded',
                         'SettlingStarted', 'MaterialSelected', 'CondensingStarted', 'ProvisionalFoundation',
                         'FoundationStable', 'StabilizationPaused', 'StabilizationResumed', 'BacklashReceived',
                         'MaterialPreparationFailed', 'AttemptEnded', 'RecoveryStarted', 'RecoveryCompleted'})


def current_work(view):
    for section in ('preparation', 'information', 'continuation', 'practice', 'supply'):
        job = view[section].get('ongoing')
        if job:
            return dict(id=job['id'], kind=job.get('verb', section), started=job.get('started'), due=job.get('due'))
    if view['attempt'] and view['attempt']['phase'] in ROOM_PHASES:
        return dict(id=view['attempt']['id'], kind='attempt', started=None, due=view['attempt']['due'])
    if view['preparation']['recovery_active']:
        return dict(id=None, kind='recovery', started=None, due=None)
    return None
