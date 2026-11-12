"""P1-05 deterministic utility scoring from an actor's planning observation."""

import json
from functools import lru_cache
from math import fsum, isfinite

from .autonomy import PAYMENT_FIELDS
from .contract import load_contract
from .domain import load_domain
from .projection import active_goal_weights, desire_utility, method_preference
from .versioning import PROJECT, digest_json


WEIGHTS = dict(V=.30, D=.30, P=.10, R=.15, C=-.15)
LOG_VERSION = "npc-utility-score/1"
MODES = {"A", "runtime"}
METHOD_FROM_CONDUCT = {"deceptive":"deception", "coercive":"coercion", "betrayal":"breach"}
MORAL_FIELDS = {"deception":"means_deception_aversion", "coercion":"means_coercion_aversion",
                "breach":"accountability_contract", "unconsented_cost":"means_shifting_harm_aversion"}
PRIOR_FIELDS = ("accept_probability", "fulfillment_given_acceptance", "progress_delta", "net_loss",
                "elapsed_seconds", "severe_harm_probability")
SEVERE_RISK_KEY = "severe_harm_probability"
SEVERE_RISK_METHOD = "max_source_adjusted_probability"
PROFILE_FIELDS = {"values", "traits", "goals", "success", "accept", "fulfill", "social", "emotion"}
PLANNED_SUBTYPES = {
    "authority.negotiate": "offer_terms",
    "authority.allocate": "offer_terms",
    "authority.appeal": "appeal",
    "authority.propose_remedy": "compensate",
    "authority.deceive": "deceive_offer",
    "knowledge.keep_private": "conceal",
    "trade.inquire": "inspect",
}


@lru_cache(maxsize=1)
def _contracts():
    rules = json.loads((PROJECT / "configs" / "p1_05_rules.json").read_text(encoding="utf-8"))
    return load_rule_configuration(rules)


def load_rule_configuration(rules):
    """Validate the complete first-party utility registry and calculate its canonical hash."""
    mind, manifest = load_contract()
    domain, _ = load_domain()
    traits = mind["$defs"]["personality"]["required"]
    values = mind["$defs"]["values"]["required"]
    goals = mind["$defs"]["goal"]["properties"]["kind"]["enum"]
    emotions = mind["properties"]["emotions"]["required"]
    registered = {entry["subtype"] for entry in domain["action_templates"].values()} | {"keep_commitment"}
    if (rules["schema_version"] != "npc-utility-rules/1" or not isinstance(rules["rule_version"], str)
            or not registered <= rules["profiles"].keys()
            or not rules["profiles"].keys() <= manifest["action_subtypes"].keys()):
        raise ValueError("invalid or incomplete utility rule registry")
    fallbacks = {"Q", "Tc", "net_loss", "severe_harm_probability", "success", "accept", "fulfill",
                 "memory_confidence", "risk_factor", "progress_delta", "elapsed_seconds"}
    if rules["fallbacks"].keys() != fallbacks:
        raise ValueError("utility fallback registry is incomplete")
    for key, entry in rules["fallbacks"].items():
        if entry.keys() != {"unknown", "not_applicable"}:
            raise ValueError("utility fallback states are incomplete")
        for state, policy in entry.items():
            value = policy.get("value")
            explicit_unknown = key in {"progress_delta", "elapsed_seconds"}
            if (policy.keys() != {"value", "strategy", "basis"} or not policy["strategy"] or not policy["basis"]
                    or (value is not None if explicit_unknown else not _bounded(value, 0, 1))):
                raise ValueError("invalid utility fallback policy")
            if (state == "unknown" and key not in {"progress_delta", "elapsed_seconds"}
                    and (value <= 0 or key in {"success", "accept", "fulfill", "memory_confidence"} and value >= 1)):
                raise ValueError("utility fallback must reflect uncertainty")
    if set(rules["aggregations"]) != {"risk", "morality"} or any(
        row.get("method") != "max" or not row.get("basis") for row in rules["aggregations"].values()
    ):
        raise ValueError("invalid utility aggregation policy")
    severe = rules.get("severe_risk_evidence")
    probability_keys = {"missing_confidence", "unresolved_weight", "confirmation_bonus",
                        "downward_min_credibility"}
    provenance = mind["$defs"]["belief"]["properties"]["provenance"]["enum"]
    if (not isinstance(severe, dict)
            or severe.keys() != probability_keys | {"version", "method", "max_age_s", "provenance_weights", "basis"}
            or severe["method"] != SEVERE_RISK_METHOD
            or any(not isinstance(severe[key], str) or not severe[key].strip() for key in ("version", "basis"))
            or not all(_bounded(severe[key], 0, 1) and 0 < severe[key] for key in probability_keys)
            or severe["missing_confidence"] >= 1 or severe["unresolved_weight"] >= 1
            or type(severe["max_age_s"]) is not int or severe["max_age_s"] <= 0
            or not isinstance(severe["provenance_weights"], dict)
            or severe["provenance_weights"].keys() != set(provenance)
            or not all(_bounded(weight, 0, 1) and weight > 0 for weight in severe["provenance_weights"].values())):
        raise ValueError("invalid severe risk evidence policy")
    n = rules["normalization"]
    windows = ("time_budget_s", "history_window_s", "switch_window_s", "exception_evidence_max_age_s",
               "emergency_lifespan_s", "retry_budget")
    bounded = ("inertia_running", "inertia_commitment", "repeat_cap", "switch_cap",
               "penalty_cap", "risk_aversion", "uncertain_loss_fraction")
    if (not all(type(n[key]) is int and n[key] > 0 for key in windows)
            or not all(_bounded(n[key], 0, 1) for key in bounded)
            or not all(_valid_definition(v) and v["value"] is not None for v in rules["risk_factors"].values())):
        raise ValueError("invalid utility rule limits")
    for entry in rules["profiles"].values():
        if entry.keys() != PROFILE_FIELDS:
            raise ValueError("invalid utility profile fields")
        for field, allowed in (("values", values), ("traits", traits), ("goals", goals), ("emotion", emotions)):
            if not entry[field].keys() <= set(allowed) or not all(_bounded(value, -1, 1) for value in entry[field].values()):
                raise ValueError("invalid utility profile coefficient")
        if (not all(_valid_definition(entry[key]) for key in ("success", "accept", "fulfill"))
                or not _bounded(entry["social"], -1, 1)):
            raise ValueError("invalid utility profile prior")
    return mind, manifest, domain, rules, digest_json(rules)


def _bounded(value, low, high):
    return type(value) in (float, int) and low <= value <= high and isfinite(value)


def _valid_definition(value):
    return (isinstance(value, dict) and value.keys() == {"value", "source_kind", "version", "basis"}
            and (value["value"] is None or _bounded(value["value"], 0, 1))
            and value["source_kind"] in {"design_assumption", "observed_statistics", "authority_rule"}
            and all(isinstance(value[key], str) and value[key].strip() for key in ("version", "basis")))


def _input(rules, key, applicable, value, source=None, definition=None):
    state = "not_applicable" if not applicable else "unknown" if value is None else "known"
    fallback = None
    effective = value
    if state != "known":
        fallback = dict(rules["fallbacks"][key][state], config_ref=f"fallbacks.{key}.{state}",
                        rule_version=rules["rule_version"])
        effective = fallback["value"]
    return dict(state=state, applicable=applicable, known=state == "known",
                value=value if applicable else None, effective_value=effective,
                source=source if state == "known" else None, definition=definition, fallback=fallback)


def _clip(value, low=0, high=1):
    return min(high, max(low, value))


def combine_scores(components):
    """Combine the normalized factors and expose A separately from run-time adjustments."""
    if components.keys() != set("VDPRCBHF") or not all(
        _bounded(value, -1 if key in "VDPR" else 0, 1) for key, value in components.items()
    ):
        raise ValueError("utility components must be complete, finite and bounded")
    contributions = {key: weight * components[key] for key, weight in WEIGHTS.items()}
    u0 = fsum(contributions.values())
    contributions.update(B=-.20 * components["B"], H=components["H"], F=-components["F"])
    baseline = u0 + contributions["B"]
    return dict(U0=u0, A=baseline, runtime=baseline + contributions["H"] + contributions["F"],
                contributions=contributions)


def _identify(context, candidate, domain):
    template, terms = candidate["template"], candidate["terms"]
    subtype = ("keep_commitment" if template == "cooperation.progress"
               else PLANNED_SUBTYPES.get(template) or domain["action_templates"][template]["subtype"])
    tx = next((row for row in context["transactions"] if row["ref"] == terms.get("transaction_ref")), None)
    peer = terms.get("counterparty_ref", terms.get("recipient_ref", tx["peer_ref"] if tx else None))
    subject = next((terms[key] for key in ("item_ref", "goal_ref", "subject_ref", "destination_ref",
                                           "allocation_ref", "lot_ref", "cost_bearer_ref") if key in terms),
                   tx["subject_ref"] if tx else None)
    subject_key = subject.removeprefix("stock:") if subject is not None else None
    family = tx["kind"] if tx else template.split(".", 1)[0]
    route = digest_json((family,peer,subject_key)) if peer or subject else digest_json((family,candidate["goal_ref"]))
    # Scheduling seconds are volatile; a still-identical bargain is a repeat.
    stable_terms = {k:v for k, v in terms.items() if k not in {"offer_valid_for_s", "start_not_before_s", "start_before_s"}}
    return dict(subtype=subtype, peer=peer, subject=subject_key, tx=tx, route=route,
                attempt=digest_json((template, stable_terms)), family=family)


def _visible(belief, now):
    return belief["visible_to_self"] and belief["learned_at_s"] <= now


def _latest_beliefs(mind):
    now = mind["observed_at_s"]
    latest = {}
    for row in mind["beliefs"]:
        if _visible(row, now):
            key = row["subject_ref"], row["claim_key"], row["source_ref"]
            if key not in latest or latest[key]["learned_at_s"] <= row["learned_at_s"]:
                latest[key] = row
    return [row for row in latest.values() if row["stance"] != "refuted"]


def _severe_risk(context, identity, rules, applicable):
    policy = rules["severe_risk_evidence"]
    unknown = _input(rules, SEVERE_RISK_KEY, True, None)
    reserve = unknown["effective_value"]
    mind = context["mind"]
    now = mind["observed_at_s"]
    subjects = {identity["subject"], context["site_ref"]} - {None}
    relevant = [belief for belief in mind["beliefs"]
                if applicable and belief["claim_key"] == SEVERE_RISK_KEY
                and belief["subject_ref"] in subjects and _visible(belief, now)]
    fields = ("ref", "subject_ref", "source_ref", "claim_value", "confidence", "provenance",
              "independently_confirmed", "stance", "learned_at_s")
    grouped = {}
    for belief in relevant:
        row = {field: belief.get(field) for field in fields}
        grouped.setdefault((row["subject_ref"], row["source_ref"]), []).append(row)

    evidence, by_source = [], {}
    for (_, source), reports in grouped.items():
        latest = max(row["learned_at_s"] for row in reports)
        refuted = any(row["stance"] == "refuted" and row["learned_at_s"] == latest for row in reports)
        for row in reports:
            reason = _severe_evidence_exclusion(row, now, latest, refuted, policy)
            row.update(valid=reason is None, exclusion_reason=reason, effective_credibility=None,
                       confidence_used=None, adjusted_probability=None, downward_adjustment_blocked=False)
            evidence.append(row)
            if reason is not None:
                continue
            confidence = policy["missing_confidence"] if row["confidence"] is None else row["confidence"]
            weight = confidence * policy["provenance_weights"][row["provenance"]]
            if row["stance"] == "unresolved":
                weight *= policy["unresolved_weight"]
            elif row["independently_confirmed"] is True:
                weight += policy["confirmation_bonus"] * (1 - weight)
            reported = row["claim_value"]
            blocked = reported < reserve and (weight < policy["downward_min_credibility"]
                                              or row["stance"] != "supported" or source is None)
            adjusted = reserve if blocked else reserve + weight * (reported - reserve)
            row.update(confidence_used=confidence, effective_credibility=weight,
                       adjusted_probability=adjusted, downward_adjustment_blocked=blocked)
            if weight > 0:
                # One vote per source, even when it reports on both the action and its site.
                # Break ties by numerical evidence only. Equivalent reports have the same vote.
                vote = (adjusted, reported, weight)
                by_source[source] = max(by_source.get(source, vote), vote)
            else:
                row.update(valid=False, exclusion_reason="zero_credibility")

    votes = sorted(by_source.values())
    reported = None
    if len(votes) == 1:
        reported = votes[0][1]
    elif votes:
        reported = fsum(p * w for _, p, w in votes) / fsum(w for _, _, w in votes)
    result = _input(rules, SEVERE_RISK_KEY, applicable, reported, "personal_belief_aggregation")
    if votes:
        result["effective_value"] = votes[-1][0]
    result["aggregation"] = dict(
        method=policy["method"], policy=dict(policy, provenance_weights=dict(policy["provenance_weights"])),
        rule_version=rules["rule_version"], observed_at_s=now,
        subject_refs=sorted(subjects), unknown_prior=unknown["fallback"],
        evidence=sorted(evidence, key=lambda row: (row["subject_ref"], row["learned_at_s"], row["ref"])),
        source_votes=[dict(source_ref=source, adjusted_probability=q, claim_value=p, effective_credibility=w)
                      for source, (q, p, w) in sorted(by_source.items(), key=lambda row: row[0] or "")],
        conflicting_reports=len({row["claim_value"] for row in evidence if row["valid"]}) > 1,
        effective_severe_harm_probability=result["effective_value"])
    return result


def _severe_evidence_exclusion(row, now, latest, refuted, policy):
    if row["learned_at_s"] != latest:
        return "superseded"
    if now - latest > policy["max_age_s"]:
        return "expired"
    if row["stance"] == "refuted":
        return "refuted"
    if refuted:
        return "refuted_at_same_time"
    if not _bounded(row["claim_value"], 0, 1):
        return "invalid_probability"
    if row["confidence"] is not None and not _bounded(row["confidence"], 0, 1):
        return "invalid_confidence"
    if row["stance"] not in {"supported", "unresolved"} or row["provenance"] not in policy["provenance_weights"]:
        return "invalid_evidence_metadata"
    return None


def _ratio(amount, budget):
    if amount == 0:
        return 0.0
    if budget is None:
        return None
    return _clip(amount / budget) if budget > 0 else 1.0


def _costs(context, row, identity, rules, beliefs, applicable):
    template, terms = row["template"], row["terms"]
    now = context["mind"]["observed_at_s"]
    time = next((terms[key] for key in ("activity_s", "seconds") if key in terms), None)
    time_source = "candidate_terms" if time is not None else None
    if template == "knowledge.investigate":
        from .autonomy import INVESTIGATION_EFFORT_S
        time, time_source = INVESTIGATION_EFFORT_S, "inspection_planning_effort"
    if template == "travel.depart":
        known = [belief["claim_value"] for belief in beliefs
                 if belief["subject_ref"] == terms["destination_ref"] and belief["claim_key"] == "travel_seconds"
                 and type(belief["claim_value"]) is int and belief["claim_value"] > 0]
        if known:
            time, time_source = min(known), "personal_route_notice"
    if time is None and identity["tx"] is not None and template == "transaction.start":
        due = identity["tx"]["due_at_s"]
        if due is not None:
            time, time_source = max(0, due-now), "visible_fulfillment_window"
    payment = PAYMENT_FIELDS.get(identity["family"])
    tx = identity["tx"]
    resource, quantity, budget = None, 0, None
    negotiating = template.endswith(".offer") or template in {"transaction.accept", "transaction.counter"}
    if payment and negotiating and (tx is None or tx["own_role"] == payment[0]):
        quote = terms.get("revised_terms", tx["terms"] if tx else terms)
        resource, quantity, budget = "spirit_stones", quote[payment[1]], context["available_stones"]
    elif template == "commission.deliver":
        resource, quantity = terms["item_ref"], terms["quantity"]
        budget = context["available_materials"].get(resource, 0)
    elif template == "authority.negotiate" and terms.get("cost_bearer_ref") == context["actor_ref"]:
        resource, quantity, budget = "spirit_stones", terms["cost_stones"], context["available_stones"]
    elif template == "authority.propose_remedy":
        resource, quantity, budget = "spirit_stones", terms["offer_stones"], context["available_stones"]
    visible_budget = context["mind"]["own_resources"].get("available_time_s")
    time_budget = rules["normalization"]["time_budget_s"] if visible_budget is None else visible_budget
    life = context["mind"]["own_resources"]["lifespan_remaining_s"]
    if life is not None:
        time_budget = min(life, time_budget)
    q = _input(rules, "Q", resource is not None, _ratio(quantity, budget) if resource is not None else None,
               "own_resources_and_terms")
    tc = _input(rules, "Tc", "elapsed_seconds" in applicable,
                None if time is None else _ratio(time, time_budget), time_source)
    return dict(resource_ref=resource, amount=quantity, resource_budget=budget, Q=q["effective_value"],
                elapsed_seconds=time, elapsed_source=time_source, time_budget_s=time_budget,
                time_budget_source="planning_window" if visible_budget is None else "own_available_time",
                Tc=tc["effective_value"], inputs=dict(Q=q, Tc=tc))


def _goal_impacts(context, row, identity, profile, probability, beliefs):
    now = context["mind"]["observed_at_s"]
    known_refs = {belief["ref"] for belief in beliefs}
    goals = [goal for goal in context["mind"]["goals"]
             if goal["progress"] < 1 and set(goal["precondition_refs"]) <= known_refs]
    weights = active_goal_weights(goals, now, 86400)
    impacts, details = {}, {}
    for goal, weight, urgency in weights:
        target = goal["target_ref"]
        matches = (target is None or target == identity["peer"]
                   or target.removeprefix("stock:") == identity["subject"])
        intent_matches = goal["ref"] == row["goal_ref"] or matches
        scale = profile["goals"].get(goal["kind"], 0) if intent_matches else 0
        if goal["attainability"] == 0:
            scale = 0
        delta = _clip(scale * probability, -goal["progress"], 1-goal["progress"])
        impacts[goal["ref"]] = delta
        details[goal["ref"]] = dict(kind=goal["kind"], weight=weight, urgency=urgency, impact=delta,
                                    weighted_impact=weight*delta)
    return desire_utility(goals, impacts, at_s=now), details


def _relationships(context, identity, profile, rules):
    mind = context["mind"]
    now = mind["observed_at_s"]
    peer = identity["peer"]
    relation = next((r for r in mind["relationships"] if r["peer_ref"] == peer and r["updated_at_s"] <= now), {})
    weights = dict(trust=.30, affinity=.25, respect=.15, favor=.10, obligation=.10, hostility=-.10)
    l = profile["social"] * fsum((relation.get(field) or 0)*weight for field, weight in weights.items())
    emotion = {key: (mind["emotions"].get(key) or 0)*weight for key, weight in profile["emotion"].items()}
    e = _clip(fsum(emotion.values()), -1, 1)
    # Social outcomes already have a relationship channel. Use only separately observed progress or loss there.
    personal_samples = [row for row in mind["experience_samples"] if row["category"] == identity["subtype"]
                        and row["peer_ref"] == peer and row["status"] in {"success","failure"}
                        and row["occurred_at_s"] <= row["observed_at_s"] <= now]
    memories, memory_confidence = {}, {}
    for row in sorted(personal_samples,key=lambda r:(r["observed_at_s"],r["event_ref"]))[-64:]:
        progress, loss = row["observed_progress_delta"], row["observed_loss"]
        if progress is None and loss is None:
            if peer is not None:
                continue
            impulse = .25 if row["status"] == "success" else -.25
        else:
            impulse = _clip((progress or 0)-(loss or 0), -1, 1)
        confidence = _input(rules, "memory_confidence", True, row["observation_confidence"], "own_observation")
        memory_confidence[row["event_ref"]] = confidence
        memories[row["event_ref"]] = impulse * confidence["effective_value"] / (1+(now-row["observed_at_s"])/86400)
    memory = fsum(memories.values()) / max(1, len(memories))
    return .50*l+.30*e+.20*memory, dict(L=l, E=e, M=memory, peer_ref=peer,
                                       relation={k:relation.get(k) for k in weights} if relation else None,
                                       emotion_contributions=emotion, memory_contributions=memories,
                                       memory_confidence=memory_confidence)


def _moral(context, row, spec, rules, beliefs):
    mind = context["mind"]
    now = mind["observed_at_s"]
    methods = {METHOD_FROM_CONDUCT[item] for item in spec["conduct"] if item in METHOD_FROM_CONDUCT}
    shifts_cost = (row.get("estimated_transferred_harm", 0) > 0
                   or (row["template"] == "authority.negotiate"
                       and row["terms"].get("cost_bearer_ref") != context["actor_ref"]
                       and row["terms"].get("cost_stones", 0) > 0
                       and not row.get("bearer_consented", False)))
    if shifts_cost:
        methods.add("unconsented_cost")
    window = rules["normalization"]["exception_evidence_max_age_s"]
    proofs = {item["ref"] for item in beliefs if item["stance"] == "supported"
              and item["claim_value"] is True and item.get("independently_confirmed") is True
              and now - item["learned_at_s"] <= window}
    blocked, reasons = [], {}
    for principle in mind["morality"]["principles"]:
        method = principle["method"]
        if method not in methods:
            continue
        mode, refs = principle["mode"], set(principle["exception_evidence_refs"])
        missing = sorted(refs-proofs)
        allowed = mode == "permissive" or mode == "conditional" and bool(refs) and not missing
        reasons[method] = dict(mode=mode, evidence_refs=sorted(refs), missing_evidence_refs=missing, allowed=allowed)
        if not allowed:
            blocked.append(f"moral_{mode}_{method}")
    summary = mind["morality"]["summary"]
    burdens = {method: summary[MORAL_FIELDS[method]] for method in sorted(methods)}
    if row["template"] == "knowledge.research" and any(
        claim["kind"] == "rule" and claim["value"]["effect"] == "deny"
        and claim["value"]["scope_ref"] in (None,context["site_ref"],row["terms"]["subject_ref"])
        and claim["value"]["valid_from_s"] <= now
        and (claim["value"]["valid_to_s"] is None or now < claim["value"]["valid_to_s"])
        for claim in context["organization"]["claims"]
    ):
        burdens["known_denial"] = summary["accountability_priority_of_rules"]
    if row["template"] == "authority.negotiate" and shifts_cost:
        prohibited_by_notice = any(
            belief["claim_key"] == "unconsented_cost" and belief["claim_value"] == "prohibited"
            for belief in beliefs
        )
        prohibited_by_org = any(
            claim["kind"] == "rule" and claim["value"].get("template") == "authority.negotiate"
            and claim["value"]["effect"] == "deny"
            and claim["value"]["scope_ref"] in (None, context["site_ref"])
            and claim["value"]["valid_from_s"] <= now
            and (claim["value"]["valid_to_s"] is None or now < claim["value"]["valid_to_s"])
            for claim in context["organization"]["claims"]
        )
        if prohibited_by_notice or prohibited_by_org:
            blocked.append("local_rule_prohibited")
            burdens["known_denial"] = summary["accountability_priority_of_rules"]
    return max(burdens.values(), default=0), sorted(blocked), dict(
        methods=sorted(methods), rules=reasons, burdens=burdens, aggregation="max",
        aggregation_basis=rules["aggregations"]["morality"]["basis"])


def _stability(context, row, identity, history, rules, beliefs):
    n = rules["normalization"]
    mind = context["mind"]
    now = mind["observed_at_s"]
    life = mind["own_resources"]["lifespan_remaining_s"]
    emergency = (life is not None and life <= n["emergency_lifespan_s"] or any(
        b["claim_key"] == "immediate_danger" and b["claim_value"] is True and b["stance"] == "supported"
        for b in beliefs
    ))
    running = any(book["running"] for book in context["bookings"])
    obligation = row["intent"] == "fulfill" and identity["tx"] is not None and identity["tx"]["phase"] in {"confirmed", "executing"}
    h = n["inertia_running"] if row["intent"] == "continue" and running else n["inertia_commitment"] if obligation else 0
    recent = [item for item in history if 0 <= now-item["at_s"] <= n["history_window_s"]]
    repeats = [item["decision_id"] for item in recent if item["attempt"] == identity["attempt"] and item["decision"] == "rejected"]
    rebuffs = [tx["ref"] for tx in context["transactions"] if tx["outcome_cause"] == "refused"
               and tx["kind"] == identity["family"] and tx["peer_ref"] == identity["peer"]
               and tx["subject_ref"] is not None and tx["subject_ref"].removeprefix("stock:") == identity["subject"]
               and now-tx["terminal_at_s"] <= n["history_window_s"] and row["template"].endswith(".offer")]
    repeat = n["repeat_cap"] * _clip((len(repeats)+len(rebuffs))/n["retry_budget"])
    previous = next((item for item in reversed(recent) if item["decision"] == "accepted"
                     and item["template"] != "time.wait" and now-item["at_s"] <= n["switch_window_s"]), None)
    committed_routes = {digest_json((tx["kind"], tx["peer_ref"], tx["subject_ref"].removeprefix("stock:")))
                        for tx in context["transactions"] if tx["phase"] in {"confirmed", "executing"}}
    previous_running = (previous is not None and running and
                        previous["template"] in {"cultivation.practice", "knowledge.research", "travel.depart"})
    switching = bool(previous and previous["route"] != identity["route"]
                     and (previous_running or previous["route"] in committed_routes)
                     and row["intent"] not in {"wait", "continue", "fulfill", "decline"})
    cost = n["switch_cap"] if switching else 0
    detail = dict(emergency=emergency, own_action_running=running, advancing_commitment=obligation,
                  repeated_decisions=repeats, visible_rebuffs=rebuffs, repeat_penalty=0 if emergency else repeat,
                  switching_from=previous["decision_id"] if switching else None,
                  switching_penalty=0 if emergency else cost)
    return (0, 0, detail) if emergency else (h, min(n["penalty_cap"], repeat+cost), detail)


def _evaluate(context, row, history, contracts):
    mind_schema, manifest, domain, rules, _ = contracts
    identity = _identify(context, row, domain)
    spec = manifest["action_subtypes"][identity["subtype"]]
    subtype = identity["subtype"]
    profile = rules["profiles"][subtype]
    risk_inputs = {}
    for risk in sorted(set(row["risk_factors"])):
        evidence = rules["risk_factors"].get(risk)
        entry = _input(rules, "risk_factor", True, evidence["value"] if evidence else None,
                       f"risk_factors.{risk}", evidence)
        risk_inputs[risk] = dict(entry, evidence=evidence)
    uncertainty = max((item["effective_value"] for item in risk_inputs.values()), default=0)
    applicable = spec["outcomes"]
    acceptance_applies = "accept_probability" in applicable
    fulfillment_applies = "fulfillment_given_acceptance" in applicable
    probability_inputs = {}
    for key, used, adjustment in (
        ("accept", acceptance_applies, uncertainty),
        ("fulfill", fulfillment_applies, 0 if acceptance_applies else uncertainty),
        ("success", not (acceptance_applies or fulfillment_applies), uncertainty),
    ):
        definition = profile[key]
        entry = _input(rules, key, used, definition["value"], f"profiles.{subtype}.{key}", definition)
        probability_inputs[key] = dict(entry, effective_value=_clip(entry["effective_value"] * (1-adjustment)) if used
                                       else entry["effective_value"], risk_adjustment=adjustment if used else 0)
    success = (probability_inputs["accept"]["effective_value"] * probability_inputs["fulfill"]["effective_value"]
               if acceptance_applies or fulfillment_applies else probability_inputs["success"]["effective_value"])
    mind = context["mind"]
    beliefs = _latest_beliefs(mind)
    values = mind["values"]
    if (values.keys() != set(mind_schema["$defs"]["values"]["required"])
            or not all(type(v) is int and 0 <= v <= 100 for v in values.values())):
        raise ValueError("utility requires all ten valid value weights")
    total = sum(values.values())
    value_weights = {k: values[k]/total if total else 1/len(values) for k in sorted(values)}
    value_effects = {k: profile["values"].get(k, 0)*success for k in value_weights}
    v = _clip(fsum(value_weights[k]*value_effects[k] for k in value_weights), -1, 1)
    d, goals = _goal_impacts(context, row, identity, profile, success, beliefs)
    coeffs = dict.fromkeys(mind_schema["$defs"]["personality"]["required"], 0)
    coeffs.update(profile["traits"])
    p = method_preference(manifest["method_groups"], mind["personality"], coeffs)
    r, relational = _relationships(context, identity, profile, rules)
    costs = _costs(context, row, identity, rules, beliefs, applicable)
    # Uncertain loss uses risk evidence; priced transfers and time already occupy Q/Tc.
    norm = rules["normalization"]
    loss = uncertainty * norm["uncertain_loss_fraction"] if risk_inputs else None
    loss_prior = _input(rules, "net_loss", "net_loss" in applicable, loss, "visible_risk_reserve")
    severe_prior = _severe_risk(context, identity, rules, SEVERE_RISK_KEY in applicable)
    risk = _clip(loss_prior["effective_value"] + norm["risk_aversion"] * severe_prior["effective_value"])
    states = {loss_prior["state"], severe_prior["state"]}
    k_state = "unknown" if "unknown" in states else "known" if "known" in states else "not_applicable"
    costs["inputs"]["K"] = dict(state=k_state, effective_value=risk, risk_aversion=norm["risk_aversion"],
                                 inputs=dict(net_loss=loss_prior, severe_harm_probability=severe_prior))
    costs.update(K=risk, risk_inputs=risk_inputs,
                 risk_aggregation=dict(rules["aggregations"]["risk"], value=uncertainty))
    c = .35*costs["Q"]+.25*costs["Tc"]+.40*risk
    b, moral_blocks, moral = _moral(context, row, spec, rules, beliefs)
    h, f, stability = _stability(context, row, identity, history, rules, beliefs)
    progress = max((item["impact"] for item in goals.values()), key=abs, default=None)
    prior = dict(accept_probability=probability_inputs["accept"],
                 fulfillment_given_acceptance=probability_inputs["fulfill"],
                 progress_delta=_input(rules, "progress_delta", "progress_delta" in applicable, progress, "matched_goal"),
                 net_loss=loss_prior,
                 elapsed_seconds=_input(rules, "elapsed_seconds", "elapsed_seconds" in applicable,
                                        costs["elapsed_seconds"], costs["elapsed_source"]),
                 severe_harm_probability=severe_prior)
    terms = dict(V=v, D=d, P=p, R=r, C=c, B=b, H=h, F=f)
    blocked = [*row["blocked_by"], *moral_blocks]
    return dict(candidate_id=row["candidate_id"], template=row["template"], subtype=identity["subtype"], terms=row["terms"],
                can_propose=row["can_propose"], can_execute=row["can_execute"], may_fail=row["may_fail"],
                selectable=row["can_propose"] and row["can_execute"] and not moral_blocks, blocked_by=blocked,
                risk_factors=row["risk_factors"], components=terms, prior=prior, route=identity["route"], attempt=identity["attempt"],
                details=dict(values=dict(weights=value_weights, expected_effects=value_effects, success_assumption=success,
                                         success_prior=probability_inputs["success"]),
                             goals=goals, personality=dict(coefficients=coeffs, traits=mind["personality"]),
                             relationships=relational, costs=costs, morality=moral, stability=stability),
                **combine_scores(terms))


def score_candidates(context, candidates, *, mode="runtime", history=()):
    """Evaluate visible candidates, choosing by score with a stable candidate-ID tiebreaker."""
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError("unknown utility score mode")
    contracts = _contracts()
    ordered = sorted(candidates, key=lambda row: row["candidate_id"])
    if len({row["candidate_id"] for row in ordered}) != len(ordered):
        raise ValueError("utility candidate IDs must be unique")
    rows = [_evaluate(context, row, history, contracts) for row in ordered]
    chosen = min((row for row in rows if row["selectable"]), key=lambda row:(-row[mode], row["candidate_id"]), default=None)
    rules = contracts[3]
    return dict(schema_version=LOG_VERSION, score_mode=mode, rule_version=rules["rule_version"], config_sha256=contracts[4],
                selected_candidate_id=chosen["candidate_id"] if chosen else None, tie_break="candidate_id_ascending",
                scores=rows)
