"""Bind the executable's supported recipe to authored source; reject silent drift."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def compile_profile(profile_path, output):
    raw = profile_path.read_bytes()
    profile = json.loads(raw)
    if profile['schema'] != 'shared-autonomy-profile/0.1' or not profile['stock_origin']:
        raise ValueError('profile version/origin')
    if profile['recipe_id'] != 'proc.ink' or profile['recipe_source'] != 'resources_processes_v0.8.json':
        raise ValueError('only bound proc.ink is executable')
    source = ROOT / 'docs/game_content/packages/data' / profile['recipe_source']
    source_raw = source.read_bytes()
    data = json.loads(source_raw)
    process = next(p for p in data['processes'] if p['id'] == profile['recipe_id'])
    inputs = {x['resource_ref']: x['quantity'] for x in process['inputs']}
    outputs = {x['resource_ref']: x['quantity'] for x in process['outputs']}
    if (inputs != {'res.charcoal': 1000, 'res.binder': 100, 'res.clean_water': 1} or
        outputs != {'res.ink': 200} or process['work_hours'] != 1 or
        process['fuel_heat_units'] != 0 or process['tool_condition_loss'] != 0):
        raise ValueError('native recipe constants no longer match source')
    manifest = {'profile_sha256': hashlib.sha256(raw).hexdigest(), 'profile': profile,
                'resource_source_sha256': hashlib.sha256(source_raw).hexdigest(),
                'resource_version': data['content_version'], 'adopted_process': process}
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    compile_profile(a.profile, a.output)
