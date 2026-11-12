from unittest import TestCase

from npc_training.acceptance import load_acceptance
from npc_training.acceptance_budget import assess_budget


class ResourceBudgetTest(TestCase):
    def check(self, stage="P3", reviewers=None, reviews=None, gpu=None, cpu=None, quote=None):
        host = load_acceptance()[2]
        return assess_budget(host, stage, reviewer_minutes=reviewers or {"a": 980, "b": 980},
                             requested_reviews=reviews or (200 if stage == "P3" else 100),
                             pilots={"gpu": gpu, "cpu": cpu}, paid_quote=quote)

    def pilot(self, **overrides):
        return dict(dict(measured_decisions=5000, pipeline_hours=1, setup_hours=1, available_hours=72,
                         peak_vram_gib=7, free_vram_gib=11), **overrides)

    def test_5k_and_200k_use_measured_pipeline_and_staffing(self):
        small = self.check(stage="P2", reviewers={"a": 360}, gpu=self.pilot())
        large = self.check(gpu=self.pilot())
        self.assertEqual((small["decisions"], small["person_hours"], small["gpu"]["estimated_hours"]), (5000, 6, 2))
        self.assertEqual((large["decisions"], large["person_hours"], large["gpu"]["estimated_hours"]), (200000, 32, 41))
        self.assertTrue(small["ready"] and large["ready"])

    def test_short_staff_and_increased_review_counts(self):
        result = self.check(reviewers={"a": 4000}, gpu=self.pilot())
        self.assertFalse(result["ready"])
        self.assertFalse(result["review_staffed"])
        increased = self.check(reviews=240, gpu=self.pilot())
        self.assertEqual(increased["ballots"], 576)
        self.assertFalse(increased["ready"])
        with self.assertRaisesRegex(ValueError, "undercut"):
            self.check(reviews=199, gpu=self.pilot())

    def test_vram_shortfall_cpu_fallback_retains_all_seeds(self):
        gpu = self.pilot(free_vram_gib=5)
        self.assertEqual(self.check(gpu=gpu)["gpu"]["reason"], "insufficient_vram")
        fallback = self.check(gpu=gpu, cpu=self.pilot(pipeline_hours=1.6))
        self.assertTrue(fallback["ready"])
        self.assertEqual((fallback["compute"], fallback["seeds"]), ("cpu_fallback", [17, 42, 113]))
        self.assertEqual(self.check(gpu=gpu, cpu=self.pilot(pipeline_hours=2))["compute"], "compute_insufficient")

    def test_paid_quote_requires_approval_and_fits_cost_and_time(self):
        quote = dict(measured_equivalent_hours=24, hourly_cost=3, fixed_cost=4, approved_cost_limit=80,
                     available_hours=36)
        self.assertEqual(self.check(quote=quote)["compute"], "paid_approval_required")
        self.assertEqual(self.check(quote=dict(quote, approval_ref="approval", approved_cost_limit=75))["compute"],
                         "compute_insufficient")
        self.assertEqual(self.check(quote=dict(quote, approval_ref="approval"))["compute"], "approved_quote_within_limits")
