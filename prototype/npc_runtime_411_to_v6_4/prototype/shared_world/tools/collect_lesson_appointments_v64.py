"""Provide a known tutor without a quote or accepted course."""

from ..cultivation_runtime_v64_lesson_appointments import SocialWorld
from .evaluate_interactions_v63 import A as LEARNER, prepare, v62


def fixture(seed=209040):
    world = v62.fixture(SocialWorld, 4, seed, 'market')
    prepare(world, 'known-teacher')
    return world
