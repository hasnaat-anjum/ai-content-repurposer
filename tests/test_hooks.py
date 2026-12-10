"""Tests for hook generation and hook scoring (repurposer/hooks.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from repurposer.analyze import analyze_text  # noqa: E402
from repurposer.hooks import (  # noqa: E402
    HOOK_STYLES,
    generate_all_hooks,
    generate_hook,
    score_hook,
)

SAMPLE = (
    "Content marketing changed my business completely. "
    "In the last 12 months, 80% of my new clients came from content. "
    "First, write one good post every week. "
    "Second, reshape it for every platform where your clients spend time."
)


class TestHooks(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_text(SAMPLE)

    def test_all_styles_generate(self):
        for style in HOOK_STYLES:
            hook = generate_hook(self.analysis, style)
            self.assertTrue(isinstance(hook, str) and len(hook) > 10)
            self.assertLessEqual(len(hook), 220)

    def test_unknown_style_raises(self):
        with self.assertRaises(ValueError):
            generate_hook(self.analysis, "mystery")

    def test_generate_all_returns_every_style_once(self):
        hooks = generate_all_hooks(self.analysis)
        self.assertEqual(len(hooks), len(HOOK_STYLES))
        self.assertEqual({h["style"] for h in hooks}, set(HOOK_STYLES))
        # Sorted best first.
        scores = [h["score"] for h in hooks]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_hooks_mention_the_topic(self):
        topic = self.analysis.topic.lower()
        hooks = generate_all_hooks(self.analysis)
        mentioned = sum(1 for h in hooks if topic in h["text"].lower())
        self.assertGreaterEqual(mentioned, 3)

    def test_number_hook_contains_a_number(self):
        hook = generate_hook(self.analysis, "number")
        self.assertRegex(hook, r"\d")

    def test_question_hook_ends_with_question(self):
        hook = generate_hook(self.analysis, "question")
        self.assertTrue(hook.rstrip().endswith("?"))


class TestScoreHook(unittest.TestCase):
    def test_short_question_scores_high(self):
        self.assertGreaterEqual(
            score_hook("Are you still doing content marketing the hard way?"), 70)

    def test_long_rambling_scores_lower(self):
        short = score_hook("Are you still doing content marketing the hard way?")
        long = score_hook(
            "So I was just thinking the other day about how really very "
            "actually content marketing is basically quite important for "
            "businesses and people who want to do marketing stuff?")
        self.assertGreater(short, long)

    def test_score_is_bounded(self):
        for text in ["x", "Are you winning?" * 30, ""]:
            score = score_hook(text)
            self.assertGreaterEqual(score, 0)
            self.assertLessEqual(score, 100)


if __name__ == "__main__":
    unittest.main()
