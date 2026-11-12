from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from jsonschema import Draft202012Validator

from npc_training.contract import read_json
from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy import goal
from p1_tests.test_transactions import command


def world(*, governed=True):
    return WorldRuntime(
        actors=[dict(actor_ref=ref, site_ref="hall", age_s=24, remaining_lifespan_s=100)
                for ref in ("a", "b", "c")],
        sites=["hall", "archive"], resources=[], public_research_topics=["scroll", "open-scroll"],
        research_sites={"scroll": "hall", "open-scroll": "hall"},
        collective_owners=[dict(owner_ref=ref, kind="organization") for ref in ("sect", "hall-guild")],
        organization_catalog={"factions": ["alliance"], "traditions": ["sword"],
                              "groups": ["villagers"]} if governed else None,
        actor_minds={"a": {"goals": [goal("knowledge")]}, "b": {"goals": [goal("knowledge")]}},
    )


def save(sim, kind, ref, **fields):
    return sim.change_organization(f"save.{ref}", "record", dict(kind=kind, ref=ref, **fields))


def join(sim, person="a", org="sect", ref="member"):
    return save(sim, "membership", ref, actor_ref=person, organization_ref=org, membership_kind="disciple")


def rule(sim, ref="scroll.rule.v1", effect="require_permission", *, rule_ref="scroll.rule"):
    return save(sim, "rule", ref, rule_ref=rule_ref, organization_ref="sect", scope_ref="scroll",
                template="knowledge.research", audience="all", effect=effect,
                permission_key="read-scroll" if effect=="require_permission" else None)


def grant(sim, ref="permission", scope="scroll", at=None):
    return save(sim, "permission", ref, actor_ref="a", organization_ref="sect", scope_ref=scope,
                permission_key="read-scroll", valid_to_s=at)


def disclose(sim, ref, record, *recipients, **options):
    return sim.change_organization(ref, "disclose", dict(ref=ref, record_ref=record,
                         recipient_refs=list(recipients), source_ref="sect", **options))


def read(sim, command_id, actor="a", topic="scroll", terms=None):
    action = {"subject_ref":topic, "activity_s":2, **(terms or {})}
    return sim.submit(actor, command(sim, actor, "knowledge.research", action, command_id))


class OrganizationContextTest(TestCase):
    def test_membership_history_and_multiple_organizations(self):
        sim = world()
        joined = join(sim)
        join(sim, org="hall-guild", ref="guild-member")
        self.assertEqual(len(sim.observe_organization_context("a")["claims"]), 2)
        sim.advance(3)
        sim.change_organization("leave", "close", {"ref":"member"})
        records = sim.snapshot()["organization_state"]["records"]
        self.assertEqual(records["member"]["valid_to_s"], 3)
        self.assertIsNone(records["guild-member"]["valid_to_s"])
        self.assertEqual(records["member"]["source_event_ref"], joined["event_refs"][0])
        self.assertEqual(sim.observe_organization_context("b")["claims"], [])
        sim.validate_integrity()

    def test_permission_grant_revoke_scope_and_expiry_control_authority(self):
        sim = world()
        join(sim)
        rule(sim)
        self.assertEqual(read(sim, "no-grant")["reason"], "organization_access_denied")
        grant(sim, "wrong-scope", scope="open-scroll")
        self.assertEqual(read(sim, "wrong-scope")["reason"], "organization_access_denied")
        grant(sim, at=6)
        ok = read(sim, "allowed")
        self.assertEqual(ok["decision"], "accepted")
        event = sim.events_after()[-1]
        self.assertEqual(event["organization_basis"]["permission_refs"], ["permission"])
        self.assertEqual(event["organization_basis"]["rules"], [{"ref":"scroll.rule.v1", "revision":1}])
        sim.advance(2)
        sim.change_organization("revoke", "close", {"ref":"permission"})
        self.assertEqual(read(sim, "revoked")["reason"], "organization_access_denied")
        grant(sim, "temp", at=3)
        sim.advance(3)
        self.assertEqual(read(sim, "expired")["reason"], "organization_access_denied")
        self.assertEqual(read(sim, "unrestricted", topic="open-scroll")["decision"], "accepted")
        sim.validate_integrity()

    def test_rule_revision_remains_private_until_directed_disclosure(self):
        left, right = world(), world()
        rule(right)
        self.assertEqual(left.observe_planning("a"), right.observe_planning("a"))
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        disclose(right, "a-notice", "scroll.rule.v1", "a")
        self.assertNotEqual(left.observe_organization_context("a"), right.observe_organization_context("a"))
        self.assertEqual(left.plan_actions("b"), right.plan_actions("b"))
        risk = next(c for c in right.plan_actions("a")["candidates"]
                    if c["terms"].get("subject_ref") == "scroll")
        self.assertIn("known_organization_rule", risk["risk_factors"])
        right.advance(2)
        rule(right, "scroll.rule.v2", "deny")
        disclose(right, "b-notice", "scroll.rule.v2", "b", available_at_s=3)
        self.assertEqual(right.observe_organization_context("b")["claims"], [])
        right.advance(3)
        old, = right.observe_organization_context("a")["claims"]
        new, = right.observe_organization_context("b")["claims"]
        self.assertEqual((old["revision"], new["revision"]), (1, 2))
        self.assertEqual((old["value"]["effect"], new["value"]["effect"]), ("require_permission", "deny"))
        records = right.snapshot()["organization_state"]["records"]
        self.assertEqual(records["scroll.rule.v1"]["valid_to_s"], 2)
        self.assertIsNone(records["scroll.rule.v2"]["valid_to_s"])
        right.validate_integrity()

    def test_affiliation_appointment_and_label_are_independent(self):
        sim = world()
        join(sim)
        save(sim, "affiliation", "actual", subject_ref="a", faction_ref="alliance", identity_ref="legate")
        save(sim, "appointment", "post", actor_ref="a", organization_ref="sect", role_ref="archivist")
        rule(sim, effect="allow")
        before = sim.observe_planning("a"), sim.plan_actions("a"), sim.snapshot()["organization_state"]["records"]
        sim.change_organization("label", "label", {"subject_ref":"a","label":"正道","issuer_ref":"sect"})
        sim.change_organization("relabel", "label", {"subject_ref":"a","label":"魔道","issuer_ref":"sect"})
        self.assertEqual((sim.observe_planning("a"), sim.plan_actions("a"),
                          sim.snapshot()["organization_state"]["records"]), before)
        self.assertEqual(sim.snapshot()["organization_state"]["labels"]["a"]["label"], "魔道")
        self.assertTrue({c["kind"] for c in before[0]["organization"]["claims"]} >= {"affiliation", "appointment"})

    def test_tradition_awareness_learning_and_mastery_are_distinct(self):
        sim = world()
        sim.change_organization("rumor", "disclose_tradition",
            dict(ref="heard", tradition_ref="sword", recipient_refs=["a"], source_ref="sect"))
        self.assertNotIn("tradition_mastery", {c["kind"] for c in sim.observe_organization_context("a")["claims"]})
        self.assertEqual(sim.observe_organization_context("b")["claims"], [])
        save(sim, "tradition_mastery", "learn", actor_ref="a", tradition_ref="sword", level="learned")
        sim.advance(1)
        save(sim, "tradition_mastery", "master", actor_ref="a", tradition_ref="sword", level="mastered")
        records = sim.snapshot()["organization_state"]["records"]
        self.assertEqual(records["learn"]["valid_to_s"], 1)
        self.assertEqual(records["master"]["level"], "mastered")
        validator = Draft202012Validator(read_json("organization_context.schema.json"))
        validator.check_schema(validator.schema)
        validator.validate(sim.observe_organization_context("a"))
        self.assertFalse(validator.is_valid(dict(sim.observe_organization_context("a"), secret_records=records)))
        sim.validate_integrity()

    def test_reputation_is_independent_per_group_and_private_without_disclosure(self):
        sim = world()
        save(sim, "reputation", "sect.rating", subject_ref="a", evaluator_group_ref="sect",
             dimension="reliability", value=.6, evidence_refs=[])
        save(sim, "reputation", "village.rating", subject_ref="a", evaluator_group_ref="villagers",
             dimension="reliability", value=-.3, evidence_refs=[])
        self.assertEqual(sim.observe_organization_context("a")["claims"], [])
        disclose(sim, "sect-rating", "sect.rating", "a")
        disclose(sim, "village-rating", "village.rating", "a")
        claims = sim.observe_organization_context("a")["claims"]
        self.assertEqual({r["value"]["evaluator_group_ref"]: r["value"]["value"] for r in claims},
                         {"sect":.6, "villagers":-.3})

    def test_forged_terms_and_historical_witness_are_rejected(self):
        sim = world()
        join(sim)
        rule(sim)
        forged = read(sim, "forged", terms={"permission_ref":"permission"})
        self.assertEqual(forged["decision"], "rejected")
        grant(sim)
        self.assertEqual(read(sim, "valid")["decision"], "accepted")
        sim.advance(2)
        sim.change_organization("revoke", "close", {"ref":"permission"})
        snapshot, history = sim.snapshot(), sim.events_after()
        sim.validate_integrity(snapshot, events=history)
        for alteration in ("forged_ref", "missing", "wrong_revision", "substituted_topic"):
            mutated = deepcopy(history)
            event = next(row for row in mutated if row["kind"] == "activity_started")
            if alteration == "missing":
                event.pop("organization_basis")
            elif alteration == "forged_ref":
                event["organization_basis"]["permission_refs"] = ["forged"]
            elif alteration == "wrong_revision":
                event["organization_basis"]["rules"][0]["revision"] = 2
            else:
                event["organization_basis"] = dict(site_ref="hall", subject_ref="open-scroll",
                                                   rules=[], permission_refs=[])
            with self.subTest(alteration=alteration), self.assertRaises(ValueError):
                sim.validate_integrity(snapshot, events=mutated)

    def test_failed_journal_append_rolls_back_authority_and_retry_is_idempotent(self):
        sim = world()
        before = sim.snapshot(), sim.events_after()
        with patch.object(sim, "_append", side_effect=RuntimeError("injected failure")):
            with self.assertRaises(RuntimeError):
                join(sim)
        self.assertEqual((sim.snapshot(), sim.events_after()), before)
        result = join(sim)
        self.assertEqual(join(sim), result)
        self.assertEqual(len(sim.events_after()), 1)
        with self.assertRaises(ValueError):
            join(sim, person="b")
        self.assertEqual(len(sim.events_after()), 1)
        sim.validate_integrity()


    def test_leaving_ends_effective_grants_and_rejoining_requires_a_new_grant(self):
        sim = world()
        join(sim)
        rule(sim)
        grant(sim)
        self.assertEqual(read(sim, "first")["decision"], "accepted")
        sim.advance(2)
        sim.change_organization("leave", "close", {"ref":"member"})
        join(sim, ref="new-membership")
        self.assertEqual(read(sim, "old-grant")["reason"], "organization_access_denied")
        grant(sim, ref="renewed")
        self.assertEqual(read(sim, "new-grant")["decision"], "accepted")
        schema = read_json("organization_context.schema.json")
        Draft202012Validator(schema).validate(sim.observe_organization_context("a"))
        Draft202012Validator({"$ref":"#/$defs/authority_state","$defs":schema["$defs"]}).validate(
            sim.snapshot()["organization_state"])
        sim.validate_integrity()

    def test_actor_command_cannot_mutate_registry_and_same_second_rule_revision_is_auditable(self):
        sim = world()
        join(sim)
        rule(sim, effect="allow")
        forged = sim.submit("a", command(sim, "a", "organization.record",
                                       {"kind":"permission", "ref":"forged"}, "forged-org"))
        self.assertEqual(forged["decision"], "rejected")
        self.assertEqual(read(sim, "old-version")["decision"], "accepted")
        rule(sim, "scroll.rule.v2", "deny")
        self.assertEqual(read(sim, "new-version", actor="b")["reason"], "organization_access_denied")
        sim.advance(2)
        sim.validate_integrity()


    def test_investigation_does_not_disclose_protected_topic_location(self):
        from p1_tests.test_autonomy import fact, run_choice
        from npc_training.world_runtime import WorldRuntime

        def run(location, restricted):
            sim = WorldRuntime(
                actors=[dict(actor_ref="a", site_ref="hall", age_s=20, remaining_lifespan_s=30)],
                sites=["hall", "elsewhere"], research_sites={"scroll": location}, resources=[],
                collective_owners=[dict(owner_ref="sect", kind="organization")], organization_catalog={},
                actor_minds={"a": {"goals":[goal("knowledge")]}},
            )
            if restricted:
                rule(sim, effect="deny")
            sim.publish_mind_notice(["a"], fact("rumor", "scroll", "research_topic", None))
            batch = sim.plan_actions("a")
            run_choice(self, sim, "a", "knowledge.investigate", "inspect")
            sim.validate_integrity()
            return batch, sim.observe_mind("a")

        self.assertEqual(run("hall", True), run("elsewhere", False))
