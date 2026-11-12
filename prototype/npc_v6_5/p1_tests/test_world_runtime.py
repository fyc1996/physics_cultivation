from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import subprocess
import sys
import unittest

from npc_training.world_runtime import WorldRuntime, demo_world


class WorldRuntimeTest(unittest.TestCase):
    def world(self, life=8):
        return WorldRuntime(
            actors=[dict(actor_ref="a", site_ref="west", age_s=20, remaining_lifespan_s=life),
                    dict(actor_ref="b", site_ref="east", age_s=25, remaining_lifespan_s=40)],
            sites=["west", "east"], travel_routes={("west", "east"): 3}, research_sites={"primer": "west"}, public_research_topics=("primer",),
            collective_owners=[dict(owner_ref="sect", kind="sect")],
            resources=[dict(resource_ref="lot", owner_ref="a", kind="cultivation_material", quantity=10, site_ref=None),
                       dict(resource_ref="wallet.a", owner_ref="a", kind="spirit_stones", quantity=10, site_ref=None),
                       dict(resource_ref="wallet.b", owner_ref="b", kind="spirit_stones", quantity=1, site_ref=None),
                       dict(resource_ref="furnace", owner_ref="sect", kind="furnace", quantity=1, site_ref="east")])

    def command(self, world, command_id, template="cultivation.practice", terms=None, actor="a"):
        view = world.observe(actor)
        return dict(command_id=command_id, expected_world_revision=None,
                    action=dict(action_id=command_id, actor_ref=actor, observed_at_s=view["at_s"],
                                observation_ref=view["observation_ref"], template=template,
                                terms={"activity_s": 3} if terms is None else terms))

    def test_completion_precedes_lifespan_expiry_at_same_second(self):
        world = self.world(life=3)
        receipt = world.submit("a", self.command(world, "practice"))
        self.assertEqual(receipt["decision"], "accepted")
        world.advance(3)
        state = world.snapshot()
        self.assertEqual((state["actors"]["a"]["alive"], state["actors"]["a"]["age_s"],
                          state["actors"]["a"]["practice_s"]), (False, 23, 3))
        self.assertEqual([e["kind"] for e in world.events_after(1)], ["activity_ended", "lifespan_expired"])
        self.assertEqual(len(world.observe("a")["activity_results"]), 1)
        self.assertEqual(world.observe("b")["activity_results"], [])
        self.assertEqual(world.submit("a", self.command(world, "after"))["reason"], "actor_not_alive")

    def test_deadline_interrupts_work_releases_booking_and_keeps_assets(self):
        world = self.world(life=2)
        world.submit("a", self.command(world, "practice"))
        before = world.snapshot()["world"]["resources"]
        world.advance(10)
        state = world.snapshot()
        activity, booking = state["world"]["activities"][0], state["world"]["person_reservations"][0]
        self.assertEqual((activity["phase"], activity["outcome_cause"], activity["actual_end_s"]), ("failed", "no_fault", 2))
        self.assertEqual((booking["status"], booking["released_at_s"]), ("released", 2))
        self.assertEqual(state["world"]["resources"], before)
        self.assertEqual(state["actors"]["a"]["age_s"], 22)
        self.assertEqual(state["actors"]["a"]["practice_s"], 0)

    def test_time_conflict_retry_revision_and_registration(self):
        world = self.world()
        command = self.command(world, "original")
        first = world.submit("a", command)
        self.assertEqual(world.submit("a", self.command(world, "overlap"))["reason"], "person_time_busy")
        self.assertEqual(world.submit("b", command)["reason"], "actor_binding_mismatch")
        self.assertEqual(world.submit("unknown", command)["reason"], "unregistered_actor")
        world.advance(3)
        self.assertEqual(world.submit("a", command), first)
        changed = deepcopy(command)
        changed["action"]["terms"]["activity_s"] = 2
        self.assertEqual(world.submit("a", changed)["reason"], "command_id_conflict")
        stale = self.command(world, "stale")
        stale["expected_world_revision"] = first["world_revision"]
        self.assertEqual(world.submit("a", stale)["reason"], "stale_world_revision")
        self.assertEqual(world.submit("a", self.command(world, "after"))["decision"], "accepted")
        with self.assertRaises(ValueError):
            world.advance(2)

    def test_ledger_conserves_wallets_and_lots_and_batch_rolls_back(self):
        world = self.world()
        opening = world.resource_totals()
        resource = lambda ref: next(r for r in world.snapshot()["world"]["resources"] if r["resource_ref"] == ref)
        transfer = dict(resource_ref="wallet.a", owner_ref="a", recipient_ref="b", quantity=4)
        world.transfer_resources([transfer, dict(resource_ref="lot", owner_ref="a", recipient_ref="sect",
                                                quantity=3, new_lot_ref="split")], command_id="initial")
        self.assertEqual((resource("wallet.a")["quantity"], resource("wallet.b")["quantity"]), (6, 5))
        self.assertEqual((resource("lot")["quantity"], resource("split")["owner_ref"]), (7, "sect"))
        before = world.snapshot()
        for bad in (dict(transfer, quantity=50), dict(transfer, recipient_ref="wallet.b"),
                    dict(transfer, owner_ref="b"), dict(transfer, recipient_ref="unknown")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                world.transfer_resources([transfer, bad], command_id=f"bad.{bad}")
            self.assertEqual(world.snapshot(), before)
        world.transfer_resources([dict(resource_ref="lot", owner_ref="a", recipient_ref="b", quantity=7)], command_id="final")
        self.assertEqual(resource("lot")["owner_ref"], "b")
        self.assertEqual(world.resource_totals(), opening)

    def test_travel_and_step_partition_keep_same_outcome_and_log(self):
        direct, split = self.world(), self.world()
        for world in (direct, split):
            receipt = world.submit("a", self.command(world, "move", "travel.depart", {"destination_ref": "east"}))
            self.assertEqual(receipt["decision"], "accepted")
        split.advance(1)
        self.assertEqual(split.observe("a")["actor"]["site_ref"], "west")
        split.advance(3)
        split.advance(10)
        direct.advance(10)
        self.assertEqual(direct.snapshot(), split.snapshot())
        self.assertEqual(direct.events_after(), split.events_after())
        self.assertEqual(direct.observe("a")["actor"]["site_ref"], "east")

    def test_explicit_wait_advances_world_and_headless_entry_is_reproducible(self):
        world = self.world()
        world.submit("a", self.command(world, "wait", "time.wait", {"seconds": 4}))
        self.assertEqual(world.snapshot()["world"]["at_s"], 4)
        self.assertEqual(demo_world(17), demo_world(17))
        result = subprocess.run([sys.executable, "-B", "-m", "npc_training.world_runtime", "--actors", "20"],
                                capture_output=True, encoding="utf-8", check=True)
        report = json.loads(result.stdout)
        self.assertEqual(len(report["snapshot"]["actors"]), 20)
        self.assertEqual(len(report["snapshot"]["site_refs"]), 3)
        self.assertTrue(report["resource_totals_unchanged"])

    def test_same_second_work_is_fifo_and_research_requires_access(self):
        world = self.world()
        terms = {"subject_ref": "primer", "activity_s": 3}
        invalid = self.command(world, "away", "knowledge.research", terms, actor="b")
        self.assertEqual(world.submit("b", invalid)["reason"], "no_authorized_subject")
        world.submit("a", self.command(world, "research", "knowledge.research", terms))
        world.submit("b", self.command(world, "practice", actor="b"))
        world.advance(3)
        self.assertEqual(world.observe("a")["actor"]["research_s"], {"primer": 3})
        completions = [row for row in world.events_after(2) if row["data"]["effect"] == "activity_ended"]
        self.assertEqual([row["data"]["disclosures"][0]["recipient_ref"] for row in completions], ["a", "b"])

    def test_concurrent_duplicate_command_emits_once(self):
        world = self.world()
        command = self.command(world, "one-command")
        with ThreadPoolExecutor(max_workers=4) as executor:
            receipts = list(executor.map(lambda _: world.submit("a", command), range(12)))
        self.assertTrue(all(receipt == receipts[0] for receipt in receipts))
        self.assertEqual(len(world.events_after()), 1)

    def test_bad_references_and_future_observation_rejected(self):
        world = self.world()
        cmd = self.command(world, "bad")
        cmd["action"]["observed_at_s"] = 1
        self.assertEqual(world.submit("a", cmd)["reason"], "stale_or_unbound_observation")
        with self.assertRaises(ValueError):
            world.observe("sect")
        with self.assertRaises(ValueError):
            WorldRuntime(actors=[dict(actor_ref="a", site_ref="fake", age_s=0, remaining_lifespan_s=1)],
                         sites=["west"], resources=[])
