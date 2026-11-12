"""Run the same deterministic 20-person headless acceptance from unittest or CLI."""

import json
from unittest import TestCase

from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy import goal


def smoke():
    people = [f"npc.{i:02}" for i in range(20)]
    researchers = set(people[::2])
    world = WorldRuntime(
        actors=[dict(actor_ref=ref, site_ref="hall", age_s=25, remaining_lifespan_s=100) for ref in people],
        sites=["hall"], resources=[], research_sites={"lecture": "hall"}, public_research_topics=["lecture"],
        collective_owners=[dict(owner_ref="academy", kind="organization")], organization_catalog={},
        actor_minds={ref: {"goals":[goal("knowledge" if ref in researchers else "cultivation")]} for ref in people},
    )
    world.change_organization("rule", "record", dict(kind="rule", ref="lecture.v1", rule_ref="lecture.policy",
        organization_ref="academy", scope_ref="lecture", template="knowledge.research", audience="all",
        effect="require_permission", permission_key="lecture.access"))
    for ref in people:
        if ref not in researchers:
            continue
        world.change_organization(f"join.{ref}", "record", dict(kind="membership", ref=f"member.{ref}",
            actor_ref=ref, organization_ref="academy", membership_kind="student"))
        world.change_organization(f"grant.{ref}", "record", dict(kind="permission", ref=f"access.{ref}",
            actor_ref=ref, organization_ref="academy", permission_key="lecture.access", scope_ref="lecture"))
    steps = {ref: world.autonomous_step(ref, f"act.{ref}") for ref in people}
    world.advance(3)
    world.validate_integrity()
    events = world.events_after()
    return dict(actors=len(people), accepted=sum(s["receipt"]["decision"] == "accepted" for s in steps.values()),
                completed=sum(len(world.observe(ref)["activity_results"]) for ref in people),
                governed_research=sum("organization_basis" in event for event in events),
                practice_actions=sum(step["candidate"]["template"] == "cultivation.practice" for step in steps.values()),
                authority_events=len(events), at_s=world.time_status()["at_s"])


class AutonomousSmokeTest(TestCase):
    def test_twenty_people_act_and_finish_headlessly(self):
        self.assertEqual(smoke(), dict(actors=20, accepted=20, completed=20, governed_research=10,
                                       practice_actions=10, authority_events=61, at_s=3))


if __name__ == "__main__":
    print(json.dumps(smoke(), indent=2))
