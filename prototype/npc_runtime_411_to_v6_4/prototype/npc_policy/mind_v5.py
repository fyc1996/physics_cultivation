"""Persistent individual state built only from personal observations and receipts."""

import copy
import hashlib
import json
import random


SCHEMA = 'npc-mind/0.5'
TRAITS = ('caution', 'sociability', 'patience', 'assertiveness', 'suspicion', 'resentment')
VALUES = ('wealth', 'cultivation', 'integrity', 'reciprocity', 'autonomy', 'reputation', 'survival', 'affiliation')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def message(kind, topic, **fields):
    if kind not in ('ask', 'inform', 'decline') or topic not in ('stock', 'learning'):
        raise ValueError('unknown communication')
    result = json.dumps(dict(mind_v5=1, kind=kind, topic=topic, **fields), separators=(',', ':'))
    if len(result) > 480:
        raise ValueError('communication too long')
    return result


def read_message(text):
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return None
    if (not isinstance(value, dict) or value.get('mind_v5') != 1
            or value.get('kind') not in ('ask', 'inform', 'decline')
            or value.get('topic') not in ('stock', 'learning')):
        return None
    if 'value' in value and (type(value['value']) is not int or not 0 <= value['value'] <= 1000000):
        return None
    if 'reply_to' in value and (type(value['reply_to']) is not int or value['reply_to'] < 0):
        return None
    return value


class Mind:
    def __init__(self, state):
        self.state = copy.deepcopy(state)

    @classmethod
    def create(cls, actor, seed):
        rng = random.Random(seed)
        return cls(dict(schema=SCHEMA, actor=actor, revision=0,
                        traits={key: rng.randrange(101) for key in TRAITS},
                        values={key: rng.randrange(101) for key in VALUES},
                        interests=dict(learning=rng.randrange(101), growth=rng.randrange(101)),
                        emotions=dict(frustration=0, gratitude=0), evidence=[], memories=[], relations={},
                        questions={}, handled=[], goals=[], route=None, obligations=[], work=None,
                        event_cursor=0, decisions=0, last_at=None, random_seed=seed, random_cursor=0,
                        legacy_plan=None, last_execution=None))

    @classmethod
    def load(cls, state):
        if not isinstance(state, dict) or state.get('schema') != SCHEMA:
            raise ValueError('mind schema')
        required = set(cls.create('validation', 0).state)
        if set(state) != required or not isinstance(state['actor'], str):
            raise ValueError('mind fields')
        for group, keys in (('traits', TRAITS), ('values', VALUES)):
            if set(state[group]) != set(keys) or any(type(value) is not int or not 0 <= value <= 100 for value in state[group].values()):
                raise ValueError('mind personality')
        return cls(state)

    def dump(self):
        return copy.deepcopy(self.state)

    def observe(self, context):
        state = self.state
        if context['actor'] != state['actor']:
            raise ValueError('cross-person mind access')
        view = context.get('personal_view', context['observation'])
        now = view['at']
        if state['last_at'] is not None and now < state['last_at']:
            raise ValueError('mind clock reversed')
        if state['last_at'] is not None:
            decay = max(0, now - state['last_at']) / 86400
            for key in state['emotions']:
                state['emotions'][key] = max(0, state['emotions'][key] - decay * 5)
        state['last_at'] = now
        events = view.get('social', {}).get('events', [])
        for event in events:
            if event['sequence'] <= state['event_cursor']:
                continue
            state['event_cursor'] = event['sequence']
            if event.get('other') != state['actor']:
                continue
            speaker = event['actor']
            state['relations'].setdefault(speaker, dict(honesty=None, fulfillment=None, affinity=0, evidence=[]))
            if event['kind'] == 'OpenMessage':
                payload = read_message(event['text'])
                if payload is None:
                    continue
                reference = event['sequence']
                if payload['kind'] == 'ask':
                    state['questions'][str(reference)] = dict(sequence=reference, speaker=speaker, at=event['at'], **payload)
                elif payload['kind'] == 'inform':
                    state['evidence'].append(dict(reference=reference, speaker=speaker, topic=payload['topic'],
                                                  value=payload.get('value'), at=event['at'], known_at=now,
                                                  status='claimed', source='received_statement'))
            elif event['kind'] in ('OpenResponse', 'OpenBuyResponse'):
                state['memories'].append(dict(kind=event['kind'], speaker=speaker, at=event['at'],
                                              reference=event['sequence'], decision=event.get('decision')))
        state['evidence'] = state['evidence'][-128:]
        state['memories'] = state['memories'][-64:]
        state['work'] = copy.deepcopy(context['observation'].get('active_work'))

    def claims(self, speaker, topic, now):
        return [row for row in self.state['evidence'] if row['speaker'] == speaker and row['topic'] == topic
                and row['status'] == 'claimed' and 0 <= now - row['known_at'] <= 86400]

    def repeated(self, action, now):
        key = digest(action)
        return any(row.get('action_digest') == key and now - row['at'] < row.get('retry_seconds', 86400)
                   for row in self.state['memories'])

    def record(self, context, selected, receipt):
        state = self.state
        action = selected['action']
        now = context['observation']['at']
        accepted = receipt.get('accepted', False) if receipt else action['verb'] == 'wait'
        state['decisions'] += 1
        state['revision'] += 1
        state['random_cursor'] += 1
        state['goals'] = [dict(kind=selected['goal'], status='active', source='personal_decision',
                               since=now, dependencies=selected.get('evidence_refs', []))]
        state['route'] = selected['route']
        state['last_execution'] = copy.deepcopy(receipt)
        if selected.get('legacy_plan') is not None:
            state['legacy_plan'] = copy.deepcopy(selected['legacy_plan'])
        payload = read_message(action['terms'].get('text')) if action['verb'] == 'say' else None
        if accepted and payload and 'reply_to' in payload:
            state['questions'].pop(str(payload['reply_to']), None)
            state['handled'] = (state['handled'] + [payload['reply_to']])[-128:]
        entry = dict(kind='own_action', at=now, action_digest=digest(action), action=copy.deepcopy(action),
                     accepted=accepted, reason=receipt.get('reason') if receipt else '',
                     retry_seconds=86400 if accepted else 172800)
        state['memories'] = (state['memories'] + [entry])[-64:]
        state['emotions']['frustration'] = min(100, state['emotions']['frustration'] + (0 if accepted else 10))
        if receipt and accepted and action['verb'] in ('respond', 'buy_respond') and action['terms']['decision'] == 'accept':
            other = selected.get('contact')
            if other:
                relation = state['relations'].setdefault(other, dict(honesty=None, fulfillment=None, affinity=0, evidence=[]))
                relation['fulfillment'] = min(100, (relation['fulfillment'] or 0) + 10)
                relation['evidence'].append(dict(at=now, command=receipt['command_id'], kind='actual_settlement'))
                state['emotions']['gratitude'] = min(100, state['emotions']['gratitude'] + 5)
