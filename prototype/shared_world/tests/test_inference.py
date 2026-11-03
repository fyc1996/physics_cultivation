import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inference import LocalModelBackend, parse_choice
from decisions import RuleBackend, candidates
from knowledge import observe
from native import NativeWorld


class InferenceTests(unittest.TestCase):
    def test_strict_output_validation(self):
        self.assertEqual(parse_choice('{"choice":1}', 2), 1)
        for text in ('{"choice":true}', '{"choice":-1}', '{"choice":2}',
                     '{"choice":1,"other":0}', '1', '{}', '{"choice":1}extra'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_choice(text, 2)

    def test_http_failure_is_explicit_fallback_not_model_coverage(self):
        w = NativeWorld(4, 7, 1)
        self.addCleanup(w.close)
        view = observe(w.state(), 0)
        prefs = {'growth': 80, 'wealth': 30, 'learning': 20}
        options = candidates(view, prefs)
        # Malformed endpoint rejected locally; no external connection or mock decision.
        backend = LocalModelBackend('http://example.com:8187', timeout=0.1)
        result = backend.choose(view, options, prefs, None)
        self.assertEqual(result['source'], 'FAILURE_FALLBACK')
        self.assertEqual(result['choice'], RuleBackend().choose(view, options, prefs, None)['choice'])
        self.assertIn('loopback', result['error'])

    def test_prompt_is_scoped_and_does_not_encode_rule_scores(self):
        w = NativeWorld(4, 7, 1)
        self.addCleanup(w.close)
        view = observe(w.state(), 1)
        options = candidates(view, {'growth': 80})
        request = LocalModelBackend().request(view, options, {'growth': 80}, None)
        self.assertNotIn('"actors"', request['prompt'])
        self.assertNotIn('"scores"', request['prompt'])
        self.assertIn('npc-1', request['prompt'])
        self.assertNotIn('npc-0', request['prompt'])

    def test_compact_encoding_preserves_personal_budget_and_quoted_terms(self):
        w = NativeWorld(4, 7, 1)
        self.addCleanup(w.close)
        ref = w.command('sale', 0, 'sell', item=1, quantity=100, price=2)['reference']
        view = observe(w.state(), 1)
        options = candidates(view, {'wealth': 80})
        request = LocalModelBackend().request(view, options, {'wealth': 80}, None)
        body = request['prompt'].split('<|im_start|>user\n')[1].split('<|im_end|>')[0]
        data = json.loads(body)
        self.assertEqual(data['private']['cash'], view['self']['money'])
        selected = next(c for c in data['options'] if c.get('quote', [None])[0] == ref)
        self.assertEqual(selected['quote'][1:], ['sell', 0, 1, 100, 2])
        self.assertEqual(selected['budget'][0], min(12, view['self']['money']))


if __name__ == '__main__':
    unittest.main()
