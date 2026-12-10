"""Tests for the analysis engine (repurposer/analyze.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from repurposer.analyze import (  # noqa: E402
    analyze_text,
    extract_cta_candidates,
    extract_key_points,
    extract_quotes,
    extract_stats,
    extract_topics,
    flesch_reading_ease,
    split_sentences,
)

SAMPLE = (
    "Content marketing changed my business completely. "
    "In the last 12 months, 80% of my new clients came from content I published. "
    '"The best marketing doesn\'t feel like marketing," one client told me. '
    "First, write one good post every week. "
    "Second, reshape it for every platform where your clients spend time. "
    "Download my free checklist to start today."
)


class TestSplitSentences(unittest.TestCase):
    def test_splits_on_periods(self):
        self.assertEqual(len(split_sentences("One. Two. Three.")), 3)

    def test_empty_text(self):
        self.assertEqual(split_sentences(""), [])
        self.assertEqual(split_sentences("   "), [])


class TestAnalyzeText(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_text(SAMPLE)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            analyze_text("")
        with self.assertRaises(ValueError):
            analyze_text("   ")

    def test_word_and_sentence_counts(self):
        self.assertGreater(self.analysis.word_count, 40)
        self.assertEqual(self.analysis.sentence_count, 6)

    def test_topic_is_meaningful(self):
        self.assertTrue(self.analysis.topic)
        self.assertNotIn(self.analysis.topic.lower(),
                         {"the", "and", "you", "this"})

    def test_key_points_are_source_sentences(self):
        self.assertTrue(1 <= len(self.analysis.key_points) <= 5)
        for point in self.analysis.key_points:
            self.assertIn(point, self.analysis.sentences)

    def test_stats_found(self):
        self.assertTrue(any(s.value.startswith("80") for s in self.analysis.stats))

    def test_quotes_found(self):
        self.assertTrue(any("marketing" in q.lower()
                             for q in self.analysis.quotes))

    def test_readability_in_range(self):
        self.assertGreaterEqual(self.analysis.flesch_ease, 0)
        self.assertLessEqual(self.analysis.flesch_ease, 100)
        self.assertTrue(self.analysis.reading_level)

    def test_as_dict_round_trips(self):
        data = self.analysis.as_dict()
        self.assertEqual(data["word_count"], self.analysis.word_count)
        self.assertEqual(data["topic"], self.analysis.topic)


class TestExtractors(unittest.TestCase):
    def test_topics_exclude_stopwords(self):
        topics, _bigrams = extract_topics(
            "the and you content marketing content marketing business")
        words = [w for w, _ in topics]
        self.assertIn("content", words)
        self.assertNotIn("the", words)

    def test_key_points_dedupe(self):
        sentences = ["Write one good post every week."] * 3 + [
            "Reshape it for every platform."]
        points = extract_key_points(sentences, {"post", "platform"})
        self.assertEqual(len(set(points)), len(points))

    def test_extract_stats_skips_bare_small_numbers(self):
        stats = extract_stats(["I have 1 idea and 2 plans for 2026."])
        values = [s.value for s in stats]
        self.assertIn("2026", values)
        self.assertNotIn("1", values)

    def test_cta_candidates(self):
        ctas = extract_cta_candidates(
            ["Download the free checklist today and start now."])
        self.assertEqual(len(ctas), 1)
        self.assertTrue(ctas[0].lower().startswith("download"))

    def test_flesch_easy_text_scores_high(self):
        easy = ["The cat sat on the mat. It was a hot day."]
        hard = ("Notwithstanding the aforementioned methodological "
                "considerations, the implementation facilitates "
                "comprehensive utilization of paradigmatic frameworks.")
        self.assertGreater(flesch_reading_ease(" ".join(easy), easy), 70)


if __name__ == "__main__":
    unittest.main()
