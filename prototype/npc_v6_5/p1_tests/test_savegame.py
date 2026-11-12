"""P1-06 continuation through the actual authority and decision entry points."""

import errno
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from npc_training.world_runtime import ScheduledExecutionError, WorldRuntime
from p1_tests.test_autonomy import fact, goal, scenario
from p1_tests.test_transactions import command, OFFER


def send(world, actor, template, terms, key):
    result = world.submit(actor, command(world, actor, template, terms, key))
    if result["decision"] != "accepted":
        raise AssertionError(result)
    return result


def continue_run(world, transaction_ref):
    world.advance(2)
    terms = dict(transaction_ref=transaction_ref, expected_version=1)
    send(world, "a", "transaction.start", terms, "start")
    request = command(world, "a", "trade.complete", terms, "finish")
    receipt = world.submit("a", request)
    world.advance(5)
    events = world.events_after()
    assert receipt["decision"] == "accepted"
    assert world.submit("a", request) == receipt
    assert world.events_after() == events
    scored = world.utility_step("a", "after-load", mode="A")
    return dict(snapshot=world.snapshot(), events=world.events_after(),
                minds={actor: world.observe_mind(actor) for actor in ("a", "b", "c")},
                audit=world.utility_log("a", "after-load"), receipt=receipt, scored=scored,
                random=[world.draw_random() for _ in range(3)])


class SaveGameTest(TestCase):
    def test_cross_process_trade_and_rule_decisions_match_uninterrupted_replay(self):
        world = scenario(goals=[goal("cultivation")])
        first = world.draw_random()
        self.assertNotEqual(first, WorldRuntime(actors=[], sites=["hall"], resources=[], seed=17).draw_random())
        world.publish_mind_notice(["a"], fact("future", "hall", "test_note", "private"), available_at_s=4)
        ref = send(world, "a", "trade.offer", dict(OFFER["trade"], counterparty_ref="b",
                   start_not_before_s=2, start_before_s=8, offer_valid_for_s=8), "offer")["transaction_ref"]
        accept = command(world, "b", "transaction.accept", dict(transaction_ref=ref, expected_version=1), "accept")
        accepted = world.submit("b", accept)
        self.assertEqual(accepted["decision"], "accepted")
        world.utility_step("c", "first-score")
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            restored = WorldRuntime.load_game(path)
            self.assertEqual(restored.submit("b", accept), accepted)
            self.assertEqual(restored.events_after(), world.events_after())
            self.assertEqual(restored.utility_log("c", "first-score"), world.utility_log("c", "first-score"))
            expected = continue_run(world, ref)
            argv = [sys.executable, "-B", "-X", "utf8", "-c",
                    "import json,sys; from p1_tests.test_savegame import continue_run, WorldRuntime; "
                    "print(json.dumps(continue_run(WorldRuntime.load_game(sys.argv[1]), sys.argv[2])))",
                    str(path), ref]
            completed = subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=30, check=True)
            self.assertEqual(json.loads(completed.stdout), json.loads(json.dumps(expected)))
            self.assertEqual(continue_run(restored, ref), expected)
            self.assertIn("future", {row["ref"] for row in restored.observe_mind("a")["beliefs"]})
            self.assertNotIn("future", {row["ref"] for row in restored.observe_mind("b")["beliefs"]})

    def test_failed_same_tick_scheduler_resumes_in_original_order(self):
        world = scenario()
        operations = [dict(operation="transfer", resource_ref="wallet.a", owner_ref="a",
                           recipient_ref="b", quantity=2)]
        for key in ("one", "two"):
            world.schedule_resource_change(3, key, operations)
        with patch.object(world, "_scheduled_resources", side_effect=ValueError("interruption")):
            with self.assertRaises(ScheduledExecutionError):
                world.advance(3)
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            restored = WorldRuntime.load_game(path)
            self.assertEqual(world.time_status(), restored.time_status())
            for instance in (world, restored):
                with self.assertRaises(ScheduledExecutionError):
                    instance.advance(3)
                instance.retry_scheduled_event("resource:one")
                instance.advance(3)
            self.assertEqual(world.snapshot(), restored.snapshot())
            self.assertEqual(world.events_after(), restored.events_after())
            self.assertEqual([e["source"]["ref"] for e in restored.events_after()], ["resource:one", "resource:two"])

    def test_invalid_save_cannot_replace_or_mutate_world(self):
        world = scenario()
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            original = path.read_bytes()
            before = world.snapshot()
            with patch("npc_training.savegame.os.replace", side_effect=OSError("disk interrupted")):
                with self.assertRaises(OSError):
                    world.save_game(path)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(path.parent.iterdir()), [path])
            for text in ("{", '{"schema_version":1,"schema_version":2}', original.decode().replace('"sha256"', '"unused"')):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    WorldRuntime.load_game(path)
            self.assertEqual(world.snapshot(), before)

    def test_research_and_organization_resume_with_private_confirmation_and_experience(self):
        from p1_tests.test_organization import disclose, grant, join, rule, world as governed

        world = governed()
        membership = join(world)
        rule(world)
        grant(world)
        disclose(world, "private-rule", "scroll.rule.v1", "a")
        world.publish_mind_notice(["a"], fact("lead", "scroll", "test_note", "text", source="b"))
        world.publish_mind_notice(["a"], fact("corroborates", "scroll", "test_note", "text", source="c"))
        world.confirm_mind_notice("a", "lead", "corroborates")
        world.set_mind_goals("a", [dict(goal("knowledge", "scroll"), precondition_refs=["lead"])])
        send(world, "a", "knowledge.research", dict(subject_ref="scroll", activity_s=3), "read")
        world.advance(1)
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            loaded = WorldRuntime.load_game(path)
            self.assertEqual(loaded.observe_organization_context("a"), world.observe_organization_context("a"))
            self.assertEqual(loaded.observe_organization_context("b"), world.observe_organization_context("b"))
            self.assertEqual(join(loaded), membership)
            for instance in (world, loaded):
                instance.advance(3)
                realized = instance.observe_mind("a")
                self.assertTrue(realized["experience_samples"])
                self.assertTrue(realized["beliefs"][0]["independently_confirmed"])
            world.save_game(path)
            finished = WorldRuntime.load_game(path)
            for actor in ("a", "b", "c"):
                self.assertEqual(finished.observe_mind(actor), world.observe_mind(actor))
                self.assertEqual(loaded.observe_mind(actor), world.observe_mind(actor))
            self.assertEqual(finished.events_after(), world.events_after())
            self.assertEqual(loaded.events_after(), world.events_after())

    def test_held_compensation_loads_then_pays_once_or_expires_at_same_deadline(self):
        from npc_training.transaction_actions import REMEDY_VALID_FOR_S

        world = scenario()
        ref = send(world, "a", "trade.offer", dict(OFFER["trade"], counterparty_ref="b",
                   start_not_before_s=2, start_before_s=8, offer_valid_for_s=8), "offer")["transaction_ref"]
        terms = dict(transaction_ref=ref, expected_version=1)
        send(world, "b", "transaction.accept", terms, "accept")
        world.advance(2)
        send(world, "a", "transaction.start", terms, "start")
        send(world, "a", "transaction.deliberate_breach", terms, "breach")
        send(world, "b", "transaction.dispute", dict(terms, reason="delivery"), "dispute")
        send(world, "a", "transaction.compensate", dict(terms, offer_stones=3), "compensate")
        accept = command(world, "b", "transaction.remedy.reply", dict(terms, proposal_version=1, accept=True), "pay")
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            pay = WorldRuntime.load_game(path)
            expires = WorldRuntime.load_game(path)
            self.assertEqual(pay.observe("a")["available_resources"]["wallet.a"], 17)
            receipt = pay.submit("b", accept)
            self.assertEqual(receipt["decision"], "accepted")
            events = pay.events_after()
            pay.save_game(path)
            paid = WorldRuntime.load_game(path)
            self.assertEqual(paid.submit("b", accept), receipt)
            self.assertEqual(paid.events_after(), events)
            self.assertEqual(paid.observe("a")["available_resources"]["wallet.a"], 17)
            for instance in (world, expires):
                instance.advance(2 + REMEDY_VALID_FOR_S)
                self.assertEqual(instance.observe("a")["available_resources"]["wallet.a"], 20)
            self.assertEqual(world.events_after(), expires.events_after())

    def test_version_checksum_and_semantic_errors_are_distinct(self):
        from npc_training.savegame import _checksum

        world = scenario()
        send(world, "a", "cultivation.practice", {"activity_s": 3}, "work")
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            data = path.read_text(encoding="utf-8")
            mutations = (
                ("incompatible", lambda envelope: envelope["payload"]["versions"].update(rules="version/999"), True),
                ("checksum", lambda envelope: envelope["payload"]["state"]["runtime"].update(_at_s=1), False),
                ("activity or lifespan job", lambda envelope: envelope["payload"]["state"]["scheduler"].clear(), True),
                ("receipt", lambda envelope: envelope["payload"]["state"]["runtime"].update(_receipts={}), True),
            )
            for expected, edit, seal in mutations:
                with self.subTest(expected=expected):
                    envelope = json.loads(data)
                    edit(envelope)
                    if seal:
                        envelope["sha256"] = _checksum(envelope["payload"])
                    path.write_text(json.dumps(envelope), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, expected):
                        WorldRuntime.load_game(path)

    def test_borrow_in_use_and_cooperation_contribution_resume(self):
        for kind in ("borrow", "commission", "cooperation"):
            with self.subTest(kind=kind), TemporaryDirectory(dir=Path.cwd()) as tmp:
                world = scenario()
                ref = send(world, "a", f"{kind}.offer", dict(OFFER[kind], counterparty_ref="b",
                           start_not_before_s=2, start_before_s=8, offer_valid_for_s=8), "offer")["transaction_ref"]
                terms = dict(transaction_ref=ref, expected_version=1)
                send(world, "b", "transaction.accept", terms, "accept")
                world.advance(2)
                send(world, "a", "transaction.start", terms, "start")
                if kind == "cooperation":
                    world.advance(4)
                    world.record_cooperation_progress("a", ref, 1)
                path = Path(tmp) / "world.json"
                world.save_game(path)
                restored = WorldRuntime.load_game(path)
                self.assertEqual(restored.snapshot(), world.snapshot())
                for instance in (world, restored):
                    if kind == "borrow":
                        self.assertTrue(instance.has_furnace_access("a", "furnace"))
                        send(instance, "a", "borrow.return", terms, "return")
                        self.assertFalse(instance.has_furnace_access("a", "furnace"))
                    elif kind == "commission":
                        send(instance, "b", "commission.deliver", dict(terms, item_ref="herbs", quantity=4), "deliver")
                    else:
                        instance.record_cooperation_progress("b", ref, 1)
                        instance.advance(7)
                    self.assertEqual(instance.snapshot()["world"]["transactions"][0]["phase"], "settled")
                self.assertEqual(restored.events_after(), world.events_after())
                self.assertEqual(restored.resource_totals(), world.resource_totals())
                restored.save_game(path)
                settled = WorldRuntime.load_game(path)
                for actor in ("a", "b", "c"):
                    self.assertEqual(settled.observe_mind(actor), world.observe_mind(actor))

    def test_ordered_stock_aliases_retirement_and_special_json_key_survive(self):
        world = WorldRuntime(
            actors=[dict(actor_ref="$save", site_ref="hall", age_s=24, remaining_lifespan_s=100)],
            sites=["hall"],
            resources=[dict(resource_ref=ref, kind="cultivation_material", owner_ref="$save", quantity=1, site_ref="hall")
                       for ref in ("tx.9.delivery", "tx.2.delivery")],
        )
        world.publish_mind_notice(["$save"], fact("local", "hall", "test_note", "site"))
        issued = world.change_resources("generate", [
            dict(operation="generate", resource_ref="hall", owner_ref="$save", kind="cultivation_material",
                 quantity=1, site_ref="hall")])
        self.assertEqual(issued["decision"], "accepted")
        self.assertEqual(world.change_resources("retire", [dict(operation="destroy", resource_ref="tx.9.delivery",
                                                               owner_ref="$save", quantity=1)])["decision"], "accepted")
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.save_game(path)
            restored = WorldRuntime.load_game(path)
            self.assertEqual(restored.observe_mind("$save"), world.observe_mind("$save"))
            self.assertEqual(restored.resolve_mind_resource_ref("$save", "received_delivery.1"), "tx.9.delivery")
            self.assertEqual(restored.resolve_mind_resource_ref("$save", "received_delivery.2"), "tx.2.delivery")
            self.assertEqual(restored.snapshot()["actors"]["$save"]["actor_ref"], "$save")
            reissue = restored.change_resources("reissue", [
                dict(operation="generate", resource_ref="tx.9.delivery", owner_ref="$save", kind="cultivation_material",
                     quantity=1, site_ref="hall")])
            self.assertEqual(reissue["decision"], "rejected")

    def test_twenty_npcs_resume_utility_work_and_keep_decision_ids(self):
        names = [f"npc.{index:02}" for index in range(20)]
        world = WorldRuntime(
            actors=[dict(actor_ref=ref, site_ref="hall", age_s=25, remaining_lifespan_s=100) for ref in names],
            sites=["hall"], resources=[], research_sites={"lecture": "hall"}, public_research_topics=["lecture"],
            actor_minds={ref: {"goals": [goal("knowledge" if i % 2 else "cultivation")]}
                         for i, ref in enumerate(names)},
        )
        decisions = {ref: world.utility_step(ref, "first") for ref in names}
        self.assertTrue(all(step["receipt"]["decision"] == "accepted" for step in decisions.values()))
        self.assertEqual(sum(step["candidate"]["template"] == "knowledge.research" for step in decisions.values()), 10)
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "world.json"
            world.advance(1)
            world.save_game(path)
            restored = WorldRuntime.load_game(path)
            events = restored.events_after()
            for ref in names:
                self.assertEqual(restored.utility_step(ref, "first"), decisions[ref])
                self.assertEqual(restored.utility_log(ref, "first"), world.utility_log(ref, "first"))
            self.assertEqual(restored.events_after(), events)
            for instance in (world, restored):
                instance.advance(3)
                self.assertEqual(sum(len(instance.observe(ref)["activity_results"]) for ref in names), 20)
            self.assertEqual(restored.snapshot(), world.snapshot())
            self.assertEqual(restored.events_after(), world.events_after())


class SaveDurabilityTest(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "world.json"
        self.world = scenario()
        self.world.save_game(self.path)
        self.original = self.path.read_bytes()
        self.before = self.world.snapshot()
        self.world.advance(1)

    def assert_original_can_be_read(self):
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_file_fsync_failure_keeps_original_and_removes_temporary_file(self):
        with patch.object(os, "fsync", side_effect=OSError(errno.EIO, "file sync failed")), \
                patch.object(os, "replace") as replace:
            with self.assertRaisesRegex(OSError, "file sync failed"):
                self.world.save_game(self.path)
        replace.assert_not_called()
        self.assert_original_can_be_read()

    def test_replace_failure_keeps_original_and_removes_temporary_file(self):
        with patch.object(os, "replace", side_effect=OSError(errno.EIO, "replace failed")):
            with self.assertRaisesRegex(OSError, "replace failed"):
                self.world.save_game(self.path)
        self.assert_original_can_be_read()

    def test_parent_open_failure_keeps_original_and_cleans_temporary_file(self):
        open_file = os.open
        failure = OSError(errno.EACCES, "parent directory open failed", self.path.parent)

        def open_path(path, flags, *args):
            if Path(path) == self.path.parent:
                raise failure
            return open_file(path, flags, *args)

        with patch("npc_training.savegame._SYNC_PARENT_DIRECTORY", True), \
                patch.object(os, "open", side_effect=open_path), patch.object(os, "replace") as replace:
            with self.assertRaises(OSError) as caught:
                self.world.save_game(self.path)
        self.assertIs(caught.exception, failure)
        replace.assert_not_called()
        self.assert_original_can_be_read()
        self.world.save_game(self.path)
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def run_with_directory_sync(self, directory_error=None):
        descriptor = 65537
        operations = []
        open_file, fsync_file, replace_file, close_file = os.open, os.fsync, os.replace, os.close

        def open_path(path, flags, *args):
            if Path(path) == self.path.parent:
                self.assertEqual(flags, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                operations.append("open directory")
                return descriptor
            return open_file(path, flags, *args)

        def sync(fd):
            if fd == descriptor:
                operations.append("sync directory")
                self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())
                if directory_error is not None:
                    raise directory_error
            else:
                operations.append("sync file")
                fsync_file(fd)

        def replace(source, destination):
            operations.append("replace")
            replace_file(source, destination)

        def close(fd):
            if fd == descriptor:
                operations.append("close directory")
            else:
                close_file(fd)

        with patch("npc_training.savegame._SYNC_PARENT_DIRECTORY", True), \
                patch.object(os, "open", side_effect=open_path), patch.object(os, "fsync", side_effect=sync), \
                patch.object(os, "replace", side_effect=replace), patch.object(os, "close", side_effect=close):
            try:
                self.world.save_game(self.path)
            finally:
                self.assertEqual(operations, ["sync file", "open directory", "replace",
                                              "sync directory", "close directory"])

    def test_parent_directory_sync_runs_after_replace(self):
        self.run_with_directory_sync()
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_unsupported_directory_sync_keeps_new_save_readable(self):
        for code in dict.fromkeys((errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP)):
            with self.subTest(errno=code):
                self.world.advance(self.world.time_status()["at_s"] + 1)
                self.run_with_directory_sync(OSError(code, "directory sync unsupported"))
                self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_directory_io_error_reports_uncertain_durability_after_commit(self):
        from npc_training.savegame import SaveDurabilityError

        with self.assertRaisesRegex(SaveDurabilityError, "save was replaced") as caught:
            self.run_with_directory_sync(OSError(errno.EIO, "directory sync failed"))
        self.assertEqual(caught.exception.errno, errno.EIO)
        self.assertEqual(Path(caught.exception.filename), self.path)
        self.assertNotEqual(self.path.read_bytes(), self.original)
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.world.advance(2)
        self.world.save_game(self.path)
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())

    def test_platform_without_directory_sync_still_flushes_and_replaces(self):
        with patch("npc_training.savegame._SYNC_PARENT_DIRECTORY", False), \
                patch.object(os, "fsync", wraps=os.fsync) as flush:
            self.world.save_game(self.path)
        flush.assert_called_once()
        self.assertEqual(WorldRuntime.load_game(self.path).snapshot(), self.world.snapshot())


class TwentyPersonCrossProcessSaveGameTest(TestCase):
    def test_twenty_person_minimal_world_true_cross_process_recovery(self):
        from npc_training.p1_minimal_world import build_minimal_world_checkpoint, continue_minimal_world

        world, state = build_minimal_world_checkpoint(seed=17)
        # Verify live in-flight transactions and activities exist before saving
        pre_snap = world.snapshot()["world"]
        self.assertGreaterEqual(len(pre_snap["transactions"]), 3)
        self.assertTrue(any(t["phase"] in {"confirmed", "executing"} for t in pre_snap["transactions"]))
        self.assertTrue(any(a["phase"] == "running" for a in pre_snap["activities"]))

        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            save_path = Path(tmp) / "world20.json"
            state_path = Path(tmp) / "state20.json"
            world.save_game(save_path)
            state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

            continuous = json.loads(json.dumps(continue_minimal_world(world, state)))

            argv = [
                sys.executable, "-B", "-X", "utf8", "-c",
                "import json, sys; "
                "from npc_training.world_runtime import WorldRuntime; "
                "from npc_training.p1_minimal_world import continue_minimal_world; "
                "w = WorldRuntime.load_game(sys.argv[1]); "
                "st = json.loads(open(sys.argv[2], encoding='utf-8').read()); "
                "print(json.dumps(continue_minimal_world(w, st), ensure_ascii=False))",
                str(save_path), str(state_path),
            ]
            proc = subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=60, check=True)
            restored = json.loads(proc.stdout)

        # Explicitly compare all required dimensions across continuous vs independent child process
        self.assertEqual(restored["snapshot"], continuous["snapshot"])
        self.assertEqual(restored["events"], continuous["events"])
        self.assertEqual(restored["snapshot"]["world"]["resources"], continuous["snapshot"]["world"]["resources"])
        self.assertEqual(restored["snapshot"]["world"]["transactions"], continuous["snapshot"]["world"]["transactions"])
        self.assertEqual(len(restored["minds"]), 20)
        for ref in state["actors"]:
            for field in ("personality", "values", "morality", "goals", "beliefs",
                          "relationships", "experience", "experience_samples"):
                self.assertEqual(restored["minds"][ref][field], continuous["minds"][ref][field],
                                 f"Cross-process mind mismatch for {ref}.{field}")
        self.assertEqual(restored["utility_logs"], continuous["utility_logs"])
        self.assertEqual(sorted(restored["utility_logs"].keys()), sorted(continuous["utility_logs"].keys()))
        self.assertEqual(restored["random_draws"], continuous["random_draws"])
