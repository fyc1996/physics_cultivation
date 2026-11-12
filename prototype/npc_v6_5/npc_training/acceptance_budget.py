"""Planning estimates for P2/P3, based on measured pilot and staffed reviewers."""

import argparse
import json
from math import ceil, isfinite
from pathlib import Path


def _amount(value, *, positive=False):
    if type(value) not in (int, float) or not isfinite(value) or value < 0 or (positive and not value):
        raise ValueError("budget inputs must be finite and in range")
    return value


def _compute_check(plan, name, pilot):
    if pilot is None:
        return {"usable": False, "reason": "missing_measured_pilot"}
    measured = _amount(pilot["measured_decisions"], positive=True)
    if type(measured) is not int or not 0 < measured <= plan["decisions"]:
        raise ValueError("pilot decision count must fit the experiment")
    hours = (_amount(pilot["pipeline_hours"], positive=True) * plan["decisions"] / measured
             + _amount(pilot["setup_hours"]))
    ceiling = min(plan[f"{name}_hour_limit"], plan["wall_hour_limit"], _amount(pilot["available_hours"]))
    memory = name == "cpu" or (0 < _amount(pilot["peak_vram_gib"]) <= _amount(pilot["free_vram_gib"]))
    return {"usable": memory and hours <= ceiling, "estimated_hours": hours, "available_hours": ceiling,
            "reason": "insufficient_vram" if not memory else "exceeds_time_budget" if hours > ceiling else None}


def assess_budget(host, stage, *, reviewer_minutes, requested_reviews, pilots, paid_quote=None):
    policy = host["resource_planning"]
    plan = policy["stages"][stage]
    if type(requested_reviews) is not int or requested_reviews < plan["minimum_review_units"]:
        raise ValueError("review workload may not undercut the experiment minimum")
    units = ceil(requested_reviews * (100 + policy["review_reserve_percent"]) / 100)
    minutes_per_ballot = plan["minutes_per_ballot"]
    ballots = units * plan["reviewers_per_unit"]
    workloads = [min(units, int(_amount(minutes) // minutes_per_ballot)) for minutes in reviewer_minutes.values()]
    available = sum(workloads)
    staffed = sum(capacity > 0 for capacity in workloads) >= plan["reviewers_per_unit"] and available >= ballots
    gpu, cpu = (_compute_check(plan, name, pilots.get(name)) for name in ("gpu", "cpu"))
    compute = "local_gpu" if gpu["usable"] else "cpu_fallback" if cpu["usable"] else "compute_insufficient"
    if compute == "compute_insufficient" and paid_quote is not None:
        hours = _amount(paid_quote["measured_equivalent_hours"], positive=True)
        total = hours * _amount(paid_quote["hourly_cost"], positive=True) + _amount(paid_quote["fixed_cost"])
        cap = _amount(paid_quote["approved_cost_limit"])
        approval = paid_quote.get("approval_ref")
        within_hours = hours <= min(plan["gpu_hour_limit"], plan["wall_hour_limit"],
                                    _amount(paid_quote["available_hours"]))
        if within_hours and total <= cap and isinstance(approval, str) and approval.strip():
            compute = "approved_quote_within_limits"
        elif within_hours and not approval:
            compute = "paid_approval_required"
    ready = staffed and compute in {"local_gpu", "cpu_fallback", "approved_quote_within_limits"}
    return {"ready": ready, "decisions": plan["decisions"], "review_units_with_reserve": units, "ballots": ballots,
            "person_hours": ballots * minutes_per_ballot / 60, "available_ballots": available,
            "review_staffed": staffed, "compute": compute, "gpu": gpu, "cpu": cpu,
            "seeds": plan["seeds"]}


def main():
    from .acceptance import load_acceptance

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("P2", "P3"))
    parser.add_argument("capacity", type=Path)
    args = parser.parse_args()
    capacity = json.loads(args.capacity.read_bytes())
    print(json.dumps(assess_budget(load_acceptance()[2], args.stage, **capacity), indent=2))


if __name__ == "__main__":
    main()
