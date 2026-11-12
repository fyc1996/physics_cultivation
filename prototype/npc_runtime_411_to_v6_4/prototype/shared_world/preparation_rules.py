"""Pin adopted control and breath rules and emit native constants."""
import argparse
import hashlib
import json
from pathlib import Path
from .g1_rules import Rules, DATA, digest


class PreparationRules(Rules):
    def __init__(self):
        super().__init__()
        name = 'ability_library_v0.6.json'
        path = DATA/name
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        adoption = json.loads((DATA/'content_adoption_v0.14.json').read_text(encoding='utf-8'))
        if actual != next(d['sha256'] for d in adoption['dependencies'] if d['file'] == name):
            raise ValueError('ability adoption digest')
        self.bindings[name] = actual
        data = json.loads(path.read_text(encoding='utf-8'))
        self.control_bands = data['control_training']['bands']
        self.breath = next(e for e in data['entries'] if e['id'] == 'tech.regulate_breath')['operation']
        rates = self.breath['effects'][0]['score_values']
        self.breath_rates = {int(k): v['numerator']*10000//v['denominator'] for k, v in rates.items()}
        if self.control_bands != [{'from': 0, 'to': 40, 'hours_per_point': 8},
            {'from': 40, 'to': 80, 'hours_per_point': 24}, {'from': 80, 'to': 100, 'hours_per_point': 72}]:
            raise ValueError('unsupported control bands')
        if self.breath_rates != {30: 100, 60: 125, 80: 150} or self.breath['preparation_s'] != 60:
            raise ValueError('unsupported breath operation')


def compile_rules(output):
    rules = PreparationRules()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('#pragma once\ninline constexpr const char* preparation_content_binding="'+
                      digest(rules.bindings)+'";\n', encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True)
    compile_rules(p.parse_args().output)
