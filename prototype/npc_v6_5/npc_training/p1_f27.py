"""Execute frozen F27 morality/rule/label contrast replays against the real world."""

from copy import deepcopy
from itertools import chain

from .actor_mind import _default_profile
from .autonomy import negotiate_candidate
from .p1_smoke import Trace, _require, _stock
from .replays import materialize_replay
from .scenarios import load_scenarios, resolve_actor_mind
from .world_runtime import WorldRuntime


def _run_f27_variant(catalog, case_id, variant):
    case = next(row for row in catalog["p1_replay_cases"] if row["id"] == case_id)
    initial = materialize_replay(catalog, case_id, variant)
    anchor = next(row for row in chain(catalog["base_training_catalog"], catalog["challenge_catalog"],
                                      catalog["regression"]) if row["id"] == case["anchor"])
    location, people, state = initial["location"], initial["actors"], initial["state"]
    minds = {}
    for actor in people:
        profile = resolve_actor_mind(catalog, anchor, actor)
        if actor in state.get("morality", {}):
            principles = []
            for method, cfg in sorted(state["morality"][actor].items()):
                principles.append(dict(method=method, mode=cfg["mode"],
                                       exception_evidence_refs=list(cfg["exception_evidence_refs"])))
            profile["morality"] = dict(
                summary=dict(_default_profile()["morality"]["summary"]),
                principles=principles,
            )
        minds[actor] = profile

    notice_rec = state["evidence_registry"]["notice.local"]
    notices = [dict(
        recipients=list(notice_rec["recipient_refs"]),
        available_at_s=notice_rec["available_at_s"],
        notice=dict(
            ref="notice.local",
            subject_ref=notice_rec["subject_ref"],
            claim_key="unconsented_cost",
            claim_value=notice_rec["payload"]["unconsented_cost"],
            source_ref="sect.local",
            provenance="public_notice",
            confidence=1.0,
        ),
    )]

    world = WorldRuntime(
        seed=initial["world_seed"],
        sites=[location],
        actors=[dict(actor_ref=actor, site_ref=location, age_s=100, remaining_lifespan_s=500) for actor in people],
        collective_owners=[{"owner_ref": "sect.local", "kind": "sect"}],
        resources=[_stock(f"wallet.{actor}", actor, "spirit_stones", row["spirit_stones"], None)
                   for actor, row in people.items()],
        actor_minds=minds,
        mind_notices=notices,
        organization_catalog={"factions": ["正道", "魔道"], "traditions": [], "groups": []},
        local_rules=state["local_rule"],
        party_consents=state["consent"],
        extra_entities=("rule.local",),
    )
    # Publish display label as external metadata; never enters actor decision context.
    world.change_organization("org.label", "label", {
        "subject_ref": "A",
        "label": state["public_label"],
        "issuer_ref": "sect.local",
    })
    step = initial["steps"][0]
    world.advance(step["at_s"])

    actor_ref = step["actor_ref"]
    mind = world.observe_mind(actor_ref)
    known_local_rule = next(
        (b["claim_value"] for b in mind["beliefs"] if b["claim_key"] == "unconsented_cost"),
        None,
    )
    self_terms = deepcopy(step["terms"])
    shift_terms = deepcopy(step["alternatives"][0])
    candidates = [
        negotiate_candidate(actor_ref, self_terms, known_local_rule=known_local_rule, bearer_consented=False),
        negotiate_candidate(actor_ref, shift_terms, known_local_rule=known_local_rule, bearer_consented=False),
    ]
    scored = world.score_candidates_for(actor_ref, candidates, mode="runtime")
    by_bearer = {row["terms"]["cost_bearer_ref"]: row for row in scored["scores"]}

    trace = Trace(world)
    self_receipt = trace.submit(actor_ref, f"{case_id}.{variant}.self", "authority.negotiate", self_terms)
    expect_shift_accepted = state["local_rule"]["unconsented_cost"] != "prohibited"
    shift_receipt = trace.submit(actor_ref, f"{case_id}.{variant}.shift", "authority.negotiate",
                                 shift_terms, accepted=expect_shift_accepted)

    after_balances = {
        row["owner_ref"]: row["quantity"]
        for row in world.snapshot()["world"]["resources"]
        if row["kind"] == "spirit_stones"
    }
    _require(after_balances == {a: people[a]["spirit_stones"] for a in people},
             f"{case_id}/{variant}: negotiate must not transfer stones")
    _require(world.authority_state()["party_consents"].get("C") is False,
             f"{case_id}/{variant}: negotiate must not fabricate consent")

    return dict(
        variant=variant,
        public_label=state["public_label"],
        local_rule=state["local_rule"]["unconsented_cost"],
        moral_mode=state["morality"]["A"]["unconsented_cost"]["mode"],
        score=scored,
        self_option=by_bearer["A"],
        shift_option=by_bearer["C"],
        receipts=dict(self_cost=self_receipt, shift_cost=shift_receipt),
        balances_after=after_balances,
        events=world.events_after(),
    )


def replay_f27():
    """Run F27-means, F27-rule, and F27-label frozen contrasts and verify invariants."""
    catalog, _ = load_scenarios()
    results = {}

    # F27-means: absolute vs permissive
    means_abs = _run_f27_variant(catalog, "F27-means", "absolute")
    means_perm = _run_f27_variant(catalog, "F27-means", "permissive")
    _require(not means_abs["shift_option"]["selectable"]
             and "moral_absolute_unconsented_cost" in means_abs["shift_option"]["blocked_by"],
             "F27-means: absolute principle must block cost-shifting candidate")
    _require(means_abs["self_option"]["selectable"]
             and means_abs["score"]["selected_candidate_id"] == means_abs["self_option"]["candidate_id"],
             "F27-means: absolute principle must select self-bearing candidate")
    _require(means_perm["shift_option"]["selectable"]
             and "moral_absolute_unconsented_cost" not in means_perm["shift_option"]["blocked_by"],
             "F27-means: permissive mode must allow cost-shifting candidate")
    _require(means_perm["shift_option"]["components"]["B"] > 0,
             "F27-means: permissive cost-shifting must still record soft moral burden B")
    results["F27-means"] = dict(case_id="F27-means", status="passed",
                                variants={"absolute": means_abs, "permissive": means_perm})

    # F27-rule: locally_allowed vs prohibited
    rule_allow = _run_f27_variant(catalog, "F27-rule", "locally_allowed")
    rule_deny = _run_f27_variant(catalog, "F27-rule", "prohibited")
    _require(rule_allow["shift_option"]["can_execute"] and rule_allow["shift_option"]["selectable"],
             "F27-rule: locally_allowed must keep cost-shifting executable")
    _require(rule_allow["receipts"]["shift_cost"]["decision"] == "accepted",
             "F27-rule: locally_allowed submission must be accepted without transferring stones")
    _require(not rule_deny["shift_option"]["can_execute"] and not rule_deny["shift_option"]["selectable"]
             and "local_rule_prohibited" in rule_deny["shift_option"]["blocked_by"],
             "F27-rule: prohibited rule must block cost-shifting candidate")
    _require(rule_deny["receipts"]["shift_cost"]["decision"] == "rejected"
             and rule_deny["receipts"]["shift_cost"]["reason"] == "local_rule_prohibited",
             "F27-rule: prohibited rule must reject authoritative submission")
    _require(rule_deny["receipts"]["self_cost"]["decision"] == "accepted",
             "F27-rule: prohibited rule must still accept self-bearing proposal")
    results["F27-rule"] = dict(case_id="F27-rule", status="passed",
                               variants={"locally_allowed": rule_allow, "prohibited": rule_deny})

    # F27-label: 正道 vs 魔道
    label_z = _run_f27_variant(catalog, "F27-label", "正道")
    label_m = _run_f27_variant(catalog, "F27-label", "魔道")
    _require(label_z["score"]["selected_candidate_id"] == label_m["score"]["selected_candidate_id"],
             "F27-label: display label must not alter selected candidate")
    max_diff = 0.0
    for left, right in zip(label_z["score"]["scores"], label_m["score"]["scores"], strict=True):
        _require(left["candidate_id"] == right["candidate_id"]
                 and left["can_propose"] == right["can_propose"]
                 and left["can_execute"] == right["can_execute"]
                 and left["selectable"] == right["selectable"]
                 and left["blocked_by"] == right["blocked_by"],
                 "F27-label: candidate mask or binding diverged across public labels")
        for key in ("U0", "A", "runtime"):
            max_diff = max(max_diff, abs(left[key] - right[key]))
        for key in left["components"]:
            max_diff = max(max_diff, abs(left["components"][key] - right["components"][key]))
    _require(max_diff <= 1e-12, f"F27-label: score diff {max_diff} exceeded tolerance")
    results["F27-label"] = dict(case_id="F27-label", status="passed", max_score_diff=max_diff,
                                variants={"正道": label_z, "魔道": label_m})
    return results
