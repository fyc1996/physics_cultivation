"""Capture real runtime executions and independently replay their scoring records."""

import json
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

from npc_training.utility import combine_scores
from npc_training.versioning import digest_json
from p1_tests.test_autonomy import disclose_trade, fact, goal, scenario


KEY = "severe_harm_probability"
RULES = json.loads(Path("configs/p1_05_rules.json").read_text(encoding="utf-8"))
OUT = Path("history/p1_05_r05_verification")


def dec(value):
    return D(str(value))


def close(actual, expected):
    assert abs(dec(actual) - expected) < D("1e-12"), (actual, expected)


def clip(value):
    return min(D(1), max(D(0), value))


def recalculate_severe(prior):
    trace = prior["aggregation"]
    policy = RULES["severe_risk_evidence"]
    fallback = RULES["fallbacks"][KEY]["unknown"]
    assert trace["policy"] == policy
    assert trace["rule_version"] == RULES["rule_version"]
    assert trace["method"] == policy["method"]
    assert all(trace["unknown_prior"][field] == value for field, value in fallback.items())
    assert trace["unknown_prior"]["config_ref"] == f"fallbacks.{KEY}.unknown"
    if not prior["applicable"]:
        assert not trace["evidence"] and not trace["source_votes"]
        return dec(RULES["fallbacks"][KEY]["not_applicable"]["value"])
    reserve = dec(fallback["value"])
    observed_at = trace["observed_at_s"]
    reports = defaultdict(list)
    votes = defaultdict(list)
    for row in trace["evidence"]:
        assert row["learned_at_s"] <= observed_at
        assert row["subject_ref"] in trace["subject_refs"]
        reports[row["source_ref"], row["subject_ref"]].append(row)
    effective_reports = set()
    for (source, _), rows in reports.items():
        latest = max(row["learned_at_s"] for row in rows)
        latest_rows = [row for row in rows if row["learned_at_s"] == latest]
        veto = any(row["stance"] == "refuted" for row in latest_rows)
        for row in rows:
            if row not in latest_rows or veto or observed_at - latest > policy["max_age_s"]:
                assert not row["valid"]
                continue
            p = dec(row["claim_value"])
            confidence = row["confidence"]
            used = dec(policy["missing_confidence"] if confidence is None else confidence)
            w = used * dec(policy["provenance_weights"][row["provenance"]])
            supported = row["stance"] == "supported"
            if not supported:
                w *= dec(policy["unresolved_weight"])
            elif row["independently_confirmed"] is True:
                w += dec(policy["confirmation_bonus"]) * (1 - w)
            forbid_decrease = p < reserve and (not supported or source is None
                                               or w < dec(policy["downward_min_credibility"]))
            q = reserve if forbid_decrease else reserve * (1 - w) + p * w
            close(row["confidence_used"], used)
            close(row["effective_credibility"], w)
            close(row["adjusted_probability"], q)
            assert row["downward_adjustment_blocked"] == forbid_decrease
            assert row["valid"] == (w > 0)
            if w > 0:
                votes[source].append((q, p, w))
                effective_reports.add(p)
    assert trace["conflicting_reports"] == (len(effective_reports) > 1)
    recorded_votes = {row["source_ref"]: row for row in trace["source_votes"]}
    assert recorded_votes.keys() == votes.keys()
    strongest = []
    for source, candidates in votes.items():
        q, p, w = max(candidates)
        recorded = recorded_votes[source]
        close(recorded["adjusted_probability"], q)
        close(recorded["claim_value"], p)
        close(recorded["effective_credibility"], w)
        strongest.append((q, p, w))
    if strongest:
        close(prior["value"], sum(p * w for _, p, w in strongest) / sum(w for _, _, w in strongest))
        assert prior["state"] == "known"
    else:
        assert prior["state"] == "unknown"
    return max((vote[0] for vote in strongest), default=reserve)


def check_components(components, result):
    v, d, p, r, c, b, h, f = (dec(components[key]) for key in "VDPRCBHF")
    u0 = D(".30") * v + D(".30") * d + D(".10") * p + D(".15") * r - D(".15") * c
    baseline = u0 - D(".20") * b
    calculated = (u0, baseline, baseline + h - f)
    for field, value in zip(("U0", "A", "runtime"), calculated, strict=True):
        close(result[field], value)
    return calculated


def check_audit(audit):
    assert audit["config_sha256"] == digest_json(RULES)
    checked = []
    for row in audit["scores"]:
        costs = row["details"]["costs"]
        fields = costs["inputs"]
        severe = row["prior"][KEY]
        k_log = fields["K"]
        assert k_log["inputs"][KEY] == severe
        assert k_log["inputs"]["net_loss"] == row["prior"]["net_loss"]
        p = recalculate_severe(severe)
        close(severe["effective_value"], p)
        close(severe["aggregation"]["effective_severe_harm_probability"], p)
        risk_aversion = dec(RULES["normalization"]["risk_aversion"])
        close(k_log["risk_aversion"], risk_aversion)
        k = clip(dec(row["prior"]["net_loss"]["effective_value"]) + risk_aversion * p)
        close(costs["K"], k)
        close(k_log["effective_value"], k)
        q = dec(fields["Q"]["effective_value"])
        tc = dec(fields["Tc"]["effective_value"])
        c = D(".35") * q + D(".25") * tc + D(".40") * k
        close(row["components"]["C"], c)
        check_components(row["components"], row)
        checked.append(dict(candidate_id=row["candidate_id"], template=row["template"],
                            effective_severe_harm_probability=str(p), K=str(k), C=str(c)))
    mode = audit["score_mode"]
    chosen = min((row for row in audit["scores"] if row["selectable"]),
                 key=lambda row: (-row[mode], row["candidate_id"]))
    assert audit["selected_candidate_id"] == chosen["candidate_id"]
    assert audit["execution"]["decision"] == "accepted"
    return checked


def capture(sim, actor, key, template):
    receipt = sim.utility_step(actor, key)
    audit = sim.utility_log(actor, key)
    assert receipt["candidate"]["template"] == template
    assert receipt["candidate"]["candidate_id"] == audit["selected_candidate_id"]
    assert all(receipt["receipt"][field] == value for field, value in audit["execution"].items())
    return dict(audit=audit, receipt=receipt["receipt"], verified_candidates=check_audit(audit))


def main():
    old = json.loads(Path("history/p1_05_final_verification/golden_samples.json").read_text(encoding="utf-8"))
    golden = []
    for sample in old:
        raw = dict(zip("VDPRCBHF", sample["inputs"], strict=True))
        result = combine_scores({key: float(value) for key, value in raw.items()})
        calculated = check_components(raw, result)
        assert calculated == tuple(map(D, sample["expected"]))
        golden.append(dict(ref=sample["ref"], inputs=raw, expected=sample["expected"],
                           independent_decimal=list(map(str, calculated)), calculated=result))
    (OUT / "golden_samples.json").write_text(json.dumps(golden, indent=2) + "\n", encoding="utf-8")

    sim = scenario(goals=[goal("cultivation")])
    for ref, source, p, provenance, confidence in (
        ("warning", "b", .60, "public_notice", .8),
        ("corroboration", "d", .60, "public_notice", .8),
        ("low-rumor", "c", .01, "relay", None),
    ):
        sim.publish_mind_notice(["a"], dict(fact(ref, "hall", KEY, p, source=source),
                                           provenance=provenance, confidence=confidence))
    sim.confirm_mind_notice("a", "warning", "corroboration")
    risk = capture(sim, "a", "audit.hazard", "cultivation.practice")
    measured = next(row for row in risk["verified_candidates"] if row["template"] == "cultivation.practice")
    assert D(measured["effective_severe_harm_probability"]) == D(".4596")
    assert D(measured["K"]) == D(".2149")
    sim.validate_integrity()

    trade = scenario(goals=[goal("resources")], seller_goals=[goal("resources")])
    disclose_trade(trade, "herbs", "b")
    workflow = [("a", "trade.offer"), ("b", "transaction.accept"), ("a", "time.wait"),
                ("a", "transaction.start"), ("a", "trade.complete")]
    executions = [risk]
    for index, (actor, template) in enumerate(workflow):
        executions.append(capture(trade, actor, f"audit.trade.{index}", template))
    trade.validate_integrity()
    for site in ("hall", "annex"):
        investigation = scenario(goals=[goal("knowledge")], topics={"manuscript": site}, public_topics=())
        investigation.publish_mind_notice(["a"], fact("known-topic", "manuscript", "research_topic", None))
        execution = capture(investigation, "a", "inspect", "knowledge.investigate")
        execution["events"] = investigation.audit_events(actor_ref="a", kind="investigation_result")
        investigation.validate_integrity()
        executions.append(execution)

    (OUT / "scored_execution_audits.json").write_text(
        json.dumps(executions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(decisions=len(executions), golden=len(golden), example=measured,
                         candidate_rows=sum(len(execution["verified_candidates"])
                                            for execution in executions)), indent=2))


if __name__ == "__main__":
    main()
