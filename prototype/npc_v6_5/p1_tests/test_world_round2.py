"""Minimal reproductions for P1-01 R01 through R05."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from npc_training.world_events import validate_authority_event
from npc_training.world_runtime import ScheduledExecutionError
from npc_training.world_schedule import EVENT_TYPES
import test_world_hardening as helpers


class WorldRoundTwoTest(unittest.TestCase):
    def setUp(self):
        self.fixture = helpers.WorldHardeningTest()
        self.world = self.fixture.world()
        self.transfer = self.fixture.transfer()

    def schedule(self, ref, at_s=3, operations=None):
        return self.world.schedule_resource_change(at_s, ref, operations or [self.transfer])

    def test_r01_reservation_cannot_execute_early_or_change_payload(self):
        job = self.schedule("reserved")
        before = self.world.snapshot()
        with self.assertRaisesRegex(ValueError, "resource_command_reserved"):
            self.world.change_resources("reserved", [self.transfer])
        changed = [dict(self.transfer, quantity=2)]
        with self.assertRaisesRegex(ValueError, "command_id_conflict"):
            self.schedule("reserved", operations=changed)
        with self.assertRaisesRegex(ValueError, "command_id_conflict"):
            self.world.change_resources("reserved", changed)
        self.assertEqual(self.world.snapshot(), before)
        self.assertEqual(self.world.resource_command("reserved")["planned_at_s"], 3)
        self.world.advance(2)
        self.assertEqual(self.world.events_after(), [])
        self.world.advance(3)
        record = self.world.resource_command("reserved")
        self.assertEqual((record["status"], record["receipt"]["at_s"]), ("succeeded", 3))
        self.assertEqual(self.world.events_after()[0]["source"], {"kind":"scheduled", "ref":job})
        self.assertEqual(self.world.change_resources("reserved", [self.transfer]), record["receipt"])

    def test_r01_already_processed_cannot_reschedule_and_canceled_id_stays_reserved(self):
        self.world.change_resources("direct", [self.transfer])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.schedule("direct")
        job = self.schedule("cancel")
        self.world.cancel_scheduled_event(job)
        self.assertEqual(self.world.resource_command("cancel")["status"], "canceled")
        with self.assertRaisesRegex(ValueError, "resource_command_canceled"):
            self.world.change_resources("cancel", [self.transfer])
        self.world.advance(3)
        self.assertEqual(len(self.world.events_after()), 1)

    def test_r01_scheduled_domain_rejection_keeps_its_actual_due_time(self):
        operations = [dict(self.transfer, quantity=999)]
        job = self.schedule("shortage", operations=operations)
        self.world.advance(3)
        command = self.world.resource_command("shortage")
        self.assertEqual((command["status"], command["receipt"]["at_s"]), ("rejected", 3))
        self.assertEqual(command["receipt"]["event_refs"], [])
        snapshot = self.world.snapshot()
        record = next(row for row in snapshot["scheduled_events"] if row["job_id"] == job)
        self.assertEqual(record["result"], command["receipt"])
        record["result"]["at_s"] = 2
        with self.assertRaisesRegex(ValueError, "actual due time"):
            self.world.validate_integrity(snapshot)

    def test_r02_settled_retry_and_conflict_never_invoke_other_failed_scheduler(self):
        before = self.world.change_resources("processed", [self.transfer])
        failed_job = self.schedule("unrelated", at_s=1)
        with patch.object(self.world, "_publish", side_effect=OSError("unrelated planning fault")):
            with self.assertRaises(ScheduledExecutionError):
                self.world.advance(1)
        self.assertEqual(self.world.resource_command("unrelated")["status"], "failed")
        with self.assertRaisesRegex(ValueError, "resource_command_failed"):
            self.world.change_resources("unrelated", [self.transfer])
        original = self.world.snapshot()
        cursor = self.world.time_status()
        with patch.object(self.world, "advance", side_effect=AssertionError("must not dispatch")) as dispatch:
            self.assertEqual(self.world.change_resources("processed", [self.transfer]), before)
            with self.assertRaisesRegex(ValueError, "command_id_conflict"):
                self.world.change_resources("processed", [dict(self.transfer, quantity=2)])
            dispatch.assert_not_called()
        self.assertEqual(self.world.snapshot(), original)
        self.assertEqual(self.world.time_status(), cursor)
        self.world.retry_scheduled_event(failed_job)
        self.world.advance(1)
        self.assertEqual(self.world.resource_command("unrelated")["receipt"]["at_s"], 1)

    def _activity(self, actor, seconds):
        action = self.fixture.command(self.world, f"work:{actor}", actor=actor, terms={"activity_s":seconds})
        self.world.submit(actor, action)

    def test_r03_terminal_matrix_requires_exact_activity_job_states(self):
        for activity in ("completed", "canceled", "failed"):
            with self.subTest(activity=activity):
                self.world = self.fixture.world(life=2 if activity == "failed" else 8)
                self._activity("a", 3)
                if activity == "canceled":
                    self.world.cancel_activity("a", "activity.1", "cancel")
                self.world.advance(3)
                good = self.world.snapshot()
                self.world.validate_integrity(good, events=self.world.events_after())
                bad = deepcopy(good)
                job = next(job for job in bad["scheduled_events"] if job["kind"] == "activity_complete")
                job.update(status="invalidated" if activity == "completed" else "executed",
                           result=None if activity == "completed" else "event.2")
                with self.assertRaisesRegex(ValueError, "terminal states"):
                    self.world.validate_integrity(bad)

    def test_r03_history_rejects_wrong_object_event_type_time_and_orphan_jobs(self):
        self._activity("a", 3)
        self._activity("b", 3)
        self.world.advance(3)
        clean = self.world.snapshot()
        history = self.world.events_after()
        for wrong in ("event.1", "event.4", "event.99"):
            bad = deepcopy(clean)
            job = next(row for row in bad["scheduled_events"] if row["job_id"]=="complete:activity.1")
            job["result"] = wrong
            self.world.validate_integrity(bad)
            with self.assertRaisesRegex(ValueError, "authoritative result"):
                self.world.validate_integrity(bad, events=history)
        wrong_time = deepcopy(history)
        wrong_time[2].update(at_s=2)
        with self.assertRaises(ValueError):
            self.world.validate_integrity(clean, events=wrong_time)
        orphan = deepcopy(clean)
        job = next(row for row in orphan["scheduled_events"] if row["job_id"]=="complete:activity.1")
        job["params"]["activity_ref"]="missing"
        with self.assertRaisesRegex(ValueError, "orphan"):
            self.world.validate_integrity(orphan)

    @staticmethod
    def split():
        return dict(operation="transfer", resource_ref="lot", owner_ref="a", recipient_ref="b",
                    quantity=3, new_lot_ref="transient")

    @staticmethod
    def material(ref, qty, owner="b"):
        return dict(resource_ref=ref, owner_ref=owner, kind="cultivation_material", site_ref="west", quantity=qty)

    def test_r04_split_then_destroy_and_ordered_forgery_rejected(self):
        destroy = dict(operation="destroy", resource_ref="transient", owner_ref="b", quantity=3)
        accepted = self.world.change_resources("transient", [self.split(), destroy])
        self.assertEqual(accepted["decision"], "accepted")
        event = self.world.events_after()[0]
        self.assertIsNone(event["data"]["before"]["transient"])
        self.assertIsNone(event["data"]["after"]["transient"])
        self.assertEqual(event["data"]["supply_delta"], {"cultivation_material": -3})
        validate = lambda data: validate_authority_event(self.world._domain, dict(event, data=data),
            actors=self.world._registered_actors, owners=self.world._registered_owners, sites=self.world._sites,
            identity={key:event[key] for key in ("sequence","event_ref","at_s")})
        for mutation in ("postings", "operations"):
            forged = deepcopy(event["data"])
            forged[mutation].reverse()
            with self.assertRaisesRegex(ValueError, "ordered stock"):
                validate(forged)
        forged = deepcopy(event["data"])
        forged["operations"][1]["resource_ref"] = "never-created"
        with self.assertRaisesRegex(ValueError, "ordered stock"):
            validate(forged)

    def test_r04_generate_transfer_process_and_consume_in_one_batch(self):
        generate = dict(self.material("new", 4, "a"), operation="generate")
        transfer = dict(operation="transfer", resource_ref="new", owner_ref="a", recipient_ref="b", quantity=4)
        process = dict(operation="process", inputs=[dict(resource_ref="new", owner_ref="b", quantity=4)],
                       outputs=[self.material("processed", 2)])
        consume = dict(operation="consume", resource_ref="processed", owner_ref="b", quantity=2)
        self.assertEqual(self.world.change_resources("all", [generate, transfer, process, consume])["decision"],
                         "accepted")
        self.assertEqual(self.world.resource_totals()["cultivation_material"], 10)
        self.assertEqual(self.world.events_after()[0]["data"]["operations"], [generate, transfer, process, consume])

    def test_r04_invalid_intermediate_stock_rolls_back_whole_batch(self):
        before = self.world.snapshot()
        overdraft = dict(operation="consume", resource_ref="transient", owner_ref="b", quantity=4)
        result = self.world.change_resources("overdraft", [self.split(), overdraft])
        self.assertEqual((result["decision"], result["event_refs"]), ("rejected", []))
        self.assertEqual(self.world.snapshot(), before)
        self.assertEqual(self.world.events_after(), [])
        self.assertEqual(self.world.change_resources("overdraft", [self.split(), overdraft]), result)

    def test_r05_external_command_closes_same_second_after_due_work(self):
        self.schedule("first", at_s=0)
        stale = self.fixture.command(self.world, "observed-before-resources")
        self.assertEqual(self.world.submit("a", stale)["reason"], "stale_or_unbound_observation")
        self._activity("a", 3)
        self.assertEqual([e["kind"] for e in self.world.events_after()], ["resource_changed", "activity_started"])
        self.assertEqual(self.world.time_status()["scheduler_drained_through_s"], 0)
        before = self.world.snapshot()
        with self.assertRaisesRegex(ValueError, "phase is already closed"):
            self.schedule("too-late", at_s=0)
        self.assertEqual(self.world.snapshot(), before)
        self.assertIsNone(self.world.resource_command("too-late"))
        self.schedule("next", at_s=1)

    def test_r05_failed_tick_remains_closed_and_retry_keeps_job_order(self):
        first = self.schedule("first")
        failed = self.schedule("second")
        third = self.schedule("third")
        publish = self.world._publish
        def inject(kind, data, **kwargs):
            if kwargs["source_ref"] == failed:
                raise OSError("test failure")
            return publish(kind, data, **kwargs)
        with patch.object(self.world, "_publish", side_effect=inject):
            with self.assertRaises(ScheduledExecutionError):
                self.world.advance(3)
        self.assertEqual(self.world.events_after(), [])
        phase = self.world.time_status()
        self.assertEqual((phase["registration_closed_through_s"], phase["scheduler_drained_through_s"]), (3, None))
        self.assertEqual(self.world.resource_command("first")["status"], "reserved")
        with self.assertRaisesRegex(ValueError, "phase is already closed"):
            self.schedule("would-overtake")
        self.world.retry_scheduled_event(failed)
        self.world.advance(3)
        self.assertEqual([event["source"]["ref"] for event in self.world.events_after()], [first, failed, third])
        contract = json.loads(Path("contracts/p1_tick_order.json").read_bytes())
        self.assertEqual(contract["scheduled_phases"], {kind: spec.priority for kind, spec in EVENT_TYPES.items()})

    def test_r05_history_rejects_same_priority_inversion_even_with_matching_refs(self):
        self.schedule("earlier")
        self.schedule("later")
        self.world.advance(3)
        forged = list(reversed(self.world.events_after()))
        updated = self.world.snapshot()
        for seq, event in enumerate(forged, 1):
            event.update(event_ref=f"event.{seq}", sequence=seq)
            job = next(job for job in updated["scheduled_events"] if job["job_id"] == event["source"]["ref"])
            job["result"]["event_refs"] = [event["event_ref"]]
        with self.assertRaisesRegex(ValueError, "same-second phase order"):
            self.world.validate_integrity(updated, events=forged)
