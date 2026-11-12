"""Native cache regression tests and an explicit, bounded 500-actor audit.

Run tests with unittest discovery from the project root. To write the audit:
  python -B -c "import runpy; runpy.run_path('tests/test_mind_performance_v54.py')['audit_population500']()"
"""

from copy import deepcopy
import importlib
import importlib.util
import json
from pathlib import Path
import time
import unittest

from prototype.shared_world.native_growth import NativeGrowth


def cached_class():
    name = 'prototype.shared_world.mind_performance_v54'
    assert importlib.util.find_spec(name) is not None, 'v54 native cache is not implemented'
    return importlib.import_module(name).CachedNative


class NativeCacheTests(unittest.TestCase):
    def setUp(self):
        self.CachedNative = cached_class()
        self.native = NativeGrowth()

    def test_real_native_parity_for_all_bands_and_exact_arguments(self):
        proxy = self.CachedNative(self.native)
        cases = [(0, 0, 0), (39, 28799, 1), (40, 86399, 2),
                 (79, 86399, 1), (80, 259199, 1), (99, 259199, 1),
                 (100, 0, 360 * 86400), (20, 123, 86400),
                 (20, 124, 86400), (20, 123, 86401)]
        for args in cases:
            expected = self.native.training(*args)
            for _ in range(2):
                actual = proxy.training(*args)
                self.assertIs(type(actual), type(expected))
                self.assertEqual(actual, expected)
        self.assertEqual((proxy.hits, proxy.misses), (len(cases), len(cases)))

    def test_real_result_is_immutable_and_caller_copy_cannot_poison_cache(self):
        proxy = self.CachedNative(self.native)
        first = proxy.training(39, 28799, 1)
        self.assertEqual(first, (40, 0))
        with self.assertRaises(TypeError):
            first[0] = 999
        changed = list(first)
        changed[0] = 999
        self.assertEqual(proxy.training(39, 28799, 1), (40, 0))
        self.assertEqual(proxy.hits, 1)

    def test_distinct_native_instances_and_wrappers_never_share_entries(self):
        proxies = [self.CachedNative(self.native), self.CachedNative(self.native),
                   self.CachedNative(NativeGrowth())]
        for proxy in proxies:
            self.assertEqual(proxy.training(50, 0, 0), (50, 0))
            self.assertEqual((proxy.hits, proxy.misses), (0, 1))
            proxy.training(50, 0, 0)
            self.assertEqual((proxy.hits, proxy.misses), (1, 1))

    def test_backend_binding_and_dll_identity_are_part_of_cache_key(self):
        proxy = self.CachedNative(self.native)
        proxy.training(50, 0, 0)
        self.native.binding += ':new-binding'
        self.assertEqual(proxy.training(50, 0, 0), (50, 0))
        replacement = NativeGrowth()
        self.native.dll = replacement.dll
        self.assertEqual(proxy.training(50, 0, 0), (50, 0))
        self.assertEqual((proxy.hits, proxy.misses), (0, 3))

    def test_cache_is_bounded_and_evicts_least_recently_used(self):
        proxy = self.CachedNative(self.native, maxsize=2)
        for score in (10, 20, 10, 30, 10, 20):
            self.assertEqual(proxy.training(score, 0, 0), (score, 0))
            self.assertLessEqual(proxy.cache_size, 2)
        self.assertEqual((proxy.hits, proxy.misses, proxy.cache_size), (2, 4, 2))

    def test_zero_capacity_disables_caching_and_invalid_bounds_are_rejected(self):
        proxy = self.CachedNative(self.native, maxsize=0)
        for _ in range(2):
            self.assertEqual(proxy.training(50, 0, 0), (50, 0))
        self.assertEqual((proxy.hits, proxy.misses, proxy.cache_size), (0, 2, 0))
        for bound in (-1, True, 1.5, None):
            with self.assertRaises(ValueError):
                self.CachedNative(self.native, maxsize=bound)

    def test_cached_integer_keys_do_not_bypass_native_argument_validation(self):
        proxy = self.CachedNative(self.native)
        proxy.training(1, 0, 0)
        invalid = [(True, 0, 0), (1.0, 0, 0), (1, False, 0),
                   (1, 0, 0.0), (101, 0, 0), (100, 1, 0),
                   (40, 86400, 0), (0, -1, 0), (0, 0, -1),
                   (0, 0, 360 * 86400 + 1), (2**63, 0, 0),
                   (0, 0), (0, 0, 0, 0)]
        for args in invalid:
            with self.subTest(args=args):
                try:
                    self.native.training(*args)
                except (TypeError, ValueError) as expected:
                    with self.assertRaises(type(expected)) as actual:
                        proxy.training(*args)
                    self.assertEqual(str(actual.exception), str(expected))
                else:
                    self.fail('invalid native fixture unexpectedly succeeded')
        self.assertEqual(proxy.cache_size, 1)
        self.assertEqual(proxy.hits, 0)

    def test_native_keyword_call_remains_supported(self):
        proxy = self.CachedNative(self.native)
        self.assertEqual(proxy.training(score=39, work=28799, seconds=1), (40, 0))

    def test_unknown_stateful_backend_and_mutable_outputs_pass_through(self):
        class Unknown:
            handle = object()

            def __init__(self):
                self.calls = 0

            def training(self, *args):
                self.calls += 1
                return [self.calls, list(args)]

            def command(self, value):
                self.calls += 1
                return self.calls, value

        backend = Unknown()
        proxy = self.CachedNative(backend)
        first = proxy.training(50, 0, 0)
        first[1].append('caller mutation')
        self.assertEqual(proxy.training(50, 0, 0), [2, [50, 0, 0]])
        self.assertIs(proxy.handle, backend.handle)
        self.assertEqual(proxy.command('x'), (3, 'x'))
        self.assertEqual(proxy.command('x'), (4, 'x'))
        self.assertEqual(proxy.cache_size, 0)

    def test_overridden_training_is_not_treated_as_audited_pure_native(self):
        proxy = self.CachedNative(self.native)
        proxy.training(50, 0, 0)
        self.native.training = lambda *args: [99, 1]
        first = proxy.training(50, 0, 0)
        first[0] = -1
        self.assertEqual(proxy.training(50, 0, 0), [99, 1])
        self.assertEqual(proxy.hits, 0)

    def test_changed_native_function_or_abi_does_not_reuse_a_cached_success(self):
        proxy = self.CachedNative(self.native)
        proxy.training(50, 0, 0)
        original = self.native.dll.gm_training
        try:
            self.native.dll.gm_training = self.native.dll.gm_breath
            with self.assertRaises(TypeError):
                proxy.training(50, 0, 0)
            self.native.dll.gm_training = original
            original.argtypes = original.argtypes + [original.argtypes[0]]
            with self.assertRaises(TypeError):
                proxy.training(50, 0, 0)
        finally:
            self.native.dll.gm_training = original
            original.argtypes = original.argtypes[:4]
        self.assertEqual(proxy.hits, 0)

    def test_native_subclass_is_not_assumed_pure(self):
        class StatefulNative(NativeGrowth):
            def __init__(self):
                super().__init__()
                self.calls = 0

            def training(self, *args):
                self.calls += 1
                return [self.calls, 0]

        proxy = self.CachedNative(StatefulNative())
        self.assertEqual(proxy.training(50, 0, 0), [1, 0])
        self.assertEqual(proxy.training(50, 0, 0), [2, 0])
        self.assertEqual(proxy.cache_size, 0)

    def test_other_native_operators_are_forwarded_without_training_cache(self):
        proxy = self.CachedNative(self.native)
        for _ in range(2):
            self.assertEqual(proxy.breath(0, 46, 60, 0, 60),
                             self.native.breath(0, 46, 60, 0, 60))
        self.assertEqual((proxy.hits, proxy.misses, proxy.cache_size), (0, 0, 0))
        self.assertIs(proxy.dll, self.native.dll)
        with self.assertRaises(AttributeError):
            proxy.unavailable_operator


class NativeCacheWorldTests(unittest.TestCase):
    def test_commands_observations_receipts_and_full_state_remain_exact(self):
        from prototype.shared_world.open_social import OpenWorld
        initial = OpenWorld.fixture(count=4, seed=89002, rooms=2, practice_source=True,
                                    notice_delay=300, redistribute=True)
        plain = OpenWorld(deepcopy(initial.state), NativeGrowth())
        cached = OpenWorld(deepcopy(initial.state), cached_class()(NativeGrowth()))
        operations = bounded_operations(4)
        for operation in operations:
            self.assertEqual(apply_operation(plain, operation), apply_operation(cached, operation))
            self.assertEqual(plain.state, cached.state)
        self.assertEqual(cached.state['actors']['actor.0']['control_work_s'], 120)
        self.assertEqual(len(cached.state['preparation']['history']), 2)
        self.assertFalse(cached.state['receipts']['audit.rejected']['receipt']['accepted'])
        self.assertGreater(cached.native.hits, 0)


def bounded_operations(count):
    """Pinned commands, not a neural rollout or a 500-actor long-run claim."""
    commands = [dict(kind='command', cid='audit.control', actor='actor.0',
                     verb='train_control', terms=dict(seconds=60))]
    commands.extend(dict(kind='command', cid=f'audit.say.{i}', actor=f'actor.{i}',
                         verb='say', terms=dict(to=f'actor.{(i + 1) % count}', text='bounded cache audit'))
                    for i in range(count))
    commands.extend([
        dict(kind='command', cid='audit.rejected', actor='actor.1', verb='train_control', terms=dict(seconds=-1)),
        dict(kind='advance', seconds=60),
        dict(kind='command', cid='audit.control.again', actor='actor.0', verb='train_control', terms=dict(seconds=60)),
        dict(kind='advance', seconds=60),
        dict(kind='command', cid='audit.control', actor='actor.0', verb='train_control', terms=dict(seconds=60)),
    ])
    commands.extend(dict(kind='observe', actor=f'actor.{i}') for i in range(count))
    return commands


def apply_operation(world, operation):
    if operation['kind'] == 'command':
        return world.command(operation['cid'], operation['actor'], operation['verb'], **operation['terms'])
    if operation['kind'] == 'advance':
        return world.advance(operation['seconds'])
    return world.observe(operation['actor'])


def audit_population500(output='logs/mind-v54-native-cache-audit.json'):
    """Time both arms on the exact v53 population fixture; compare full results."""
    import hashlib
    from datetime import datetime, timezone
    from prototype.shared_world.open_social import OpenWorld

    initial = OpenWorld.fixture(count=500, seed=89002, rooms=8, practice_source=True,
                                notice_delay=300, redistribute=True)
    operations = bounded_operations(500)
    runs = []
    reference = None
    for enabled in (False, True):
        backend = NativeGrowth()
        native = cached_class()(backend) if enabled else backend
        started = time.perf_counter()
        world = OpenWorld(deepcopy(initial.state), native)
        construction_seconds = time.perf_counter() - started
        started = time.perf_counter()
        results = [apply_operation(world, op) for op in operations]
        elapsed = time.perf_counter() - started
        state = deepcopy(world.state)
        assert state['actors']['actor.0']['control_work_s'] == 120, 'bounded control work did not run'
        assert len(state['preparation']['history']) == 2, 'both actual work completions must be exercised'
        assert not state['receipts']['audit.rejected']['receipt']['accepted']
        if reference is None:
            reference = (results, state)
        else:
            assert results == reference[0], 'command receipts or personal observations differ'
            assert state == reference[1], 'full authoritative world state differs'
        encode = lambda obj: json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        runs.append(dict(cache_enabled=enabled, construction_wall_seconds=construction_seconds,
                         operations_wall_seconds=elapsed, operation_count=len(operations),
                         command_count=sum(op['kind'] == 'command' for op in operations),
                         unique_receipt_count=len(state['receipts']),
                         completed_work_count=len(state['preparation']['history']),
                         simulated_seconds=state['now'] - initial.state['now'],
                         state_sha256=hashlib.sha256(encode(state)).hexdigest(),
                         results_sha256=hashlib.sha256(encode(results)).hexdigest(),
                         cache_hits=native.hits if enabled else None,
                         cache_misses=native.misses if enabled else None,
                         cache_size=native.cache_size if enabled else None))
        print(json.dumps(runs[-1]), flush=True)
    assert runs[1]['cache_hits'] > 0
    audit = dict(schema='mind-v54-native-cache-audit/1', utc=datetime.now(timezone.utc).isoformat(),
                 fixture=dict(count=500, seed=89002, rooms=8, practice_source=True,
                              notice_delay=300, redistribute=True),
                 native_binding=backend.binding, operations=operations, runs=runs,
                 sources_sha256={p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (
                     'prototype/shared_world/mind_performance_v54.py',
                     'tests/test_mind_performance_v54.py',
                     'prototype/shared_world/native_growth.py',
                     'prototype/shared_world/cpp/growth_math.cpp')},
                 full_state_equal=True, receipts_and_observations_equal=True,
                 timing_scope='one baseline then one fresh-cache run; construction measured separately; no neural inference',
                 long500_validated=False, training_executed=False)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return audit


if __name__ == '__main__':
    unittest.main()
