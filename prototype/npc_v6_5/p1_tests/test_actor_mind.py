from copy import deepcopy
from unittest import TestCase

from jsonschema import Draft202012Validator

from npc_training.contract import read_json
from npc_training.scenarios import load_scenarios, resolve_actor_mind
from npc_training.world_runtime import WorldRuntime

from p1_tests.test_transactions import OFFER, command


GOAL = dict(ref="study", kind="knowledge", target_ref="primer", activation=1,
            importance=.7, progress=0, status="active", deadline_s=30,
            precondition_refs=[], attainability=None, reserved_time_s=0)


def world(*, notices=(), life=90, extra_resources=(), sites=("hall",), **mind_fields):
    actors = [dict(actor_ref=ref, site_ref="hall", age_s=100, remaining_lifespan_s=life)
              for ref in ("a", "b", "c", "d")]
    resources = [dict(resource_ref=f"wallet.{ref}", owner_ref=ref, kind="spirit_stones", quantity=20,
                      site_ref=None) for ref in ("a", "b", "c", "d")]
    resources += [dict(resource_ref="herbs", owner_ref="b", kind="cultivation_material", quantity=10,
                       site_ref="hall")]
    return WorldRuntime(actors=actors, sites=sites, resources=[*resources, *extra_resources], research_sites={"primer": "hall"}, public_research_topics=("primer",),
                        cooperation_goals={"joint": 2}, actor_minds={"a": mind_fields},
                        **({"mind_notices": notices} if notices else {}))


def submit(sim, actor, template, terms, key):
    result = sim.submit(actor, command(sim, actor, template, terms, key))
    if result["decision"] != "accepted":
        raise AssertionError(result)
    return result


def launch(sim, kind="trade", prefix="", **offer_changes):
    now = sim.observe("a")["at_s"]
    offer = dict(OFFER[kind], counterparty_ref="b", start_not_before_s=now + 2, start_before_s=now + 10, offer_valid_for_s=10)
    offer.update(offer_changes)
    ref = submit(sim, "a", f"{kind}.offer", offer, prefix + "offer")["transaction_ref"]
    terms = dict(transaction_ref=ref, expected_version=1)
    submit(sim, "b", "transaction.accept", terms, prefix + "accept")
    sim.advance(now + 2)
    submit(sim, "a", "transaction.start", terms, prefix + "start")
    return terms


class ActorMindTest(TestCase):
    def test_profile_uses_frozen_fields_and_detaches_inputs_and_outputs(self):
        schema = read_json("mind_schema.json")
        profile = {"goals": [deepcopy(GOAL)]}
        sim = world(**profile)
        first = sim.observe_mind("a")
        self.assertEqual(set(first), set(schema["required"]))
        self.assertEqual(len(first["personality"]), 15)
        self.assertEqual(len(first["values"]), 10)
        self.assertEqual(len(first["morality"]["summary"]), 15)
        self.assertEqual(first["goals"], [GOAL])
        self.assertEqual(first["own_resources"]["spirit_stones"], 20)
        self.assertIsNone(first["own_resources"]["cultivation_progress"])
        profile["goals"][0]["progress"] = 1
        first["goals"].clear()
        self.assertEqual(sim.observe_mind("a")["goals"], [GOAL])

    def test_c02_personality_counterfactual_only_changes_sociability(self):
        catalog, _ = load_scenarios()
        scenario = next(row for row in catalog["challenge_catalog"] if row["id"] == "C02")
        control = resolve_actor_mind(catalog, scenario, "A")
        alternative = deepcopy(scenario)
        alternative["initial"]["actors"]["A"]["mind"]["personality"] = "organized_high_social"
        changed = resolve_actor_mind(catalog, alternative, "A")
        low, high = world(**control).observe_mind("a"), world(**changed).observe_mind("a")
        self.assertEqual((low["personality"]["sociability"], high["personality"]["sociability"]), (20, 80))
        low["personality"]["sociability"] = high["personality"]["sociability"]
        self.assertEqual(low, high)

    def test_goal_replacement_validates_before_commit(self):
        sim = world(goals=[GOAL])
        before = sim.observe_mind("a")
        for goals in ([GOAL, GOAL], [dict(GOAL, importance=float("nan"))], [dict(GOAL, progress=2)]):
            with self.subTest(goals=goals), self.assertRaises(ValueError):
                sim.set_mind_goals("a", goals)
            self.assertEqual(sim.observe_mind("a"), before)
        sim.set_mind_goals("a", [dict(GOAL, progress=.3)])
        self.assertEqual(sim.observe_mind("a")["goals"][0]["progress"], .3)
        self.assertEqual(sim.observe_mind("b")["goals"], [])

    def test_invalid_profile_and_unknown_actor(self):
        for profile in ({"personality": {"trust": 50}}, {"values": 0}, {"beliefs": []}, {"goals": None}):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                world(**profile)
        with self.assertRaises(ValueError):
            world().observe_mind("absent")

    def test_double_world_hidden_event_ids_do_not_change_personal_projection(self):
        left, right = world(), world()
        submit(right, "c", "cultivation.practice", {"activity_s": 1}, "hidden")
        for sim in (left, right):
            submit(sim, "a", "cultivation.practice", {"activity_s": 2}, "self")
            sim.advance(2)
        self.assertNotEqual(left.events_after(), right.events_after())
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))
        self.assertEqual(left.observe_mind("b"), right.observe_mind("b"))
        self.assertEqual(len(right.observe_mind("c")["experience_samples"]), 1)

    def test_notice_recipient_source_time_and_idempotency(self):
        sim = world()
        other = sim.observe_mind("b")
        notice = dict(ref="local.1", subject_ref="hall", claim_key="local_rule", claim_value="ban",
                      source_ref="hall", provenance="public_notice", confidence=None)
        with self.assertRaises(ValueError):
            sim.publish_mind_notice(["a", "absent"], notice)
        self.assertEqual(sim.observe_mind("a")["beliefs"], [])
        with self.assertRaises(ValueError):
            sim.publish_mind_notice(["a"], dict(notice, source_ref="unregistered"))
        self.assertEqual(sim.observe_mind("a")["beliefs"], [])
        sim.publish_mind_notice(["a"], notice)
        seen = sim.observe_mind("a")["beliefs"][0]
        self.assertEqual((seen["source_ref"], seen["learned_at_s"], seen["confidence"]), ("hall", 0, None))
        sim.advance(1)
        sim.publish_mind_notice(["a"], notice)
        self.assertEqual(sim.observe_mind("a")["beliefs"], [seen])
        with self.assertRaises(ValueError):
            sim.publish_mind_notice(["a"], dict(notice, claim_value="permit"))
        self.assertEqual(sim.observe_mind("b")["beliefs"], other["beliefs"])

    def test_real_trade_commitment_outcome_and_no_third_party_update(self):
        sim = world()
        terms = launch(sim)
        running = sim.observe_mind("a")
        self.assertEqual(running["commitments"][0]["phase"], "executing")
        self.assertEqual(running["own_resources"]["reserved_spirit_stones"], 6)
        self.assertEqual(running["experience_samples"], [])
        self.assertEqual(sim.observe_mind("c"), self._idle(at_s=2))
        submit(sim, "a", "trade.complete", terms, "complete")
        done = sim.observe_mind("a")
        self.assertEqual(done["commitments"], [])
        self.assertEqual(done["own_resources"]["spirit_stones"], 14)
        self.assertEqual(done["relationships"][0]["peer_ref"], "b")
        self.assertGreater(done["relationships"][0]["trust"], 0)
        self.assertGreater(done["emotions"]["gratitude"], 0)
        self.assertEqual(done["experience"][0]["successes"], 1)
        self.assertEqual(len(done["experience_samples"]), 1)
        self.assertEqual(sim.observe_mind("a"), done)
        # Replay an already delivered outcome to exercise the two deduplication paths.
        sim._results["a"].extend(deepcopy(sim._results["a"]))
        self.assertEqual(sim.observe_mind("a"), done)
        sim.advance(5)
        self.assertLess(sim.observe_mind("a")["emotions"]["gratitude"], done["emotions"]["gratitude"])
        self.assertEqual(sim.observe_mind("a")["personality"], done["personality"])
        self.assertEqual(sim.observe_mind("c"), self._idle(at_s=5))

    def test_private_transaction_number_changes_do_not_leak_through_delivery_or_commitment(self):
        left, right = world(), world()
        hidden = dict(OFFER["cooperation"], counterparty_ref="d", start_not_before_s=2,
                      start_before_s=10, offer_valid_for_s=10)
        submit(right, "c", "cooperation.offer", hidden, "private")
        for sim in (left, right):
            terms = launch(sim)
            if sim is left:
                first = sim.observe_mind("a")
            else:
                self.assertEqual(first, sim.observe_mind("a"))
            submit(sim, "a", "trade.complete", terms, "complete")
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))

    def test_deliberate_breach_changes_only_victims_directed_relationship(self):
        sim = world()
        terms = launch(sim)
        submit(sim, "a", "transaction.deliberate_breach", terms, "breach")
        victim = sim.observe_mind("b")
        self.assertEqual(victim["relationships"][0]["peer_ref"], "a")
        self.assertLess(victim["relationships"][0]["trust"], 0)
        self.assertGreater(victim["emotions"]["resentment"], 0)
        self.assertEqual(sim.observe_mind("a")["relationships"], [])
        self.assertEqual(sim.observe_mind("c")["relationships"], [])

    def test_running_cooperation_projects_time_for_both_and_one_result_each(self):
        sim = world()
        terms = launch(sim, "cooperation")
        sim.advance(4)
        for actor in ("a", "b"):
            self.assertEqual(sim.observe_mind(actor)["commitments"][0]["reserved_time_s"], 3)
            sim.record_cooperation_progress(actor, terms["transaction_ref"], terms["expected_version"])
        sim.advance(7)
        for actor in ("a", "b"):
            mind = sim.observe_mind(actor)
            self.assertEqual(mind["commitments"], [])
            self.assertEqual(len(mind["experience_samples"]), 1)
            self.assertEqual(mind["experience"][0]["successes"], 1)

    def _idle(self, at_s):
        sim = world()
        sim.advance(at_s)
        return sim.observe_mind("c")

    def test_no_fault_interruption_is_not_failure_experience_or_breach(self):
        sim = WorldRuntime(actors=[dict(actor_ref="a", site_ref="hall", age_s=10, remaining_lifespan_s=1)],
                           sites=["hall"], resources=[])
        submit(sim, "a", "cultivation.practice", {"activity_s": 3}, "practice")
        sim.advance(2)
        mind = sim.observe_mind("a")
        self.assertEqual(mind["own_resources"]["lifespan_remaining_s"], 0)
        self.assertEqual(mind["experience"], [])
        self.assertEqual(mind["experience_samples"][0]["status"], "censored")
        self.assertEqual(mind["relationships"], [])


def notice(ref="proof", source="hall", **changes):
    return dict(dict(ref=ref, subject_ref="hall", claim_key="emergency", claim_value=True,
                     source_ref=source, provenance="public_notice", confidence=.8), **changes)


def seed_notice(*recipients, at=0):
    return dict(recipients=list(recipients), notice=notice(), available_at_s=at)


def principle(method, mode, *refs):
    return dict(method=method, mode=mode, exception_evidence_refs=list(refs))


def morality(*principles):
    keys = read_json("mind_schema.json")["$defs"]["morality"]["properties"]["summary"]["required"]
    return dict(summary={key: (i + 1) / 20 for i, key in enumerate(keys)}, principles=list(principles))


def relationship(peer, trust=.4):
    return dict(peer_ref=peer, trust=trust, affinity=.2, respect=.3, favor=.1,
                obligation=.1, hostility=0, updated_at_s=0)


class MindReferenceTest(TestCase):
    def test_r01_registered_targets_and_unspecified_target(self):
        goals = [dict(GOAL, ref=f"goal.{i}", target_ref=target)
                 for i, target in enumerate(("a", "hall", "primer", "herbs", "joint", None))]
        facts = [dict(recipients=["a"], notice=notice(ref=f"known.{ref}", subject_ref=ref))
                 for ref in ("herbs", "joint")]
        sim = world(goals=goals, notices=facts)
        self.assertEqual(sim.observe_mind("a")["goals"], goals)
        sim.set_mind_goals("a", list(reversed(goals)))
        self.assertEqual(sim.observe_mind("a")["goals"], list(reversed(goals)))

    def test_r01_unknown_target_and_evidence_rejected_at_both_entry_points(self):
        for goal in (dict(GOAL, target_ref="missing"), dict(GOAL, precondition_refs=["missing"])):
            with self.subTest(goal=goal):
                with self.assertRaises(ValueError):
                    world(goals=[goal])
                sim = world(goals=[GOAL])
                before = sim.observe_mind("a")
                with self.assertRaises(ValueError):
                    sim.set_mind_goals("a", [goal])
                self.assertEqual(sim.observe_mind("a"), before)

    def test_r01_private_and_future_preconditions_rejected_until_disclosure(self):
        goal = dict(GOAL, precondition_refs=["proof"])
        for seeded in (seed_notice("b"), seed_notice("a", at=5)):
            with self.subTest(seeded=seeded):
                with self.assertRaises(ValueError):
                    world(notices=[seeded], goals=[goal])
                sim = world(notices=[seeded], goals=[GOAL])
                with self.assertRaises(ValueError):
                    sim.set_mind_goals("a", [goal])
                self.assertEqual(sim.observe_mind("a")["goals"], [GOAL])
        sim = world(notices=[seed_notice("a", at=5)])
        baseline = world()
        sim.advance(4)
        baseline.advance(4)
        self.assertEqual(sim.observe_mind("a"), baseline.observe_mind("a"))
        self.assertEqual(sim.observe_mind("a")["beliefs"], [])
        with self.assertRaises(ValueError):
            sim.set_mind_goals("a", [goal])
        sim.advance(5)
        sim.set_mind_goals("a", [goal])
        self.assertEqual(sim.observe_mind("a")["goals"], [goal])
        self.assertEqual(sim.observe_mind("a")["beliefs"][0]["learned_at_s"], 5)

    def test_r01_immediately_visible_evidence_works_for_initial_and_updated_goals(self):
        goal = dict(GOAL, precondition_refs=["proof"])
        seeded = world(notices=[seed_notice("a")], goals=[goal])
        dynamic = world()
        dynamic.publish_mind_notice(["a"], notice())
        dynamic.set_mind_goals("a", [goal])
        self.assertEqual(seeded.observe_mind("a")["goals"], dynamic.observe_mind("a")["goals"])
        with self.assertRaises(ValueError):
            dynamic.set_mind_goals("b", [goal])

    def test_r01_scheduled_notice_cannot_be_backdated_or_replayed_early(self):
        sim = world()
        sim.publish_mind_notice(["a"], notice(), available_at_s=5)
        sim.advance(2)
        sim.publish_mind_notice(["a"], notice())
        self.assertEqual(sim.observe_mind("a")["beliefs"], [])
        for changed, at in ((notice(), 2), (notice(claim_value=1), 5), (notice("retroactive"), 1)):
            with self.subTest(changed=changed, at=at), self.assertRaises(ValueError):
                sim.publish_mind_notice(["a"], changed, available_at_s=at)
        sim.advance(5)
        self.assertIs(sim.observe_mind("a")["beliefs"][0]["claim_value"], True)

    def test_r02_unknown_private_and_undelivered_exception_evidence_rejected(self):
        rules = morality(principle("deception", "conditional", "proof"))
        for notices in ([], [seed_notice("b")], [seed_notice("a", at=5)]):
            with self.subTest(notices=notices), self.assertRaises(ValueError):
                world(notices=notices, morality=rules)

    def test_r02_absolute_and_permissive_modes(self):
        rules = morality(principle("deception", "absolute"), principle("coercion", "permissive"))
        sim = world(notices=[seed_notice("a")], morality=rules)
        sim.publish_mind_notice(["a"], notice("corroboration", "b"))
        sim.confirm_mind_notice("a", "proof", "corroboration")
        self.assertFalse(sim.mind_method_allowed("a", "deception"))
        self.assertTrue(sim.mind_method_allowed("a", "coercion"))
        with self.assertRaises(ValueError):
            world(notices=[seed_notice("a")], morality=morality(principle("deception", "absolute", "proof")))

    def test_r02_conditional_requires_all_visible_confirmed_affirmative_claims(self):
        records = [seed_notice("a", "b"), dict(recipients=["a"], notice=notice("second", claim_key="consent"))]
        sim = world(notices=records, morality=morality(principle("deception", "conditional", "proof", "second")))
        self.assertFalse(sim.mind_method_allowed("a", "deception"))
        for ref, source, recipients, fields in [
                ("private", "b", ["b"], {}), ("same-source", "hall", ["a"], {}),
                ("contradiction", "b", ["a"], {"claim_value": False}),
                ("different-claim", "b", ["a"], {"claim_key": "other"}),
                ("relay", "b", ["a"], {"provenance": "relay"})]:
            sim.publish_mind_notice(recipients, notice(ref, source, **fields))
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                sim.confirm_mind_notice("a", "proof", ref)
        with self.assertRaises(ValueError):
            sim.confirm_mind_notice("a", "proof", "missing")
        sim.publish_mind_notice(["a"], notice("later", "b"), available_at_s=5)
        with self.assertRaises(ValueError):
            sim.confirm_mind_notice("a", "proof", "later")
        self.assertFalse(sim.mind_method_allowed("a", "deception"))
        sim.advance(5)
        sim.confirm_mind_notice("a", "proof", "later")
        self.assertFalse(sim.mind_method_allowed("a", "deception"))
        sim.publish_mind_notice(["a"], notice("confirm-consent", "c", claim_key="consent"))
        sim.confirm_mind_notice("a", "second", "confirm-consent")
        self.assertTrue(sim.mind_method_allowed("a", "deception"))
        beliefs = {row["ref"]: row for row in sim.observe_mind("a")["beliefs"]}
        self.assertTrue(beliefs["proof"]["independently_confirmed"])
        self.assertEqual(beliefs["proof"]["independent_source_refs"], ["b", "hall"])
        other = sim.observe_mind("b")
        self.assertEqual([(row["ref"], row["stance"]) for row in other["beliefs"]],
                         [("proof", "unresolved"), ("private", "unresolved")])
        Draft202012Validator(read_json("mind_schema.json")).validate(sim.observe_mind("a"))

    def test_r02_confirmed_negative_claim_does_not_enable_exception(self):
        sim = world(notices=[dict(recipients=["a"], notice=notice(claim_value=False))],
                    morality=morality(principle("deception", "conditional", "proof")))
        sim.publish_mind_notice(["a"], notice("corroboration", "b", claim_value=False))
        sim.confirm_mind_notice("a", "proof", "corroboration")
        self.assertFalse(sim.mind_method_allowed("a", "deception"))


class CompleteMindProfileTest(TestCase):
    def test_r03_complete_profile_is_detached_personal_and_draft_2020_12_valid(self):
        schema = read_json("mind_schema.json")
        profile = dict(
            personality={key: i * 5 for i, key in enumerate(schema["$defs"]["personality"]["required"])},
            values={key: i * 7 for i, key in enumerate(schema["$defs"]["values"]["required"])},
            morality=morality(principle("deception", "conditional", "proof"), principle("breach", "absolute"),
                              principle("coercion", "permissive")),
            goals=[GOAL, dict(GOAL, ref="resources", kind="resources", target_ref=None)],
            emotions={key: (i + 1) / 10 for i, key in enumerate(schema["properties"]["emotions"]["required"])},
            relationships=[relationship("b"), relationship("c", -.3)],
        )
        expected = deepcopy(profile)
        sim = world(notices=[seed_notice("a")], **profile)
        profile["personality"]["trust"] = 100
        profile["morality"]["principles"][0]["exception_evidence_refs"].clear()
        profile["relationships"][0]["trust"] = 1
        first = sim.observe_mind("a")
        for field, values in expected.items():
            self.assertEqual(first[field], values)
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        validator.validate(first)
        self.assertEqual(first, sim.observe_mind("a"))
        first["beliefs"][0]["claim_value"] = False
        first["goals"].clear()
        first["relationships"].clear()
        other = sim.observe_mind("b")
        validator.validate(other)
        self.assertEqual(other["goals"], [])
        self.assertEqual(other["relationships"], [])
        self.assertEqual(other["beliefs"], [])
        self.assertNotEqual(other["personality"], expected["personality"])
        self.assertEqual(sim.observe_mind("a")["goals"], expected["goals"])
        self.assertEqual(sim.observe_mind("a")["relationships"], expected["relationships"])
        self.assertIs(sim.observe_mind("a")["beliefs"][0]["claim_value"], True)

    def test_r03_rejects_invalid_duplicate_and_self_relationships(self):
        for rows in ([relationship("missing")], [relationship("b"), relationship("b")],
                     [relationship("a")], [relationship("b", 1.01)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                world(relationships=rows)


class ExactMindFeedbackTest(TestCase):
    def test_r04_fulfillment_accumulates_at_event_time_with_exact_half_life_and_dedup(self):
        sim = world(life=2000, relationships=[relationship("b")])
        first = launch(sim, prefix="first.")
        submit(sim, "a", "trade.complete", first, "first.complete")
        initial = sim.observe_mind("a")
        self.assertAlmostEqual(initial["relationships"][0]["trust"], .4 + .10, places=12)
        self.assertAlmostEqual(initial["emotions"]["gratitude"], .10, places=12)
        sim.advance(600)
        second = launch(sim, prefix="second.")
        self.assertAlmostEqual(sim.observe_mind("a")["emotions"]["gratitude"], .05, places=12)
        submit(sim, "a", "trade.complete", second, "second.complete")
        again = sim.observe_mind("a")
        self.assertAlmostEqual(again["relationships"][0]["trust"], .60, places=12)
        self.assertAlmostEqual(again["emotions"]["gratitude"], .15, places=12)
        sim._results["a"].extend(deepcopy(sim._results["a"]))
        self.assertEqual(sim.observe_mind("a"), again)
        sim.advance(1202)
        self.assertAlmostEqual(sim.observe_mind("a")["emotions"]["gratitude"], .075, places=12)

    def test_r04_breach_penalty_is_exact_and_only_applies_to_victim(self):
        sim = world(relationships=[relationship("b")])
        terms = launch(sim)
        submit(sim, "b", "transaction.deliberate_breach", terms, "breach")
        victim = sim.observe_mind("a")
        self.assertAlmostEqual(victim["relationships"][0]["trust"], .4 - .20, places=12)
        self.assertAlmostEqual(victim["emotions"]["resentment"], .20, places=12)
        self.assertEqual(sim.observe_mind("b")["relationships"], [])
        self.assertIsNone(sim.observe_mind("b")["emotions"]["resentment"])

    def test_r04_no_fault_trade_interruption_preserves_trust_and_failure_count(self):
        sim = world(life=4, relationships=[relationship("b")])
        launch(sim)
        sim.advance(4)
        mind = sim.observe_mind("a")
        self.assertEqual(mind["relationships"], [relationship("b")])
        self.assertEqual(mind["experience"], [])
        self.assertEqual(mind["experience_samples"][0]["status"], "censored")
        self.assertIsNone(mind["emotions"]["resentment"])


def material(ref, owner, quantity=3, site="hall"):
    return dict(resource_ref=ref, owner_ref=owner, kind="cultivation_material",
                quantity=quantity, site_ref=site)


def resource_notice(ref):
    return notice(f"knowledge.{ref}", subject_ref=ref, claim_key="resource_known")


def hide_trade_number(sim):
    hidden = dict(OFFER["cooperation"], counterparty_ref="d", start_not_before_s=2,
                  start_before_s=10, offer_valid_for_s=10)
    submit(sim, "c", "cooperation.offer", hidden, "private")


class GoalVisibilityTest(TestCase):
    def test_r06_own_resources_and_registered_initial_knowledge_can_be_targets(self):
        facts = [dict(recipients=["a"], notice=resource_notice("herbs"))]
        sim = world(notices=facts, goals=[dict(GOAL, target_ref="herbs")],
                    extra_resources=[material("own", "a")])
        sim.set_mind_goals("a", [dict(GOAL, target_ref="own")])
        self.assertEqual(sim.observe_mind("a")["goals"][0]["target_ref"], "own")
        with self.assertRaises(ValueError):
            world(goals=[dict(GOAL, target_ref="herbs")])

    def test_r06_hidden_resource_and_nonexistent_object_have_identical_rejection(self):
        left = world(goals=[GOAL])
        right = world(goals=[GOAL], extra_resources=[material("secret", "c")])
        before = left.observe_mind("a")
        self.assertEqual(before, right.observe_mind("a"))
        reasons = []
        for sim in (left, right):
            with self.assertRaises(ValueError) as rejected:
                sim.set_mind_goals("a", [dict(GOAL, target_ref="secret")])
            reasons.append(str(rejected.exception))
            self.assertEqual(sim.observe_mind("a"), before)
        self.assertEqual(*reasons)

    def test_r06_authorized_disclosure_is_local_timed_and_survives_secret_destruction(self):
        def informed():
            sim = world(extra_resources=[material("secret", "c")])
            sim.publish_mind_notice(["a"], resource_notice("secret"), available_at_s=2)
            with self.assertRaises(ValueError):
                sim.set_mind_goals("a", [dict(GOAL, target_ref="secret")])
            sim.advance(2)
            sim.set_mind_goals("a", [dict(GOAL, target_ref="secret")])
            return sim

        left, right = informed(), informed()
        destroyed = right.change_resources("hidden-destroy", [dict(operation="destroy",
                        resource_ref="secret", owner_ref="c", quantity=3)])
        self.assertEqual(destroyed["decision"], "accepted")
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))
        for sim in (left, right):
            sim.set_mind_goals("a", [dict(GOAL, target_ref="stock:secret")])
            with self.assertRaises(ValueError):
                sim.set_mind_goals("b", [dict(GOAL, target_ref="secret")])
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))

    def test_r06_registered_nonresource_requires_a_personal_source(self):
        sim = world()
        with self.assertRaises(ValueError):
            sim.set_mind_goals("a", [dict(GOAL, target_ref="d")])
        sim.publish_mind_notice(["a"], notice("introduction", subject_ref="d"))
        sim.set_mind_goals("a", [dict(GOAL, target_ref="d")])
        self.assertEqual(sim.observe_mind("a")["goals"][0]["target_ref"], "d")


class PersonalResourceReferenceTest(TestCase):
    def test_r07_resolves_observed_alias_and_rejects_unknown_or_private_alias(self):
        sim = world(extra_resources=[material("own", "a")])
        alias, = [row["item_ref"] for row in sim.observe_mind("a")["own_resources"]["materials"]]
        self.assertEqual(sim.resolve_mind_resource_ref("a", alias), "own")
        sim.set_mind_goals("a", [dict(GOAL, target_ref=alias)])
        for target in ("stock:missing", "stock:herbs", "commitment.1.delivery", "received_delivery.1"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                sim.resolve_mind_resource_ref("a", target)

    def test_r07_visible_delivery_alias_is_independent_of_hidden_transaction_number(self):
        left, right = world(), world()
        hide_trade_number(right)
        resolved = []
        for sim in (left, right):
            terms = launch(sim)
            submit(sim, "a", "trade.complete", terms, "complete")
            alias, = [row["item_ref"] for row in sim.observe_mind("a")["own_resources"]["materials"]]
            self.assertEqual(alias, "commitment.1.delivery")
            raw = sim.resolve_mind_resource_ref("a", alias)
            self.assertEqual(raw, terms["transaction_ref"] + ".delivery")
            with self.assertRaises(ValueError):
                sim.set_mind_goals("a", [dict(GOAL, target_ref=raw)])
            sim.set_mind_goals("a", [dict(GOAL, target_ref=alias)])
            resolved.append(raw)
        self.assertNotEqual(*resolved)
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))

    def test_r07_indirect_delivery_alias_is_not_reassigned_after_transfer(self):
        sim = world(extra_resources=[material("tx.9.delivery", "a"),
                                     material("tx.11.delivery", "a")])
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.1"), "tx.9.delivery")
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.2"), "tx.11.delivery")
        sim.transfer_resources([dict(resource_ref="tx.9.delivery", owner_ref="a", recipient_ref="c", quantity=3)],
                               command_id="trade-away")
        sim.set_mind_goals("a", [dict(GOAL, target_ref="received_delivery.1")])
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.1"), "tx.9.delivery")
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.2"), "tx.11.delivery")
        self.assertEqual([row["item_ref"] for row in sim.observe_mind("a")["own_resources"]["materials"]],
                         ["received_delivery.2"])

    def test_r07_host_can_disclose_a_delivery_without_exposing_its_global_number(self):
        projections = []
        for hidden in (False, True):
            sim = world()
            if hidden:
                hide_trade_number(sim)
            terms = launch(sim)
            submit(sim, "a", "trade.complete", terms, "complete")
            raw = terms["transaction_ref"] + ".delivery"
            sim.publish_mind_notice(["c"], notice("delivery-known", subject_ref=raw))
            view = sim.observe_mind("c")
            subject = view["beliefs"][0]["subject_ref"]
            self.assertEqual(subject, "disclosed:delivery-known")
            self.assertEqual(sim.resolve_mind_resource_ref("c", subject), raw)
            with self.assertRaises(ValueError):
                sim.resolve_mind_resource_ref("d", subject)
            sim.set_mind_goals("c", [dict(GOAL, target_ref=subject)])
            projections.append(sim.observe_mind("c"))
        # c also made the hidden offer in the second case; compare recipients' resource evidence and goals.
        self.assertEqual(projections[0]["beliefs"], projections[1]["beliefs"])
        self.assertEqual(projections[0]["goals"], projections[1]["goals"])

    def test_r07_authority_names_cannot_occupy_the_personal_alias_namespace(self):
        sim = world(extra_resources=[material("stock:own", "a")])
        self.assertEqual(sim.resolve_mind_resource_ref("a", "stock:stock:own"), "stock:own")
        with self.assertRaises(ValueError):
            sim.resolve_mind_resource_ref("a", "stock:own")
        sim.set_mind_goals("a", [dict(GOAL, target_ref="stock:stock:own")])
        created = sim.change_resources("create", [dict(material("own", "a"), operation="generate")])
        self.assertEqual(created["decision"], "accepted")
        self.assertEqual(sim.resolve_mind_resource_ref("a", "stock:own"), "own")
        self.assertEqual(sim.resolve_mind_resource_ref("a", "stock:stock:own"), "stock:own")
        self.assertEqual(sim.observe_mind("a")["goals"][0]["target_ref"], "stock:stock:own")

    def test_r10_committed_transfer_gives_recipient_a_stable_private_alias(self):
        first, second = "tx.19.delivery", "tx.7.delivery"
        sim = world(extra_resources=[material(first, "b"), material(second, "b")])

        def transfer(key, ref, owner, recipient):
            return sim.change_resources(key, [dict(operation="transfer", resource_ref=ref,
                                                  owner_ref=owner, recipient_ref=recipient, quantity=3)])

        def inventory(actor):
            return sim.observe_mind(actor)["own_resources"]["materials"]

        alias = "received_delivery.1"
        self.assertEqual(inventory("a"), [])
        with self.assertRaises(ValueError):
            sim.resolve_mind_resource_ref("a", alias)

        receipt = transfer("give-first", first, "b", "a")
        self.assertEqual(receipt["decision"], "accepted")
        event, = sim.audit_events(actor_ref="a", kind="resource_changed")
        self.assertEqual([event["event_ref"]], receipt["event_refs"])
        self.assertEqual(event["data"]["after"][first]["owner_ref"], "a")
        self.assertEqual(inventory("a"), [dict(item_ref=alias, available_quantity=3, reserved_quantity=0)])
        self.assertEqual(sim.resolve_mind_resource_ref("a", alias), first)
        with self.assertRaises(ValueError):
            sim.resolve_mind_resource_ref("c", alias)

        self.assertEqual(transfer("give-first", first, "b", "a"), receipt)
        self.assertEqual(sim.audit_events(actor_ref="a", kind="resource_changed"), [event])
        self.assertEqual(len(inventory("a")), 1)
        self.assertEqual(transfer("relay-first", first, "a", "c")["decision"], "accepted")
        self.assertEqual(inventory("a"), [])
        recipient_alias, = [row["item_ref"] for row in inventory("c")]
        self.assertEqual(sim.resolve_mind_resource_ref("c", recipient_alias), first)

        self.assertEqual(transfer("give-second", second, "b", "a")["decision"], "accepted")
        self.assertEqual(inventory("a"), [dict(item_ref="received_delivery.2", available_quantity=3,
                                             reserved_quantity=0)])
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.2"), second)
        self.assertEqual(sim.resolve_mind_resource_ref("a", alias), first)
        events = sim.audit_events(kind="resource_changed")
        self.assertEqual(transfer("give-first", first, "b", "a"), receipt)
        self.assertEqual(sim.audit_events(kind="resource_changed"), events)
        self.assertEqual(len(events), 3)
        for private_ref in (alias, "received_delivery.2", first):
            with self.assertRaises(ValueError):
                sim.resolve_mind_resource_ref("d", private_ref)
        sim.validate_integrity()


def transfer_batch(sim, command_id, rows, owner="b", recipient="a"):
    return sim.change_resources(command_id, [
        dict(operation="transfer", resource_ref=row["resource_ref"], owner_ref=owner,
             recipient_ref=recipient, quantity=row["quantity"])
        for row in rows
    ])


class ResourceAcquisitionOrderTest(TestCase):
    def assert_acquisitions(self, sim, actor, rows, first=1):
        stocks = {row["resource_ref"]: row for row in sim.snapshot()["world"]["resources"]}
        for index, row in enumerate(rows, first):
            ref = sim.resolve_mind_resource_ref(actor, f"received_delivery.{index}")
            self.assertEqual(ref, row["resource_ref"])
            self.assertEqual(stocks[ref], dict(row, owner_ref=actor))

    def assert_double_batch(self, ids_per_world, quantities=(3, 3), sites=("hall", "hall")):
        views = []
        for refs in ids_per_world:
            rows = [material(ref, "b", quantity, site) for ref, quantity, site in zip(refs, quantities, sites, strict=True)]
            sim = world(extra_resources=rows, sites=("hall", "annex"))
            result = transfer_batch(sim, "batch", rows)
            self.assertEqual(result["decision"], "accepted")
            event, = sim.audit_events(kind="resource_changed")
            self.assertEqual([row["resource_ref"] for row in event["data"]["postings"]
                              if row["account_ref"] == "a" and row["quantity_delta"] > 0], list(refs))
            self.assert_acquisitions(sim, "a", rows)
            views.append(sim.observe_mind("a"))
        self.assertEqual(*views)

    def test_r12_same_event_batch_uses_posting_order_across_worlds(self):
        self.assert_double_batch((("tx.17.delivery", "tx.5.delivery"), ("tx.31.delivery", "tx.29.delivery")))

    def test_r12_reversed_hidden_numbers_do_not_swap_personal_identities(self):
        self.assert_double_batch((("tx.5.delivery", "tx.17.delivery"), ("tx.17.delivery", "tx.5.delivery")))

    def test_r12_reversed_global_numbers_keep_location_quantity_and_kind(self):
        self.assert_double_batch((("tx.17.delivery", "tx.5.delivery"), ("tx.5.delivery", "tx.17.delivery")),
                                 quantities=(2, 7), sites=("hall", "annex"))

    def test_r12_successive_batches_keep_old_aliases_and_number_new_ones(self):
        batches = [[material(f"tx.{num}.delivery", "b") for num in nums]
                   for nums in ((80, 31), (19, 2))]
        rows = batches[0] + batches[1]
        sim = world(extra_resources=rows)
        for index, batch in enumerate(batches):
            self.assertEqual(transfer_batch(sim, f"batch.{index}", batch)["decision"], "accepted")
            self.assert_acquisitions(sim, "a", rows[: (index + 1) * 2])
        self.assertEqual(len(sim.observe_mind("a")["own_resources"]["materials"]), 4)

    def test_r12_retransfer_uses_separate_personal_maps_and_keeps_sender_history(self):
        left = material("tx.19.delivery", "b")
        right = material("tx.7.delivery", "b")
        private = material("tx.3.delivery", "c")
        sim = world(extra_resources=[left, right, private, material("a-private", "a"), material("c-private", "c")])
        self.assertEqual(transfer_batch(sim, "batch", [left, right])["decision"], "accepted")
        self.assert_acquisitions(sim, "a", [left, right])
        self.assertEqual(transfer_batch(sim, "relay", [left], owner="a", recipient="c")["decision"], "accepted")
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.1"), left["resource_ref"])
        self.assertEqual([row["item_ref"] for row in sim.observe_mind("a")["own_resources"]["materials"]],
                         ["received_delivery.2", "stock:a-private"])
        self.assert_acquisitions(sim, "c", [private, left])
        self.assertEqual(sim.resolve_mind_resource_ref("a", "received_delivery.2"), right["resource_ref"])
        with self.assertRaises(ValueError):
            sim.resolve_mind_resource_ref("c", right["resource_ref"])
        with self.assertRaises(ValueError):
            sim.resolve_mind_resource_ref("a", private["resource_ref"])
        for actor, private_alias in (("a", "stock:c-private"), ("c", "stock:a-private")):
            with self.subTest(actor=actor), self.assertRaises(ValueError):
                sim.resolve_mind_resource_ref(actor, private_alias)
        self.assertEqual(transfer_batch(sim, "return", [left], owner="c", recipient="a")["decision"], "accepted")
        self.assert_acquisitions(sim, "a", [left, right])
        self.assertEqual(sim.resolve_mind_resource_ref("c", "received_delivery.2"), left["resource_ref"])

    def test_r12_initial_inventory_order_is_host_order_across_worlds(self):
        views = []
        for refs in (("tx.31.delivery", "tx.5.delivery"), ("tx.5.delivery", "tx.31.delivery")):
            rows = [material(ref, "a", qty, site) for ref, qty, site in zip(refs, (8, 2), ("hall", "annex"), strict=True)]
            sim = world(extra_resources=rows, sites=("hall", "annex"))
            self.assert_acquisitions(sim, "a", rows)
            views.append(sim.observe_mind("a"))
        self.assertEqual(*views)

    def test_r12_replay_does_not_append_event_or_allocate_an_alias(self):
        rows = [material(f"tx.{num}.delivery", "b") for num in (9, 6, 2)]
        sim = world(extra_resources=rows)
        initial = transfer_batch(sim, "same", rows[:2])
        self.assertEqual(initial["decision"], "accepted")
        before = sim.observe_mind("a")
        events = sim.events_after()
        self.assertEqual(transfer_batch(sim, "same", rows[:2]), initial)
        self.assertEqual(sim.events_after(), events)
        self.assertEqual(sim.observe_mind("a"), before)
        self.assertEqual(transfer_batch(sim, "next", rows[2:])["decision"], "accepted")
        self.assert_acquisitions(sim, "a", rows)

    def test_r12_trade_settlements_keep_owned_postings_and_direct_delivery_local(self):
        views = []
        for hidden, refs in ((False, ("tx.19.delivery", "tx.7.delivery")),
                             (True, ("tx.7.delivery", "tx.19.delivery"))):
            rows = [material(ref, "b", qty) for ref, qty in zip(refs, (3, 2), strict=True)]
            sim = world(extra_resources=rows)
            if hidden:
                hide_trade_number(sim)
            cases = [(row["resource_ref"], row["quantity"]) for row in rows] + [("herbs", 2)]
            for index, (item, qty) in enumerate(cases):
                terms = launch(sim, prefix=f"trade.{index}.", item_ref=item, quantity=qty, price_stones=2)
                submit(sim, "a", "trade.complete", terms, f"trade.{index}.complete")
                event = sim.events_after()[-1]
                self.assertEqual(event["kind"], "transaction_transition")
                raw = item if index < 2 else terms["transaction_ref"] + ".delivery"
                owned_credits = [(row["account_ref"], row["resource_ref"]) for row in event["data"]["event"]["resource_deltas"]
                                 if row["bucket"] == "owned" and row["quantity_delta"] > 0]
                self.assertEqual(owned_credits, [("b", "wallet.b"), ("a", raw)])
                if index < 2:
                    self.assert_acquisitions(sim, "a", rows[:index + 1])
                else:
                    self.assertEqual(sim.resolve_mind_resource_ref("a", "commitment.3.delivery"), raw)
                    with self.assertRaises(ValueError):
                        sim.resolve_mind_resource_ref("a", raw)
            self.assertEqual(sim.observe_mind("b")["own_resources"]["spirit_stones"], 26)
            sim.validate_integrity()
            views.append(sim.observe_mind("a"))
        self.assertEqual(*views)
