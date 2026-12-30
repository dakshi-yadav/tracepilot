"""Tests for Module 2. Run them with: python -m unittest"""

import json
import unittest
from pathlib import Path

from secrets_filter import hide_secrets
from timeline import build_timeline


class TimelineTests(unittest.TestCase):
    def test_release_in_incident1_comes_after_the_first_error(self):
        incident = json.loads(Path("incidents/incident1.json").read_text(encoding="utf-8"))
        clues = {name: "\n".join(incident[name]) for name in ("alerts", "logs", "changes")}
        result = build_timeline(clues)
        self.assertEqual(result["start_id"], "logs-7")
        notes = {e["text"]: e["note"] for e in result["events"] if e["type"] == "change"}
        self.assertEqual(notes["Deployed checkout-service v2.4.1"], "7 min 48 s after the trouble started")
        self.assertIn("before", notes["Report job moved from 02:00 to 23:38"])

    def test_events_after_midnight_come_last(self):
        result = build_timeline({"logs": "2027-01-01T00:05:00 ERROR b\n2026-12-31T23:50:00 INFO a"})
        self.assertEqual([e["text"] for e in result["events"]], ["INFO a", "ERROR b"])

    def test_missing_and_impossible_times_are_kept_apart(self):
        result = build_timeline({"logs": "no time here\n23:40 ERROR only a clock\n2026-13-45T10:00:00 ERROR bad date"})
        self.assertEqual(result["events"], [])
        self.assertEqual([e["line"] for e in result["untimed"]], [1, 2, 3])

    def test_blank_lines_do_not_change_line_numbers(self):
        result = build_timeline({"logs": "\n\n2026-12-31T23:40:00 ERROR x"})
        self.assertEqual(result["events"][0]["line"], 3)

    def test_time_zones_are_compared_correctly(self):
        # 05:10 in India is 23:40 in UTC on the day before.
        result = build_timeline({"logs": "2026-12-31T23:41:00Z INFO b\n2027-01-01T05:10:00+05:30 INFO a"})
        self.assertEqual([e["text"] for e in result["events"]], ["INFO a", "INFO b"])

    def test_the_level_decides_what_is_an_error(self):
        result = build_timeline({"logs": "2026-12-31T23:40:00 INFO finished with 0 ERROR lines"})
        self.assertEqual(result["events"][0]["type"], "normal")
        self.assertIsNone(result["start_id"])

    def test_the_engineer_can_choose_the_start(self):
        clues = {"logs": "2026-12-31T23:30:00 WARN slow\n2026-12-31T23:40:00 ERROR x"}
        self.assertEqual(build_timeline(clues, "logs-1")["start_id"], "logs-1")
        self.assertEqual(build_timeline(clues, "logs-99")["start_id"], "logs-2")


class SecretTests(unittest.TestCase):
    def test_common_secrets_are_hidden(self):
        lines = {
            "login password=hunter22 ok": "hunter22",
            '{"api_key": "abc 123"}': "abc 123",
            "DB_PASSWORD: s3cret!": "s3cret!",
            "Authorization: Bearer abcdef123456": "abcdef123456",
            "db at postgres://admin:pa55@db.local/x": "pa55",
            "mail to sam@example.com failed": "sam@example.com",
            "key tvly-abcdefgh1234 used": "tvly-abcdefgh1234",
        }
        for line, secret in lines.items():
            self.assertNotIn(secret, hide_secrets(line))

    def test_normal_lines_stay_the_same(self):
        line = "2026-12-31T23:40:12 ERROR database connection pool full order=1044"
        self.assertEqual(hide_secrets(line), line)


if __name__ == "__main__":
    unittest.main()
