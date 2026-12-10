"""Tests for scoring, the session store, and the CLI (scoring/store/cli)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from repurposer.analyze import analyze_text  # noqa: E402
from repurposer.cli import main  # noqa: E402
from repurposer.platforms import repurpose_all  # noqa: E402
from repurposer.scoring import grade_for, score_output  # noqa: E402
from repurposer.store import (  # noqa: E402
    add_session,
    compute_stats,
    get_session,
    list_sessions,
    load_store,
    new_store,
    save_store,
)

SAMPLE = (
    "Content marketing changed my business completely. "
    "In the last 12 months, 80% of my new clients came from content I published. "
    "First, write one good post every week. "
    "Second, reshape it for every platform where your clients spend time. "
    "Third, consistency beats perfection every single time."
)


class TestScoring(unittest.TestCase):
    def test_grades(self):
        self.assertTrue(grade_for(95).startswith("A"))
        self.assertTrue(grade_for(80).startswith("B"))
        self.assertTrue(grade_for(65).startswith("C"))
        self.assertTrue(grade_for(45).startswith("D"))
        self.assertTrue(grade_for(10).startswith("F"))

    def test_good_linkedin_scores_well(self):
        analysis = analyze_text(SAMPLE)
        output = repurpose_all(analysis)["linkedin"]
        scored = score_output("linkedin", output)
        self.assertGreaterEqual(scored["score"], 60)

    def test_empty_text_scores_zero(self):
        scored = score_output("linkedin", {"text": "", "word_count": 0,
                                           "hashtags": []})
        self.assertLess(scored["score"], 40)
        self.assertTrue(scored["suggestions"])


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "data.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_gives_empty_store(self):
        store = load_store(self.path)
        self.assertEqual(store["sessions"], [])

    def test_save_load_round_trip(self):
        store = new_store()
        add_session(store, source_title="T", topic="Content", word_count=10,
                    platforms=["linkedin"], hook_style="question",
                    scores={"linkedin": 80})
        save_store(self.path, store)
        loaded = load_store(self.path)
        self.assertEqual(len(loaded["sessions"]), 1)
        self.assertEqual(loaded["sessions"][0]["source_title"], "T")

    def test_backup_kept_on_second_save(self):
        store = new_store()
        save_store(self.path, store)
        save_store(self.path, store)
        self.assertTrue(os.path.exists(self.path + ".bak"))

    def test_list_sessions_most_recent_first(self):
        store = new_store()
        first = add_session(store, source_title="First", topic="A",
                            word_count=1, platforms=[], hook_style="question",
                            scores={})
        second = add_session(store, source_title="Second", topic="B",
                             word_count=1, platforms=[], hook_style="question",
                             scores={})
        listed = list_sessions(store, 10)
        self.assertEqual(listed[0]["id"], second["id"])
        self.assertEqual(listed[1]["id"], first["id"])

    def test_get_session(self):
        store = new_store()
        session = add_session(store, source_title="X", topic="A",
                              word_count=1, platforms=[], hook_style="question",
                              scores={})
        self.assertEqual(get_session(store, session["id"])["id"],
                         session["id"])
        self.assertIsNone(get_session(store, "nope"))

    def test_compute_stats(self):
        store = new_store()
        add_session(store, source_title="A", topic="T", word_count=100,
                    platforms=["linkedin", "x_thread"], hook_style="question",
                    scores={"linkedin": 80, "x_thread": 90})
        add_session(store, source_title="B", topic="T", word_count=50,
                    platforms=["linkedin"], hook_style="number",
                    scores={"linkedin": 70})
        stats = compute_stats(store)
        self.assertEqual(stats["total_sessions"], 2)
        self.assertEqual(stats["total_outputs"], 3)
        self.assertEqual(stats["total_source_words"], 150)
        self.assertEqual(stats["average_score_by_platform"]["linkedin"], 75.0)
        self.assertEqual(stats["best_platform"], "x_thread")

    def test_corrupt_store_raises(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        with self.assertRaises(ValueError):
            load_store(self.path)


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "data.json")
        self.source = os.path.join(self.tmp.name, "post.md")
        with open(self.source, "w", encoding="utf-8") as handle:
            handle.write(SAMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_analyze_runs(self):
        self.assertEqual(main(["--data", self.data, "analyze", self.source]), 0)

    def test_analyze_json_runs(self):
        self.assertEqual(
            main(["--data", self.data, "analyze", self.source, "--json"]), 0)

    def test_hooks_runs(self):
        self.assertEqual(main(["--data", self.data, "hooks", self.source]), 0)

    def test_repurpose_saves_session(self):
        rc = main(["--data", self.data, "repurpose", self.source,
                   "--platforms", "linkedin,x_thread"])
        self.assertEqual(rc, 0)
        store = load_store(self.data)
        self.assertEqual(len(store["sessions"]), 1)
        self.assertEqual(
            set(store["sessions"][0]["platforms"]), {"linkedin", "x_thread"})

    def test_repurpose_unknown_platform_fails(self):
        rc = main(["--data", self.data, "repurpose", self.source,
                   "--platforms", "myspace"])
        self.assertEqual(rc, 1)

    def test_history_and_stats_run(self):
        main(["--data", self.data, "repurpose", self.source,
              "--platforms", "linkedin"])
        self.assertEqual(main(["--data", self.data, "history"]), 0)
        self.assertEqual(main(["--data", self.data, "stats"]), 0)

    def test_export_round_trip(self):
        main(["--data", self.data, "repurpose", self.source,
              "--platforms", "linkedin"])
        session_id = load_store(self.data)["sessions"][0]["id"]
        out = os.path.join(self.tmp.name, "out")
        rc = main(["--data", self.data, "export", session_id, "--out", out])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(os.path.join(out, "linkedin.md")))
        self.assertTrue(os.path.exists(os.path.join(out, "report.html")))
        self.assertTrue(os.path.exists(os.path.join(out, "summary.md")))

    def test_export_unknown_session_fails(self):
        self.assertEqual(
            main(["--data", self.data, "export", "deadbeef",
                  "--out", os.path.join(self.tmp.name, "o")]), 1)

    def test_missing_source_fails(self):
        self.assertEqual(
            main(["--data", self.data, "analyze",
                  os.path.join(self.tmp.name, "missing.md")]), 1)

    def test_stdin_source(self):
        import io
        old_stdin = sys.stdin
        sys.stdin = io.StringIO(SAMPLE)
        try:
            rc = main(["--data", self.data, "analyze", "-"])
        finally:
            sys.stdin = old_stdin
        self.assertEqual(rc, 0)

    def test_batch_runs(self):
        folder = os.path.join(self.tmp.name, "sources")
        os.makedirs(folder)
        for name in ("a.md", "b.txt"):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as h:
                h.write(SAMPLE)
        rc = main(["--data", self.data, "batch", folder,
                   "--platforms", "linkedin"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(load_store(self.data)["sessions"]), 2)


if __name__ == "__main__":
    unittest.main()
