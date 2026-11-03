"""Real offline inference; failures remain explicitly separate from model decisions."""
import copy
import json
import time
import urllib.request
from urllib.parse import urlparse

from decisions import RuleBackend
from knowledge import policy_input


def parse_choice(text, count):
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or set(data) != {'choice'}:
            raise ValueError('output_shape')
        value = data['choice']
        if type(value) is not int or not 0 <= value < count:
            raise ValueError('output_choice_range')
        return value
    except (TypeError, json.JSONDecodeError) as e:
        raise ValueError('output_json') from e


class LocalModelBackend:
    name = 'qwen3-4b-local'

    def __init__(self, endpoint='http://127.0.0.1:8187', timeout=90):
        self.endpoint = endpoint.rstrip('/')
        self.timeout = timeout

    def request(self, view, options, preferences, goal):
        known = policy_input(view, options, preferences, goal)
        me = known['self']
        encoded = {'schema': 'compact-strategy/0.1', 'you': me['entity_id'],
                   'private': {'cash': me['money'], 'stock': me['inventory'],
                               'knows_ink': me['knows_ink'], 'busy': me['busy'], 'progress': me['progress']},
                   'preferences': preferences,
                   'goal': {k: v for k, v in (goal or {}).items() if k in ('kind', 'status', 'blocked_reason')},
                   'now': known['at'], 'K_version': known['K_version'], 'observed_at': known['observed_at'],
                   'public': {'stock': known['local_stock'], 'workstation_busy': known['workstation_busy'],
                              'seats': [known['seats']['occupied'], known['seats']['capacity']]},
                   'feedback': [[e['kind'], e['other'], e['reference']] for e in known['feedback']],
                   'ongoing': known['ongoing'], 'my_agreements': known['agreements'],
                   'resources': ['charcoal_g', 'binder_g', 'clean_water_L', 'ink_units'], 'options': []}
        for c in known['candidates']:
            option = {'id': c['id'], 'strategy': c['strategy'],
                      'steps': [[s['verb'], {k: v for k, v in s.items() if k != 'verb'}] for s in c['steps']],
                      'budget': [c['budget']['cash'], c['budget']['seconds']]}
            if c['terms']:
                t = c['terms']
                option['quote'] = [t[k] for k in ('id', 'kind', 'maker', 'item', 'quantity', 'price')]
                option['known_experience'] = t.get('known_experience')
            encoded['options'].append(option)
        system = ('Control only this NPC. Choose a strategy from personal knowledge and preferences (0..100 importance). '
                  'growth=cultivation,wealth=assets,learning=knowledge/preparation,autonomy=avoid commitments,patience=waiting. '
                  'Others independently accept or refuse. Sales need buyers; offers may be stale. Reconsider failures. '
                  'Cultivation takes24h, processing1h, lessons8h. Quote=[id,kind,maker,item,quantity,price]; budget=[cash,seconds]. '
                  'Return only {"choice":integer option id}. /no_think')
        prompt = ('<|im_start|>system\n' + system + '<|im_end|>\n<|im_start|>user\n' +
                  json.dumps(encoded, ensure_ascii=False, separators=(',', ':')) +
                  '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n')
        numbers = ' | '.join(json.dumps(str(i)) for i in range(len(options)))
        grammar = 'root ::= "{\\\"choice\\\":" choice "}"\nchoice ::= ' + numbers + '\n'
        return {'prompt': prompt, 'n_predict': 24, 'temperature': 0.35,
                'seed': (view['actor'] * 7919 + view['version'] * 101) % 2147483647,
                'grammar': grammar, 'cache_prompt': True, 'stream': False}

    def choose(self, view, options, preferences, goal):
        begin = time.perf_counter()
        request, response = None, None
        try:
            parsed = urlparse(self.endpoint)
            if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1'):
                raise ValueError('loopback_endpoint_required')
            encode_begin = time.perf_counter()
            request = self.request(view, options, preferences, goal)
            body = json.dumps(request, ensure_ascii=False).encode('utf-8')
            encode_ms = (time.perf_counter() - encode_begin) * 1000
            req = urllib.request.Request(self.endpoint + '/completion', body,
                                         headers={'Content-Type': 'application/json'})
            # Disable proxies: localhost requests must stay on this machine.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(req, timeout=self.timeout) as res:
                raw = res.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('response_limit')
            response = json.loads(raw)
            decode_begin = time.perf_counter()
            choice = parse_choice(response['content'], len(options))
            decode_ms = (time.perf_counter() - decode_begin) * 1000
            result = {'choice': choice, 'source': 'MODEL_NEW', 'error': None,
                      'encoding_ms': encode_ms, 'decoding_ms': decode_ms,
                      'tokens': response.get('timings', {}), 'response': response}
        except Exception as e:
            result = RuleBackend().choose(view, options, preferences, goal)
            result.update(source='FAILURE_FALLBACK', error=f'{type(e).__name__}: {e}', response=response)
        result.update(request=request, elapsed_ms=(time.perf_counter() - begin) * 1000)
        return result
