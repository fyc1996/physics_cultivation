"""Freeze a small reviewable report from verified local v5 experiment artifacts."""

import argparse
import json
from pathlib import Path

from prototype.npc_policy.dataset_v5 import load
from prototype.npc_policy.model_v5 import Scorer, sha


def bundle(registration, behavior, audit, output):
    registration = Path(registration)
    behavior, audit = Path(behavior), Path(audit)
    training = json.loads(registration.read_text(encoding='utf-8'))
    model = Scorer(training['selected_manifest'])
    _, course = load(training['dataset'], 'train')
    load(training['dataset'], 'validation')
    natural = json.loads(behavior.read_text(encoding='utf-8'))
    replay = json.loads(audit.read_text(encoding='utf-8'))
    if (model.metadata['dataset_sha256'] != training['dataset_sha256']
            or model.metadata['sources'] != training['sources']
            or natural['model_manifest_sha256'] != model.identity):
        raise ValueError('experiment artifacts disagree')
    result = dict(schema='mind-experiment-summary/0.5', date='2026-11-20',
                  registration=dict(path=str(registration), sha256=sha(registration)),
                  selected_manifest=dict(path=training['selected_manifest'], sha256=model.identity),
                  dataset=dict(path=training['dataset'], sha256=training['dataset_sha256'], splits=course['splits']),
                  experiments=[{key: value for key, value in run.items() if key != 'history'}
                               for run in training['experiments']],
                  course_audit=dict(path=str(audit), sha256=sha(audit), result=replay),
                  behavior=dict(path=str(behavior), sha256=sha(behavior), result=natural),
                  default_replaced=False, full_product_acceptance=False,
                  browser_verification='not completed: loopback sandbox access denied; approval review timed out')
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    print(json.dumps(dict(output=str(output), sha256=sha(output)), ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('registration', 'behavior', 'audit', 'output'):
        parser.add_argument('--' + field, required=True)
    bundle(**vars(parser.parse_args()))
