"""Train, compare, and run the offline personality/value interaction experiment."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from .data import DATA_VERSION, TEACHER_VERSION, corpus, sample_groups
from .decision import BINARY_OUTCOMES, CANDIDATE_FIELDS, FEATURE_VERSION, OUTCOMES, STATE_FIELDS, rank
from .world import World

DEFAULT_RUN = Path(__file__).parent / "runs" / "g1"


def json_file(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def simulate(seed, steps, count, decide, world=None):
    world = World.create(seed, count) if world is None else world
    money, herbs = world.money(), world.herbs_total()
    action_counts = Counter()
    opportunities = Counter()
    choices = []
    loan_research = 0
    for _ in range(steps):
        open_loan = world.loan
        event, obs, ranking = world.step(decide)
        chosen = ranking[0].id if ranking else "wait"
        candidate = next(c for c in obs.candidates if c.id == chosen)
        opportunities.update({c.kind for c in obs.candidates})
        action_counts[candidate.kind] += 1
        loan_research += bool(open_loan and event.actor == open_loan.borrower and event.kind == "research")
        choices.append({"actor": event.actor, "revision": obs.revision, "chosen": chosen,
                        "ranking": [vars(item) for item in ranking]})
        if (world.money() != money or world.herbs_total() != herbs
                or any(min(a.wealth, a.herbs) < 0 for a in world.actors)):
            raise AssertionError("resource invariant violated")
    report = {
        "seed": seed, "population": len(world.actors), "decisions": steps, "simulated_days": world.time,
        "actions": dict(action_counts),
        "opportunities": dict(opportunities),
        "events": dict(Counter(e.kind for e in world.events)),
        "transactions": dict(Counter(f"{e.terms_kind}:{e.kind}" for e in world.events if e.terms_kind)),
        "open_offers": int(world.offer is not None), "outstanding_loans": int(world.loan is not None),
        "actors_with_research": sum(a.research > 0 for a in world.actors),
        "research": sum(a.research for a in world.actors),
        "research_actions_under_loan": loan_research,
        "cultivation": sum(a.cultivation for a in world.actors),
        "personal_observations": sum(sum(sum(h) for h in a.experience.values()) for a in world.actors),
        "invariant_violations": 0,
    }
    return report, world, choices


def scores_report(scores, data):
    import torch
    from .decision import PERSONALITY, VALUES
    from .learning import gather_change

    valid, teacher, cf = data["valid"], data["teacher"], data["cf"]
    teacher_top = teacher.masked_fill(~valid, -torch.inf).amax(1)
    maximum = scores.masked_fill(~valid, -torch.inf).argmax(1)
    top = teacher.gather(1, maximum.unsqueeze(1)).squeeze(1)
    margins = teacher.unsqueeze(2) - teacher.unsqueeze(1)
    pairs = valid.unsqueeze(2) & valid.unsqueeze(1) & (margins >= .025)
    correct = (scores.unsqueeze(2) - scores.unsqueeze(1)) > 0
    changes = gather_change(scores, cf)
    directions = {}
    for i, name in enumerate(PERSONALITY + VALUES):
        available = cf[:, 4] == i
        directions[name] = {"correct": int(((changes > 0) & available).sum()),
                            "count": int(available.sum())}
    return {
        "top1_acceptable": float((teacher_top - top <= .025).float().mean()),
        "decisions": int(len(scores)),
        "teacher_pairwise_accuracy": float(correct[pairs].float().mean()) if pairs.any() else None,
        "teacher_pairs": int(pairs.sum()),
        "counterfactual_direction_rate": float((changes > 0).float().mean()) if len(cf) else None,
        "counterfactual_by_trait": directions,
    }


def calibration(model, data, train_data):
    import torch
    from .decision import BINARY_OUTCOMES
    from .learning import outcome_predictions, raw_scores

    with torch.inference_mode():
        predictions = outcome_predictions(raw_scores(model, data))
    known = data["observed"]
    labels = data["outcome"]
    start = CANDIDATE_FIELDS.index("estimate.accepted")
    prior_values = data["candidate"][..., start:start + 6]
    prior_known = data["candidate"][..., start + 6:start + 12] > 0
    train_known = train_data["observed"]
    train_average = (train_data["outcome"] * train_known).sum(dim=(0, 1)) / train_known.sum(dim=(0, 1)).clamp_min(1)
    result = {}
    for index, name in enumerate(OUTCOMES):
        mask = known[..., index]
        p = predictions[..., index][mask]
        y = labels[..., index][mask]
        reference = torch.where(prior_known[..., index], prior_values[..., index], 0.)[mask]
        loss = (lambda x: x.square()) if index in BINARY_OUTCOMES else torch.abs
        summary = {"n": len(y), "mean_label": float(y.mean()) if len(y) else None,
                   "model": float(loss(p - y).mean()) if len(y) else None,
                   "prior": float(loss(reference - y).mean()) if len(y) else None,
                   "train_mean": float(loss(train_average[index] - y).mean()) if len(y) else None,
                   "metric": "brier" if index in BINARY_OUTCOMES else "mae"}
        if index in BINARY_OUTCOMES and len(y):
            for key, probs in (("ece_model", p), ("ece_prior", reference)):
                bins = (probs * 10).long().clamp(0, 9)
                summary[key] = sum(
                    float((probs[bins == b].mean() - y[bins == b].mean()).abs()) *
                    float((bins == b).float().mean()) for b in range(10) if (bins == b).any()
                )
        result[name] = summary
    return result


def order_check(policy, rows):
    from dataclasses import replace

    checks = []
    mismatches = 0
    for row in rows[:64]:
        obs = row["_observation"]
        original = policy.decide(obs)
        reordered = policy.decide(replace(obs, candidates=obs.candidates[::-1]))
        mapping = {item.id: item.score for item in reordered}
        mismatches += [item.id for item in original] != [item.id for item in reordered]
        checks.append(max((abs(item.score - mapping[item.id]) for item in original), default=0.))
    return {"n": len(checks), "max_score_delta": max(checks, default=0.), "ranking_mismatches": mismatches}


def run_training(args):
    import torch
    from .learning import Policy, TwoTower, dataset, forecast_rows, logits_for, train

    torch.set_num_threads(args.threads)
    directory = args.output
    directory.mkdir(parents=True, exist_ok=True)
    splits = sample_groups(args.groups)
    json_file(directory / "protocol.json",
              {"data_version": DATA_VERSION, "teacher_version": TEACHER_VERSION, "feature_version": FEATURE_VERSION,
               "splits": splits, "decisions_per_group": args.per_group, "seed_list": args.seeds,
               "max_epochs": args.epochs, "challenge_groups": list(range(10_000, 10_005)),
               "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in
                                 Path(__file__).parent.glob("*.py") if not p.name.startswith("test_")},
               "state_fields": STATE_FIELDS, "candidate_fields": CANDIDATE_FIELDS,
               "torch_version": str(torch.__version__), "device": "cpu", "threads": args.threads})
    started = perf_counter()
    all_rows = {}
    audit = {}
    for split, groups in splits.items():
        split_rows = list(corpus(groups, args.per_group))
        all_rows[split] = split_rows
        audit[split] = {
            "decisions": len(split_rows),
            "active": sum(row["active"] for row in split_rows),
            "families": dict(Counter(row["family"] for row in split_rows)),
            "family_stages": dict(Counter(f"{row['family']}:{'active' if row['active'] else 'response'}"
                                          for row in split_rows)),
            "sources": dict(Counter(row["source"] for row in split_rows)),
            "action_candidates": dict(Counter(kind for row in split_rows for kind in row["actions"])),
            "outcome_labels": dict(zip(OUTCOMES, [sum(v[i] is not None for row in split_rows
                                        for v in row["outcomes"]) for i in range(6)])),
        }
    for split, split_rows in all_rows.items():
        with gzip.open(directory / f"{split}.jsonl.gz", "wt", encoding="utf-8") as decisions, \
             gzip.open(directory / f"{split}-outcomes.jsonl.gz", "wt", encoding="utf-8") as outcomes:
            for row in split_rows:
                decisions.write(json.dumps({key: value for key, value in row.items()
                                            if key not in ("_observation", "outcomes")}) + "\n")
                outcomes.write(json.dumps({"schema": DATA_VERSION, "sample": row["sample"], "episode": row["episode"],
                                           "traits": row["raw_traits"], "candidate_ids": row["candidate_ids"],
                                           "observed_outcomes": row["outcomes"]}) + "\n")

    json_file(directory / "audit.json", audit)
    all_rows["challenge"] = list(corpus(range(10_000, 10_005), args.per_group))
    initial = {split: dataset(rows) for split, rows in all_rows.items()}
    print(f"Generated {sum(len(all_rows[split]) for split in splits)} grouped decisions", flush=True)
    reports = {}
    checkpoints = {}
    for seed in args.seeds:
        torch.manual_seed(seed)
        m1 = TwoTower(6)
        m1_history = train(m1, initial["train"], initial["validation"], "outcome", args.epochs, seed)
        # A binary head must see both labels before replacing a prior.
        labels, observed = initial["train"]["outcome"], initial["train"]["observed"]
        enabled = []
        for index in range(len(OUTCOMES)):
            seen = labels[..., index][observed[..., index]]
            enabled.append(bool(len(seen) and (index not in BINARY_OUTCOMES or len(seen.unique()) > 1)))
        enabled = tuple(enabled)
        boosted = {key: dataset(rows, forecast_rows(m1, initial[key], rows, enabled))
                   for key, rows in all_rows.items()}
        variants = {}
        for name, data, mode in (("learned", initial, "pure"), ("hybrid_priors", initial, "hybrid"),
                                 ("hybrid", boosted, "hybrid")):
            torch.manual_seed(seed + (1 if mode == "pure" else 2))
            network = TwoTower(1)
            history = train(network, data["train"], data["validation"], mode, args.epochs, seed)
            variants[name] = (network, data, mode == "hybrid", history)
        checkpoint = directory / f"seed-{seed}.pt"
        if checkpoint.exists():
            raise FileExistsError(f"choose a fresh output directory: {checkpoint}")
        torch.save({
            "feature_version": FEATURE_VERSION, "m1": m1.state_dict(),
            "m0": variants["hybrid"][0].state_dict(), "m0_priors": variants["hybrid_priors"][0].state_dict(),
            "m0_pure": variants["learned"][0].state_dict(), "outcome_supported": enabled,
        }, checkpoint)
        checkpoints[seed] = checkpoint
        checksum = sha256(checkpoint.read_bytes()).hexdigest()
        json_file(checkpoint.with_suffix(".manifest.json"),
                  {"feature_version": FEATURE_VERSION, "sha256": checksum, "seed": seed,
                   "m1_parameters": sum(p.numel() for p in m1.parameters()),
                   "m0_parameters": sum(p.numel() for p in variants["hybrid"][0].parameters())})
        test_reports = {}
        with torch.inference_mode():
            for split in ("validation", "test", "challenge"):
                tests = {"rules": scores_report(initial[split]["base"], initial[split]),
                         "rules_m1": scores_report(boosted[split]["base"], initial[split])}
                for name, (net, data, hybrid, _) in variants.items():
                    scores, _ = logits_for(net, data[split], hybrid)
                    tests[name] = scores_report(scores, initial[split])
                test_reports[split] = tests
        restored = Policy.load(checkpoint, "hybrid")
        reports[seed] = {
            "checkpoint": checkpoint.name, "sha256": checksum, "ranking": test_reports,
            "deployed_outcome_heads": [name for name, use in zip(OUTCOMES, enabled) if use],
            "outcome": {key: calibration(m1, initial[key], initial["train"])
                        for key in ("validation", "test", "challenge")},
            "order": order_check(restored, all_rows["test"]),
            "training": {"m1": m1_history, **{name: value[-1] for name, value in variants.items()}},
        }
        print(f"Trained and validated seed {seed}", flush=True)
        json_file(directory / "report.json", {"seeds": reports})

    selected = max(args.seeds, key=lambda s: reports[s]["ranking"]["validation"]["hybrid"]["top1_acceptable"])
    worlds = {}
    for mode in ("rules", "outcome", "hybrid-priors", "hybrid"):
        policy = Policy.load(checkpoints[selected], mode)
        worlds[mode] = []
        for seed in (601, 602, 603):
            report, world, choices = simulate(seed, args.steps, 20, policy.decide)
            worlds[mode].append(report)
            with gzip.open(directory / f"world-{mode}-{seed}.json.gz", "wt", encoding="utf-8") as file:
                json.dump({"decisions": choices, "world": json.loads(world.dumps())}, file)
    aggregate = {}
    for mode in ("rules", "rules_m1", "learned", "hybrid_priors", "hybrid"):
        values = [row["ranking"]["test"][mode]["top1_acceptable"] for row in reports.values()]
        aggregate[mode] = {"mean_top1_acceptable": mean(values), "worst_top1_acceptable": min(values)}
    json_file(directory / "report.json",
              {"seeds": reports, "test_summary": aggregate, "selected_by_validation": selected,
               "closed_loop": worlds, "elapsed_seconds": perf_counter() - started,
               "deployment_default": "rules", "human_preference_labels": 0})
    print(f"Report: {directory / 'report.json'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    training = subparsers.add_parser("train")
    training.add_argument("--output", type=Path, default=DEFAULT_RUN)
    training.add_argument("--groups", type=int, default=100)
    training.add_argument("--per-group", type=int, default=50)
    training.add_argument("--epochs", type=int, default=30)
    training.add_argument("--seeds", type=int, nargs="+", default=(17, 42, 113))
    training.add_argument("--threads", type=int, default=4)
    training.add_argument("--steps", type=int, default=240)
    play = subparsers.add_parser("simulate")
    play.add_argument("--seed", type=int, default=601)
    play.add_argument("--steps", type=int, default=240)
    play.add_argument("--count", type=int, default=20)
    play.add_argument("--mode", choices=("rules", "outcome", "hybrid-priors", "hybrid"), default="rules")
    play.add_argument("--checkpoint", type=Path)
    play.add_argument("--save", type=Path)
    play.add_argument("--resume", type=Path)
    args = parser.parse_args()
    if args.command == "train":
        if args.epochs < 1 or args.per_group < 4 or args.threads < 1 or len(set(args.seeds)) != len(args.seeds):
            parser.error("training requires positive epochs and threads, at least 4 decisions per group, and unique seeds")
        if args.output.exists() and any(args.output.iterdir()):
            parser.error("choose an empty training output directory")
        run_training(args)
    else:
        decide = rank
        model_mode = "rules"
        if args.mode != "rules":
            import torch
            from .learning import Policy
            torch.set_num_threads(1)
            if args.checkpoint is None:
                parser.error("--checkpoint is required in learned modes")
            policy = Policy.load(args.checkpoint, args.mode)
            model_mode = policy.mode
            decide = policy.decide
        world = World.loads(args.resume.read_text(encoding="utf-8")) if args.resume else None
        report, world, _ = simulate(args.seed, args.steps, args.count, decide, world)
        report["policy_requested"] = args.mode
        report["policy_used"] = model_mode
        if args.save:
            args.save.write_text(world.dumps(), encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
