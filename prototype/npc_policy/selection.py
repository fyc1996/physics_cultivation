"""Versioned score decoding; personal counter streams never consume World RNG.

The address (actor, K version, request time) is persisted by the existing
personal snapshot. Recomputing the same request repeats its draw, even after
an unexecuted batch is discarded. IDs address streams; they encode no preference.
"""
import hashlib
import json

import numpy as np

MODES = ('argmax-v1', 'exact-tie-v1')
SCHEMA = 'npc-score-selection/0.1'


def validate_settings(mode, seed):
    if mode not in MODES: raise ValueError('unknown selection_mode')
    if type(seed) is not int or not 0 <= seed < 2**63: raise ValueError('invalid policy_seed')


def select(scores, actor, k_version, at, *, mode='argmax-v1', seed=0):
    validate_settings(mode, seed)
    for value, minimum in ((actor, 0), (k_version, 1), (at, 0)):
        if type(value) is not int or not minimum <= value < 2**63:
            raise ValueError('invalid personal selection address')
    values = np.asarray(scores, dtype=np.float32)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError('invalid selection scores')
    tied = np.flatnonzero(values == values.max())
    address = [seed, actor, k_version, at]
    rank = 0; rejected = 0
    if mode == 'exact-tie-v1' and len(tied) > 1:
        # Rejection eliminates modulo bias; the retry counter is local to this
        # address, not mutable backend state. Domain separation fixes the codec.
        ceiling = 2**256 - (2**256 % len(tied))
        while True:
            payload = json.dumps([SCHEMA, *address, rejected], separators=(',', ':')).encode('ascii')
            value = int.from_bytes(hashlib.sha256(payload).digest(), 'big')
            if value < ceiling:
                rank = value % len(tied); break
            rejected += 1
    picked = int(tied[rank])
    return picked, dict(schema=SCHEMA, selection_mode=mode, policy_seed=seed,
                        rng='sha256-personal-k-counter/1' if mode == 'exact-tie-v1' else None,
                        address=address[1:], rejection_count=rejected,
                        tie_count=len(tied), chosen_rank=int(rank),
                        probability=1. / len(tied) if mode == 'exact-tie-v1' else 1.)
