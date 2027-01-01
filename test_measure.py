"""Tests for Module 8. They use a pretend AI, so they need no key."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import llm
import measure

JOB = "2026-12-31T22:05:00 Report job moved from 02:00 to 23:38"
POOL = "2026-12-31T23:40:12 ERROR database connection pool full"
DEPLOY = "2026-12-31T23:48:00 Deployed checkout-service v2.4.1"


class MeasureTests(unittest.TestCase):
    def test_right_wrong_and_failed_runs_are_all_reported(self):
        good = {"causes": [
            {"text": "The moved report job filled the database", "blamed_event": JOB, "evidence_for": [JOB, POOL, "a line the AI made up"]},
            {"text": "The release broke it", "blamed_event": DEPLOY, "evidence_for": [DEPLOY]},
        ]}
        wrong = {"causes": [{"text": "Aliens"}]}
        answers = [good, wrong, wrong, llm.AIError("busy | now"), wrong]
        with tempfile.TemporaryDirectory() as folder, patch("builtins.print"), \
                patch("app.SAVED_IDEAS", Path(folder) / "saved.json"), patch("measure.RESULTS", Path(folder) / "RESULTS.md"), \
                patch("app.search_web", return_value={"query": "", "links": [], "message": ""}), \
                patch("app.challenge", return_value={"challenges": []}), \
                patch("app.ask_chatbot", return_value="Line one\nLine two"), \
                patch("app.suggest", side_effect=answers):
            measure.main()
            text = measure.RESULTS.read_text(encoding="utf-8")
        self.assertIn("**Finished:** 4 of 5", text)
        self.assertIn("expected answer:** 2 of 4", text)  # Incident 1, and "we can't tell" for incident 3.
        self.assertIn("really in the clues:** 3 of 4", text)
        self.assertIn("Not finished: busy / now", text)

    def test_every_sample_has_an_expected_answer(self):
        self.assertEqual({incident["id"] for incident in app.load_incidents()}, set(measure.EXPECTED))


if __name__ == "__main__":
    unittest.main()
