"""Stable, typed simulated-time event queue."""

from copy import deepcopy
from dataclasses import dataclass
from heapq import heappop, heappush
from types import MappingProxyType

from .versioning import digest_json
from .world_ledger import reference, whole


@dataclass(frozen=True)
class EventType:
    priority: int
    handler: str
    parameters: frozenset


TICK_ORDER_VERSION = "npc-p1-tick-order/3"


EVENT_TYPES = MappingProxyType({
    "activity_complete": EventType(0, "_scheduled_activity", frozenset({"activity_ref"})),
    "lifespan_expired": EventType(1, "_scheduled_lifespan", frozenset({"actor_ref"})),
    "resource_change": EventType(2, "_scheduled_resources", frozenset({"command_id", "operations"})),
    "transaction_deadline": EventType(1, "_scheduled_transaction_deadline", frozenset({"transaction_ref"})),
    "remedy_deadline": EventType(1, "_scheduled_remedy_deadline", frozenset({"transaction_ref", "proposal_version"})),
    "transaction_completion": EventType(0, "_scheduled_transaction_completion", frozenset({"transaction_ref"})),
})
LIVE = {"pending", "failed"}
TERMINAL = {"executed", "canceled", "invalidated"}


def validate_parameters(kind, params):
    if not isinstance(kind, str) or kind not in EVENT_TYPES:
        raise ValueError("unknown scheduled event type")
    if not isinstance(params, dict) or params.keys() != EVENT_TYPES[kind].parameters:
        raise ValueError("invalid scheduled event parameters")
    if any(not reference(value) for key, value in params.items() if key not in {"operations", "proposal_version"}):
        raise ValueError("scheduled event requires nonempty references")
    if kind == "remedy_deadline":
        whole(params["proposal_version"], minimum=1)
    if kind == "resource_change":
        operations = params["operations"]
        if not isinstance(operations, list) or not operations or not all(isinstance(row, dict) for row in operations):
            raise ValueError("scheduled resource event requires operations")
        digest_json(operations)


class EventQueue:
    def __init__(self):
        self._heap = []
        self._records = {}
        self._next = 0

    def _push(self, record):
        heappush(self._heap, (record["at_s"], record["priority"], record["order"], record["job_id"]))

    def schedule(self, job_id, kind, at_s, params):
        validate_parameters(kind, params)
        whole(at_s)
        if not reference(job_id) or job_id in self._records:
            raise ValueError("invalid or duplicate scheduled event reference")
        self._next += 1
        record = dict(job_id=job_id, kind=kind, at_s=at_s, priority=EVENT_TYPES[kind].priority,
                      order=self._next, params=deepcopy(params), status="pending", result=None, error=None)
        self._records[job_id] = record
        self._push(record)

    def next_record(self):
        while self._heap:
            job = self._records[self._heap[0][-1]]
            if job["status"] in LIVE:
                return job
            heappop(self._heap)
        return None

    def finish(self, ref, result):
        job = self._records[ref]
        if job["status"] != "pending":
            raise ValueError("only pending jobs can execute")
        job.update(status="executed", result=deepcopy(result))

    def close(self, ref, status):
        job = self._records.get(ref)
        if job is None or job["status"] not in LIVE or status not in {"canceled", "invalidated"}:
            raise ValueError("scheduled event is not available to cancel or invalidate")
        job.update(status=status, error=None)

    def fail(self, ref, error):
        self._records[ref].update(status="failed", error=str(error) or type(error).__name__)

    def retry(self, ref):
        job = self._records.get(ref)
        if job is None or job["status"] != "failed":
            raise ValueError("scheduled event is not failed")
        job.update(status="pending", error=None)

    def record(self, ref):
        return deepcopy(self._records.get(ref))

    def records(self):
        return deepcopy(list(self._records.values()))

    def validate_heap(self):
        actual = [item for item in self._heap if self._records.get(item[-1], {}).get("status") in LIVE]
        expected = [(job["at_s"], job["priority"], job["order"], job["job_id"])
                    for job in self._records.values() if job["status"] in LIVE]
        if sorted(actual) != sorted(expected) or any(self._heap[(i - 1) // 2] > item for i, item in
                                                    enumerate(self._heap) if i):
            raise ValueError("scheduled event queue and lifecycle records disagree")
