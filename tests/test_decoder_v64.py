"""Decoder contract: generated terms, private pointers and native execution."""
from copy import deepcopy
from types import SimpleNamespace

import unittest
import torch

from prototype.npc_policy.decoder_v64 import ParameterDecoder, build_sources, command_tensors
from prototype.shared_world.commission_v64 import SocialWorld


def market():
    world = SocialWorld.fixture(count=4, seed=197107, variant='market',
                                practice_source=True, redistribute=True)
    buyer, seller = 'actor.1', 'actor.0'
    assert world.command('inform', seller, 'inform', to=buyer, topic='inventory')['accepted']
    return world, buyer, seller


def test_generated_quantities_prices_and_training_on_observed_tensors():
    world, buyer, seller = market()
    sources = build_sources(world.observe(buyer))
    model = ParameterDecoder()
    context, goal = torch.randn(96, requires_grad=True), torch.randn(96, requires_grad=True)
    result = model(context, goal, sources)
    offers = [r for r in result.rows if r['action']['verb'] == 'commission_offer']
    assert len(offers) > 12
    assert len({r['action']['terms']['quantity'] for r in offers}) >= 3
    assert len({r['action']['terms']['unit_price'] for r in offers}) >= 3
    assert len({r['key'] for r in result.rows}) == len(result.rows)
    action = deepcopy(offers[0]['action'])
    action['terms'].update(quantity=3, unit_price=3, seconds=737)
    observed = command_tensors([action], sources)
    loss = model.loss(context, goal, sources, observed)
    assert loss.ndim == 0 and torch.isfinite(loss)
    loss.backward()
    assert model.parameter_head.weight.grad.abs().sum() > 0
    assert context.grad.abs().sum() > 0 and goal.grad.abs().sum() > 0
    assert world.command('generated', buyer, action['verb'], **action['terms'])['accepted']


def test_mixed_options_permutation_goal_target_and_identity():
    world, buyer, seller = market()
    sources = build_sources(world.observe(buyer))
    model = ParameterDecoder()
    context, goal = torch.randn(96), torch.randn(96)
    a = model(context, goal, sources)
    b = model(context, goal, list(reversed(sources)))
    by_key = {r['key']: p for r, p in zip(b.rows, b.logits)}
    assert all(torch.allclose(p, by_key[r['key']], atol=1e-5)
               for r, p in zip(a.rows, a.logits))
    other = model(context, -goal, sources)
    goal_scores = {r['key']: p for r, p in zip(other.rows, other.logits)}
    assert any(not torch.allclose(p, goal_scores[r['key']]) for r, p in zip(a.rows, a.logits)
               if r['key'] in goal_scores)
    changed = deepcopy(sources)
    for source in changed:
        if source.target == seller:
            source.records = ((1.,) * 16,)
    other = model(context, goal, changed)
    target_scores = {r['key']: p for r, p in zip(other.rows, other.logits)}
    assert any(not torch.allclose(p, target_scores[r['key']]) for r, p in zip(a.rows, a.logits)
               if r['key'] in target_scores)
    renamed = deepcopy(sources)
    # Pointers including arbitrary non-numeric IDs must have zero identity signal.
    def rename(value):
        if isinstance(value, dict):
            return {k: rename(v) for k, v in value.items()}
        if isinstance(value, str):
            return value.replace(seller, 'opaque-seller').replace(buyer, 'opaque-buyer')
        return value
    for source in renamed:
        source.action = rename(source.action)
        source.target = rename(source.target)
    assert torch.allclose(a.logits, model(context, goal, renamed).logits, atol=1e-6)


def test_counter_bounds_native_execution_duplicate_and_privacy():
    world, buyer, seller = market()
    view = world.observe(buyer)
    lot = next(l for l in world.observe(seller)['inventory'] if l['quantity'] >= 4)
    ref = world.command('offer', buyer, 'commission_offer', to=seller, item=lot['item'],
                        quantity=4, unit_price=1, seconds=600)['reference']
    model = ParameterDecoder()
    args = (torch.zeros(96), torch.zeros(96))
    assert not any(s.verb == 'commission_offer' and s.action['terms']['item'] == lot['item']
                   and s.target == seller for s in build_sources(world.observe(buyer)))
    rows = model(*args, build_sources(world.observe(seller))).rows
    counters = [r for r in rows if r['action']['verb'] == 'commission_reply'
                and r['action']['terms'].get('decision') == 'counter']
    assert len(counters) >= 2
    for i, row in enumerate(counters):
        branch = SocialWorld(deepcopy(world.state), world.native)
        action = row['action']
        assert action['terms']['unit_price'] != 1
        receipt = branch.command(f'counter.{i}', seller, action['verb'], **action['terms'])
        assert receipt['accepted'], receipt
    third = world.observe('actor.2')
    assert not any(ref in s.references for s in build_sources(third))
    poisoned = deepcopy(view)
    poisoned['interactions']['evidence'].append(dict(id='hidden', to='actor.2', subject='ghost',
        topic='inventory', source='verified_personal_snapshot', at=view['at'],
        value=[dict(id='secret', item='res.rice', quantity=999)]))
    assert [s.action for s in build_sources(view)] == [s.action for s in build_sources(poisoned)]


def test_teaching_generated_fee_duration_and_native_acceptance():
    world = SocialWorld.fixture(count=8, seed=31)
    student, teacher = 'actor.0', 'actor.1'
    assert world.command('skills', teacher, 'inform', to=student, topic='skills')['accepted']
    model = ParameterDecoder()
    sources = build_sources(world.observe(student))
    result = model(torch.zeros(96), torch.zeros(96), sources)
    rows = [r for r in result.rows if r['action']['verb'] == 'society_propose'
            and r['action']['terms']['terms']['recipe'] == 'proc.binder']
    assert len({r['action']['terms']['terms']['seconds'] for r in rows}) >= 3
    assert len({r['action']['terms']['terms']['fee'] for r in rows}) >= 3
    for i, row in enumerate(rows):
        branch = SocialWorld(deepcopy(world.state), world.native)
        lesson = row['action']['terms']['terms']
        assert 1800 <= lesson['seconds'] <= 28800
        receipt = branch.command(f'lesson.{i}', student, row['action']['verb'], **row['action']['terms'])
        assert receipt['accepted'], receipt
    picked = rows[0]['action']
    receipt = world.command('pick', student, picked['verb'], **picked['terms'])
    assert receipt['accepted']
    later = model(torch.zeros(96), torch.zeros(96), build_sources(world.observe(student))).rows
    assert not any(r['action']['verb'] == 'society_propose'
                   and r['action']['terms']['terms'] == picked['terms']['terms'] for r in later)


def test_invalid_observed_commands_are_not_silently_clamped():
    world, buyer, _ = market()
    sources = build_sources(world.observe(buyer))
    action = next(s.action for s in sources if s.verb == 'commission_offer')
    bad = deepcopy(action)
    bad['terms']['quantity'] = 1001
    with unittest.TestCase().assertRaises(ValueError):
        command_tensors([bad], sources)


def test_model_controls_terms_and_boundary_counter_is_not_lost():
    world, buyer, seller = market()
    model = ParameterDecoder()
    sources = build_sources(world.observe(buyer))
    with torch.no_grad():
        model.parameter_head.weight.zero_()
        model.parameter_head.bias[0] = -2
    low = model(torch.zeros(96), torch.zeros(96), sources)
    with torch.no_grad():
        model.parameter_head.bias[0] = 2
    high = model(torch.zeros(96), torch.zeros(96), sources)
    assert {r['key'] for r in low.rows} != {r['key'] for r in high.rows}
    lot = next(l for l in world.observe(seller)['inventory'] if l['quantity'] >= 4)
    ref = world.command('boundary', buyer, 'commission_offer', to=seller, item=lot['item'],
                        quantity=4, unit_price=100, seconds=600)['reference']
    result = model(torch.zeros(96), torch.zeros(96), build_sources(world.observe(seller)))
    assert any(r['action']['verb'] == 'commission_reply'
               and r['action']['terms'].get('decision') == 'counter' for r in result.rows)
    assert world.command('lower', seller, 'commission_reply', order=ref, version=1,
                         decision='counter', unit_price=1)['accepted']
    assert world.command('accept', buyer, 'commission_reply', order=ref, version=2,
                         decision='accept')['accepted']
    deliveries = model(torch.zeros(96), torch.zeros(96), build_sources(world.observe(seller)))
    for i, row in enumerate(deliveries.rows):
        if row['action']['verb'] != 'commission_deliver':
            continue
        branch = SocialWorld(deepcopy(world.state), world.native)
        action = row['action']
        receipt = branch.command(f'delivery.{i}', seller, action['verb'], **action['terms'])
        assert receipt['accepted'], receipt


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in globals().items()
                              if name.startswith('test_') and callable(value))


if __name__ == '__main__':
    unittest.main()
