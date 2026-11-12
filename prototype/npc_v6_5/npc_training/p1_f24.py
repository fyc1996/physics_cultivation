"""Consolidated F24 subject-reference registration acceptance suite (all 4 positive/negative groups)."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .domain import load_domain
from .p1_smoke import Trace, _require, _stock
from .world_events import validate_authority_event
from .world_runtime import WorldRuntime


def run_f24_acceptance(scratch=None):
    """Verify all four P1_ACCEPTANCE.md F24 registration groups in one consolidated run."""
    if scratch is None:
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            return run_f24_acceptance(Path(tmp))
    domain, _ = load_domain()
    groups = {}

    # Group 1: Ordinary actions and zero-asset transactions (registered pass vs unregistered rejected, zero side effects)
    w1 = WorldRuntime(
        seed=17, sites=["hall"],
        actors=[dict(actor_ref=ref, site_ref="hall", age_s=50, remaining_lifespan_s=200) for ref in ("A", "B")],
        resources=[_stock("wallet.A", "A", "spirit_stones", 10, None),
                   _stock("wallet.B", "B", "spirit_stones", 10, None)],
        cooperation_goals={"joint": 2},
    )
    tr1 = Trace(w1)
    ok_act = tr1.submit("A", "f24.g1.ok_act", "cultivation.practice", {"activity_s": 2}, accepted=True)
    ok_tx = tr1.submit("A", "f24.g1.ok_coop", "cooperation.offer", {
        "counterparty_ref": "B", "goal_ref": "joint", "activity_s": 5, "lead_share": 0.5,
        "offer_valid_for_s": 10, "start_not_before_s": 5, "start_before_s": 10,
    }, accepted=True)
    snap_before_bad = w1.snapshot()
    events_before_bad = w1.events_after()
    # Unregistered submitting actor
    bad_actor_receipt = w1.submit("ghost", {
        "command_id": "f24.g1.bad_actor", "expected_world_revision": None,
        "action": {"action_id": "act.bad", "actor_ref": "ghost", "observation_ref": "obs",
                   "observed_at_s": 0, "template": "cultivation.practice", "terms": {"activity_s": 2}},
    })
    _require(bad_actor_receipt["decision"] == "rejected" and bad_actor_receipt["reason"] == "unregistered_actor",
             f"F24-G1: unregistered actor not rejected: {bad_actor_receipt}")
    # Registered actor proposing zero-asset cooperation to unregistered counterparty
    bad_peer_receipt = tr1.submit("A", "f24.g1.bad_peer", "cooperation.offer", {
        "counterparty_ref": "ghost_peer", "goal_ref": "joint", "activity_s": 5, "lead_share": 0.5,
        "offer_valid_for_s": 10, "start_not_before_s": 5, "start_before_s": 10,
    }, accepted=False)
    _require(w1.snapshot() == snap_before_bad and w1.events_after() == events_before_bad,
             "F24-G1: rejected unregistered submission mutated world or journal")
    groups["ordinary_and_zero_asset"] = dict(status="passed", ok_action=ok_act["decision"],
                                             ok_zero_asset=ok_tx["decision"],
                                             unregistered_actor=bad_actor_receipt["reason"],
                                             unregistered_peer=bad_peer_receipt["reason"])

    # Group 2: System activity_ended event delivers to registered participant; forged participant/recipient/type rejected
    w1.advance(2)
    ended = next(ev for ev in w1.events_after() if ev["kind"] == "activity_ended")
    _require(ended["actor_refs"] == ["A"] and ended["source"]["kind"] == "scheduled",
             "F24-G2: scheduled activity_ended must deliver to registered participant A")
    _require(any(s["category"] == "practice" for s in w1.observe_mind("A")["experience_samples"]),
             "F24-G2: registered participant did not receive activity experience")
    # Forge unregistered participant, unregistered recipient, and collective-as-actor on activity_ended event
    forged_rejections = {}
    for label, mutator in (
        ("forged_participant", lambda ev: (ev["data"]["person_reservation"].update(actor_ref="ghost"),
                                           ev.update(actor_refs=["ghost"]))),
        ("forged_recipient", lambda ev: ev["data"]["disclosures"][0].update(recipient_ref="ghost")),
        ("wrong_type_collective_as_actor", lambda ev: (ev["data"]["person_reservation"].update(actor_ref="sect.1"),
                                                       ev.update(actor_refs=["sect.1"]))),
    ):
        forged = deepcopy(ended)
        mutator(forged)
        rejected = False
        try:
            validate_authority_event(
                domain, forged, actors={"A", "B"}, owners={"A", "B", "sect.1"}, sites={"hall"},
                identity={"event_ref": forged["event_ref"], "sequence": forged["sequence"], "at_s": forged["at_s"]},
            )
        except ValueError:
            rejected = True
        _require(rejected, f"F24-G2: {label} was not rejected by authority event validator")
        forged_rejections[label] = "rejected"
    groups["system_activity_delivery"] = dict(status="passed", valid_event=ended["event_ref"],
                                              forged_rejections=forged_rejections)

    # Group 3: Registered actor/sect/organization ownership vs unknown owner / wallet-as-account / mismatched holder
    w3 = WorldRuntime(
        seed=17, sites=["hall"],
        actors=[dict(actor_ref="A", site_ref="hall", age_s=50, remaining_lifespan_s=200)],
        collective_owners=[{"owner_ref": "sect.1", "kind": "sect"}, {"owner_ref": "org.1", "kind": "organization"}],
        resources=[
            _stock("wallet.A", "A", "spirit_stones", 10, None),
            _stock("wallet.sect", "sect.1", "spirit_stones", 30, None),
            _stock("herb.org", "org.1", "cultivation_material", 5, "hall"),
        ],
    )
    snap_g3 = w3.snapshot()
    g3_checks = {}
    # Unknown owner at construction
    unknown_owner_rejected = False
    try:
        WorldRuntime(seed=17, sites=["hall"],
                     actors=[dict(actor_ref="A", site_ref="hall", age_s=50, remaining_lifespan_s=200)],
                     resources=[_stock("herb.bad", "unknown_owner", "cultivation_material", 1, "hall")])
    except ValueError:
        unknown_owner_rejected = True
    _require(unknown_owner_rejected, "F24-G3: unknown resource owner must be rejected")
    g3_checks["unknown_owner"] = "rejected"
    # Wallet ID used as account subject
    wallet_as_owner = w3.change_resources("f24.g3.wallet_account", [{
        "operation": "transfer", "resource_ref": "herb.org", "owner_ref": "org.1",
        "recipient_ref": "wallet.A", "quantity": 1, "new_lot_ref": "herb.split1",
    }])
    _require(wallet_as_owner["decision"] == "rejected", f"F24-G3: wallet as account not rejected: {wallet_as_owner}")
    g3_checks["wallet_as_account"] = wallet_as_owner["decision"]
    # Mismatched holder (claiming sect.1 holds herb.org owned by org.1)
    mismatched_holder = w3.change_resources("f24.g3.wrong_holder", [{
        "operation": "transfer", "resource_ref": "herb.org", "owner_ref": "sect.1",
        "recipient_ref": "A", "quantity": 1, "new_lot_ref": "herb.split2",
    }])
    _require(mismatched_holder["decision"] == "rejected", f"F24-G3: wrong holder not rejected: {mismatched_holder}")
    g3_checks["mismatched_holder"] = mismatched_holder["decision"]
    _require(w3.snapshot() == snap_g3, "F24-G3: rejected resource ops mutated ledger")
    groups["resource_accounts_and_holders"] = dict(status="passed", registered_owners=["A", "sect.1", "org.1"],
                                                   rejections=g3_checks)

    # Group 4: Zero-posting authoritative consequence subject & savegame historical replay tamper detection
    tr3 = Trace(w3)
    bad_conseq = tr3.submit("A", "f24.g4.unreg_conseq", "authority.negotiate", {
        "counterparty_ref": "ghost_target", "cost_bearer_ref": "A", "cost_stones": 1,
    }, accepted=False)
    _require(bad_conseq["decision"] == "rejected", "F24-G4: unregistered consequence subject must be rejected")
    # Save valid history, verify clean load, then tamper historical event actor_ref and verify load rejects
    save_ok = scratch / "f24_ok.json"
    w1.save_game(save_ok)
    loaded = WorldRuntime.load_game(save_ok)
    _require(loaded.snapshot() == w1.snapshot() and loaded.events_after() == w1.events_after(),
             "F24-G4: clean savegame load diverged")
    raw = json.loads(save_ok.read_text(encoding="utf-8"))
    # Tamper first event's actor_refs to unregistered subject and recompute checksum to test semantic replay check
    from .savegame import _checksum
    raw["payload"]["state"]["runtime"]["_journal"][0]["actor_refs"] = ["ghost_historical"]
    raw["sha256"] = _checksum(raw["payload"])
    save_bad = scratch / "f24_bad.json"
    save_bad.write_text(json.dumps(raw), encoding="utf-8")
    tamper_rejected = False
    try:
        WorldRuntime.load_game(save_bad)
    except ValueError:
        tamper_rejected = True
    _require(tamper_rejected, "F24-G4: tampered historical actor reference must fail savegame replay validation")
    groups["consequence_and_historical_replay"] = dict(status="passed",
                                                       unregistered_consequence=bad_conseq["reason"],
                                                       clean_save_reload=True,
                                                       tampered_history_rejected=tamper_rejected)

    return dict(case_id="F24", status="passed", groups=groups)
