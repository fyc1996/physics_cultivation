"""Train the attachment's standalone candidate scorer from random weights."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from . import personality_course as course


TEMPERATURE = .05
RESIDUAL_LIMIT = .15
SPLITS = {"train": (80_000, 24_000), "validation": (10_000, 3_000),
          "test": (10_000, 3_000)}


class CandidateRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.state = nn.Sequential(nn.Linear(25+len(course.CONTEXT), 128), nn.SiLU(),
                                   nn.Linear(128, 64), nn.SiLU())
        self.candidate = nn.Sequential(nn.Linear(25+len(course.AUX), 96), nn.SiLU(),
                                       nn.Linear(96, 64), nn.SiLU())
        self.score = nn.Sequential(nn.Linear(192, 128), nn.SiLU(), nn.Linear(128, 64),
                                   nn.SiLU(), nn.Linear(64, 1))

    def forward(self, state, candidates):
        h = self.state(state)[:, None, :]
        g = self.candidate(candidates)
        return self.score(torch.cat([h.expand_as(g), g, h*g], dim=-1)).squeeze(-1)


def load_weights(path):
    model = CandidateRanker()
    artifact = torch.load(path, map_location="cpu", weights_only=True)
    if artifact["schema"] != course.SCHEMA:
        raise ValueError("checkpoint uses a different feature schema")
    model.load_state_dict(artifact["weights"])
    return model.eval()


def masked(scores, valid):
    return scores.masked_fill(~valid, -torch.inf)


def list_loss(scores, teacher, valid):
    target = (masked(teacher, valid)/TEMPERATURE).softmax(dim=-1)
    log_prediction = (masked(scores, valid)/TEMPERATURE).log_softmax(dim=-1)
    return -(target*log_prediction.masked_fill(~valid, 0)).sum(-1).mean()


def permutation_delta(scores, ranks):
    named = scores.gather(1, ranks)
    return named[:, 0]-named[:, 1]


def batches(data, indices, device):
    return tuple(torch.from_numpy(value[indices]).to(device) for value in data)


def tensors(rows):
    x, a = course.encode(rows["state"], rows["candidates"], rows["valid"])
    return x, a, rows["valid"], rows["utility"]


@torch.no_grad()
def evaluate(model, arrays, rows, device):
    all_scores = []
    for index in range(0, len(arrays[0]), 512):
        state, option, _, teacher = batches(arrays, slice(index, index+512), device)
        output = model(state, option) if model is not None else teacher
        all_scores.append(output.cpu())
    scores = torch.cat(all_scores)
    if not torch.isfinite(scores).all():
        raise ValueError("non-finite evaluation predictions")
    valid, teacher = (torch.from_numpy(a) for a in arrays[-2:])
    choices = masked(scores, valid).argmax(dim=1)
    selected = teacher.gather(1, choices[:, None]).squeeze(1)
    best = masked(teacher, valid).amax(dim=1)
    acceptable = best-selected <= .02
    semantic = torch.from_numpy(rows["order"]).long().gather(1, choices[:, None]).squeeze(1)
    named_indices = torch.from_numpy(np.argsort(rows["order"], axis=1)[:, :2])
    delta = permutation_delta(scores, named_indices)
    target = permutation_delta(teacher, named_indices)
    low = np.flatnonzero(rows["branch"] == 0)
    variation = delta[low+1]-delta[low]
    teacher_variation = target[low+1]-target[low]
    top_changed = semantic[low+1] != semantic[low]
    cf = {}
    names = (*course.PERSONALITY, *course.VALUES, "moral_constraint", "known_rule",
             "object_reliability", "evidence", "lifespan_pressure", "affiliation_name")
    for index, name in enumerate(names):
        local = rows["lesson"][low] == index
        clear = local & (teacher_variation.abs().numpy() >= .015)
        matches = variation[clear].sign() == teacher_variation[clear].sign()
        cf[name] = {
            "pairs": int(local.sum()), "clear_direction": int(clear.sum()),
            "matched_direction": int(matches.sum()), "top_choice_changed": int(top_changed[local].sum()),
            "max_margin_change": float(variation[local].abs().max()) if local.any() else None,
        }
    denied = ~valid.gather(1, choices[:, None])
    clusters = np.array([lesson[0] for lesson in course.LESSONS])[rows["lesson"]]
    return dict(
        decisions=len(choices), exact_top=float((selected == best).float().mean()),
        acceptable_top=float(acceptable.float().mean()), invalid_choices=int(denied.sum()),
        loss=float(list_loss(scores, teacher, valid)), cf=cf,
        clusters={name: dict(decisions=int((clusters == i).sum()),
                             acceptable=int(acceptable[clusters == i].sum()))
                  for i, name in enumerate(course.CLUSTERS)},
    )


def batch_indices(n_rule, n_pair, batch_size, rng):
    rule = rng.permutation(n_rule)
    paired = rng.permutation(n_pair)
    both = n_rule + np.column_stack([2*paired, 2*paired+1])
    steps = int(np.ceil((n_rule+2*n_pair)/batch_size))
    for ordinary, pairs in zip(np.array_split(rule, steps), np.array_split(both, steps)):
        yield np.concatenate((ordinary, pairs.ravel())), len(ordinary)


def fit(arrays, validation, validation_rows, rows, args, seed):
    device = torch.device(args.device)
    torch.manual_seed(seed)
    model = CandidateRanker().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.0003, weight_decay=.0001)
    rng = np.random.default_rng(seed)
    initial = {k: p.detach().cpu().clone() for k, p in model.state_dict().items()}
    train_count = int((rows["branch"] < 0).sum())
    pairs = int((rows["branch"] == 0).sum())
    named = torch.from_numpy(np.argsort(rows["order"], axis=1)[:, :2])
    best, best_state, best_epoch = float("inf"), None, 0
    history = []
    updates = 0
    for epoch in range(1, args.epochs+1):
        start = time.monotonic()
        model.train()
        losses = []
        for ids, ordinary in batch_indices(train_count, pairs, args.batch_size, rng):
            state, candidate, valid, teacher = batches(arrays, ids, device)
            scores = model(state, candidate)
            loss = list_loss(scores, teacher, valid)
            # The weak margin only applies to teacher-supported paired contrasts whose
            # focal alternatives remain feasible on both sides.
            names = named[ids[ordinary:]].to(device)
            gaps = permutation_delta(scores[ordinary:], names)
            expected = permutation_delta(teacher[ordinary:], names)
            target_change = expected[1::2]-expected[::2]
            both_valid = valid[ordinary:].gather(1, names).all(dim=-1)
            direction = (target_change.abs() >= .015) & both_valid[1::2] & both_valid[::2]
            gap_change = gaps[1::2]-gaps[::2]
            margin_loss = (F.relu(.02-gap_change*target_change.sign())*direction).sum()
            loss = loss+.5*margin_loss/direction.sum().clamp_min(1)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step()
            updates += 1
            losses.append(float(loss.detach()))
        model.eval()
        metric = evaluate(model, validation, validation_rows, device)
        result = dict(epoch=epoch, optimizer_updates=updates, train_loss=float(np.mean(losses)),
                      validation_loss=metric["loss"], validation_acceptable=metric["acceptable_top"],
                      seconds=round(time.monotonic()-start, 2))
        print(f"seed {seed}: {json.dumps(result)}", flush=True)
        history.append(result)
        if metric["loss"] < best-1e-5:
            best, best_epoch = metric["loss"], epoch
            best_state = deepcopy(model.state_dict())
        elif epoch-best_epoch >= 5:
            break
    model.load_state_dict(best_state)
    changed = [k for k, p in model.state_dict().items() if not torch.equal(initial[k], p.cpu())]
    if not changed:
        raise ValueError("training did not change model weights")
    return model, dict(seed=seed, best_epoch=best_epoch, history=history, changed_tensors=changed)


def audit(rows):
    low = np.flatnonzero(rows["branch"] == 0)
    high = low+1
    assert np.array_equal(rows["lesson"][low], rows["lesson"][high])
    assert np.all(rows["branch"][high] == 1)
    canonical = np.take_along_axis(rows["candidates"], np.argsort(rows["order"], axis=1)[..., None], axis=1)
    assert np.array_equal(canonical[low], canonical[high])
    personal = rows["lesson"][low] < 25
    changes = rows["state"][low[personal]] != rows["state"][high[personal]]
    assert (changes.sum(-1) == 1).all()
    assert changes[np.arange(len(changes)), rows["lesson"][low[personal]]].all()
    assert np.array_equal(rows["valid"][low[personal]].sum(axis=-1),
                          rows["valid"][high[personal]].sum(axis=-1))
    return dict(
        decisions=len(rows["state"]), candidate_records=int(rows["valid"].size),
        invalid_candidates=int((~rows["valid"]).sum()), rule=int((rows["branch"] < 0).sum()),
        counterfactual_pairs=len(low), authored_situations=len(np.unique(rows["lesson"])),
        scenario_counts=np.bincount(rows["lesson"], minlength=len(course.LESSONS)).tolist(),
    )


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n", encoding="utf8")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(args):
    torch.set_num_threads(args.threads)
    args.output.mkdir(parents=True, exist_ok=False)
    corpus, arrays, datasets, samples = {}, {}, {}, {}
    for split, (name, (rule, pair)) in enumerate(SPLITS.items()):
        print(f"generate {name}", flush=True)
        rows = course.make_split(split, max(31, rule//args.scale), max(31, pair//args.scale))
        stats = audit(rows)
        path = args.output/f"{name}.npz"
        np.savez(path, **rows)
        datasets[name] = dict(**stats, file=path.name, sha256=sha256(path))
        corpus[name], arrays[name] = rows, tensors(rows)
        sample = list(range(min(2, stats["rule"])))
        for lesson in range(len(course.LESSONS)):
            b = np.flatnonzero((rows["branch"] == 0) & (rows["lesson"] == lesson))[0]
            sample.extend((b, b+1))
        samples[name] = [course.readable(rows, i) for i in sample]
    write_json(args.output/"examples.zh.json", samples)
    write_json(args.output/"dataset.json", dict(schema=course.SCHEMA, datasets=datasets,
               personality=course.PERSONALITY, values=course.VALUES, state=course.CONTEXT,
               candidate=course.AUX, lessons=course.LESSONS, generator_sha256=sha256(Path(course.__file__)),
               label_source="procedural_utility_only", human_reviewed=0,
               observed_outcomes=0, world_trajectories=0, world_states_used=False))
    runs = []
    for seed in args.seeds:
        model, result = fit(arrays["train"], arrays["validation"], corpus["validation"],
                            corpus["train"], args, seed)
        checkpoint = args.output/f"seed-{seed}.pt"
        torch.save(dict(schema=course.SCHEMA, seed=seed, initialization="random",
                        dataset_sha256=sha256(args.output/"dataset.json"),
                        weights={k: p.cpu() for k, p in model.state_dict().items()}), checkpoint)
        # Evaluate the serialized artifact through the inference loader, including varying K.
        reloaded = load_weights(checkpoint).to(args.device)
        with torch.no_grad():
            x, a, _, _ = batches(arrays["test"], slice(0, 256), args.device)
            sample = reloaded(x, a)
            error = (sample.flip(1)-reloaded(x, a.flip(1))).abs().max().item()
            smaller_error = (sample[:, :3]-reloaded(x, a[:, :3])).abs().max().item()
        if max(error, smaller_error) > 1e-5:
            raise ValueError("candidate scoring depends on order or set size")
        result.update(file=checkpoint.name, sha256=sha256(checkpoint), permutation_max_error=error,
                      variable_candidate_max_error=smaller_error,
                      parameters=sum(p.numel() for p in model.parameters()),
                      validation=evaluate(reloaded, arrays["validation"], corpus["validation"], args.device),
                      test=evaluate(reloaded, arrays["test"], corpus["test"], args.device))
        runs.append(result)
        write_json(args.output/"runs.json", runs)
    report = dict(schema=course.SCHEMA, initialization="random", parent_checkpoint=None,
                  device=args.device, sources=sha256(args.output/"dataset.json"),
                  datasets=datasets, runs=runs,
                  selected_seed=min(runs, key=lambda r: r["validation"]["loss"])["seed"],
                  utility_baseline=evaluate(None, arrays["test"], corpus["test"], args.device),
                  residual_limit_for_future_corrected_policy=RESIDUAL_LIMIT,
                  world_acceptance=False)
    write_json(args.output/"report.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--scale", type=int, default=1, help="shrink corpus for smoke checks")
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 42, 113])
    run(parser.parse_args())
