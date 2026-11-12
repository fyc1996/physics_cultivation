"""Separate ranking and outcome networks, trained and used entirely offline."""

from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from pickle import UnpicklingError

import torch
from torch import nn
from torch.nn import functional as F

from .decision import (BINARY_OUTCOMES, CANDIDATE_FIELDS, FEATURE_VERSION, MAX_CANDIDATES,
                       RESIDUAL_LIMIT, STATE_FIELDS, encode, rank)

TEMPERATURE = .05


class TwoTower(nn.Module):
    def __init__(self, outputs):
        super().__init__()
        self.actor = nn.Sequential(nn.Linear(len(STATE_FIELDS), 128), nn.SiLU(),
                                   nn.Linear(128, 64), nn.SiLU())
        self.candidate = nn.Sequential(nn.Linear(len(CANDIDATE_FIELDS), 96), nn.SiLU(),
                                       nn.Linear(96, 64), nn.SiLU())
        self.head = nn.Sequential(nn.Linear(192, 128), nn.SiLU(), nn.Linear(128, 64),
                                  nn.SiLU(), nn.Linear(64, outputs))

    def forward(self, states, candidates):
        actors = self.actor(states).unsqueeze(1)
        actions = self.candidate(candidates)
        return self.head(torch.cat((actors.expand_as(actions), actions, actors * actions), dim=-1))


def outcome_predictions(raw):
    return torch.cat((raw[..., :2].sigmoid(), raw[..., 2:3].tanh(), raw[..., 3:].sigmoid()), dim=-1)


def dataset(rows, forecasts=None):
    n = len(rows)
    tensors = {
        "state": torch.zeros(n, len(STATE_FIELDS)), "candidate": torch.zeros(n, MAX_CANDIDATES, len(CANDIDATE_FIELDS)),
        "valid": torch.zeros(n, MAX_CANDIDATES, dtype=torch.bool), "base": torch.zeros(n, MAX_CANDIDATES),
        "teacher": torch.zeros(n, MAX_CANDIDATES), "outcome": torch.zeros(n, MAX_CANDIDATES, 6),
        "observed": torch.zeros(n, MAX_CANDIDATES, 6, dtype=torch.bool),
        "anchor": torch.zeros(n, dtype=torch.bool),
    }
    pairs = {}
    for i, row in enumerate(rows):
        count = len(row["candidate_ids"])
        forecasts_i = forecasts[i] if forecasts is not None else None
        if forecasts_i is None:
            state, features, base = row["state"], row["features"], row["base"]
        else:
            obs = row["_observation"]
            state, features = encode(obs, forecasts_i)
            scores = {item.id: item.score for item in rank(obs, forecasts=forecasts_i)}
            base = [scores[c.id] for c in obs.candidates]
        tensors["state"][i] = torch.tensor(state)
        tensors["candidate"][i, :count] = torch.tensor(features)
        tensors["valid"][i, :count] = True
        tensors["base"][i, :count] = torch.tensor(base)
        tensors["teacher"][i, :count] = torch.tensor(row["teacher"])
        for k, values in enumerate(row["outcomes"]):
            for j, value in enumerate(values):
                if value is not None:
                    tensors["outcome"][i, k, j] = value
                    tensors["observed"][i, k, j] = True
        tensors["anchor"][i] = row["source"] == "utility_anchor"
        if row["cf"]:
            pairs.setdefault(row["cf"], []).append(i)

    counterfactuals = []
    for pair_id, indexes in pairs.items():
        low, high = indexes
        count = len(rows[low]["candidate_ids"])
        change = tensors["teacher"][high, :count] - tensors["teacher"][low, :count]
        positive, negative = int(change.argmax()), int(change.argmin())
        if float(change[positive] - change[negative]) >= .001:
            counterfactuals.append((low, high, positive, negative, int(pair_id.rsplit(":", 1)[1])))
    tensors["cf"] = torch.tensor(counterfactuals, dtype=torch.long).reshape(-1, 5)
    return tensors


def batch(data, indexes):
    return {key: value[indexes] for key, value in data.items() if key != "cf"}


def raw_scores(model, data):
    return model(data["state"], data["candidate"])


def logits_for(model, data, hybrid):
    raw = raw_scores(model, data).squeeze(-1)
    return (data["base"] + RESIDUAL_LIMIT * raw.tanh() if hybrid else raw), raw


def observed_loss(raw, data):
    labels, known = data["outcome"], data["observed"]
    binary = F.binary_cross_entropy_with_logits(raw, labels.clamp(0, 1), reduction="none")
    continuous = F.smooth_l1_loss(outcome_predictions(raw), labels, reduction="none")
    losses = torch.stack(tuple(binary[..., i] if i in BINARY_OUTCOMES else continuous[..., i]
                               for i in range(6)), dim=-1)
    counts = known.sum(dim=(0, 1))
    means = (losses * known).sum(dim=(0, 1)) / counts.clamp_min(1)
    return means.sum() / (counts > 0).sum().clamp_min(1)


def masked_prob(scores, valid):
    return (scores / TEMPERATURE).masked_fill(~valid, -torch.inf)


def ranking_loss(model, data, hybrid):
    valid = data["valid"]
    scores, raw = logits_for(model, data, hybrid)
    teacher = masked_prob(data["teacher"], valid).softmax(-1)
    logp = masked_prob(scores, valid).log_softmax(-1).masked_fill(~valid, 0)
    list_loss = -(teacher * logp).sum(-1).mean()

    delta = data["teacher"].unsqueeze(2) - data["teacher"].unsqueeze(1)
    ordered = valid.unsqueeze(2) & valid.unsqueeze(1) & (delta >= .025)
    margins = (scores.unsqueeze(2) - scores.unsqueeze(1)) / TEMPERATURE
    pair_loss = (F.softplus(-margins) * ordered).sum() / ordered.sum().clamp_min(1)
    anchors = valid & data["anchor"].unsqueeze(1)
    regularizer = (raw.tanh().square() * anchors).sum() / anchors.sum().clamp_min(1) if hybrid else 0.
    return list_loss + .5 * pair_loss + .05 * regularizer


def gather_change(scores, cf):
    low, high, positive, negative = cf.T[:4]
    return scores[high, positive] - scores[high, negative] - scores[low, positive] + scores[low, negative]


def train(model, train_data, validation, mode, epochs, seed):
    optimizer = torch.optim.AdamW(model.parameters(), lr=.0003, weight_decay=.0001)
    generator = torch.Generator().manual_seed(seed)
    is_outcome = mode == "outcome"
    hybrid = mode == "hybrid"

    def loss(data):
        return observed_loss(raw_scores(model, data), data) if is_outcome else ranking_loss(model, data, hybrid)

    cf = train_data["cf"]
    best_loss, best_epoch = float("inf"), 0
    history = []
    for epoch in range(epochs):
        model.train()
        batches = torch.randperm(len(train_data["state"]), generator=generator).split(256)
        total_loss = 0.
        for indexes in batches:
            optimizer.zero_grad()
            objective = loss(batch(train_data, indexes))
            if not is_outcome and len(cf):
                selected = cf[torch.randint(len(cf), (64,), generator=generator)]
                low, high, pos, neg = selected.T[:4]
                scores_low, _ = logits_for(model, batch(train_data, low), hybrid)
                scores_high, _ = logits_for(model, batch(train_data, high), hybrid)
                i = torch.arange(len(selected))
                change = scores_high[i, pos] - scores_high[i, neg] - scores_low[i, pos] + scores_low[i, neg]
                objective = objective + .5 * (.02 - change).clamp_min(0).mean()
            objective.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step()
            total_loss += float(objective.detach())
        model.eval()
        with torch.no_grad():
            dev_loss = float(loss(validation))
        history.append({"train_loss": total_loss / len(batches), "validation_loss": dev_loss})
        if not torch.isfinite(torch.tensor(dev_loss)):
            raise ValueError(f"{mode} validation loss is not finite")
        if dev_loss < best_loss:
            best_loss, best_epoch = dev_loss, epoch
            best = {key: value.detach().clone() for key, value in model.state_dict().items()}
        if epoch - best_epoch >= 5:
            break
    model.load_state_dict(best)
    return {"selected_epoch": best_epoch + 1, "epochs": history}


def forecast_rows(model, data, rows, supported):
    with torch.inference_mode():
        forecasts = torch.cat([
            outcome_predictions(raw_scores(model, batch(data, indexes)))
            for indexes in torch.arange(len(rows)).split(256)
        ])
    return [
        {c.id: tuple(float(value) if supported[j] and applicable(c, j) else c.prior[j]
                     for j, value in enumerate(row_forecasts[k]))
         for k, c in enumerate(row["_observation"].candidates)}
        for row, row_forecasts in zip(rows, forecasts)
    ]


def applicable(c, index):
    if index == 0:
        return c.kind in ("loan", "trade", "cooperate", "counter")
    if index == 1:
        return c.terms_kind == "loan" and c.kind in ("loan", "counter", "accept")
    return True


class Policy:
    def __init__(self, outcome=None, residual=None, supported=(False,) * 6):
        self.outcome = outcome
        self.residual = residual
        self.supported = supported

    @classmethod
    def load(cls, checkpoint, mode):
        path = Path(checkpoint)
        if mode == "rules":
            return cls()
        try:
            manifest = json.loads(path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
            raw = path.read_bytes()
            if manifest["feature_version"] != FEATURE_VERSION or sha256(raw).hexdigest() != manifest["sha256"]:
                return cls()
            payload = torch.load(BytesIO(raw), map_location="cpu", weights_only=True)
            if payload["feature_version"] != FEATURE_VERSION or len(payload["outcome_supported"]) != 6:
                return cls()
            outcome = TwoTower(6).eval()
            outcome.load_state_dict(payload["m1"])
            residual = None
            if mode in ("hybrid", "hybrid-priors"):
                residual = TwoTower(1).eval()
                residual.load_state_dict(payload["m0" if mode == "hybrid" else "m0_priors"])
            return cls(outcome if mode in ("outcome", "hybrid") else None,
                       residual, payload["outcome_supported"])
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, EOFError, IndexError, UnpicklingError):
            return cls()

    @property
    def mode(self):
        if self.residual is not None:
            return "hybrid" if self.outcome is not None else "hybrid-priors"
        return "outcome" if self.outcome is not None else "rules"

    def decide(self, obs):
        if not obs.candidates or (self.outcome is None and self.residual is None):
            return rank(obs)
        # Canonical tensor order also keeps floating-point ties deterministic.
        obs = replace(obs, candidates=tuple(sorted(obs.candidates, key=lambda c: c.id)))
        residuals = forecasts = None
        with torch.inference_mode():
            if self.outcome:
                state, candidates = encode(obs)
                values = outcome_predictions(self.outcome(torch.tensor([state]), torch.tensor([candidates])))[0]
                if values.isfinite().all():
                    forecasts = {c.id: tuple(float(value) if self.supported[j] and applicable(c, j)
                                             else c.prior[j] for j, value in enumerate(row))
                                 for c, row in zip(obs.candidates, values)}
            if self.residual:
                state, candidates = encode(obs, forecasts)
                raw = self.residual(torch.tensor([state]), torch.tensor([candidates]))[0, :, 0]
                if raw.isfinite().all():
                    residuals = dict(zip((c.id for c in obs.candidates), raw.tolist()))
        return rank(obs, residuals, forecasts)
