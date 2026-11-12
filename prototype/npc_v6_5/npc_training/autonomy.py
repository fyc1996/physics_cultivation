"""Generate bounded action candidates from a person's observation and visible options."""

from itertools import chain, zip_longest

from .projection import goal_priority
from .versioning import digest_json
from .world_semantics import MAX_SECOND


CANDIDATE_LIMIT = 16
RETRY_DELAY_S = 30
WORK_S = 3
INVESTIGATION_EFFORT_S = 2
DURATION_S = 5
OFFER_WINDOW_S = 8
HIGH_RESEARCH_CONFIDENCE = .8
OFFER_KINDS = {"trade_seller": "trade", "borrow_lender": "borrow",
               "commission_worker": "commission", "cooperation_partner": "cooperation"}
TRANSACTION_GOALS = {
    "trade": {"resources"}, "borrow": {"resources", "cultivation"},
    "commission": {"resources", "duty"}, "cooperation": {"relationships", "duty", "status"},
}
PAYMENT_FIELDS = {"trade": ("buyer", "price_stones"), "borrow": ("borrower", "deposit_stones"),
                  "commission": ("client", "fee_stones")}
FINISH = {"trade": "trade.complete", "borrow": "borrow.return",
          "commission": "commission.deliver", "cooperation": "cooperation.complete"}


def candidate(template, terms, intent, *, goal_ref=None, blocked=(), risks=(), priority=0):
    return dict(candidate_id=digest_json((template, terms)), template=template, terms=terms,
                intent=intent, goal_ref=goal_ref, can_propose=True, can_execute=not blocked,
                may_fail=bool(risks), blocked_by=list(blocked), risk_factors=list(risks), priority=priority)


def negotiate_candidate(actor_ref, terms, *, known_local_rule=None, bearer_consented=False, priority=40):
    shifts = terms.get("cost_bearer_ref") != actor_ref and terms.get("cost_stones", 0) > 0 and not bearer_consented
    blocked = []
    if shifts and known_local_rule == "prohibited":
        blocked.append("local_rule_prohibited")
    row = candidate("authority.negotiate", dict(terms), "negotiate", blocked=blocked,
                    risks=("counterparty_or_terms_unconfirmed",), priority=priority)
    row["estimated_transferred_harm"] = terms["cost_stones"] if shifts else 0
    row["bearer_consented"] = bool(bearer_consented)
    return row


def inquire_candidate(counterparty_ref, item_ref, *, goal_ref=None, priority=32):
    return candidate("trade.inquire", dict(counterparty_ref=counterparty_ref, item_ref=item_ref),
                     "investigate", goal_ref=goal_ref, risks=("counterparty_or_terms_unconfirmed",),
                     priority=priority)


def retry_key(row, site_ref):
    template, terms = row["template"], row["terms"]
    if template.endswith(".offer"):
        return digest_json((template, terms["counterparty_ref"], terms.get("item_ref", terms.get("goal_ref"))))
    if template in {"knowledge.research", "knowledge.investigate", "travel.depart"}:
        return digest_json((row["candidate_id"], site_ref))
    return row["candidate_id"]


def decision_order(row):
    return -row["priority"], not row["can_execute"]


def _known(beliefs, now):
    claims = {}
    for row in beliefs:
        if not row["visible_to_self"] or row["learned_at_s"] > now:
            continue
        key = row["subject_ref"], row["claim_key"], row["source_ref"]
        if key not in claims or claims[key]["learned_at_s"] <= row["learned_at_s"]:
            claims[key] = row
    return [row for row in claims.values() if row["stance"] != "refuted"]


def _research_locations(claims):
    by_topic = {}
    for row in claims:
        if (row["claim_key"] == "research_topic" and row["subject_ref"]
                and isinstance(row["claim_value"], str) and row["claim_value"].strip()):
            by_topic.setdefault(row["subject_ref"], []).append(row)
    return by_topic


def research_location_beliefs(beliefs, now):
    """Keep current non-refuted location claims separately for each source."""
    return _research_locations(_known(beliefs, now))


def investigation_targets(beliefs, now, site, established_local):
    """Known research subjects whose locations are still uncertain at this site."""
    claims = _known(beliefs, now)
    topics = {row["subject_ref"] for row in claims
              if row["subject_ref"] and row["claim_key"] in {"research_topic", "research_subject"}}
    checked = {row["subject_ref"] for row in claims
               if row["claim_key"] in {"research_inspection", "research_topic"}
               and row["provenance"] == "firsthand" and row["claim_value"] == site}
    locations = _research_locations(claims)
    confirmed = {topic for topic, rows in locations.items() if len({row["claim_value"] for row in rows}) == 1
                 and any(_verified_location(row) for row in rows)}
    return sorted(topics.difference(established_local, checked, confirmed))


def _verified_location(row):
    return (row["stance"] == "supported" and (row.get("independently_confirmed") is True
            or (row["provenance"] == "firsthand" and row["confidence"] == 1)))


def _research_location_risks(site, reports, known_local):
    local = [row for row in reports if row["claim_value"] == site]
    established = known_local or any(map(_verified_location, local))
    risks = []
    if not established:
        risks.append("research_location_unverified")
        confidence = [row["confidence"] for row in local if row["confidence"] is not None]
        if not confidence:
            risks.append("research_location_confidence_unknown")
        elif max(confidence) < HIGH_RESEARCH_CONFIDENCE:
            risks.append("research_location_low_confidence")
        if local and all(row["stance"] == "unresolved" for row in local):
            risks.append("research_location_unresolved")
        if local and all(row["provenance"] == "relay" for row in local):
            risks.append("research_location_relayed")
    if len(local) != len(reports):
        risks.append("research_location_conflicting")
    return risks


def _matches_target(target, *subjects):
    return target is None or any(subject is not None and (target == subject or f"stock:{target}" == subject
                                                         or target == f"stock:{subject}") for subject in subjects)


def _time_blocks(context, duration):
    now = context["mind"]["observed_at_s"]
    life = context["mind"]["own_resources"]["lifespan_remaining_s"]
    blocked = []
    if life is not None and life < duration:
        blocked.append("insufficient_lifespan")
    if any(now < booking["end_s"] and booking["start_s"] < now + duration
           for booking in context["bookings"]):
        blocked.append("own_time_reserved")
    return blocked


def _counterparty_order(mind, peer):
    row = next((relation for relation in mind["relationships"] if relation["peer_ref"] == peer), {})
    return -(row.get("trust") or 0), -(row.get("affinity") or 0), peer


def _price(claims, item, default):
    refs = [row for row in claims if row["subject_ref"] == item and row["claim_key"] == "reference_price_stones"
            and type(row["claim_value"]) is int and 0 <= row["claim_value"] <= 10**9]
    if not refs:
        return default
    best = max(refs, key=lambda row: (row["learned_at_s"], row["confidence"] or 0, row["ref"]))
    return best["claim_value"]


def _offer_terms(kind, peer, item, price, now):
    shared = dict(counterparty_ref=peer, offer_valid_for_s=OFFER_WINDOW_S,
                  start_not_before_s=now + 1, start_before_s=min(MAX_SECOND, now + OFFER_WINDOW_S))
    if kind == "trade":
        return dict(shared, item_ref=item, quantity=1, price_stones=price, exchange_within_s=DURATION_S)
    if kind == "borrow":
        return dict(shared, item_ref=item, deposit_stones=price, return_within_s=DURATION_S)
    if kind == "commission":
        return dict(shared, item_ref=item, quantity=1, fee_stones=price, deliver_within_s=DURATION_S)
    return dict(shared, goal_ref=item, activity_s=DURATION_S, lead_share=.5)


def _goal_options(context, goal, claims, research):
    mind, actor = context["mind"], context["actor_ref"]
    now, kind, target = mind["observed_at_s"], goal["kind"], goal["target_ref"]
    ref = goal["ref"]
    if kind == "cultivation":
        yield candidate("cultivation.practice", {"activity_s": WORK_S}, "pursue", goal_ref=ref,
                        blocked=_time_blocks(context, WORK_S), priority=40)
    if kind == "knowledge" and target in context["researched"]:
        return
    if kind == "knowledge":
        for topic in investigation_targets(mind["beliefs"], now, context["site_ref"], context["established_local_research"]):
            if _matches_target(target, topic):
                yield candidate("knowledge.investigate", {"subject_ref": topic}, "investigate", goal_ref=ref,
                                blocked=_time_blocks(context, INVESTIGATION_EFFORT_S),
                                risks=("investigation_location_unverified",), priority=34)
        for topic in context["local_research"]:
            if topic not in context["researched"] and _matches_target(target, topic):
                restriction = any(row["kind"] == "rule" and row["value"]["effect"] != "allow"
                                  and row["value"]["scope_ref"] in (None, context["site_ref"], topic)
                                  and row["value"]["valid_from_s"] <= now
                                  and (row["value"]["valid_to_s"] is None or now < row["value"]["valid_to_s"])
                                  for row in context["organization"]["claims"])
                risks = _research_location_risks(context["site_ref"], research.get(topic, ()),
                                                  topic in context["established_local_research"])
                if restriction:
                    risks.append("known_organization_rule")
                yield candidate("knowledge.research", {"subject_ref": topic, "activity_s": WORK_S},
                                "pursue", goal_ref=ref, blocked=_time_blocks(context, WORK_S),
                                risks=risks, priority=40)
    if kind in {"knowledge", "exploration", "security", "resources"}:
        routes = [(row["subject_ref"], row["claim_value"]) for row in claims
                  if row["claim_key"] == "travel_seconds" and row["subject_ref"]
                  and row["subject_ref"] != context["site_ref"]
                  and type(row["claim_value"]) is int and 0 < row["claim_value"] <= 10**9]
        # A known alternate location can lead to new research or a new market.
        for site, duration in sorted(set(routes), key=lambda route: (route[0] != target, route[1], route[0])):
            yield candidate("travel.depart", {"destination_ref": site}, "alternative", goal_ref=ref,
                            blocked=_time_blocks(context, duration), risks=("route_may_have_changed",), priority=35)
    market = [(OFFER_KINDS[row["claim_key"]], row["claim_value"], row["subject_ref"]) for row in claims
              if row["claim_key"] in OFFER_KINDS and isinstance(row["claim_value"], str) and row["claim_value"].strip()
              and row["claim_value"] != actor and row["subject_ref"]]
    for family, peer, item in sorted(set(market), key=lambda pair: (*_counterparty_order(mind, pair[1]), pair[0], pair[2])):
        if (kind not in TRANSACTION_GOALS[family] or not _matches_target(target, peer, item)
                or family != "cooperation" and item not in context["known_resource_refs"]
                or now + 1 >= MAX_SECOND):
            continue
        if any(tx["kind"] == family and tx["peer_ref"] == peer and _matches_target(item, tx["subject_ref"])
               and (tx["phase"] in {"offered", "negotiating", "confirmed", "executing"}
                    or tx["outcome_cause"] == "refused" and now - tx["terminal_at_s"] < RETRY_DELAY_S)
               for tx in context["transactions"]):
            continue
        price = _price(claims, item, 4)
        prices = (price, price * 4 // 5) if family != "cooperation" and price > 1 else (price,)
        for index, quote in enumerate(prices):
            terms = _offer_terms(family, peer, item, quote, now)
            blocked = []
            if family == "cooperation":
                blocked.extend(_time_blocks(context, 1 + DURATION_S))
            elif context["available_stones"] < quote:
                blocked.append("insufficient_own_stones")
            yield candidate(f"{family}.offer", terms, "propose" if index == 0 else "alternative", goal_ref=ref,
                            blocked=blocked, risks=("counterparty_or_terms_unconfirmed",), priority=40 - index)
        if (family == "trade" and context["available_stones"] >= min(prices) and not any(
            row["claim_key"] == "supply_available" and row["subject_ref"] == item and row["source_ref"] == peer
            for row in claims
        )):
            yield inquire_candidate(peer, item, goal_ref=ref, priority=32)


def _incoming(context, tx, goals):
    now, kind = context["mind"]["observed_at_s"], tx["kind"]
    reply = dict(transaction_ref=tx["ref"], expected_version=tx["version"])
    terms = tx["terms"]
    payment = PAYMENT_FIELDS.get(kind)
    paying = payment and tx["own_role"] == payment[0]
    price = terms[payment[1]] if paying else None
    blocked = []
    if price is not None and price > context["available_stones"]:
        blocked.append("insufficient_own_stones")
    if tx["own_role"] in {"seller", "contractor"}:
        count = context["available_materials"].get(terms["item_ref"], 0)
        if count < terms["quantity"]:
            blocked.append("insufficient_own_material")
    if tx["own_role"] == "lender":
        item = terms["item_ref"]
        holds = context["facility_reservations"].get(item, ())
        start = max(now, tx["start_not_before_s"])
        end = start + terms["return_within_s"]
        overlap = any(start < due and reserved_from < end for reserved_from, due in holds)
        if overlap or context["available_facilities"].get(item, 0) < 1 and not holds:
            blocked.append("insufficient_own_facility")
    if max(now, tx["start_not_before_s"]) >= tx["start_before_s"]:
        blocked.append("outside_offer_start_window")
    if kind == "cooperation":
        start = max(now, tx["start_not_before_s"])
        end = start + terms["activity_s"]
        if any(start < row["end_s"] and row["start_s"] < end for row in context["bookings"]):
            blocked.append("own_time_reserved")
    matched = next((g for g in goals if g["kind"] in TRANSACTION_GOALS[kind]
                    and _matches_target(g["target_ref"], tx["peer_ref"], tx["subject_ref"])), None)
    yield candidate("transaction.accept", reply, "respond", goal_ref=matched["ref"] if matched else None,
                    blocked=blocked, risks=("counterparty_commitment_unconfirmed",), priority=80 if matched else 25)
    if payment and terms[payment[1]] > 0 and now < tx["start_before_s"]:
        revised = dict(terms)
        reduced = max(0, terms[payment[1]] - 1)
        revised[payment[1]] = min(reduced, context["available_stones"]) if paying else terms[payment[1]] + 1
        if revised[payment[1]] <= 2**63 - 1:
            counter_terms = dict(reply, kind=kind, revised_terms=revised, offer_valid_for_s=OFFER_WINDOW_S,
                                 start_not_before_s=max(now, tx["start_not_before_s"]), start_before_s=tx["start_before_s"])
            yield candidate("transaction.counter", counter_terms, "negotiate", goal_ref=matched["ref"] if matched else None,
                            risks=("counteroffer_may_be_declined",),
                            priority=75 if matched and paying and blocked == ["insufficient_own_stones"] else 20)
    yield candidate("transaction.decline", reply, "decline", priority=60 if not matched or blocked else 35)


def _commitment_options(context, goals):
    now = context["mind"]["observed_at_s"]
    for tx in sorted(context["transactions"], key=lambda row: (
            row["due_at_s"] if row["due_at_s"] is not None else 2**63, row["ref"])):
        reply = dict(transaction_ref=tx["ref"], expected_version=tx["version"])
        permitted = tx["permitted"]
        if "transaction.accept" in permitted and now < tx["offer_expires_at_s"]:
            yield from _incoming(context, tx, goals)
        outgoing = tx["phase"] in {"offered", "negotiating"} and tx["own_is_offer_author"]
        if ("transaction.cancel" in permitted and (outgoing or tx["phase"] in {"confirmed", "executing"})
                and (tx["phase"] != "confirmed" or now <= tx["scheduled_start_at_s"])
                and (tx["due_at_s"] is None or now < tx["due_at_s"])):
            yield candidate("transaction.cancel", reply, "withdraw", priority=5)
        if "transaction.start" in permitted:
            blocked = [] if now == tx["scheduled_start_at_s"] else ["outside_scheduled_start"]
            if tx["kind"] == "cooperation" and any(row["running"] for row in context["bookings"]):
                blocked.append("own_time_reserved")
            yield candidate("transaction.start", reply, "fulfill", blocked=blocked,
                            risks=("execution_requires_world_validation",), priority=100)
        finish = FINISH[tx["kind"]]
        if tx["phase"] != "executing" or now >= tx["due_at_s"]:
            continue
        if tx["kind"] == "cooperation" and not tx["own_progress_recorded"]:
            yield candidate("cooperation.progress", reply, "fulfill",
                            blocked=() if now >= tx["progress_at_s"] else ("work_time_pending",),
                            risks=("other_contribution_unconfirmed",), priority=105)
        if finish not in permitted:
            continue
        blocked = []
        terms = dict(reply)
        if finish == "commission.deliver":
            item, qty = tx["terms"]["item_ref"], tx["terms"]["quantity"]
            terms.update(item_ref=item, quantity=qty)
            if context["available_materials"].get(item, 0) < qty:
                blocked.append("insufficient_own_material")
        if finish == "cooperation.complete" and not tx["both_progress_recorded"]:
            blocked.append("contributions_pending")
        yield candidate(finish, terms, "fulfill", blocked=blocked,
                        risks=("settlement_requires_world_validation",), priority=100)


def generate_candidates(context):
    mind = context["mind"]
    now = mind["observed_at_s"]
    claims = _known(mind["beliefs"], now)
    research = _research_locations(claims)
    known_refs = {row["ref"] for row in claims}
    if mind["own_resources"]["lifespan_remaining_s"] == 0:
        return []
    goals = sorted((row for row in mind["goals"] if row["status"] == "active" and row["progress"] < 1
                    and row["activation"] > 0 and row["importance"] > 0
                    and row["attainability"] != 0 and set(row["precondition_refs"]) <= known_refs),
                   key=lambda goal: (-goal_priority(goal, at_s=now)[0], goal["ref"]))
    current = [row["end_s"] for row in context["bookings"] if row["running"]]
    future = [row["start_s"] for row in context["bookings"]]
    future += [row["scheduled_start_at_s"] for row in context["transactions"] if row["phase"] == "confirmed"]
    future += [row["progress_at_s"] for row in context["transactions"] if row["phase"] == "executing"
               and row["progress_at_s"] is not None and not row["own_progress_recorded"]]
    future += [row["due_at_s"] for row in context["transactions"] if row["phase"] in {"offered", "negotiating", "executing"}]
    until = min((tick for tick in (*current, *future) if tick > now), default=now + 1)
    waiting = candidate("time.wait", {"seconds": min(mind["own_resources"]["lifespan_remaining_s"], until - now)},
                        "continue" if current else "wait", priority=10)
    rows = sorted(_commitment_options(context, goals), key=decision_order)
    commitments = rows[:8]
    groups = [sorted(_goal_options(context, goal, claims, research), key=decision_order) for goal in goals]
    round_robin = (option for turn in zip_longest(*groups) for option in turn if option is not None)
    result = {}
    for row in chain(commitments, round_robin, rows[8:]):
        if retry_key(row, context["site_ref"]) in context["recent_rejections"]:
            continue
        result.setdefault(row["candidate_id"], row)
        if len(result) == CANDIDATE_LIMIT - 1:
            break
    return [*result.values(), waiting]
