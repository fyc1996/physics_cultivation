"""Observed-state utility and independently censored probability/regression loss.

Utility is an engineering objective, not human gold. No receipt count, proposed
agreement, event count or claimed goal status is a fulfillment reward.
"""
import math

import torch

from .model_v55 import CONTINUOUS_SCALES

DAY = 86400.


def _number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('mind55 nonfinite observed value')
    return value


def _debts(view):
    actor = view.get('actor', view['self'].get('id'))
    if actor is None:
        raise ValueError('mind55 missing personal actor')
    debts = {}
    for row in view.get('interactions', {}).get('obligations', []):
        if row.get('debtor') != actor:
            continue
        kind = row.get('kind')
        if kind == 'service' and row.get('completed_at') is None:
            continue  # A promised but unperformed service has no fee owed yet.
        if kind not in ('loan', 'borrow', 'debt', 'service'):
            continue
        key = row['id']
        if key in debts:
            raise ValueError('mind55 duplicate personal debt')
        remaining = _number(row.get('remaining', 0))
        if remaining < 0:
            raise ValueError('mind55 negative debtor remaining')
        debts[key] = remaining
    return debts


def net_assets(view):
    """Cash less real own remaining debt, including an earned unpaid service fee."""
    return _number(view['self']['money']) - sum(_debts(view).values())


def _stock(view):
    return sum(_number(row['quantity']) for row in view.get('inventory', [])
               if row.get('item') == 'res.medium_g1')


def _amount(objective, view):
    """Personal state predicates only; unsupported social counts earn nothing."""
    if objective == 'resources.materials':
        return _stock(view) / max(1, view.get('routes', {}).get('material_count', 4))
    if objective == 'learning.theory':
        c = view.get('continuation', {})
        return _number(c.get('theory_seconds', 0)) / max(1, c.get('required_theory_seconds', 576000))
    if objective == 'learning.practice':
        p = view.get('practice', {})
        return _number(p.get('progress_seconds', 0)) / max(1, p.get('required_practice_seconds', 1728000))
    if objective == 'learning.control':
        return _number(view['self'].get('control', 0)) / 100
    if objective == 'recovery.restore':
        return _number(view['self'].get('mana', 0)) / max(1, view['self'].get('mana_capacity', 100))
    society = view.get('society', {})
    if objective == 'learning.skill':
        return len(society.get('skills', []))
    if objective == 'cooperation.produce':
        inventory = {row['id']: _number(row['quantity']) for row in view.get('inventory', [])}
        delivered = {}
        for agreement in society.get('agreements', []):
            if agreement.get('kind') != 'cooperation':
                continue
            for output in agreement.get('outputs', []):
                if output.get('owner') == view['actor']:
                    lot = output['lot']
                    # Output identity and actual holdings, never completed event count.
                    delivered[lot] = min(_number(output['quantity']), inventory.get(lot, 0))
        return sum(delivered.values())
    if objective == 'organization.belong':
        return sum(bool(row.get('member')) for row in society.get('organizations', []))
    if objective == 'exploration.discover':
        # Public locations are not new personal discoveries.
        return len(society.get('known_places', []))
    if objective == 'growth.advance':
        from .goals_v53 import measure
        return measure(objective, view)
    return None


def goal_progress(before_view, after_view, before_goals):
    result = 0.
    seen = set()
    if isinstance(before_goals, dict):
        before_goals = before_goals.values()
    for goal in before_goals:
        key = goal['id']
        if key in seen:
            raise ValueError('mind55 duplicate goal')
        seen.add(key)
        objective = goal.get('desired_state', {}).get('predicate', goal.get('objective'))
        # Money/debt have their own signed potentials below. Giving a newly
        # created repayment goal an extra bonus would reintroduce a loan cycle.
        if objective in ('resources.money', 'agreement.resolve'):
            continue
        before, after = _amount(objective, before_view), _amount(objective, after_view)
        if before is None:
            continue
        target = _number(goal.get('desired_state', {}).get('target', 1))
        origin = _number(goal.get('baseline', 0))
        if target <= origin:
            result += float(after >= target) - float(before >= target)
            continue
        span = max(1e-6, target - origin)
        potential = lambda value: max(0., min(1., (value - origin) / span))
        result += potential(after) - potential(before)
    return result


def utility(before_view, after_view, before_goals, after_goals, *, state=None,
            real_costs=0., elapsed_seconds=None):
    """Signed potentials plus actual elapsed/extra costs, never event rewards.

    New debt carries the opposite potential of its later repayment. Explicit
    settled records are required; dropping an obligation is not repayment.
    `after_goals` is intentionally not trusted as completion evidence. Real
    costs are additional observed harm/effort units, excluding cash/material
    costs already counted in the state deltas. Preferences use 0..100 scales.
    """
    if before_view.get('actor') != after_view.get('actor'):
        raise ValueError('mind55 utility personal actor mismatch')
    before_debt, after_debt = _debts(before_view), _debts(after_view)
    if any(remaining > 0 and key not in after_debt for key, remaining in before_debt.items()):
        raise ValueError('mind55 missing responsibility observation')
    state = state or {}
    values, traits = state.get('values', {}), state.get('traits', {})
    wealth = values.get('wealth', 50) / 100.
    integrity = values.get('integrity', 50) / 100.
    cultivation = values.get('cultivation', 50) / 100.
    patience = traits.get('patience', 50) / 100.
    elapsed = after_view['at'] - before_view['at'] if elapsed_seconds is None else elapsed_seconds
    elapsed, costs = _number(elapsed), _number(real_costs)
    if elapsed < 0 or costs < 0:
        raise ValueError('mind55 negative elapsed time/cost')
    assets = (net_assets(after_view) - net_assets(before_view)) / 40.
    debt_reduction = (sum(before_debt.values()) - sum(after_debt.values())) / 40.
    progress = goal_progress(before_view, after_view, before_goals)
    return ((.3 + 2 * wealth) * assets + (.2 + integrity) * debt_reduction
            + (.5 + 2 * cultivation) * progress
            - .015 * (1.5 - patience) * elapsed / DAY - costs)


def _masked_target(prediction, target, observed):
    mask = observed.to(dtype=torch.bool)
    # torch.where BEFORE arithmetic is essential: NaN * 0 is still NaN.
    return torch.where(mask, target, torch.zeros_like(prediction)), mask.to(prediction.dtype)


def balanced_bce(logits, target, observed):
    """Equal positive/negative mass per observed head; absent classes not invented."""
    target, mask = _masked_target(logits, target, observed)
    positives = (mask * target).sum(0)
    negatives = (mask * (1 - target)).sum(0)
    classes = (positives > 0).to(logits.dtype) + (negatives > 0).to(logits.dtype)
    weights = mask * (target / positives.clamp_min(1) + (1 - target) / negatives.clamp_min(1))
    # DirectML's fused BCE invokes log_sigmoid_forward with a CPU fallback.
    # Stable log-sum-exp using supported tensor ops, with a detached shift so
    # the derivative at exactly zero remains sigmoid(0)-target, not 1-target.
    shift = logits.detach().clamp_min(0)
    loss = shift - logits * target + torch.log(torch.exp(-shift) + torch.exp(logits - shift))
    per_head = (loss * weights).sum(0) / classes.clamp_min(1)
    active = (classes > 0).to(logits.dtype)
    return (per_head * active).sum() / active.sum().clamp_min(1)


def scaled_regression(prediction, target, observed, scales=CONTINUOUS_SCALES):
    target, mask = _masked_target(prediction, target, observed)
    scale = torch.tensor(scales, dtype=prediction.dtype, device=prediction.device)
    error = (prediction - target) / scale
    count = mask.sum(0)
    per_head = (error.square() * mask).sum(0) / count.clamp_min(1)
    active = (count > 0).to(prediction.dtype)
    return (per_head * active).sum() / active.sum().clamp_min(1)


def outcome_loss(probability_logits, continuous_prediction, probability, continuous,
                 probability_mask, continuous_mask):
    probability_loss = balanced_bce(probability_logits, probability, probability_mask)
    continuous_loss = scaled_regression(continuous_prediction, continuous, continuous_mask)
    return probability_loss + continuous_loss, dict(probability=probability_loss.detach(),
                                                     continuous=continuous_loss.detach())
