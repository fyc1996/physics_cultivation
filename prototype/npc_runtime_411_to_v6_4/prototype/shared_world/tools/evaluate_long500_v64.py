"""Run the trained v6.4 expansion in an autonomous 500-NPC world."""

import argparse
from collections import Counter, deque
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from shutil import disk_usage
import sys
from time import monotonic


SCHEMA = 'npc-long500/1'
CHECKPOINT = 'checkpoint.json.gz'
SAMPLE_COUNT = 32
MIB = 1024 ** 2
POPULATION = 500
RUNS = Path('prototype/npc_policy/runs')
MODELS = {
    'model': Path('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'),
    'weights': RUNS / 'v64-social-route-training/576/manifest.json',
    'aid_weights': RUNS / 'v64-aid-20261201-membership-driver/144/manifest.json',
    'membership_weights': RUNS / 'v64-membership-retention-20261201/144/manifest.json',
    'shelter_weights': RUNS / 'v64-shelter-information-driver-20261201/144/manifest.json',
    'information_weights': RUNS / 'v64-private-information-20261201/144/manifest.json',
}
EXTENSIONS = ('cash_weights', 'market_weights', 'dispute_weights', 'estate_weights')


class StorageLimit(RuntimeError):
    pass


@contextmanager
def writer_lock(path):
    # The OS releases this byte-range lock even if the process is killed.
    with path.open('a+b') as lock:
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('another writer holds this run directory') from error
        yield


class BoundedWriter:
    def __init__(self, stream, capacity):
        self.stream = stream
        self.remaining = capacity

    def write(self, data):
        if len(data) > self.remaining:
            raise StorageLimit('checkpoint exceeds space available beside the committed checkpoint')
        self.remaining -= len(data)
        return self.stream.write(data)


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':'))


def publish(path, summary, state, *, budget, reserve):
    pending = path.with_suffix('.pending')
    pending.unlink(missing_ok=True)
    committed = path.stat().st_size if path.exists() else 0
    capacity = min(budget - committed, disk_usage(path.parent).free - reserve)
    if capacity <= 0:
        raise StorageLimit('disk budget or free-space reserve prevents checkpointing')
    try:
        with pending.open('xb') as raw:
            with gzip.GzipFile(fileobj=BoundedWriter(raw, capacity), mode='wb',
                               compresslevel=3, mtime=0) as stream:
                stream.write((encode(summary) + '\n').encode('ascii'))
                # Buffer encoder fragments while preserving authoritative dict order.
                encoder = json.JSONEncoder(ensure_ascii=True, allow_nan=False, separators=(',', ':'))
                block = bytearray()
                for fragment in encoder.iterencode(state):
                    block.extend(fragment.encode('ascii'))
                    if len(block) >= 64 * 1024:
                        stream.write(block)
                        block.clear()
                stream.write(block)
            raw.flush()
            os.fsync(raw.fileno())
        if disk_usage(path.parent).free < reserve:
            raise StorageLimit('free-space reserve crossed during checkpointing')
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def read_checkpoint(path, *, summary_only=False):
    with gzip.open(path, 'rt', encoding='ascii') as stream:
        summary = json.loads(stream.readline())
        if summary_only:
            return summary
        return summary, json.load(stream)


class Progress:
    COUNTERS = ('decisions_by_actor', 'actions', 'accepted', 'rejected', 'events',
                'positive_goal_changes', 'actors_with_goal_progress', 'affair_transitions')

    def __init__(self, saved=None):
        saved = {} if saved is None else saved
        self.counters = {key: Counter(saved.get(key, {})) for key in self.COUNTERS}
        self.decisions = saved.get('decisions', 0)
        self.event_count = saved.get('event_count', 0)
        self.recent_decisions = deque(saved.get('recent_decisions', ()), maxlen=SAMPLE_COUNT)
        self.recent_events = deque(saved.get('recent_events', ()), maxlen=SAMPLE_COUNT)
        self.decision_chain = bytes.fromhex(saved.get('decision_chain', '00' * 32))

    def record(self, row):
        self.decisions += 1
        actor, verb = row['actor'], row.get('action', {}).get('verb')
        receipt = row.get('receipt') or {}
        sample = dict(at=row['at'], actor=actor, verb=verb, goal=row.get('goal_id'),
                      accepted=receipt.get('accepted'), reason=receipt.get('reason'),
                      command_id=receipt.get('command_id'), reference=receipt.get('reference'))
        self.recent_decisions.append(sample)
        self.decision_chain = sha256(self.decision_chain + encode(sample).encode('ascii')).digest()
        if verb is not None:
            self.counters['decisions_by_actor'][actor] += 1
            self.counters['actions'][verb] += 1
        if receipt:
            if receipt['accepted']:
                self.counters['accepted'][verb] += 1
            else:
                self.counters['rejected'][receipt['reason']] += 1
        for change in row.get('observed_goal_changes', ()):
            if change['after'] > change['before']:
                self.counters['positive_goal_changes'][change['objective']] += 1
                self.counters['actors_with_goal_progress'][actor] += 1
        for change in row.get('affair_changes', ()):
            after, before = change['after'], change.get('before')
            if before is None or before['state'] != after['state']:
                self.counters['affair_transitions'][after['kind'] + '.' + after['state']] += 1

    def record_events(self, events):
        for event in events:
            self.event_count += 1
            self.counters['events'][event['kind']] += 1
            self.recent_events.append({key: event[key] for key in
                                       ('kind', 'sequence', 'at', 'actor', 'command_id') if key in event})

    def dump(self):
        return dict(decisions=self.decisions, event_count=self.event_count,
                    decision_chain=self.decision_chain.hex(),
                    recent_decisions=list(self.recent_decisions), recent_events=list(self.recent_events),
                    **{key: dict(counter) for key, counter in self.counters.items()})


def print_progress(summary, checkpoint, stop):
    totals = summary['progress']
    print(encode(dict(stop=stop, simulated_seconds=summary['now'] - summary['start'],
                      horizon_seconds=summary['config']['seconds'], full_horizon=summary['full_horizon'],
                      decisions=totals['decisions'], actors=len(totals['decisions_by_actor']),
                      accepted=sum(totals['accepted'].values()), events=totals['event_count'],
                      checkpoint_bytes=checkpoint.stat().st_size)), flush=True)


def run(args, checkpoint):
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'
    import torch
    from .. import cultivation_runtime_v64_expansion as driver_module
    from .evaluate_interactions_v62 import fixture

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model_paths = {name: getattr(args, name) for name in MODELS}
    extra = {name: getattr(args, name) for name in EXTENSIONS if getattr(args, name) is not None}
    if args.estate_weights is not None:
        from .. import cultivation_runtime_v64_estate as driver_module
    elif args.dispute_weights is not None:
        from .. import cultivation_runtime_v64_dispute as driver_module
    elif args.market_weights is not None:
        from .. import cultivation_runtime_v64_market as driver_module
    elif args.cash_weights is not None:
        from .. import cultivation_runtime_v64_cash as driver_module
    scorer = driver_module.load(model_paths.pop('model'), **model_paths, **extra)
    driver = driver_module.binding()
    config = dict(population=POPULATION, seed=args.seed, variant=args.variant, seconds=args.seconds,
                  model=scorer.identity, source=scorer.source, driver=driver['sha256'],
                  fixture=sha256(Path(sys.modules[fixture.__module__].__file__).read_bytes()).hexdigest(),
                  torch=torch.__version__)
    if args.resume:
        summary, saved = read_checkpoint(checkpoint)
        if summary['schema'] != SCHEMA or summary['config'] != config:
            raise ValueError('checkpoint run configuration, model or driver differs')
        start, initial_events = summary['start'], summary['initial_events']
        runtime = driver_module.MindRuntime.restore(saved, scorer)
        del saved
        progress = Progress(summary['progress'])
    else:
        world = fixture(driver_module.SocialWorld, POPULATION, args.seed, args.variant)
        runtime = driver_module.MindRuntime(world, scorer, player=None)
        start, initial_events = world.state['now'], len(world.state['events'])
        progress = Progress()
    world = runtime.world
    end = start + args.seconds
    cursor = initial_events + progress.event_count
    if (len(runtime.minds) != POPULATION or runtime.player is not None
            or cursor != len(world.state['events']) or not start <= world.state['now'] <= end
            or args.resume and (summary['now'] != world.state['now']
                                or summary['full_horizon'] != (world.state['now'] == end))):
        raise ValueError('checkpoint world and progress disagree')

    def commit():
        snapshot = runtime.checkpoint()
        if snapshot['execution_driver'] != driver:
            raise ValueError('execution driver changed during evaluation')
        now = world.state['now']
        summary = dict(schema=SCHEMA, config=config, start=start, now=now,
                       full_horizon=now == end, initial_events=initial_events,
                       progress=progress.dump())
        publish(checkpoint, summary, snapshot, budget=args.disk_mib * MIB,
                reserve=args.reserve_mib * MIB)
        return summary

    if not args.resume:
        summary = commit()
    print_progress(summary, checkpoint, 'resumed' if args.resume else 'started')

    initial_decisions = progress.decisions
    deadline = monotonic() + args.max_wall_seconds if args.max_wall_seconds else float('inf')
    while world.state['now'] < end:
        at = world.state['now']
        turns = args.checkpoint_every
        if args.max_decisions is not None:
            turns = min(turns, args.max_decisions - (progress.decisions - initial_decisions))
        if turns <= 0 or monotonic() >= deadline:
            break
        free = disk_usage(checkpoint.parent).free
        if min(free - args.reserve_mib * MIB,
               args.disk_mib * MIB - checkpoint.stat().st_size) <= 0:
            raise StorageLimit('no space for a replacement checkpoint')
        with_rows = runtime.iter_run(turns, end - at)
        try:
            for row in with_rows:
                progress.record(row)
                if monotonic() >= deadline:
                    break
        finally:
            with_rows.close()
        if not runtime.last_run['decisions'] and world.state['now'] == at:
            raise RuntimeError('native scheduler made no progress')
        events = world.state['events']
        progress.record_events(events[cursor:])
        cursor = len(events)
        summary = commit()
        print_progress(summary, checkpoint, 'checkpoint')
    print_progress(summary, checkpoint, 'horizon' if summary['full_horizon'] else 'paused')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--resume', action='store_true')
    mode.add_argument('--status', action='store_true', help='read committed summary without loading models')
    parser.add_argument('--seed', type=int, default=207600)
    parser.add_argument('--variant', choices=('market', 'herb_valley', 'workshops'), default='market')
    parser.add_argument('--seconds', type=int, default=21600, help='fixed simulated horizon from world start')
    parser.add_argument('--checkpoint-every', type=int, default=50, metavar='DECISIONS')
    parser.add_argument('--max-decisions', type=int, help='pause this invocation after committing this many decisions')
    parser.add_argument('--max-wall-seconds', type=int, help='soft pause after this many working seconds')
    parser.add_argument('--disk-mib', type=int, default=512, help='cap including the replacement checkpoint')
    parser.add_argument('--reserve-mib', type=int, default=512, help='leave this much free on the output volume')
    for name, path in MODELS.items():
        parser.add_argument('--' + name.replace('_', '-'), type=Path, default=path)
    for name in EXTENSIONS:
        parser.add_argument('--' + name.replace('_', '-'), type=Path)
    args = parser.parse_args(argv)
    checkpoint = args.output / CHECKPOINT
    try:
        if args.status:
            print(json.dumps(read_checkpoint(checkpoint, summary_only=True), indent=2))
            return 0
        if (args.seed < 0 or not 1 <= args.seconds <= 365 * 86400
                or not 1 <= args.checkpoint_every <= 1000 or args.disk_mib < 1 or args.reserve_mib < 0
                or any(value is not None and value < 1 for value in
                       (args.max_decisions, args.max_wall_seconds))):
            parser.error('invalid horizon, checkpoint interval, disk limits or pause limits')
        if args.resume:
            if not checkpoint.is_file():
                raise ValueError('no committed checkpoint to resume')
        else:
            args.output.mkdir(parents=True)
        with writer_lock(args.output / 'run.lock'):
            return run(args, checkpoint)
    except KeyboardInterrupt:
        print('Interrupted. Resume from the last committed checkpoint if present.', file=sys.stderr)
        return 130
    except (StorageLimit, OSError, ValueError, RuntimeError) as error:
        print(f'{error}. Committed checkpoint: {checkpoint if checkpoint.is_file() else "none"}',
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
