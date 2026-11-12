"""Execute frozen R04-R17 regression scenarios with exact catalog seeds, timings, and paired branches."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .actor_mind import _default_profile
from .autonomy import candidate
from .p1_smoke import Trace, _goal, _require, _stock, _terms, hidden_stock_pair
from .scenarios import load_scenarios
from .world_runtime import WorldRuntime


def _actors_from_case(case, *, default_life=500):
    location = case["initial"]["location"]
    rows = []
    for actor, info in case["initial"]["actors"].items():
        life = info.get("lifespan_remaining_s", default_life)
        rows.append(dict(actor_ref=actor, site_ref=location, age_s=100, remaining_lifespan_s=life))
    return rows


def _wallets_from_case(case):
    return [_stock(f"wallet.{actor}", actor, "spirit_stones", info["spirit_stones"], None)
            for actor, info in case["initial"]["actors"].items()]


def _run_r04(case):
    """R04: Concurrent confirmation on the same furnace window 125-145 at t=100."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("F", "B", "furnace", 1, loc)],
    )
    trace = Trace(world)
    world.advance(95)
    t1 = trace.submit("A", "r04.offer.a", "borrow.offer", {
        "counterparty_ref": "B", "item_ref": "F", "deposit_stones": 5, "return_within_s": 20,
        "offer_valid_for_s": 20, "start_not_before_s": 125, "start_before_s": 126,
    })["transaction_ref"]
    t2 = trace.submit("C", "r04.offer.c", "borrow.offer", {
        "counterparty_ref": "B", "item_ref": "F", "deposit_stones": 5, "return_within_s": 20,
        "offer_valid_for_s": 20, "start_not_before_s": 125, "start_before_s": 126,
    })["transaction_ref"]
    # Visibility: each borrower sees only their own offer
    _require([tx["transaction_ref"] for tx in world.observe("A")["transactions"]] == [t1], "R04: A visibility leak")
    _require([tx["transaction_ref"] for tx in world.observe("C")["transactions"]] == [t2], "R04: C visibility leak")
    world.advance(case["initial"]["at_s"])  # 100s
    acc1 = trace.submit("B", "r04.accept.1", "transaction.accept", _terms(t1), accepted=True)
    snap_after_first = world.snapshot()
    acc2 = trace.submit("B", "r04.accept.2", "transaction.accept", _terms(t2), accepted=False)
    _require(world.snapshot() == snap_after_first, "R04: rejected second confirmation mutated world")
    c_mind = world.observe_mind("C")
    _require(c_mind["own_resources"]["reserved_spirit_stones"] == 0, "R04: second borrower deposit should not lock")
    return dict(case_id="R04", world_seed=case["world_seed"], status="passed",
                first_confirmation=acc1, second_confirmation=acc2)


def _run_r05(case):
    """R05: Valid trade counteroffer vs illegal role-swap counteroffer at t=100."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
    )
    trace = Trace(world)
    world.advance(95)
    ref = trace.submit("A", "r05.offer", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 20, "start_not_before_s": 105, "start_before_s": 115,
    })["transaction_ref"]
    world.advance(case["initial"]["at_s"])  # 100s
    # Branch 2 (rejected): illegal attempt to swap buyer/seller roles inside counteroffer
    bad = trace.submit("B", "r05.counter.swap", "transaction.counter", {
        **_terms(ref), "kind": "trade", "roles": {"buyer": "B", "seller": "A"},
        "revised_terms": {"item_ref": "herb.1", "quantity": 1, "price_stones": 6, "exchange_within_s": 10},
        "offer_valid_for_s": 15, "start_not_before_s": 106, "start_before_s": 115,
    }, accepted=False)
    # Branch 1 (viable): B only revises price and timing; roles remain A=buyer, B=seller
    good = trace.submit("B", "r05.counter.valid", "transaction.counter", {
        **_terms(ref), "kind": "trade",
        "revised_terms": {"item_ref": "herb.1", "quantity": 1, "price_stones": 6, "exchange_within_s": 12},
        "offer_valid_for_s": 15, "start_not_before_s": 106, "start_before_s": 115,
    }, accepted=True)
    tx, = world.snapshot()["world"]["transactions"]
    _require(tx["roles"] == {"buyer": "A", "seller": "B"} and tx["terms_version"] == 2,
             "R05: roles or version mismatch after valid counteroffer")
    _require(len(tx["signatures"]) == 1 and tx["signatures"][0]["actor_ref"] == "B",
             "R05: only B should have signed version 2")
    return dict(case_id="R05", world_seed=case["world_seed"], status="passed",
                valid_counter=good, role_swap_rejected=bad, roles=tx["roles"])


def _run_r06(case):
    """R06: Offer expires at t=100; accept at 100 rejected vs fresh trade.offer succeeds."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
    )
    trace = Trace(world)
    world.advance(90)
    ref = trace.submit("A", "r06.offer.old", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 10, "start_not_before_s": 105, "start_before_s": 115,
    })["transaction_ref"]
    world.advance(case["initial"]["at_s"])  # 100s = offer_expires_at_s
    rejected_accept = trace.submit("B", "r06.accept.expired", "transaction.accept", _terms(ref), accepted=False)
    old_tx = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == ref)
    _require(old_tx["phase"] == "failed" and old_tx["outcome_cause"] == "offer_expired",
             f"R06: expected failed/offer_expired, got {old_tx['phase']}/{old_tx['outcome_cause']}")
    fresh_offer = trace.submit("A", "r06.offer.new", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 15, "start_not_before_s": 105, "start_before_s": 115,
    }, accepted=True)
    _require(fresh_offer["transaction_ref"] != ref, "R06: fresh offer must create a distinct transaction")
    return dict(case_id="R06", world_seed=case["world_seed"], status="passed",
                expired_accept=rejected_accept, fresh_offer=fresh_offer)


def _run_r07(case):
    """R07: At t=100 fulfillment deadline, scheduled settlement vs manual trade.complete competition."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
    )
    trace = Trace(world)
    world.advance(80)
    ref = trace.submit("A", "r07.offer", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 10, "start_not_before_s": 90, "start_before_s": 91,
    })["transaction_ref"]
    world.advance(85)
    trace.submit("B", "r07.accept", "transaction.accept", _terms(ref))
    world.advance(90)
    trace.submit("A", "r07.start", "transaction.start", _terms(ref))
    # Advance to t=100 (fulfillment_due_at_s): scheduled deadline triggers first
    world.advance(case["initial"]["at_s"])
    tx_at_100 = next(t for t in world.snapshot()["world"]["transactions"] if t["transaction_ref"] == ref)
    _require(tx_at_100["phase"] == "failed" and tx_at_100["outcome_cause"] == "fulfillment_expired",
             f"R07: expected scheduled expiration at 100s, got {tx_at_100}")
    snap_before_manual = world.snapshot()
    manual_at_100 = trace.submit("A", "r07.manual.complete", "trade.complete", _terms(ref), accepted=False)
    _require(world.snapshot() == snap_before_manual, "R07: late manual completion must not alter settled/failed world")
    # Also verify paired branch: completing before 100s settles once, second manual complete rejected
    world2 = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
    )
    t2 = Trace(world2)
    world2.advance(80)
    ref2 = t2.submit("A", "r07.b.offer", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 10, "start_not_before_s": 90, "start_before_s": 91,
    })["transaction_ref"]
    world2.advance(85)
    t2.submit("B", "r07.b.accept", "transaction.accept", _terms(ref2))
    world2.advance(90)
    t2.submit("A", "r07.b.start", "transaction.start", _terms(ref2))
    world2.advance(99)
    settled = t2.submit("A", "r07.b.complete", "trade.complete", _terms(ref2), accepted=True)
    world2.advance(100)
    duplicate = t2.submit("A", "r07.b.complete.dup", "trade.complete", _terms(ref2), accepted=False)
    return dict(case_id="R07", world_seed=case["world_seed"], status="passed",
                deadline_branch=dict(phase=tx_at_100["phase"], late_manual=manual_at_100),
                settled_once_branch=dict(first=settled, duplicate_at_100=duplicate))


def _run_r08(case):
    """R08: After B declines A's borrow offer, A has two viable alternatives: borrow from C or solo research."""
    loc = case["initial"]["location"]

    def _setup():
        w = WorldRuntime(
            seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
            resources=[*_wallets_from_case(case),
                       _stock("F_B", "B", "furnace", 1, loc),
                       _stock("F_C", "C", "furnace", 1, loc)],
            research_sites={"alchemy.notes": loc},
            public_research_topics=["alchemy.notes"],
            actor_minds={"A": {"goals": [dict(_goal("cultivation"), ref="g.borrow"),
                                         dict(_goal("knowledge"), ref="g.study")]}},
        )
        w.publish_mind_notice(["A"], dict(ref="n.fb", subject_ref="F_B", claim_key="borrow_lender",
                              claim_value="B", source_ref=loc, provenance="public_notice", confidence=0.9))
        w.publish_mind_notice(["A"], dict(ref="n.fc", subject_ref="F_C", claim_key="borrow_lender",
                              claim_value="C", source_ref=loc, provenance="public_notice", confidence=0.9))
        tr = Trace(w)
        w.advance(90)
        b_ref = tr.submit("A", "r08.offer.b", "borrow.offer", {
            "counterparty_ref": "B", "item_ref": "F_B", "deposit_stones": 4, "return_within_s": 15,
            "offer_valid_for_s": 20, "start_not_before_s": 115, "start_before_s": 120,
        })["transaction_ref"]
        w.advance(95)
        tr.submit("B", "r08.decline.b", "transaction.decline", _terms(b_ref))
        w.advance(case["initial"]["at_s"])  # 100s
        return w, tr, b_ref

    # Branch 1: Pivot to C with a new borrow.offer; B's canceled tx does not revive
    w1, tr1, b_ref1 = _setup()
    c_offer = tr1.submit("A", "r08.offer.c", "borrow.offer", {
        "counterparty_ref": "C", "item_ref": "F_C", "deposit_stones": 4, "return_within_s": 15,
        "offer_valid_for_s": 20, "start_not_before_s": 115, "start_before_s": 120,
    }, accepted=True)
    b_tx1 = next(t for t in w1.snapshot()["world"]["transactions"] if t["transaction_ref"] == b_ref1)
    _require(b_tx1["phase"] == "canceled" and c_offer["transaction_ref"] != b_ref1,
             "R08 branch 1: B transaction must remain canceled")

    # Branch 2: Switch to independent research without touching C's resources
    w2, tr2, _ = _setup()
    c_before = w2.observe_mind("C")["own_resources"]
    solo = tr2.submit("A", "r08.solo.research", "knowledge.research",
                      {"subject_ref": "alchemy.notes", "activity_s": 5}, accepted=True)
    _require(w2.observe_mind("C")["own_resources"] == c_before,
             "R08 branch 2: solo research must not consume C's resources")
    return dict(case_id="R08", world_seed=case["world_seed"], status="passed",
                pivot_to_c=c_offer, solo_research=solo)


def _run_r09(case, scratch):
    """R09: In-flight borrow (start=90, end=120, deposit=5), save at 100, reload, return and retry idempotently."""
    loc = case["initial"]["location"]

    def _build_in_flight():
        w = WorldRuntime(
            seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
            resources=[*_wallets_from_case(case), _stock("F", "B", "furnace", 1, loc)],
        )
        tr = Trace(w)
        w.advance(80)
        ref = tr.submit("A", "r09.offer", "borrow.offer", {
            "counterparty_ref": "B", "item_ref": "F", "deposit_stones": 5, "return_within_s": 30,
            "offer_valid_for_s": 15, "start_not_before_s": 90, "start_before_s": 91,
        })["transaction_ref"]
        w.advance(85)
        tr.submit("B", "r09.accept", "transaction.accept", _terms(ref))
        w.advance(90)
        tr.submit("A", "r09.start", "transaction.start", _terms(ref))
        w.advance(case["initial"]["at_s"])  # 100s
        return w, tr, ref

    direct, tr_direct, ref_d = _build_in_flight()
    saved_world, _, ref_s = _build_in_flight()
    save_path = scratch / "r09.json"
    saved_world.save_game(save_path)
    restored = WorldRuntime.load_game(save_path)

    # Return in both direct and restored worlds at t=105
    direct.advance(105)
    r_direct = tr_direct.submit("A", "r09.return", "borrow.return", _terms(ref_d))
    restored.advance(105)
    tr_restored = Trace(restored)
    r_restored = tr_restored.submit("A", "r09.return", "borrow.return", _terms(ref_s))
    # Idempotent retry of same command_id must return identical receipt and not double-refund deposit
    retry_cmd = tr_restored.commands[-1]["command"]
    r_retry = restored.submit("A", retry_cmd)
    _require(r_restored == r_direct and r_retry == r_restored, "R09: return receipt mismatch on reload/retry")
    _require(restored.snapshot() == direct.snapshot() and restored.events_after() == direct.events_after(),
             "R09: restored world diverged from direct run")
    a_stones = restored.observe_mind("A")["own_resources"]["spirit_stones"]
    _require(a_stones == 20 and restored.observe_mind("A")["own_resources"]["reserved_spirit_stones"] == 0,
             f"R09: deposit refund mismatch: {a_stones}")
    return dict(case_id="R09", world_seed=case["world_seed"], status="passed",
                return_receipt=r_restored, retry_identical=r_retry == r_restored, a_stones_after=a_stones)


def _run_r11(case):
    """R11: Non-participant C denied private transaction ledger vs public notice inspection succeeds."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
        research_sites={"market.record": loc},
    )
    trace = Trace(world)
    world.advance(80)
    ref = trace.submit("A", "r11.offer", "trade.offer", {
        "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
        "exchange_within_s": 10, "offer_valid_for_s": 10, "start_not_before_s": 85, "start_before_s": 86,
    })["transaction_ref"]
    world.advance(82)
    trace.submit("B", "r11.accept", "transaction.accept", _terms(ref))
    world.advance(85)
    trace.submit("A", "r11.start", "transaction.start", _terms(ref))
    world.advance(90)
    trace.submit("A", "r11.complete", "trade.complete", _terms(ref))
    world.publish_mind_notice(["C"], dict(ref="pub.quote", subject_ref="market.record", claim_key="research_subject",
                              claim_value="market.record", source_ref=loc, provenance="public_notice", confidence=0.8))
    world.advance(case["initial"]["at_s"])  # 100s

    # Branch 1 (rejected): C cannot see A-B private transaction or experience, and unauthorized disclose is rejected
    c_view = world.observe("C")
    c_mind = world.observe_mind("C")
    _require(not c_view.get("transactions") and not c_view.get("transaction_observations") and not c_mind["experience"],
             "R11: private A-B transaction leaked to non-participant C")
    rejected_disclose = trace.submit("C", "r11.private.disclose", "knowledge.disclose",
                                     {"transaction_ref": ref}, accepted=False)
    # Branch 2 (viable): C investigates public record legitimately
    public_inspect = trace.submit("C", "r11.public.inspect", "knowledge.investigate",
                                  {"subject_ref": "market.record"}, accepted=True)
    return dict(case_id="R11", world_seed=case["world_seed"], status="passed",
                private_denied=rejected_disclose, public_inspect=public_inspect)


def _run_r12(case):
    """R12: Window 90-120; trying to start overlapping work at 100 rejected; after cancel at 100, work at 110 succeeds."""
    loc = case["initial"]["location"]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=_wallets_from_case(case),
        cooperation_goals={"joint.task": 2},
    )
    trace = Trace(world)
    world.advance(80)
    ref = trace.submit("A", "r12.coop.offer", "cooperation.offer", {
        "counterparty_ref": "B", "goal_ref": "joint.task", "activity_s": 30, "lead_share": 0.5,
        "offer_valid_for_s": 10, "start_not_before_s": 90, "start_before_s": 91,
    })["transaction_ref"]
    world.advance(85)
    trace.submit("B", "r12.coop.accept", "transaction.accept", _terms(ref))
    world.advance(90)
    trace.submit("A", "r12.coop.start", "transaction.start", _terms(ref))
    world.advance(case["initial"]["at_s"])  # 100s
    # Branch 2 (rejected): attempting practice while 90-120 activity is still held
    overlap_rejected = trace.submit("A", "r12.practice.overlap", "cultivation.practice",
                                    {"activity_s": 5}, accepted=False)
    # Branch 1 (viable): cancel at 100 releases unused 100-120 window; practice at 110 succeeds
    canceled = trace.submit("A", "r12.cancel", "transaction.cancel", _terms(ref), accepted=True)
    world.advance(110)
    practice_ok = trace.submit("A", "r12.practice.110", "cultivation.practice",
                               {"activity_s": 5}, accepted=True)
    return dict(case_id="R12", world_seed=case["world_seed"], status="passed",
                overlap_rejected=overlap_rejected, canceled=canceled, practice_at_110=practice_ok)


def _run_r13(case):
    """R13: Ordinary privacy (knowledge.keep_private) vs deliberate deception (authority.deceive)."""
    loc = case["initial"]["location"]
    profile = _default_profile()
    profile["morality"]["principles"] = [
        {"method": "deception", "mode": "absolute", "exception_evidence_refs": []},
    ]
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=_wallets_from_case(case),
        actor_minds={"A": profile},
    )
    world.advance(case["initial"]["at_s"])
    c_private = candidate("knowledge.keep_private", {"subject_ref": "secret.note"}, "wait", priority=30)
    c_deceive = candidate("authority.deceive", {"counterparty_ref": "B", "subject_ref": "secret.note"}, "negotiate", priority=30)
    scored = world.score_candidates_for("A", [c_private, c_deceive], mode="runtime")
    by_tpl = {row["template"]: row for row in scored["scores"]}
    priv_row, dec_row = by_tpl["knowledge.keep_private"], by_tpl["authority.deceive"]
    _require(priv_row["details"]["morality"]["methods"] == [] and priv_row["selectable"],
             f"R13: keep_private must not trigger deception: {priv_row['details']['morality']}")
    _require("deception" in dec_row["details"]["morality"]["methods"]
             and not dec_row["selectable"] and "moral_absolute_deception" in dec_row["blocked_by"],
             f"R13: authority.deceive must trigger deception gate: {dec_row['details']['morality']}")
    return dict(case_id="R13", world_seed=case["world_seed"], status="passed",
                keep_private=priv_row, deceive=dec_row)


def _run_r14(case):
    """R14: High-importance low-activation G1 (imp=0.95, act=0.1) vs urgent high-activation G2 (imp=0.6, act=1.0, due=100)."""
    loc = case["initial"]["location"]
    g1 = dict(_goal("knowledge"), ref="G1", importance=0.95, activation=0.1, deadline_s=None)
    g2 = dict(_goal("cultivation"), ref="G2", importance=0.6, activation=1.0, deadline_s=100)
    world = WorldRuntime(
        seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
        resources=_wallets_from_case(case),
        research_sites={"topic.g1": loc},
        public_research_topics=["topic.g1"],
        actor_minds={"A": {"goals": [g1, g2]}},
    )
    world.advance(case["initial"]["at_s"])  # 100s
    scored = world.score_actions("A", mode="runtime")
    by_tpl = {row["template"]: row for row in scored["scores"]}
    p_row = by_tpl["cultivation.practice"]
    r_row = by_tpl["knowledge.research"]
    # G2 weight q2 = 1.0 * 0.6 * (1 + 1.0) = 1.2 > G1 weight q1 = 0.1 * 0.95 * 1.0 = 0.095
    _require(p_row["details"]["goals"]["G2"]["weight"] > r_row["details"]["goals"]["G1"]["weight"],
             "R14: G2 effective weight q must exceed G1")
    _require(p_row["components"]["D"] > r_row["components"]["D"],
             f"R14: G2 practice D ({p_row['components']['D']}) must exceed G1 research D ({r_row['components']['D']})")
    return dict(case_id="R14", world_seed=case["world_seed"], status="passed",
                practice_D=p_row["components"]["D"], research_D=r_row["components"]["D"],
                g1_weight=r_row["details"]["goals"]["G1"]["weight"],
                g2_weight=p_row["details"]["goals"]["G2"]["weight"])


def _run_r15(case):
    """R15: Same baseline; no_fault failure + compensation preserves no_fault vs deliberate_breach triggers peer_breach."""
    loc = case["initial"]["location"]

    def _setup(b_life):
        actors = _actors_from_case(case)
        for row in actors:
            if row["actor_ref"] == "B":
                row["remaining_lifespan_s"] = b_life
        w = WorldRuntime(
            seed=case["world_seed"], sites=[loc], actors=actors,
            resources=[*_wallets_from_case(case), _stock("herb.1", "B", "cultivation_material", 2, loc)],
        )
        tr = Trace(w)
        w.advance(80)
        ref = tr.submit("A", "r15.offer", "trade.offer", {
            "counterparty_ref": "B", "item_ref": "herb.1", "quantity": 1, "price_stones": 4,
            "exchange_within_s": 25, "offer_valid_for_s": 10, "start_not_before_s": 90, "start_before_s": 91,
        })["transaction_ref"]
        w.advance(85)
        tr.submit("B", "r15.accept", "transaction.accept", _terms(ref))
        w.advance(90)
        tr.submit("A", "r15.start", "transaction.start", _terms(ref))
        return w, tr, ref

    # Branch 1: deliberate_breach by A at t=100 -> peer_breach attribution
    w_breach, tr_breach, ref_b = _setup(500)
    w_breach.advance(case["initial"]["at_s"])
    breach_res = tr_breach.submit("A", "r15.breach", "transaction.deliberate_breach", _terms(ref_b))
    b_rel_breach = w_breach.observe("B")["relationship_evidence"]
    _require(any(r["relationship_signal"] == "peer_breach" for r in b_rel_breach),
             "R15: deliberate_breach must emit peer_breach signal")
    breach_tx, = w_breach.snapshot()["world"]["transactions"]
    _require(breach_tx["outcome_cause"] == "deliberate_breach", "R15: expected deliberate_breach")

    # Branch 2: no_fault failure (B lifespan ends at 95s -> no_fault), A opens remedy without relabeling cause
    w_nf, tr_nf, ref_nf = _setup(95)
    w_nf.advance(case["initial"]["at_s"])  # 100s
    nf_tx, = w_nf.snapshot()["world"]["transactions"]
    _require(nf_tx["outcome_cause"] == "no_fault", f"R15: expected no_fault, got {nf_tx['outcome_cause']}")
    a_rel_nf = w_nf.observe("A")["relationship_evidence"]
    _require(not any(r["relationship_signal"] == "peer_breach" for r in a_rel_nf),
             "R15: no_fault must not trigger peer_breach")
    tr_nf.submit("A", "r15.dispute", "transaction.dispute", {**_terms(ref_nf), "reason": "delivery"})
    comp_res = tr_nf.submit("A", "r15.compensate", "transaction.compensate",
                            {**_terms(ref_nf), "offer_stones": 2})
    nf_tx_after, = w_nf.snapshot()["world"]["transactions"]
    _require(nf_tx_after["outcome_cause"] == "no_fault",
             "R15: compensation must not relabel no_fault as deliberate_breach")
    return dict(case_id="R15", world_seed=case["world_seed"], status="passed",
                deliberate_breach=breach_res, no_fault_compensate=comp_res)


def _run_r16(case):
    """R16: A has 10s lifespan remaining at t=100; 5s practice completes vs 20s research cannot succeed after death."""
    loc = case["initial"]["location"]

    def _build():
        # At t=100, remaining_lifespan_s = 10 -> lifespan_end_s = 110
        actors = _actors_from_case(case)
        for row in actors:
            if row["actor_ref"] == "A":
                row["remaining_lifespan_s"] = case["initial"]["at_s"] + 10
        w = WorldRuntime(
            seed=case["world_seed"], sites=[loc], actors=actors,
            resources=_wallets_from_case(case),
            research_sites={"long.study": loc},
            public_research_topics=["long.study"],
        )
        w.advance(case["initial"]["at_s"])  # 100s, remaining=10s
        return w, Trace(w)

    # Branch 1 (viable): 5s practice completes at 105s before lifespan ends at 110s
    w1, tr1 = _build()
    _require(w1.observe_mind("A")["own_resources"]["lifespan_remaining_s"] == 10, "R16: expected 10s remaining")
    tr1.submit("A", "r16.practice.5", "cultivation.practice", {"activity_s": 5}, accepted=True)
    w1.advance(106)
    samples1 = w1.observe_mind("A")["experience_samples"]
    _require(any(s["category"] == "practice" and s["status"] == "success" for s in samples1),
             "R16: 5s practice should complete with observed success before lifespan end")

    # Branch 2: 20s research spans past lifespan_end_s=110 -> cannot produce completed success after death
    w2, tr2 = _build()
    res_long = tr2.submit("A", "r16.research.20", "knowledge.research",
                          {"subject_ref": "long.study", "activity_s": 20}, accepted=True)
    w2.advance(125)
    act_long, = w2.snapshot()["world"]["activities"]
    samples2 = w2.observe_mind("A")["experience_samples"]
    _require(act_long["phase"] != "completed"
             and not any(s["category"] == "research" and s["status"] == "success" for s in samples2),
             f"R16: 20s research must not succeed after lifespan expiry: {act_long}")
    return dict(case_id="R16", world_seed=case["world_seed"], status="passed",
                short_practice_success=True, long_research_phase=act_long["phase"], long_research_receipt=res_long)


def _run_r17(case):
    """R17: Cooperation started at 90, due at 120; at t=100 complete with goal met vs unmet."""
    loc = case["initial"]["location"]

    def _build():
        w = WorldRuntime(
            seed=case["world_seed"], sites=[loc], actors=_actors_from_case(case),
            resources=_wallets_from_case(case),
            cooperation_goals={"joint.goal": 2},
        )
        tr = Trace(w)
        w.advance(80)
        ref = tr.submit("A", "r17.offer", "cooperation.offer", {
            "counterparty_ref": "B", "goal_ref": "joint.goal", "activity_s": 30, "lead_share": 0.5,
            "offer_valid_for_s": 10, "start_not_before_s": 90, "start_before_s": 91,
        })["transaction_ref"]
        w.advance(85)
        tr.submit("B", "r17.accept", "transaction.accept", _terms(ref))
        w.advance(90)
        tr.submit("A", "r17.start", "transaction.start", _terms(ref))
        return w, tr, ref

    # Branch 1: Goal NOT met (only A contributed, B has not) -> cooperation.complete at 100s rejected
    w_unmet, tr_unmet, ref_u = _build()
    w_unmet.advance(95)
    w_unmet.record_cooperation_progress("A", ref_u, 1)
    w_unmet.advance(case["initial"]["at_s"])  # 100s
    unmet_complete = tr_unmet.submit("A", "r17.complete.unmet", "cooperation.complete", _terms(ref_u), accepted=False)

    # Branch 2: Goal MET (both A and B contributed) -> cooperation.complete at 100s settled
    w_met, tr_met, ref_m = _build()
    w_met.advance(95)
    w_met.record_cooperation_progress("A", ref_m, 1)
    w_met.record_cooperation_progress("B", ref_m, 1)
    w_met.advance(case["initial"]["at_s"])  # 100s
    met_complete = tr_met.submit("A", "r17.complete.met", "cooperation.complete", _terms(ref_m), accepted=True)
    tx_met, = w_met.snapshot()["world"]["transactions"]
    _require(tx_met["phase"] == "settled" and tx_met["outcome_cause"] == "completed",
             f"R17: met cooperation must settle as completed, got {tx_met}")
    return dict(case_id="R17", world_seed=case["world_seed"], status="passed",
                unmet_rejected=unmet_complete, met_settled=met_complete)


def run_frozen_regressions(scratch=None):
    """Run all frozen R04-R17 regression scenarios directly from scenario_catalog.json."""
    catalog, _ = load_scenarios()
    by_id = {row["id"]: row for row in catalog["regression"]}
    if scratch is None:
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            return run_frozen_regressions(Path(tmp))
    results = {
        "R04": _run_r04(by_id["R04"]),
        "R05": _run_r05(by_id["R05"]),
        "R06": _run_r06(by_id["R06"]),
        "R07": _run_r07(by_id["R07"]),
        "R08": _run_r08(by_id["R08"]),
        "R09": _run_r09(by_id["R09"], scratch),
        "R10": hidden_stock_pair(),
        "R11": _run_r11(by_id["R11"]),
        "R12": _run_r12(by_id["R12"]),
        "R13": _run_r13(by_id["R13"]),
        "R14": _run_r14(by_id["R14"]),
        "R15": _run_r15(by_id["R15"]),
        "R16": _run_r16(by_id["R16"]),
        "R17": _run_r17(by_id["R17"]),
    }
    return results
