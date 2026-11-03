"""Diagnostic measurements and acceptance boundaries; never policy input.

Existing experiment files remain immutable. Unknown measurements stay null.
Nested phase durations are inclusive and must not be summed as wall time.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time


MODES = {
    'core': dict(new_world_execution=True, teacher_labels=False, trajectory_io=False,
                 periodic_checkpoint=False, model_load=False, full_audit=False),
    'collect': dict(new_world_execution=True, teacher_labels=True, trajectory_io=True,
                    periodic_checkpoint=True, model_load=False, full_audit=False),
    'restore': dict(new_world_execution=False, teacher_labels=False, trajectory_io=False,
                    periodic_checkpoint=False, model_load=False, full_audit=False),
    'audit': dict(new_world_execution=False, teacher_labels=True, trajectory_io=False,
                  periodic_checkpoint=False, model_load=True, full_audit=True),
}


class PhaseTimer:
    def __init__(self, mode, *, background_load='unknown', includes=None):
        if mode not in MODES:
            raise ValueError('measurement mode')
        self.mode = mode
        self.background_load = background_load
        self.includes = dict(MODES[mode], **(includes or {}))
        self.phases = {}

    @contextmanager
    def measure(self, name):
        started = time.perf_counter()
        failed = False
        try:
            yield
        except BaseException:
            failed = True
            raise
        finally:
            self.add(name, (time.perf_counter() - started) * 1000, failed=failed)

    def add(self, name, milliseconds, *, failed=False):
        if milliseconds < 0:
            raise ValueError('negative duration')
        row = self.phases.setdefault(name, dict(count=0, total_ms=0., max_ms=0., failed=0))
        row['count'] += 1
        row['total_ms'] += milliseconds
        row['max_ms'] = max(row['max_ms'], milliseconds)
        row['failed'] += int(failed)

    def report(self):
        return dict(schema='npc-performance/0.1', mode=self.mode, unit='milliseconds',
                    timing_scope='inclusive; nested phases overlap; not additive',
                    includes=dict(self.includes), background_load=self.background_load,
                    phases={k: dict(v) for k, v in self.phases.items()})


def memory_summary(memory):
    peaks = {}
    tree_peak = None
    for sample in memory.get('samples', []):
        rows = sample.get('processes', {})
        if rows:
            value = sum(row['rss_bytes'] for row in rows.values())
            tree_peak = max(tree_peak or 0, value)
        for pid, row in rows.items():
            if row.get('rss_highwater_bytes') is not None:
                peaks[pid] = max(peaks.get(pid, 0), row['rss_highwater_bytes'])
    scoped=memory.get('process_scope')=='roots_and_descendants'
    return dict(sampled_observed_process_peak_bytes=tree_peak,
                sampled_process_tree_peak_bytes=tree_peak if scoped else None,
                process_samples_complete=all(not r.get('unmeasured_pids') and
                    not r.get('process_enumeration_error') for r in memory.get('samples', []))
                    if scoped and memory.get('samples') else None,
                process_lifetime_highwater_bytes=peaks,
                scope=memory.get('scope', 'unknown'),
                gpu_process_peak_bytes=None,
                gpu_scope='unknown; adapter counters include unrelated processes',
                gpu_counter_error=memory.get('gpu_counter_error'))


def acceptance_report(episode, audit, *, memory=None, audit_memory=None):
    """Interpret evidence conservatively, without inferring behavioral success."""
    def status(value, reason):
        return dict(status=value, reason=reason)
    population = episode['population']
    accepted = audit.get('successful_people')
    historical = episode.get('historical_decisions', 0)
    new_people = audit.get('network_people_new')
    new_attempts = audit.get('submitted_people') if not historical else audit.get('submitted_people_new')
    complete_audit = audit.get('audit_status', 'complete') == 'complete'
    errors = audit.get('errors', [])
    replayed = audit.get('world_replay_performed') is True
    integrity = status('fail' if errors and complete_audit else 'pass' if complete_audit and replayed else 'incomplete',
                       'complete independent audit' if complete_audit else 'audit incomplete')
    coverage = status('pass' if complete_audit and not errors and
                      new_people == population and new_attempts == population else 'incomplete',
                      'new model participation and attempts; historical prefix/replay excluded')
    cfg = episode.get('configuration', {})
    target_hours = cfg.get('target_world_hours', cfg.get('rounds'))
    # A continuation's rounds are additional hours; explicit total target overrides.
    target_seconds = target_hours * 3600 if target_hours is not None else None
    reached = episode.get('world_seconds')
    if historical and 'target_world_hours' not in cfg:
        start = episode.get('historical_world_seconds')
        reached = reached - start if reached is not None and start is not None else None
    within_wall = (episode.get('wall_seconds', float('inf')) <= cfg.get('wall_limit_seconds', 1800))
    mem = memory_summary(memory or {})
    audit_mem=memory_summary(audit_memory or {})
    rss = mem['sampled_process_tree_peak_bytes']
    within_rss = None if rss is None or not mem['process_samples_complete'] else rss <= cfg.get('rss_budget_mib', 8192) * 1024**2
    audit_wall = audit.get('audit_wall_seconds')
    within_audit = None if audit_wall is None else audit_wall <= cfg.get('audit_wall_limit_seconds',1800)
    audit_rss=audit_mem['sampled_process_tree_peak_bytes']
    within_audit_rss=None if audit_rss is None or not audit_mem['process_samples_complete'] else audit_rss<=cfg.get('rss_budget_mib',8192)*1024**2
    reached_target = target_seconds is not None and reached is not None and reached >= target_seconds
    capacity = status('pass' if episode.get('status') == 'complete' and reached_target and
                      within_wall and within_rss is True and within_audit is True and
                      within_audit_rss is True and complete_audit else 'incomplete',
                      'requested span, collection wall budget and sampled RSS; audit costs reported separately')
    capacity.update(requested_seconds=target_seconds, measured_seconds=reached,
                    within_wall_budget=within_wall, within_sampled_rss_budget=within_rss,
                    within_audit_wall_budget=within_audit,within_audit_sampled_rss_budget=within_audit_rss)
    return dict(schema='npc-acceptance/0.1', integrity_status=integrity,
                coverage_status=coverage,
                behavior_status=status('not_assessed', 'accepted steps do not prove results or sensible behavior'),
                capacity_status=capacity,
                experience_status=status('not_assessed', 'no player/3D experience evidence'),
                counts=dict(population=population, new_model_people=new_people,
                            attempt_people=audit.get('submitted_people'),
                            no_attempt_people=None if audit.get('submitted_people') is None else population-audit['submitted_people'],
                            new_attempt_people=new_attempts, historical_decisions=historical,
                            accepted_step_people=accepted,
                            no_accepted_step_people=None if accepted is None else population-accepted,
                            result_people=None, goal_progress_people=None), memory=mem,audit_memory=audit_mem)


def existing_baseline(root=None):
    root = Path(root) if root else Path(__file__).resolve().parents[2]
    runs = root / 'prototype/npc_policy/runs'
    names = ['repair-final-verification.json', 'repair-profile-large-day.json',
             'repair-profile-large-day-v3.json', 'repair-observation-copy-benchmark.json',
             'repair-v3-hour744-equivalence.json', 'sp1-v2-execution-v3-freeze.json']
    evidence = []
    for name in names:
        path = runs / name
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        evidence.append(dict(path=path.relative_to(root).as_posix(),
                             source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), data=data))
    accepted = []
    for seed in (39001, 39002, 39003):
        path = runs / f'repair-v3-blind-{seed}/audit.json'
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        accepted.append(data['successful_people'])
        evidence.append(dict(path=path.relative_to(root).as_posix(),
                             source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             data={k: data[k] for k in ('population', 'stage_pass', 'network_people_new',
                                                       'submitted_people', 'successful_people', 'errors')}))
    return dict(schema='npc-performance-baseline/0.1', existing_evidence_only=True,
                model='sp1-v2', execution='v3', annual_capacity_pass=False,
                blind_accepted_step_people=accepted, evidence=evidence,
                unavailable=['Core backup/validation native subphase timings',
                             'controlled longer-than-month historical workload',
                             'product hardware/fast-forward latency SLO'],
                comparisons='Do not divide cProfile, collection, audit or observation-only wall times')


def native_history_probe(native_dll, checkpoints, *, population=500, operations=16):
    """Fixed query/submit workloads on real saved worlds; never a capacity test."""
    from .dataset import ROOT
    from .recovery import read_checkpoint
    from native import NativeWorld
    from metrics import Sampler
    rows = []
    for checkpoint in [None] + list(checkpoints):
        timer = PhaseTimer('core', includes={'model_load': False}, background_load='not isolated; no profiler')
        sampler = Sampler(); sampler.start()
        world = NativeWorld(population,1003,8,dll_path=native_dll)
        try:
            if checkpoint:
                with timer.measure('checkpoint_read'):
                    meta, snapshot = read_checkpoint(checkpoint)
                    data = json.loads(snapshot) if isinstance(snapshot,str) else snapshot
                with timer.measure('native_restore'):
                    world.restore(data['native'])
                del snapshot, data
            before = world.state()
            initial_diagnostics = world.diagnostics()
            for i in range(operations):
                with timer.measure('state_query'):
                    world.state()
            receipts = []
            for i in range(operations):
                with timer.measure('command_submit'):
                    receipts.append(world.command(f'n0-history-probe-{i}',i % population,'cultivate'))
            final_diagnostics = world.diagnostics()
            differences = None if initial_diagnostics is None else {
                name: {key: value[key]-initial_diagnostics[name][key] for key in ('count','total_ms')}
                for name,value in final_diagnostics.items() if isinstance(value,dict)}
            rows.append(dict(checkpoint=str(checkpoint) if checkpoint else None,
                world_at=before['now'], event_count=len(before['events']),
                initial_state_sha256=hashlib.sha256(json.dumps(before,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                operations=operations, receipts=receipts, native_phase_deltas=differences,
                measurements=timer.report()))
        finally:
            world.close()
            memory = sampler.stop()
        rows[-1]['memory'] = memory_summary(memory)
    path = Path(native_dll)
    return dict(schema='npc-native-history-probe/0.1', native_dll=str(path),
                native_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                rows=rows, scope='fixed native query/submit workload; no policy inference, '
                'world-hour advance, teacher annotation, trajectory writing or full audit',
                capacity_pass=None, longer_history='31 days is not an annual window')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--native-dll')
    parser.add_argument('--checkpoint', action='append', default=[])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise ValueError('baseline output already exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    result = native_history_probe(args.native_dll,args.checkpoint) if args.native_dll else existing_baseline()
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
