"""V1.2 §11.2 complete 20-actor, 3-site minimal cultivation world and cross-process continuation."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .actor_mind import DEFINITIONS, _default_profile
from .p1_smoke import Trace, _require, _stock, _terms
from .versioning import digest_json
from .world_runtime import WorldRuntime


TRAITS = tuple(DEFINITIONS["personality"]["required"])
VALUES = tuple(DEFINITIONS["values"]["required"])
MORAL_SUMMARY_KEYS = tuple(DEFINITIONS["morality"]["properties"]["summary"]["required"])
SITES = ("sect", "market", "valley")


def _goal(ref, kind, *, target_ref=None, activation=0.75, importance=0.75, progress=0.0,
          deadline_s=None, attainability=0.85, reserved_time_s=0):
    return dict(
        ref=ref, kind=kind, target_ref=target_ref, activation=activation, importance=importance,
        progress=progress, status="active", deadline_s=deadline_s, precondition_refs=[],
        attainability=attainability, reserved_time_s=reserved_time_s,
    )


def _actor_profile(index, actors):
    """Build 20 distinct, non-default 15-trait + 10-value + morality + dual-goal profiles."""
    # Deterministic varied traits (range 22..88, never all-50, guaranteed unique per index)
    personality = {
        trait: 22 + ((index * 17 + t_idx * 13 + (index * t_idx) % 7) % 67)
        for t_idx, trait in enumerate(TRAITS)
    }
    values = {
        val: 18 + ((index * 23 + v_idx * 19 + (index + v_idx) * 5) % 73)
        for v_idx, val in enumerate(VALUES)
    }
    summary = {
        key: round(0.15 + (((index * 11 + m_idx * 7) % 15) / 20.0), 3)
        for m_idx, key in enumerate(MORAL_SUMMARY_KEYS)
    }
    # Diverse moral principles across the 20 cultivators (not tied to sect labels)
    mode_cycle = index % 4
    if mode_cycle == 0:
        principles = [
            {"method": "deception", "mode": "absolute", "exception_evidence_refs": []},
            {"method": "unconsented_cost", "mode": "absolute", "exception_evidence_refs": []},
        ]
    elif mode_cycle == 1:
        principles = [
            {"method": "coercion", "mode": "absolute", "exception_evidence_refs": []},
            {"method": "unconsented_cost", "mode": "permissive", "exception_evidence_refs": []},
        ]
    elif mode_cycle == 2:
        principles = [
            {"method": "deception", "mode": "conditional", "exception_evidence_refs": [f"exc.{index:02}"]},
            {"method": "breach", "mode": "absolute", "exception_evidence_refs": []},
        ]
    else:
        principles = [
            {"method": "deception", "mode": "permissive", "exception_evidence_refs": []},
            {"method": "coercion", "mode": "permissive", "exception_evidence_refs": []},
        ]

    # At least 2 valid, potentially conflicting goals per NPC with distinct priorities/deadlines
    goal_pairs = [
        (_goal(f"g.{index:02}.1", "knowledge", activation=0.85, importance=0.85, deadline_s=240),
         _goal(f"g.{index:02}.2", "resources", activation=0.70, importance=0.75, deadline_s=300)),
        (_goal(f"g.{index:02}.1", "resources", activation=0.90, importance=0.80, deadline_s=180),
         _goal(f"g.{index:02}.2", "cultivation", activation=0.65, importance=0.78, deadline_s=360)),
        (_goal(f"g.{index:02}.1", "cultivation", activation=0.82, importance=0.88, deadline_s=200),
         _goal(f"g.{index:02}.2", "security", activation=0.60, importance=0.72, deadline_s=None)),
        (_goal(f"g.{index:02}.1", "duty", activation=0.78, importance=0.84, deadline_s=220),
         _goal(f"g.{index:02}.2", "cultivation", activation=0.72, importance=0.70, deadline_s=None)),
        (_goal(f"g.{index:02}.1", "relationships", activation=0.76, importance=0.74, deadline_s=260),
         _goal(f"g.{index:02}.2", "resources", activation=0.80, importance=0.82, deadline_s=280)),
        (_goal(f"g.{index:02}.1", "exploration", activation=0.84, importance=0.76, deadline_s=250),
         _goal(f"g.{index:02}.2", "knowledge", activation=0.74, importance=0.86, deadline_s=320)),
    ]
    g1, g2 = deepcopy(goal_pairs[index % len(goal_pairs)])
    # Ensure key scenario roles have matching active goals while still keeping >= 2 goals
    if index in (0, 1, 2):  # sect researchers/cultivators
        g1 = _goal(f"g.{index:02}.1", "knowledge", activation=0.88, importance=0.85, deadline_s=200 + index * 15)
        g2 = _goal(f"g.{index:02}.2", "cultivation", activation=0.70, importance=0.75, deadline_s=300)
    elif index in (7, 8):  # market traders competing for contested herb.spirit (urgent resources goal vs secondary cultivation)
        g1 = _goal(f"g.{index:02}.1", "resources", activation=0.98, importance=0.96, deadline_s=20 + index)
        g2 = _goal(f"g.{index:02}.2", "cultivation", activation=0.25, importance=0.30, deadline_s=400)
    elif index in (9, 10):  # market borrowers competing for shared furnace
        g1 = _goal(f"g.{index:02}.1", "resources", activation=0.90, importance=0.86, deadline_s=180 + index * 10)
        g2 = _goal(f"g.{index:02}.2", "cultivation", activation=0.68, importance=0.74, deadline_s=340)
    elif index == 11:  # low-stone blocked cultivator -> falls back to cultivation
        g1 = _goal(f"g.{index:02}.1", "resources", activation=0.92, importance=0.90, deadline_s=160)
        g2 = _goal(f"g.{index:02}.2", "cultivation", activation=0.75, importance=0.78, deadline_s=260)
    elif index in (12, 13):  # market sellers: active cultivation + resources goals
        g1 = _goal(f"g.{index:02}.1", "cultivation", activation=0.88, importance=0.86, deadline_s=240)
        g2 = _goal(f"g.{index:02}.2", "resources", activation=0.70, importance=0.72, deadline_s=320)
    elif index in (14, 15):  # valley investigators/explorers
        g1 = _goal(f"g.{index:02}.1", "knowledge", activation=0.86, importance=0.84, deadline_s=220)
        g2 = _goal(f"g.{index:02}.2", "exploration", activation=0.72, importance=0.76, deadline_s=290)
    elif index in (16, 17):  # travelers valley -> market/sect
        g1 = _goal(f"g.{index:02}.1", "exploration", activation=0.88, importance=0.82, deadline_s=210)
        g2 = _goal(f"g.{index:02}.2", "cultivation", activation=0.62, importance=0.70, deadline_s=350)

    # Directed initial relationships (distinct peer, updated_at_s=0)
    peer = "npc.12" if index == 8 else actors[(index + 1) % len(actors)]
    trust = 0.6 if index == 8 else round(-0.4 + ((index * 7) % 10) * 0.1, 2)
    affinity = 0.4 if index == 8 else round(-0.2 + ((index * 5) % 8) * 0.1, 2)
    relationships = [dict(
        peer_ref=peer, trust=trust, affinity=affinity, respect=0.2,
        favor=0.0, obligation=0.0, hostility=max(0.0, -trust), updated_at_s=0,
    )]

    profile = _default_profile()
    profile.update(
        personality=personality,
        values=values,
        morality=dict(summary=summary, principles=principles),
        goals=[g1, g2],
        relationships=relationships,
    )
    return profile


def build_minimal_world_checkpoint(seed=17):
    """Build the 20-actor 3-site world, run phase 1 (with live in-flight tx/activities), ready to save."""
    actors = [f"npc.{i:02}" for i in range(20)]
    # Distribute across all 3 sites: sect (00..02,05,06), market (03,04,07..13), valley (14..19)
    site_of = {
        ref: ("market" if i in (3, 4) else SITES[0 if i < 7 else 1 if i < 14 else 2])
        for i, ref in enumerate(actors)
    }
    actor_rows = [
        dict(
            actor_ref=ref,
            site_ref=site_of[ref],
            age_s=60 + i * 5,
            remaining_lifespan_s=180 + (i % 5) * 40,
        )
        for i, ref in enumerate(actors)
    ]

    # Diverse wallets (npc.11 intentionally has 0 stones to trigger resource-shortage blockage)
    resources = [
        _stock(f"wallet.{ref}", ref, "spirit_stones", 0 if ref == "npc.11" else 16 + (i % 6) * 4, None)
        for i, ref in enumerate(actors)
    ]
    # Shared alchemy furnaces + tradable materials across sites + hidden stock
    resources.extend([
        _stock("furnace.shared", "npc.03", "furnace", 1, "market"),
        _stock("furnace.alt", "npc.04", "furnace", 1, "market"),
        _stock("herb.spirit", "npc.12", "cultivation_material", 1, "market"),  # contested qty=1
        _stock("herb.backup", "npc.13", "cultivation_material", 3, "market"),
        _stock("ore.jade", "npc.05", "cultivation_material", 2, "sect"),
        _stock("pill.qi", "npc.06", "cultivation_material", 2, "sect"),
        _stock("herb.valley", "npc.18", "cultivation_material", 2, "valley"),
        _stock("herb.hidden", "npc.19", "cultivation_material", 0, "valley"),  # hidden empty stock
    ])

    # Conditional exception notices for actors with index % 4 == 2
    initial_notices = []
    for i, ref in enumerate(actors):
        if i % 4 == 2:
            initial_notices.append(dict(
                recipients=[ref],
                available_at_s=0,
                notice=dict(
                    ref=f"exc.{i:02}", subject_ref="sect.main", claim_key="emergency_exception",
                    claim_value=True, source_ref="sect.main", provenance="direct_message", confidence=0.9,
                ),
            ))

    actor_minds = {ref: _actor_profile(i, actors) for i, ref in enumerate(actors)}

    world = WorldRuntime(
        seed=seed,
        sites=SITES,
        actors=actor_rows,
        collective_owners=[
            {"owner_ref": "sect.main", "kind": "sect"},
            {"owner_ref": "guild.market", "kind": "organization"},
        ],
        resources=resources,
        travel_routes={
            ("sect", "market"): 2, ("market", "sect"): 2,
            ("market", "valley"): 2, ("valley", "market"): 2,
            ("sect", "valley"): 3, ("valley", "sect"): 3,
        },
        research_sites={"scripture.sect": "sect", "scripture.valley": "valley"},
        public_research_topics=["scripture.sect"],
        cooperation_goals={"joint.explore": 2},
        actor_minds=actor_minds,
        mind_notices=initial_notices,
        organization_catalog={"factions": ["正道", "魔道"], "traditions": ["dan_dao"], "groups": ["market_board"]},
    )

    # Organization rules: scripture.sect requires sect membership + permission
    world.change_organization("org.rule.sect", "record", {
        "kind": "rule", "ref": "rec.rule.sect", "rule_ref": "rule.sect.research",
        "organization_ref": "sect.main", "scope_ref": "scripture.sect",
        "template": "knowledge.research", "audience": "all",
        "effect": "require_permission", "permission_key": "sect.library",
    })
    for ref in ("npc.00", "npc.01", "npc.02", "npc.03"):
        world.change_organization(f"org.join.{ref}", "record", {
            "kind": "membership", "ref": f"mem.{ref}", "actor_ref": ref,
            "organization_ref": "sect.main", "membership_kind": "disciple",
        })
        world.change_organization(f"org.grant.{ref}", "record", {
            "kind": "permission", "ref": f"perm.{ref}", "actor_ref": ref,
            "organization_ref": "sect.main", "permission_key": "sect.library", "scope_ref": "scripture.sect",
        })
    # Disclose sect rule only to a subset of actors (epistemic diversity)
    world.change_organization("org.disclose.rule", "disclose", {
        "ref": "notice.org.rule.sect", "record_ref": "rec.rule.sect",
        "recipient_refs": ["npc.00", "npc.01", "npc.02", "npc.07"], "source_ref": "sect.main",
    })

    # Differentiated personal knowledge (epistemic asymmetry)
    # 1. Market public trade quote for herb.spirit known to npc.07, npc.08, npc.11
    world.publish_mind_notice(["npc.07", "npc.08", "npc.11"], dict(
        ref="notice.market.herb", subject_ref="herb.spirit", claim_key="trade_seller",
        claim_value="npc.12", source_ref="market", provenance="public_notice", confidence=0.9,
    ))
    world.publish_mind_notice(["npc.07", "npc.08", "npc.11"], dict(
        ref="notice.market.herb.price", subject_ref="herb.spirit", claim_key="reference_price_stones",
        claim_value=4, source_ref="market", provenance="public_notice", confidence=0.9,
    ))
    # 2. Backup seller known to npc.08 and npc.09
    world.publish_mind_notice(["npc.08", "npc.09"], dict(
        ref="notice.market.backup", subject_ref="herb.backup", claim_key="trade_seller",
        claim_value="npc.13", source_ref="market", provenance="direct_message", confidence=0.85,
    ))
    # 3. Shared furnace borrow terms known to npc.09 and npc.10; alt furnace known to npc.10
    world.publish_mind_notice(["npc.09", "npc.10"], dict(
        ref="notice.furnace.shared", subject_ref="furnace.shared", claim_key="borrow_lender",
        claim_value="npc.03", source_ref="market", provenance="public_notice", confidence=0.9,
    ))
    world.publish_mind_notice(["npc.10"], dict(
        ref="notice.furnace.alt", subject_ref="furnace.alt", claim_key="borrow_lender",
        claim_value="npc.04", source_ref="market", provenance="direct_message", confidence=0.85,
    ))
    # 4. Valley material source known only to npc.14 and npc.15
    world.publish_mind_notice(["npc.14", "npc.15"], dict(
        ref="notice.valley.herb", subject_ref="herb.valley", claim_key="trade_seller",
        claim_value="npc.18", source_ref="valley", provenance="direct_message", confidence=0.8,
    ))
    # 5. Differentiated valley rumors:
    #    - npc.14 holds an unverified relay rumor placing scripture.valley in valley
    #    - npc.15 holds only the research_subject lead + a conflicting rumor placing it in sect
    #      so npc.15 cannot research directly in valley and autonomously chooses knowledge.investigate!
    world.publish_mind_notice(["npc.14"], dict(
        ref="rumor.valley.scripture", subject_ref="scripture.valley", claim_key="research_topic",
        claim_value="valley", source_ref="npc.18", provenance="relay", confidence=0.45,
    ))
    world.publish_mind_notice(["npc.15"], dict(
        ref="rumor.valley.subject", subject_ref="scripture.valley", claim_key="research_subject",
        claim_value="scripture.valley", source_ref="npc.18", provenance="relay", confidence=0.45,
    ))
    world.publish_mind_notice(["npc.15"], dict(
        ref="rumor.valley.conflict", subject_ref="scripture.valley", claim_key="research_topic",
        claim_value="sect", source_ref="npc.05", provenance="relay", confidence=0.40,
    ))
    # 6. Travel routes known to valley/sect travelers (npc.16 -> market, npc.17 -> sect, npc.05 -> market)
    world.publish_mind_notice(["npc.16", "npc.17"], dict(
        ref="route.valley.market", subject_ref="market", claim_key="travel_seconds",
        claim_value=2, source_ref="valley", provenance="public_notice", confidence=0.9,
    ))
    world.publish_mind_notice(["npc.17"], dict(
        ref="route.valley.sect", subject_ref="sect", claim_key="travel_seconds",
        claim_value=3, source_ref="valley", provenance="public_notice", confidence=0.9,
    ))
    world.publish_mind_notice(["npc.05"], dict(
        ref="route.sect.market", subject_ref="market", claim_key="travel_seconds",
        claim_value=2, source_ref="sect", provenance="public_notice", confidence=0.9,
    ))
    # 7. Cooperation partner notice for npc.18 <-> npc.19
    world.publish_mind_notice(["npc.18"], dict(
        ref="notice.coop.19", subject_ref="joint.explore", claim_key="cooperation_partner",
        claim_value="npc.19", source_ref="valley", provenance="direct_message", confidence=0.9,
    ))

    # Record initial personality/values snapshot and initial resource totals for conservation audit
    initial_traits_values = {
        ref: (deepcopy(world.observe_mind(ref)["personality"]), deepcopy(world.observe_mind(ref)["values"]))
        for ref in actors
    }
    initial_resource_totals = {}
    for stock in world.snapshot()["world"]["resources"]:
        initial_resource_totals[stock["kind"]] = initial_resource_totals.get(stock["kind"], 0) + stock["quantity"]
    # Verify WP-03 initial dual-goal invariants across all 20 NPCs
    initial_dual_goal_check = {}
    for ref in actors:
        goals = world.observe_mind(ref)["goals"]
        kinds = {g["kind"] for g in goals}
        priorities = {(g["activation"], g["importance"], g["deadline_s"]) for g in goals}
        initial_dual_goal_check[ref] = dict(
            count=len(goals),
            all_active=all(g["status"] == "active" for g in goals),
            distinct_kinds=len(kinds) >= 2,
            distinct_priority_or_urgency=len(priorities) >= 2,
        )
        _require(all(initial_dual_goal_check[ref].values()) and len(goals) >= 2,
                 f"WP-03 initial dual-goal invariant failed for {ref}: {initial_dual_goal_check[ref]}")

    trace = Trace(world)
    utility_decisions = []

    def _u_step(actor_ref, cmd_id):
        res = world.utility_step(actor_ref, cmd_id, mode="runtime")
        utility_decisions.append(dict(actor_ref=actor_ref, command_id=cmd_id,
                                      template=res["candidate"]["template"] if res["candidate"] else None,
                                      receipt=res["receipt"]))
        return res

    # Phase 1 (t=0): Every NPC participates in autonomous Utility AI decisions & starts in-flight actions/tx
    # Sect actors: npc.00..02 research scripture.sect, npc.03..06 practice/travel
    for ref in ("npc.00", "npc.01", "npc.02", "npc.03", "npc.04", "npc.05", "npc.06"):
        _u_step(ref, f"p1.u.{ref}")

    # Market actors:
    # - npc.07 inquiries then proposes trade for contested herb.spirit (qty=1)
    inquire_07 = trace.submit("npc.07", "p1.inquire.07", "trade.inquire",
                              {"counterparty_ref": "npc.12", "item_ref": "herb.spirit"})
    u_07 = _u_step("npc.07", "p1.u.npc.07")
    tx_contested_1 = u_07["receipt"]["transaction_ref"]

    # - npc.08 ALSO autonomously bids for the same contested herb.spirit (qty=1) -> material competition!
    u_08 = _u_step("npc.08", "p1.u.npc.08")
    if u_08["candidate"] and u_08["candidate"]["template"] == "trade.inquire":
        u_08 = _u_step("npc.08", "p1.u.npc.08.offer")
    tx_contested_2 = u_08["receipt"]["transaction_ref"]

    # - npc.12 accepts npc.07's offer (reserving the 1 herb.spirit) and tries to accept npc.08's -> atomic rejection!
    acc_07 = trace.submit("npc.12", "p1.acc.07", "transaction.accept", _terms(tx_contested_1), accepted=True)
    snap_before_dup_mat = world.snapshot()
    rej_08_mat = trace.submit("npc.12", "p1.acc.08.dup", "transaction.accept", _terms(tx_contested_2), accepted=False)
    _require(world.snapshot() == snap_before_dup_mat, "Material competition rejection mutated world")
    # npc.12 explicitly declines npc.08 so npc.08 observes refusal (Blockage Type 2: counterparty refusal)
    trace.submit("npc.12", "p1.dec.08", "transaction.decline", _terms(tx_contested_2), accepted=True)

    # - npc.11 has 0 stones (Blockage Type 1: insufficient resources):
    #   trade.offer is blocked by insufficient_own_stones; Utility AI autonomously falls back to cultivation!
    score_11_before = world.score_actions("npc.11", mode="runtime")
    u_11 = _u_step("npc.11", "p1.u.npc.11")
    _require(u_11["candidate"]["template"] == "cultivation.practice",
             f"npc.11 with 0 stones should fall back to cultivation, got {u_11['candidate']['template']}")

    # - Shared furnace competition: npc.09 and npc.10 both offer to borrow furnace.shared for overlapping window [4, 9)
    tx_furn_09 = trace.submit("npc.09", "p1.offer.furn.09", "borrow.offer", {
        "counterparty_ref": "npc.03", "item_ref": "furnace.shared", "deposit_stones": 4,
        "return_within_s": 5, "offer_valid_for_s": 8, "start_not_before_s": 4, "start_before_s": 5,
    })["transaction_ref"]
    # npc.03 counteroffers deposit=5 (negotiation/counteroffer coverage), then npc.09 accepts!
    trace.submit("npc.03", "p1.counter.furn.09", "transaction.counter", {
        **_terms(tx_furn_09), "kind": "borrow",
        "revised_terms": {"item_ref": "furnace.shared", "deposit_stones": 5, "return_within_s": 5},
        "offer_valid_for_s": 8, "start_not_before_s": 4, "start_before_s": 5,
    })
    trace.submit("npc.09", "p1.acc.furn.09", "transaction.accept", _terms(tx_furn_09, version=2), accepted=True)

    # npc.10 tries to borrow the same furnace.shared in overlapping window [4, 9) -> Blockage Type 3: facility contention!
    tx_furn_10 = trace.submit("npc.10", "p1.offer.furn.10", "borrow.offer", {
        "counterparty_ref": "npc.03", "item_ref": "furnace.shared", "deposit_stones": 4,
        "return_within_s": 5, "offer_valid_for_s": 8, "start_not_before_s": 4, "start_before_s": 5,
    })["transaction_ref"]
    snap_before_dup_furn = world.snapshot()
    rej_furn_10 = trace.submit("npc.03", "p1.acc.furn.10.conflict", "transaction.accept",
                               _terms(tx_furn_10), accepted=False)
    _require(world.snapshot() == snap_before_dup_furn, "Furnace double-booking rejection mutated world")
    # npc.10 cancels blocked offer (cancel coverage) and will replan via Utility AI in phase 2
    cancel_furn_10 = trace.submit("npc.10", "p1.cancel.furn.10", "transaction.cancel", _terms(tx_furn_10), accepted=True)

    # Also let npc.09, npc.10, npc.12, npc.13 run Utility AI decisions in phase 1
    for ref in ("npc.09", "npc.10", "npc.12", "npc.13"):
        _u_step(ref, f"p1.u.{ref}")

    # Valley actors: npc.14..19 run Utility AI decisions (autonomous investigation, travel, cooperation, cultivation)
    _u_step("npc.14", "p1.u.npc.14")
    # Capture npc.15 pre-investigation beliefs & scores, then let Utility AI autonomously choose knowledge.investigate
    npc15_beliefs_before = deepcopy(world.observe_mind("npc.15")["beliefs"])
    npc15_score_before = deepcopy(world.score_actions("npc.15", mode="runtime"))
    u_15 = _u_step("npc.15", "p1.u.npc.15")
    _require(u_15["candidate"] is not None and u_15["candidate"]["template"] == "knowledge.investigate",
             f"WP-01: npc.15 must autonomously choose knowledge.investigate, got {u_15['candidate']}")
    npc15_beliefs_after = deepcopy(world.observe_mind("npc.15")["beliefs"])
    npc15_score_after = deepcopy(world.score_actions("npc.15", mode="runtime"))
    # Verify private investigation evidence only reaches npc.15 (not npc.14 or unrelated actors)
    _require(any(b["provenance"] == "firsthand" and b["claim_key"] == "research_topic"
                 and b["subject_ref"] == "scripture.valley" and b["claim_value"] == "valley"
                 for b in npc15_beliefs_after),
             "WP-01: npc.15 did not receive firsthand verified research_topic belief")
    _require(not any(b["provenance"] == "firsthand" and b["subject_ref"] == "scripture.valley"
                     for b in world.observe_mind("npc.14")["beliefs"]),
             "WP-01: npc.14 must not receive npc.15's private investigation result")
    _require(not any(b["provenance"] == "firsthand" and b["subject_ref"] == "scripture.valley"
                     for b in world.observe_mind("npc.00")["beliefs"]),
             "WP-01: unrelated npc.00 must not receive npc.15's private investigation result")
    for ref in ("npc.16", "npc.17", "npc.18", "npc.19"):
        _u_step(ref, f"p1.u.{ref}")

    # Open an in-flight cooperation between npc.18 and npc.19 so it stays live across save/reload!
    tx_coop = trace.submit("npc.18", "p1.coop.offer", "cooperation.offer", {
        "counterparty_ref": "npc.19", "goal_ref": "joint.explore", "activity_s": 4,
        "lead_share": 0.5, "offer_valid_for_s": 8, "start_not_before_s": 5, "start_before_s": 6,
    })["transaction_ref"]
    trace.submit("npc.19", "p1.coop.acc", "transaction.accept", _terms(tx_coop), accepted=True)

    # Advance to tx_contested_1 scheduled_start_at_s so trade is executing (in-flight) across save/reload
    tx1_rec = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == tx_contested_1)
    start_t1 = tx1_rec["scheduled_start_at_s"]
    if world.time_status()["at_s"] < start_t1:
        world.advance(start_t1)
    if world.time_status()["at_s"] == start_t1:
        trace.submit("npc.07", "p1.start.07", "transaction.start", _terms(tx_contested_1), accepted=True)
    # Draw one random value before checkpoint to test RNG state continuity
    pre_save_rand = world.draw_random()

    continuation_state = dict(
        actors=actors,
        tx_contested_1=tx_contested_1,
        tx_furn_09=tx_furn_09,
        tx_coop=tx_coop,
        inquire_07=inquire_07,
        acc_07=acc_07,
        rej_08_mat=rej_08_mat,
        rej_furn_10=rej_furn_10,
        cancel_furn_10=cancel_furn_10,
        score_11_before=score_11_before,
        u_11=u_11,
        u_15_investigate=u_15,
        npc15_beliefs_before=npc15_beliefs_before,
        npc15_beliefs_after=npc15_beliefs_after,
        npc15_score_before=npc15_score_before,
        npc15_score_after=npc15_score_after,
        initial_resource_totals=initial_resource_totals,
        initial_dual_goal_check=initial_dual_goal_check,
        pre_save_rand=pre_save_rand,
        initial_traits_values=initial_traits_values,
        phase1_decisions=utility_decisions,
    )
    return world, continuation_state


def continue_minimal_world(world, state):
    """Continue phase 2 deterministically (usable in both uninterrupted and cross-process restored runs)."""
    trace = Trace(world)
    actors = state["actors"]
    phase2_decisions = []

    def _u_step(actor_ref, cmd_id):
        res = world.utility_step(actor_ref, cmd_id, mode="runtime")
        phase2_decisions.append(dict(actor_ref=actor_ref, command_id=cmd_id,
                                     template=res["candidate"]["template"] if res["candidate"] else None,
                                     receipt=res["receipt"]))
        return res

    # Advance to complete trade tx_contested_1 (npc.07 receives herb.spirit)
    now = world.time_status()["at_s"]
    world.advance(max(now, 2))
    tx1_now = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == state["tx_contested_1"])
    if tx1_now["phase"] == "executing":
        trace.submit("npc.07", "p2.complete.07", "trade.complete", _terms(state["tx_contested_1"]), accepted=True)

    # Blockage 2 recovery (WP-06 accurate description):
    # npc.08 was refused by npc.12; Utility AI re-evaluates and switches to its second active goal (cultivation.practice)
    replan_08 = _u_step("npc.08", "p2.replan.08")
    _require(replan_08["candidate"] is not None and replan_08["candidate"]["template"] == "cultivation.practice",
             f"WP-06: expected npc.08 to switch to cultivation.practice after refusal, got {replan_08['candidate']}")

    # Blockage 3 recovery (WP-02 full fulfillment):
    # npc.10 (blocked on furnace.shared) re-scores via Utility AI and proposes borrowing furnace.alt from npc.04;
    # npc.04 accepts, npc.10 starts usage in window, then returns furnace.alt with full deposit refund.
    npc10_stones_before_alt = world.observe_mind("npc.10")["own_resources"]["spirit_stones"]
    replan_10 = _u_step("npc.10", "p2.replan.10")
    _require(replan_10["candidate"] is not None
             and replan_10["candidate"]["template"] == "borrow.offer"
             and replan_10["candidate"]["terms"].get("item_ref") == "furnace.alt",
             f"WP-02: npc.10 must autonomously propose borrowing furnace.alt, got {replan_10['candidate']}")
    tx_10_alt = replan_10["receipt"]["transaction_ref"]
    _require(tx_10_alt is not None, "WP-02: npc.10 borrow.offer on furnace.alt did not create transaction")
    acc_10_alt = trace.submit("npc.04", "p2.acc.10.alt", "transaction.accept", _terms(tx_10_alt), accepted=True)

    # Start npc.10's alternative furnace borrow (furnace.alt) at its scheduled_start_at_s
    alt_rec = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == tx_10_alt)
    world.advance(max(world.time_status()["at_s"], alt_rec["scheduled_start_at_s"]))
    start_10_alt = trace.submit("npc.10", "p2.start.10.alt", "transaction.start", _terms(tx_10_alt), accepted=True)
    alt_exec = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == tx_10_alt)
    _require(alt_exec["phase"] == "executing", f"WP-02: furnace.alt borrow should be executing, got {alt_exec['phase']}")

    # Start shared furnace borrow (tx_furn_09) at its scheduled start & advance travel/practice/research
    furn_rec = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == state["tx_furn_09"])
    world.advance(max(world.time_status()["at_s"], furn_rec["scheduled_start_at_s"]))
    if world.time_status()["at_s"] == furn_rec["scheduled_start_at_s"]:
        trace.submit("npc.09", "p2.start.furn.09", "transaction.start", _terms(state["tx_furn_09"], version=2), accepted=True)
    # Return alternative furnace.alt and verify full settlement, deposit refund, and goal completion
    return_10_alt = trace.submit("npc.10", "p2.return.10.alt", "borrow.return", _terms(tx_10_alt), accepted=True)
    alt_done = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == tx_10_alt)
    _require(alt_done["phase"] == "settled" and alt_done["outcome_cause"] == "completed",
             f"WP-02: furnace.alt borrow must settle as completed, got {alt_done}")
    npc10_mind_after = world.observe_mind("npc.10")
    _require(npc10_mind_after["own_resources"]["spirit_stones"] == npc10_stones_before_alt
             and npc10_mind_after["own_resources"]["reserved_spirit_stones"] == 0,
             "WP-02: npc.10 deposit was not refunded in full after returning furnace.alt")
    _require(any(g["status"] == "completed" for g in npc10_mind_after["goals"]),
             "WP-02: npc.10 goal should advance to completed after returning furnace.alt")

    # Travelers depart across sites (valley -> market, sect -> market)
    if world.snapshot()["actors"]["npc.16"]["site_ref"] == "valley" and "npc.16" not in world.snapshot()["busy"]:
        trace.submit("npc.16", "p2.travel.16", "travel.depart", {"destination_ref": "market"}, accepted=True)
    if world.snapshot()["actors"]["npc.05"]["site_ref"] == "sect" and "npc.05" not in world.snapshot()["busy"]:
        trace.submit("npc.05", "p2.travel.05", "travel.depart", {"destination_ref": "market"}, accepted=True)

    # Start cooperation (npc.18 & npc.19) at its scheduled start
    coop_rec = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == state["tx_coop"])
    world.advance(max(world.time_status()["at_s"], coop_rec["scheduled_start_at_s"]))
    if world.time_status()["at_s"] == coop_rec["scheduled_start_at_s"]:
        trace.submit("npc.18", "p2.start.coop", "transaction.start", _terms(state["tx_coop"]), accepted=True)

    # Record cooperation progress & return borrowed furnace.shared
    world.advance(max(world.time_status()["at_s"], 7))
    coop_now = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == state["tx_coop"])
    if coop_now["phase"] == "executing":
        world.record_cooperation_progress("npc.18", state["tx_coop"], 1)
        world.record_cooperation_progress("npc.19", state["tx_coop"], 1)
        trace.submit("npc.18", "p2.complete.coop", "cooperation.complete", _terms(state["tx_coop"]), accepted=True)
    furn_now = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == state["tx_furn_09"])
    if furn_now["phase"] == "executing":
        trace.submit("npc.09", "p2.return.furn.09", "borrow.return", _terms(state["tx_furn_09"], version=2), accepted=True)

    # Explicit wait decision & post-recovery Utility steps (including npc.15 post-investigation re-scoring)
    wait_res = trace.submit("npc.04", "p2.wait.04", "time.wait", {"seconds": 1}, accepted=True)
    post_u_07 = _u_step("npc.07", "p2.post.u.07")
    post_u_11 = _u_step("npc.11", "p2.post.u.11")
    post_u_15 = _u_step("npc.15", "p2.post.u.15")

    world.advance(max(world.time_status()["at_s"], 10))
    world.validate_integrity()

    minds = {ref: world.observe_mind(ref) for ref in actors}
    # Verify personality & values remained strictly unchanged for all 20 actors
    for ref in actors:
        p0, v0 = state["initial_traits_values"][ref]
        _require(minds[ref]["personality"] == p0 and minds[ref]["values"] == v0,
                 f"Minimal world: personality/values mutated for {ref}")
    # Verify completing one goal did not erase the second goal
    _require(len(minds["npc.07"]["goals"]) >= 2 and any(g["status"] == "active" for g in minds["npc.07"]["goals"]),
             "Minimal world: completing one goal erased other goals for npc.07")

    utility_logs = {
        f"{row['actor_ref']}:{row['command_id']}": world.utility_log(row["actor_ref"], row["command_id"])
        for row in [*state["phase1_decisions"], *phase2_decisions]
    }
    return dict(
        snapshot=world.snapshot(),
        events=world.events_after(),
        minds=minds,
        utility_logs=utility_logs,
        phase2_decisions=phase2_decisions,
        replan_08=replan_08,
        replan_10=replan_10,
        alt_furnace_fulfillment=dict(
            transaction_ref=tx_10_alt,
            accept=acc_10_alt,
            start=start_10_alt,
            returned=return_10_alt,
            final_phase=alt_done["phase"],
            outcome_cause=alt_done["outcome_cause"],
        ),
        inv_15=state["u_15_investigate"],
        wait_res=wait_res,
        post_u_07=post_u_07,
        post_u_11=post_u_11,
        post_u_15=post_u_15,
        random_draws=[world.draw_random() for _ in range(5)],
    )


def _valid_decision_log(actor_ref, log):
    if not isinstance(log, dict):
        return False
    if log.get("actor_ref") != actor_ref or not log.get("observation_ref"):
        return False
    selected = log.get("selected_candidate_id")
    scores = log.get("scores")
    if not selected or not isinstance(scores, list) or not scores:
        return False
    if not any(row.get("candidate_id") == selected for row in scores):
        return False
    execution = log.get("execution")
    if not isinstance(execution, dict):
        return False
    decision = execution.get("decision")
    if decision not in {"accepted", "rejected"}:
        return False
    if decision == "rejected" and not execution.get("reason"):
        return False
    return True


def run_dual_goal_competition_contrast(seed=17):
    """WP-03: Same NPC (identical personality/values/morality/facts) under ample vs scarce stones."""
    actors = ["npc.a", "npc.b"]
    profile = _actor_profile(7, [f"npc.{i:02}" for i in range(20)])
    profile["relationships"] = []
    profile["goals"] = [
        _goal("g.res", "resources", activation=0.98, importance=0.96, deadline_s=20),
        _goal("g.cult", "cultivation", activation=0.25, importance=0.30, deadline_s=400),
    ]

    def _run_branch(stones):
        world = WorldRuntime(
            seed=seed,
            sites=["market"],
            actors=[dict(actor_ref=ref, site_ref="market", age_s=80, remaining_lifespan_s=300) for ref in actors],
            resources=[
                _stock("wallet.a", "npc.a", "spirit_stones", stones, None),
                _stock("wallet.b", "npc.b", "spirit_stones", 12, None),
                _stock("herb.x", "npc.b", "cultivation_material", 2, "market"),
            ],
            actor_minds={"npc.a": deepcopy(profile)},
        )
        world.publish_mind_notice(["npc.a"], dict(
            ref="n.seller", subject_ref="herb.x", claim_key="trade_seller",
            claim_value="npc.b", source_ref="market", provenance="public_notice", confidence=0.9,
        ))
        world.publish_mind_notice(["npc.a"], dict(
            ref="n.price", subject_ref="herb.x", claim_key="reference_price_stones",
            claim_value=4, source_ref="market", provenance="public_notice", confidence=0.9,
        ))
        mind_before = world.observe_mind("npc.a")
        score_before = world.score_actions("npc.a", mode="runtime")
        step = world.utility_step("npc.a", "dg.step.1", mode="runtime")
        if step["candidate"] and step["candidate"]["template"] == "trade.inquire":
            step = world.utility_step("npc.a", "dg.step.2", mode="runtime")
        mind_after = world.observe_mind("npc.a")
        _require(mind_after["personality"] == mind_before["personality"]
                 and mind_after["values"] == mind_before["values"],
                 "WP-03: personality/values changed during dual-goal contrast")
        _require(len(mind_after["goals"]) == 2, "WP-03: executing one goal erased the second goal")
        return dict(
            stones=stones,
            personality=mind_before["personality"],
            values=mind_before["values"],
            goals_before=mind_before["goals"],
            goals_after=mind_after["goals"],
            score_before=score_before,
            selected_template=step["candidate"]["template"] if step["candidate"] else None,
            receipt=step["receipt"],
        )

    ample = _run_branch(20)
    scarce = _run_branch(0)
    _require(ample["personality"] == scarce["personality"] and ample["values"] == scarce["values"],
             "WP-03: branch A and B must share identical personality and values")
    _require(ample["selected_template"] == "trade.offer",
             f"WP-03 branch A (ample stones) expected trade.offer, got {ample['selected_template']}")
    _require(scarce["selected_template"] == "cultivation.practice",
             f"WP-03 branch B (0 stones) expected cultivation.practice, got {scarce['selected_template']}")
    return dict(status="passed", branch_ample=ample, branch_scarce=scarce)


def run_twenty_person_minimal_world(seed=17, scratch=None, *, cross_process=True):
    """Run the full 20-actor 3-site minimal world with real cross-process save/reload verification."""
    if scratch is None:
        with TemporaryDirectory(dir=Path.cwd(), prefix="p1-min20-") as tmp:
            return run_twenty_person_minimal_world(seed=seed, scratch=Path(tmp), cross_process=cross_process)

    world, state = build_minimal_world_checkpoint(seed=seed)
    save_path = scratch / "minimal_world_20.json"
    state_path = scratch / "minimal_world_state.json"
    world.save_game(save_path)
    state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    # Continuous uninterrupted branch
    continuous = continue_minimal_world(world, state)

    # Same-process reload branch
    reloaded = WorldRuntime.load_game(save_path)
    same_proc = continue_minimal_world(reloaded, state)
    same_proc_equal = (json.loads(json.dumps(same_proc)) == json.loads(json.dumps(continuous)))
    _require(same_proc_equal, "20-person minimal world same-process save/reload diverged")

    # True cross-process reload branch via independent Python subprocess
    cross_proc_equal = False
    if cross_process:
        cmd = [
            sys.executable, "-B", "-X", "utf8", "-c",
            "import json, sys; "
            "from npc_training.world_runtime import WorldRuntime; "
            "from npc_training.p1_minimal_world import continue_minimal_world; "
            "w = WorldRuntime.load_game(sys.argv[1]); "
            "st = json.loads(open(sys.argv[2], encoding='utf-8').read()); "
            "print(json.dumps(continue_minimal_world(w, st), ensure_ascii=False))",
            str(save_path), str(state_path),
        ]
        out = subprocess.check_output(cmd, encoding="utf-8", timeout=60)
        cross_proc = json.loads(out)
        cross_proc_equal = (cross_proc == json.loads(json.dumps(continuous)))
        _require(cross_proc_equal, "20-person minimal world cross-process save/reload diverged")

    # Collect strict verification metrics for WP-01..WP-06 & G0 hard checks
    actors = state["actors"]
    minds = continuous["minds"]
    traits_values_valid = all(
        set(minds[ref]["personality"].keys()) == set(TRAITS)
        and all(type(v) is int and 0 <= v <= 100 for v in minds[ref]["personality"].values())
        and set(minds[ref]["values"].keys()) == set(VALUES)
        and all(type(v) is int and 0 <= v <= 100 for v in minds[ref]["values"].values())
        for ref in actors
    )
    unique_pv = len({
        digest_json((minds[ref]["personality"], minds[ref]["values"]))
        for ref in actors
    })
    unique_morality = len({digest_json(minds[ref]["morality"]) for ref in actors})
    unique_beliefs = len({
        digest_json(sorted((b["subject_ref"], b["claim_key"], b["claim_value"]) for b in minds[ref]["beliefs"]))
        for ref in actors
    })
    min_goals = min(len(minds[ref]["goals"]) for ref in actors)

    # WP-04 5.1: Strict per-actor valid decision check (not just log key existence)
    valid_decision_by_actor = {
        ref: any(_valid_decision_log(ref, log) for log in continuous["utility_logs"].values())
        for ref in actors
    }
    all_decided = all(valid_decision_by_actor.values())

    # WP-04 5.2: Actual site activity evidence from authoritative events (never inferred from initial positions)
    site_activities = {site: 0 for site in SITES}
    travel_records = []
    # Track current actor sites chronologically across events
    actor_site_now = {
        ref: ("market" if i in (3, 4) else SITES[0 if i < 7 else 1 if i < 14 else 2])
        for i, ref in enumerate(actors)
    }
    for ev in continuous["events"]:
        kind = ev["kind"]
        data = ev.get("data", {})
        if kind == "activity_started":
            act = data.get("activity_state") or {}
            actor_ref = data.get("actor_ref")
            site = act.get("site_ref") or actor_site_now.get(actor_ref)
            if site in site_activities:
                site_activities[site] += 1
            if data.get("action_template") == "travel.depart":
                dest = (continuous["snapshot"]["activity_work"].get(act.get("activity_ref"), {}).get("destination_ref")
                        or continuous["snapshot"]["actors"].get(actor_ref, {}).get("site_ref"))
                travel_records.append(dict(actor_ref=actor_ref, origin=site, destination=dest, at_s=ev["at_s"]))
        elif kind == "activity_ended":
            act = data.get("activity_state") or {}
            if act.get("kind") == "travel" and act.get("phase") == "completed":
                actor_ref = (data.get("person_reservation") or {}).get("actor_ref")
                dest = continuous["snapshot"]["activity_work"].get(act.get("activity_ref"), {}).get("destination_ref")
                if actor_ref and dest in site_activities:
                    actor_site_now[actor_ref] = dest
                    site_activities[dest] += 1
        elif kind == "investigation_result":
            site = data.get("site_ref")
            if site in site_activities:
                site_activities[site] += 1
        elif kind == "authority_action":
            site = actor_site_now.get(data.get("actor_ref"))
            if site in site_activities:
                site_activities[site] += 1
        elif kind == "transaction_transition":
            actor_ref = data.get("event", {}).get("actor_ref")
            site = actor_site_now.get(actor_ref)
            if site in site_activities:
                site_activities[site] += 1
    sites_used = sorted(site for site, count in site_activities.items() if count > 0)

    action_templates = sorted({
        ev["data"].get("action_template")
        or ev["data"].get("event", {}).get("action_template")
        for ev in continuous["events"]
        if isinstance(ev.get("data"), dict)
    } - {None})

    # WP-05: Real resource conservation audit (initial totals vs final totals, ownership, live reservations)
    final_resource_totals = {}
    for stock in continuous["snapshot"]["world"]["resources"]:
        final_resource_totals[stock["kind"]] = final_resource_totals.get(stock["kind"], 0) + stock["quantity"]
    live_txs = [tx for tx in continuous["snapshot"]["world"]["transactions"]
                if tx["phase"] in {"offered", "negotiating", "confirmed", "executing"}]
    dangling_reservations = sum(
        1 for tx in continuous["snapshot"]["world"]["transactions"]
        if tx["phase"] in {"settled", "canceled", "failed"}
        and any(r["status"] == "held" for r in tx.get("reservations", ()))
    )
    resource_audit = dict(
        initial_totals=state["initial_resource_totals"],
        final_totals=final_resource_totals,
        totals_conserved=(final_resource_totals == state["initial_resource_totals"]),
        live_transactions=len(live_txs),
        dangling_reservations=dangling_reservations,
        alt_furnace_owner=next(
            r["owner_ref"] for r in continuous["snapshot"]["world"]["resources"]
            if r["resource_ref"] == "furnace.alt"
        ),
        shared_furnace_owner=next(
            r["owner_ref"] for r in continuous["snapshot"]["world"]["resources"]
            if r["resource_ref"] == "furnace.shared"
        ),
    )
    _require(resource_audit["totals_conserved"] and dangling_reservations == 0,
             f"WP-05 resource conservation audit failed: {resource_audit}")

    # WP-01 investigation audit
    investigation_events = [ev for ev in continuous["events"] if ev["kind"] == "investigation_result"]
    npc15_private_leaked = any(
        any(b["provenance"] == "firsthand" and b["subject_ref"] == "scripture.valley"
            for b in minds[ref]["beliefs"])
        for ref in actors if ref != "npc.15"
    )
    investigation_audit = dict(
        inv_15_executed=continuous["inv_15"] is not None
        and continuous["inv_15"]["candidate"]["template"] == "knowledge.investigate",
        investigation_event_count=len(investigation_events),
        npc15_outcome=investigation_events[0]["data"]["outcome"] if investigation_events else None,
        npc15_belief_updated=len(state["npc15_beliefs_after"]) > len(state["npc15_beliefs_before"]),
        private_result_leaked_to_others=npc15_private_leaked,
        post_investigation_score_recomputed=continuous["post_u_15"]["receipt"] is not None,
    )

    dual_goal_contrast = run_dual_goal_competition_contrast(seed=seed)

    return dict(
        id="twenty-minimal-world",
        actors=len(actors),
        registered_actors=list(actors),
        sites=list(SITES),
        sites_used=sites_used,
        site_activities=site_activities,
        travel_records=travel_records,
        traits_values_valid=traits_values_valid,
        unique_personality_value_profiles=unique_pv,
        unique_morality_profiles=unique_morality,
        unique_belief_sets=unique_beliefs,
        min_goals_per_actor=min_goals,
        initial_dual_goal_all_valid=all(
            all(row.values()) and row["count"] >= 2 for row in state["initial_dual_goal_check"].values()
        ),
        dual_goal_contrast_passed=dual_goal_contrast["status"] == "passed",
        dual_goal_contrast=dual_goal_contrast,
        all_actors_decided=all_decided,
        shared_furnaces=["furnace.shared", "furnace.alt"],
        resource_competition=dict(
            material_conflict_rejected=state["rej_08_mat"]["decision"] == "rejected",
            furnace_conflict_rejected=state["rej_furn_10"]["decision"] == "rejected",
            cancel_released=state["cancel_furn_10"]["decision"] == "accepted",
        ),
        alt_furnace_fulfillment=continuous["alt_furnace_fulfillment"],
        investigation_audit=investigation_audit,
        resource_audit=resource_audit,
        blockage_recoveries=dict(
            insufficient_stones_fallback=state["u_11"]["candidate"]["template"],
            refusal_replan_action=continuous["replan_08"]["candidate"]["template"],
            refusal_replan_summary="npc.08 refused by npc.12; Utility AI pivoted to second active goal (cultivation.practice). Counterparty-switch trade settlement is verified separately in three-replan.",
            facility_conflict_replan_template=continuous["replan_10"]["candidate"]["template"],
            facility_conflict_alt_settled=continuous["alt_furnace_fulfillment"]["final_phase"] == "settled"
            and continuous["alt_furnace_fulfillment"]["outcome_cause"] == "completed",
        ),
        action_templates_observed=action_templates,
        authority_events=len(continuous["events"]),
        utility_decision_count=len(continuous["utility_logs"]),
        save_replay_equal=same_proc_equal,
        cross_process_save_replay_equal=cross_proc_equal,
        snapshot=continuous["snapshot"],
        events=continuous["events"],
    )
