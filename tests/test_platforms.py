"""Tests for the platform formatters (repurposer/platforms.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from repurposer.analyze import analyze_text  # noqa: E402
from repurposer.platforms import (  # noqa: E402
    PLATFORMS,
    hashtags_for,
    repurpose,
    repurpose_all,
    x_thread,
)
from repurposer.scoring import score_output  # noqa: E402

SAMPLE = (
    "Content marketing changed my business completely. "
    "In the last 12 months, 80% of my new clients came from content I published. "
    '"The best marketing doesn\'t feel like marketing," one client told me. '
    "First, write one good post every week. "
    "Second, reshape it for every platform where your clients spend time. "
    "Third, consistency beats perfection every single time. "
    "Download my free checklist to start today."
)


class TestPlatforms(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_text(SAMPLE)

    def test_linkedin_word_budget_and_hashtags(self):
        out = repurpose(self.analysis, "linkedin")
        self.assertLessEqual(out["word_count"], 260)
        self.assertTrue(1 <= len(out["hashtags"]) <= 5)
        self.assertIn("?", out["text"])  # ends with a question

    def test_x_thread_tweets_within_limit(self):
        out = x_thread(self.analysis)
        self.assertGreaterEqual(out["tweet_count"], 3)
        for tweet in out["tweets"]:
            self.assertLessEqual(len(tweet), 280)
        self.assertTrue(out["tweets"][0].startswith("1/"))

    def test_instagram_hashtags_capped(self):
        out = repurpose(self.analysis, "instagram")
        self.assertLessEqual(len(out["hashtags"]), 10)
        self.assertTrue(all(t.startswith("#") for t in out["hashtags"]))

    def test_newsletter_has_subject_lines(self):
        out = repurpose(self.analysis, "newsletter")
        self.assertEqual(len(out["subject_lines"]), 3)
        self.assertTrue(all(out["subject_lines"]))

    def test_video_script_has_beats(self):
        out = repurpose(self.analysis, "video_script")
        self.assertEqual(len(out["beats"]), 3)
        self.assertGreater(out["estimated_seconds"], 60)
        self.assertEqual(len(out["titles"]), 3)

    def test_short_video_30_and_60(self):
        for seconds in (30, 60):
            out = repurpose(self.analysis, "short_video", seconds=seconds)
            self.assertEqual(out["seconds"], seconds)
            self.assertTrue(out["beats"])
        with self.assertRaises(ValueError):
            repurpose(self.analysis, "short_video", seconds=45)

    def test_unknown_platform_raises(self):
        with self.assertRaises(ValueError):
            repurpose(self.analysis, "myspace")

    def test_repurpose_all_covers_every_platform(self):
        outputs = repurpose_all(self.analysis)
        self.assertEqual(set(outputs), set(PLATFORMS))
        for platform, output in outputs.items():
            self.assertTrue(output["text"].strip())

    def test_hashtags_are_clean(self):
        tags = hashtags_for(self.analysis, 5)
        for tag in tags:
            self.assertRegex(tag, r"^#[A-Za-z0-9]+$")

    def test_every_output_scores_above_zero(self):
        outputs = repurpose_all(self.analysis)
        for platform, output in outputs.items():
            scored = score_output(platform, output)
            self.assertGreaterEqual(scored["score"], 0)
            self.assertLessEqual(scored["score"], 100)
            self.assertTrue(scored["grade"])


if __name__ == "__main__":
    unittest.main()
