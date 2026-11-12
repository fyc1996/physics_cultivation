from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from npc_training.world_events import validate_authority_event
from npc_training.world_runtime import ScheduledExecutionError, WorldRuntime, demo_world
from npc_training.world_schedule import EventQueue
from npc_training.world_semantics import MAX_SECOND
import test_world_runtime as helpers


class WorldHardeningTest(unittest.TestCase):
    def world(self, life=8):
        return helpers.WorldRuntimeTest().world(life)

    def command(self, world, ref, **kwargs):
        return helpers.WorldRuntimeTest().command(world, ref, **kwargs)

    @staticmethod
    def transfer(quantity=1, owner="a", recipient="b"):
        return dict(operation="transfer", resource_ref=f"wallet.{owner}", owner_ref=owner,
                    recipient_ref=recipient, quantity=quantity)

    def test_a01_actor_schema_boundary_and_extensions(self):
        fields = dict(actor_ref="a", site_ref="west", age_s=0, remaining_lifespan_s=1,
                      extensions={"realm": "initial", "cultivation": 0, "injuries": ["minor"]})
        for bad in ({"actor_ref": " "}, {"age_s": True}, {"age_s": -1}, {"age_s": MAX_SECOND},
                    {"remaining_lifespan_s": 1.0}, {"remaining_lifespan_s": -1},
                    {"site_ref": "missing"}, {"alive": False}, {"lifespan_end_s": 2},
                    {"extensions": {"injuries": ["same", "same"]}}, {"extensions": {"death_cause": "wrong"}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                WorldRuntime(actors=[dict(fields, **bad)], sites=["west"], resources=[])
        dead = dict(fields, alive=False, remaining_lifespan_s=0, age_s=MAX_SECOND, lifespan_end_s=0)
        world = WorldRuntime(actors=[dead], sites=["west"], resources=[])
        self.assertFalse(world.observe("a")["actor"]["alive"])
        self.assertEqual(world.submit("a", self.command(world, "dead"))["reason"], "actor_not_alive")
        world = WorldRuntime(actors=[fields], sites=["west"], resources=[])
        world.advance(1)
        self.assertEqual(world.observe("a")["actor"]["extensions"]["death_cause"], "lifespan_expired")
        for name in ("p1_actor_state.schema.json", "p1_authority_event.schema.json"):
            self.assertEqual(json.loads((Path("contracts") / name).read_bytes())["type"], "object")

    def test_a02_global_integrity_rejects_invalid_cross_references_and_orphans(self):
        world = self.world()
        world.submit("a", self.command(world, "run"))
        good = world.snapshot()
        def mutate(candidate, case):
            if case == "missing-job":
                candidate["scheduled_events"].pop()
            elif case == "wrong-due":
                candidate["scheduled_events"][-1]["at_s"] += 1
            elif case == "wrong-slot":
                candidate["world"]["person_reservations"][0]["actor_ref"] = "missing"
            elif case == "bad-owner":
                candidate["world"]["resources"][0]["owner_ref"] = "missing"
            elif case == "dead-busy":
                candidate["actors"]["a"].update(alive=False, lifespan_end_s=0, remaining_lifespan_s=0)
            elif case == "orphan-work":
                candidate["activity_work"]["extra"] = {}
            elif case == "wrong-site":
                candidate["actors"]["a"]["site_ref"] = "missing"
            else:
                candidate["world"]["activities"][0]["actual_start_s"] = 1
        for case in ("missing-job", "wrong-due", "wrong-slot", "bad-owner", "dead-busy",
                     "orphan-work", "wrong-site", "future-start"):
            changed = deepcopy(good)
            mutate(changed, case)
            with self.subTest(case=case), self.assertRaises(ValueError):
                world.validate_integrity(changed)
        self.assertEqual(world.snapshot(), good)

    def test_a03_registry_duplicate_cancel_and_death_invalidation(self):
        queue = EventQueue()
        with self.assertRaisesRegex(ValueError, "unknown"):
            queue.schedule("unknown", "unregistered_kind", 0, {})
        self.assertEqual(queue.records(), [])
        world = self.world(life=2)
        ref = world.schedule_resource_change(1, "cancel-me", [self.transfer()])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            world.schedule_resource_change(1, "cancel-me", [self.transfer()])
        world.cancel_scheduled_event(ref)
        world.submit("a", self.command(world, "dies", terms={"activity_s":4}))
        world.advance(4)
        status = {row["job_id"]: row["status"] for row in world.snapshot()["scheduled_events"]}
        self.assertEqual(status[ref], "canceled")
        self.assertEqual(status["complete:activity.1"], "invalidated")
        self.assertEqual(world.audit_events(kind="resource_changed"), [])

    def test_a03_dispatch_failure_rolls_back_all_work_at_that_tick(self):
        world = self.world()
        world.submit("a", self.command(world, "first"))
        world.submit("b", self.command(world, "second", actor="b"))
        before = world.snapshot()
        publish = world._publish
        def failing(kind, data, **kwargs):
            result = publish(kind, data, **kwargs)
            if kind == "activity_ended" and kwargs["actors"] == ["b"]:
                raise OSError("simulated event output fault")
            return result
        with patch.object(world, "_publish", side_effect=failing):
            with self.assertRaisesRegex(ScheduledExecutionError, "complete:activity.2"):
                world.advance(3)
        after = world.snapshot()
        self.assertEqual(after["world"], before["world"])
        self.assertEqual(after["actors"], before["actors"])
        self.assertEqual(len(world.events_after()), 2)
        self.assertEqual(after["scheduled_events"][-1]["status"], "failed")
        with self.assertRaises(ScheduledExecutionError):
            world.advance(4)
        world.retry_scheduled_event("complete:activity.2")
        world.advance(3)
        self.assertEqual([event["actor_refs"] for event in world.audit_events(kind="activity_ended")], [["a"], ["b"]])

    def test_a04_event_schemas_and_invalid_authority_payload(self):
        world = self.world()
        world.change_resources("move", [self.transfer()])
        event = world.audit_events(resource_ref="wallet.a")[0]
        identity = {field: event[field] for field in ("event_ref", "sequence", "at_s")}
        def check(record):
            return validate_authority_event(world._domain, record, identity=identity, sites=world._sites,
                   actors=world._registered_actors, owners=world._registered_owners)
        self.assertEqual(check(event), event)
        for case in ("missing_source", "fake_actor", "fake_account", "fake_snapshot", "unknown_event"):
            bad = deepcopy(event)
            if case == "missing_source":
                del bad["source"]
            elif case == "fake_actor":
                bad["actor_refs"] = ["none"]
            elif case == "fake_account":
                bad["data"]["postings"][0]["account_ref"] = "wallet.a"
            elif case == "fake_snapshot":
                bad["data"]["after"]["wallet.a"]["quantity"] += 1
            else:
                bad["kind"] = "unknown"
            with self.subTest(case=case), self.assertRaises(ValueError):
                check(bad)
        self.assertEqual(world.events_after(), [event])

    def test_a04_activity_journal_carries_validated_record_and_booking(self):
        world = self.world()
        world.submit("a", self.command(world, "work"))
        world.advance(3)
        start, end = world.events_after()
        self.assertEqual(start["data"]["activity_state"]["phase"], "running")
        self.assertEqual(end["data"]["activity_state"]["phase"], "completed")
        self.assertEqual(end["data"]["person_reservation"]["released_at_s"], 3)
        tampered = deepcopy(end)
        tampered["data"]["person_reservation"]["actor_ref"] = "b"
        identity = {key: end[key] for key in ("event_ref", "sequence", "at_s")}
        with self.assertRaises(ValueError):
            validate_authority_event(world._domain, tampered, actors=world._registered_actors,
                                     owners=world._registered_owners, sites=world._sites, identity=identity)
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            return
        actor_schema, event_schema = (json.loads((Path("contracts") / name).read_bytes())
                                      for name in ("p1_actor_state.schema.json", "p1_authority_event.schema.json"))
        for schema in actor_schema, event_schema:
            Draft202012Validator.check_schema(schema)
        for actor in world.snapshot()["actors"].values():
            Draft202012Validator(actor_schema).validate(actor)
        for event in world.events_after():
            Draft202012Validator(event_schema).validate(event)

    def test_a05_resource_receipts_repeat_and_cache_domain_rejection(self):
        world = self.world()
        first = world.change_resources("move", [self.transfer(2)])
        self.assertEqual(world.change_resources("move", [self.transfer(2)]), first)
        with self.assertRaisesRegex(ValueError, "command_id_conflict"):
            world.change_resources("move", [self.transfer(1)])
        rejected = world.change_resources("too-large", [self.transfer(9)])
        self.assertEqual(rejected["decision"], "rejected")
        world.change_resources("return", [self.transfer(2, "b", "a")])
        self.assertEqual(world.change_resources("too-large", [self.transfer(9)]), rejected)
        self.assertEqual(world.change_resources("new-attempt", [self.transfer(9)])["decision"], "accepted")
        self.assertEqual(len(world.events_after()), 3)

    def test_a06_fault_after_journal_append_rolls_back_event_and_ledger(self):
        world = self.world()
        before = world.snapshot()
        append = world._append
        def broken(record):
            append(record)
            raise OSError("journal write failed")
        with patch.object(world, "_append", side_effect=broken):
            with self.assertRaisesRegex(OSError, "journal write"):
                world.change_resources("retry-after-fault", [self.transfer(3)])
        self.assertEqual(world.snapshot(), before)
        self.assertEqual(world.events_after(), [])
        result = world.change_resources("retry-after-fault", [self.transfer(3)])
        self.assertEqual(result["event_refs"], ["event.1"])
        self.assertEqual(world.resource_totals()["spirit_stones"], 11)

    def test_a06_fault_after_ledger_publication_restores_prior_root(self):
        world = self.world()
        before = world.snapshot()
        publish = world._ledger.publish
        def broken(checkpoint):
            publish(checkpoint)
            raise OSError("ledger publication failed")
        with patch.object(world._ledger, "publish", side_effect=broken):
            with self.assertRaisesRegex(OSError, "ledger publication"):
                world.change_resources("retry", [self.transfer(4)])
        self.assertEqual(world.snapshot(), before)
        self.assertEqual(world.events_after(), [])
        self.assertEqual(world.change_resources("retry", [self.transfer(4)])["event_refs"], ["event.1"])

    def test_a07_b04_same_second_completion_death_and_resource_order(self):
        world = self.world(life=3)
        for actor in ("a", "b"):
            world.submit(actor, self.command(world, f"work.{actor}", actor=actor))
        world.schedule_resource_change(3, "end-of-tick", [self.transfer()])
        before = world.snapshot()
        world.advance(0)
        self.assertEqual(world.snapshot(), before)
        world.advance(3)
        events = world.audit_events(start_s=3, end_s=3)
        self.assertEqual([event["kind"] for event in events],
                         ["activity_ended", "activity_ended", "lifespan_expired", "resource_changed"])
        self.assertEqual([event["sequence"] for event in events], [3, 4, 5, 6])
        self.assertEqual([event["actor_refs"] for event in events[:3]], [["a"], ["b"], ["a"]])

    def test_a08_concurrent_contention_and_activity_cancellation(self):
        world = self.world()
        world.submit("a", self.command(world, "long", terms={"activity_s": 20}))
        world.submit("b", self.command(world, "other", actor="b"))
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda i: world.change_resources(f"race.{i}", [self.transfer(2)]), range(16)))
        self.assertEqual(sum(row["decision"] == "accepted" for row in receipts), 5)
        self.assertEqual(world.resource_totals()["spirit_stones"], 11)
        self.assertEqual(len(world.audit_events(kind="resource_changed")), 5)
        world.advance(1)
        world.cancel_activity("a", "activity.1", "cancel")
        world.advance(8)
        rows = world.snapshot()["world"]["activities"]
        self.assertEqual([(row["phase"], row["actual_end_s"]) for row in rows], [("canceled", 1), ("completed", 3)])
        self.assertEqual([event["sequence"] for event in world.events_after()], list(range(1, 11)))

    def test_a08_unique_npcs_compete_for_one_funds_source(self):
        actors = [dict(actor_ref=f"npc.{i}", site_ref="center", age_s=1, remaining_lifespan_s=50)
                  for i in range(13)]
        resources = [dict(resource_ref=f"wallet.{actor['actor_ref']}", owner_ref=actor["actor_ref"],
                          kind="spirit_stones", quantity=10 if i == 0 else 0, site_ref=None)
                     for i, actor in enumerate(actors)]
        world = WorldRuntime(actors=actors, sites=["center"], resources=resources)
        def request(i):
            ref = f"npc.{i}"
            return world.change_resources(f"from-pool:{ref}", [self.transfer(2, "npc.0", ref)])
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(request, range(1, 13)))
        self.assertEqual(sum(row["decision"] == "accepted" for row in receipts), 5)
        stocks = world.snapshot()["world"]["resources"]
        self.assertEqual(sum(row["quantity"] > 0 for row in stocks), 5)
        self.assertEqual(sum(row["quantity"] for row in stocks), 10)
        self.assertEqual(world.observe("npc.0")["resources"][0]["quantity"], 0)

    def test_b01_generation_consumption_processing_and_destruction(self):
        world = self.world()
        def lot(ref, count):
            return dict(resource_ref=ref, owner_ref="a", kind="cultivation_material", site_ref="west", quantity=count)
        def charge(ref, count):
            return dict(resource_ref=ref, owner_ref="a", quantity=count)
        operations = [dict(lot("new", 4), operation="generate"), dict(charge("lot", 2), operation="consume"),
                      dict(operation="process", inputs=[charge("new", 3)], outputs=[lot("product", 1)]),
                      dict(charge("product", 1), operation="destroy")]
        result = world.change_resources("process-all", operations)
        self.assertEqual(result["decision"], "accepted")
        self.assertEqual(world.resource_totals()["cultivation_material"], 9)
        event = world.events_after()[0]
        self.assertEqual(event["data"]["supply_delta"], {"cultivation_material": -1})
        self.assertIsNone(event["data"]["after"]["product"])
        self.assertEqual(world.change_resources("cannot-reuse", [dict(lot("product", 1), operation="generate")])
                         ["decision"], "rejected")

    def test_b05_b07_sparse_long_clock_bulk_queue_and_split_repeat(self):
        direct, split = self.world(), self.world()
        jump = 10**9
        for world in (direct, split):
            for index in range(1000):
                operation = self.transfer() if index % 2 == 0 else self.transfer(owner="b", recipient="a")
                world.schedule_resource_change(jump, f"bulk.{index}", [operation])
        split.advance(8)
        split.advance(40)
        split.advance(jump - 1)
        split.advance(jump)
        direct.advance(jump)
        self.assertEqual(direct.snapshot(), split.snapshot())
        self.assertEqual(direct.events_after(), split.events_after())
        self.assertEqual(len(direct.audit_events(kind="resource_changed", start_s=jump, end_s=jump)), 1000)
        final = MAX_SECOND - len(direct.events_after())
        direct.advance(final)
        with self.assertRaises(ValueError):
            direct.advance(final + 1)

    def test_b06_b08_twenty_actual_contributors_and_audit_filters(self):
        report = demo_world(17, 20)
        self.assertEqual(report, demo_world(17, 20))
        events = report["events"]
        starters = [event for event in events if event["kind"] == "activity_started"]
        completed = [event for event in events if event["kind"] == "activity_ended"]
        stocks = [event for event in events if event["kind"] == "resource_changed"][0]
        self.assertEqual(len(starters), 20)
        self.assertEqual(len(completed), 20)
        self.assertEqual(len(stocks["actor_refs"]), 20)
        self.assertEqual({row["kind"] for row in report["snapshot"]["world"]["activities"]},
                         {"practice", "travel", "research"})
        world = self.world()
        world.change_resources("audited", [self.transfer()])
        world.advance(2)
        self.assertEqual(len(world.audit_events(actor_ref="b", resource_ref="wallet.a", kind="resource_changed",
                                               start_s=0, end_s=0)), 1)
        self.assertEqual(world.audit_events(actor_ref="sect"), [])
        self.assertEqual(world.audit_events(start_s=1), [])
