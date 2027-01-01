"""Tests for Modules 4 and 5. They use a pretend AI, so they need no key."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import openai

import app
import checker
import llm
from timeline import build_timeline

INCIDENT = json.loads(Path("incidents/incident1.json").read_text(encoding="utf-8"))
CLUES = {name: "\n".join(INCIDENT[name]) for name in ("alerts", "logs", "changes")}
POOL = "2026-12-31T23:40:12 ERROR database connection pool full"
POOL_AGAIN = "2026-12-31T23:42:27 ERROR database connection pool full"
JOB = "2026-12-31T23:38:30 INFO report job started workers=40"
JOB_MOVED = "2026-12-31T22:05:00 Report job moved from 02:00 to 23:38"
DEPLOY = "2026-12-31T23:48:00 Deployed checkout-service v2.4.1"
ALERT = INCIDENT["alerts"][0]


def diagnose(cause, objection=None, start_id=None, links=()):
    """Run Proof Check on one cause and return the checked cause."""
    objections = {"challenges": [{"cause_number": 1, **objection}]} if objection else {}
    report = checker.build_report({"causes": [{"text": "A cause", **cause}]}, objections, build_timeline(CLUES, start_id), list(links))
    return report["causes"][0]


class LabelTests(unittest.TestCase):
    def test_strong_needs_clues_from_two_sources(self):
        self.assertEqual(diagnose({"blamed_event": JOB_MOVED, "evidence_for": [JOB_MOVED, JOB, POOL]})["label"], checker.STRONG)
        self.assertEqual(diagnose({"evidence_for": [JOB, POOL]})["label"], checker.PARTIAL)

    def test_an_alert_does_not_support_any_one_cause(self):
        self.assertEqual(diagnose({"evidence_for": [ALERT]})["label"], checker.UNKNOWN)
        self.assertEqual(diagnose({"evidence_for": [ALERT, POOL]})["label"], checker.WEAK)

    def test_routine_events_alone_are_weak(self):
        routine = ["2026-12-31T23:35:02 INFO user login ok", "2026-12-31T23:36:14 INFO cart updated"]
        self.assertEqual(diagnose({"evidence_for": routine})["label"], checker.WEAK)

    def test_evidence_against_lowers_strong_to_partial(self):
        objection = {"evidence_against": [{"quote": DEPLOY, "reason": "because"}]}
        self.assertEqual(diagnose({"evidence_for": [JOB_MOVED, POOL]}, objection)["label"], checker.PARTIAL)

    def test_the_same_error_twice_is_one_clue(self):
        self.assertEqual(diagnose({"evidence_for": [POOL, POOL_AGAIN]})["label"], checker.WEAK)

    def test_made_up_quotes_count_for_nothing(self):
        cause = diagnose({"evidence_for": ["2026-12-31T23:40:12 ERROR payment provider is down", "ERROR"]})
        self.assertEqual(cause["label"], checker.UNKNOWN)
        self.assertFalse(any(item["verified"] for item in cause["evidence_for"]))

    def test_the_release_is_ruled_out_by_time(self):
        cause = {"blamed_event": DEPLOY, "evidence_for": [DEPLOY, POOL]}
        self.assertEqual(diagnose(cause)["label"], checker.RULED_OUT)
        # If the engineer says the trouble began later, the release is a suspect again.
        self.assertEqual(diagnose(cause, start_id="logs-15")["label"], checker.STRONG)

    def test_a_late_symptom_does_not_rule_out_a_cause(self):
        late_error = "2026-12-31T23:46:33 ERROR payment timed out waiting for database order=1044"
        self.assertEqual(diagnose({"blamed_event": late_error, "evidence_for": [late_error]})["label"], checker.WEAK)

    def test_web_pages_change_the_order_but_not_the_label(self):
        suggestion = {"causes": [{"text": "A"}, {"text": "B", "web_pages": [1, 99]}]}
        report = checker.build_report(suggestion, {}, build_timeline(CLUES), [{"title": "Page"}])
        self.assertEqual([(c["text"], c["label"]) for c in report["causes"]], [("B", checker.UNKNOWN), ("A", checker.UNKNOWN)])
        self.assertIn("can't tell yet", report["verdict"])

    def test_risky_checks_are_hidden(self):
        self.assertIn("hidden", diagnose({"next_check": "Look at the logs. Restart the database."})["next_check"])
        self.assertEqual(diagnose({"next_check": "Look for a recent restart."})["next_check"], "Look for a recent restart.")

    def test_facts_are_the_engineers_own_lines(self):
        report = checker.build_report({"facts": ["ERROR made up by the AI", "report job started workers=40"]}, {}, build_timeline(CLUES), [])
        self.assertEqual([fact["quote"] for fact in report["facts"]], [JOB, POOL])

    def test_strange_ai_answers_do_not_crash(self):
        for odd in ({}, {"causes": "x", "facts": 3}, {"causes": [None, 4, {"text": 5}, {"text": "ok", "evidence_for": [None, {}], "missing": "x", "web_pages": [True, "1"]}]}):
            checker.build_report(odd, {"challenges": [None, {"cause_number": []}, {"cause_number": 1, "evidence_against": ["x"]}]}, build_timeline(CLUES), [])


class AITests(unittest.TestCase):
    def setUp(self):
        llm._last_good["model"] = ""
        settings = {"LLM_BASE_URL": "https://example.test/v1", "LLM_API_KEY": "test", "LLM_MODEL": "test"}
        for patcher in (patch.dict(os.environ, settings), patch("builtins.print")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.create = patch("llm.OpenAI").start().return_value.chat.completions.create
        self.addCleanup(patch.stopall)

    @staticmethod
    def reply(text):
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])

    @staticmethod
    def http_error(kind, status):
        return kind("private detail", response=httpx.Response(status, request=httpx.Request("POST", "https://example.test")), body=None)

    def test_json_is_found_inside_other_text(self):
        self.create.return_value = self.reply('<think>{hmm}</think>Here:\n```json\n{"causes": []}\n```')
        self.assertEqual(llm.suggest(CLUES, []), {"causes": []})

    def test_bad_json_is_tried_twice_then_reported(self):
        self.create.return_value = self.reply("I think the database broke")
        with self.assertRaisesRegex(llm.AIError, "couldn't be read"):
            llm.suggest(CLUES, [])
        self.assertEqual(self.create.call_count, 2)

    def test_models_without_json_mode_still_work(self):
        self.create.side_effect = [self.http_error(openai.BadRequestError, 400), self.reply('{"causes": []}')]
        self.assertEqual(llm.suggest(CLUES, []), {"causes": []})

    def test_the_next_model_is_used_if_one_fails(self):
        self.create.side_effect = [self.http_error(openai.RateLimitError, 429), self.reply("not JSON"), self.reply('{"causes": []}')]
        with patch.dict(os.environ, {"LLM_MODEL": "one, two, three"}):
            self.assertEqual(llm.suggest(CLUES, []), {"causes": []})
        self.assertEqual([call.kwargs["model"] for call in self.create.call_args_list], ["one", "two", "three"])

    def test_a_slow_model_is_left_behind_and_the_good_one_goes_first_next_time(self):
        def answer(**request):
            if request["model"] == "slow":
                time.sleep(0.5)
            return self.reply('{"causes": []}')
        self.create.side_effect = answer
        with patch.dict(os.environ, {"LLM_MODEL": "slow,quick"}), patch("llm.TIMEOUT_SECONDS", 0.1):
            started = time.monotonic()
            llm.suggest(CLUES, [])
            self.assertLess(time.monotonic() - started, 0.4)
            llm.suggest(CLUES, [])
        self.assertEqual([call.kwargs["model"] for call in self.create.call_args_list], ["slow", "quick", "quick"])

    def test_the_chatbot_gets_the_clues_but_not_our_rules(self):
        self.create.return_value = self.reply("<think>hmm</think> It was the release.")
        self.assertEqual(llm.ask_chatbot(CLUES), "It was the release.")
        request = self.create.call_args.kwargs
        self.assertNotIn("response_format", request)
        self.assertEqual(len(request["messages"]), 1)
        self.assertIn(POOL, request["messages"][0]["content"])
        self.assertNotIn("Never invent a quote", request["messages"][0]["content"])

    def test_a_wrong_key_stops_at_once(self):
        self.create.side_effect = self.http_error(openai.AuthenticationError, 401)
        with patch.dict(os.environ, {"LLM_MODEL": "one,two"}), self.assertRaises(llm.AIError):
            llm.suggest(CLUES, [])
        self.assertEqual(self.create.call_count, 1)

    def test_errors_become_clear_messages(self):
        for error, words in (
            (self.http_error(openai.AuthenticationError, 401), "didn't accept the key"),
            (self.http_error(openai.NotFoundError, 404), "model wasn't found"),
            (self.http_error(openai.RateLimitError, 429), "limit"),
            (openai.APITimeoutError(httpx.Request("POST", "https://example.test")), "too long"),
        ):
            self.create.side_effect = error
            with self.assertRaisesRegex(llm.AIError, words) as caught:
                llm.suggest(CLUES, [])
            self.assertNotIn("private detail", str(caught.exception))


class ChatbotTests(unittest.TestCase):
    def test_the_answer_is_saved_secrets_are_hidden_and_failures_are_clear(self):
        answer = "The release broke it. I saw: ERROR database connection pool full"
        clues = {**CLUES, "logs": CLUES["logs"] + "\n2026-12-31T23:55:00 INFO password=hunter2hunter2"}
        with tempfile.TemporaryDirectory() as folder, \
                patch("app.SAVED_IDEAS", Path(folder) / "saved.json"), \
                patch("app.ask_chatbot", return_value=answer) as ask:
            client = app.app.test_client()
            first = client.post("/chatbot", json=clues).get_json()
            self.assertEqual((first["text"], first["copied_lines"], first["saved_at"]), (answer, 1, ""))
            self.assertNotIn("hunter2", str(ask.call_args))
            self.assertTrue(client.post("/chatbot", json=clues).get_json()["saved_at"])
            self.assertEqual(ask.call_count, 1)
            ask.side_effect = llm.AIError("busy")
            failed = client.post("/chatbot", json={**clues, "ask_again": True})
            self.assertEqual((failed.status_code, failed.get_json()), (502, {"error": "busy"}))
            self.assertEqual(client.post("/chatbot", json={"logs": ""}).status_code, 400)


class SavedReportTests(unittest.TestCase):
    def test_a_saved_report_is_reused_until_asked_again(self):
        idea = {"causes": [{"text": "The pool is full", "evidence_for": [POOL]}]}
        with tempfile.TemporaryDirectory() as folder, \
                patch("app.SAVED_IDEAS", Path(folder) / "saved.json"), \
                patch("app.search_web", return_value={"query": "", "links": [], "message": ""}), \
                patch("app.challenge", return_value={"challenges": []}), \
                patch("app.suggest", return_value=idea) as suggest:
            client = app.app.test_client()
            first = client.post("/analyze", json=CLUES).get_json()
            second = client.post("/analyze", json=CLUES).get_json()
            self.assertEqual((first["saved_at"], suggest.call_count), ("", 1))
            self.assertTrue(second["saved_at"])
            self.assertEqual(first["causes"], second["causes"])

            # If the AI fails, nothing is made up and the saved report is kept.
            suggest.side_effect = llm.AIError("busy")
            failed = client.post("/analyze", json={**CLUES, "ask_again": True}).get_json()
            self.assertEqual(failed["ai_message"], "busy")
            self.assertNotIn("causes", failed)
            self.assertTrue(client.post("/analyze", json=CLUES).get_json()["saved_at"])

    def test_a_damaged_or_locked_save_file_does_not_stop_a_report(self):
        with tempfile.TemporaryDirectory() as folder, patch("builtins.print"), patch("app.SAVED_IDEAS", Path(folder) / "saved.json"):
            for damaged in ('{"half": ', "[]"):
                app.SAVED_IDEAS.write_text(damaged, encoding="utf-8")
                self.assertEqual(app.read_saved_ideas(), {})
            app.save_ideas("one", {"text": "kept"})
            with patch("pathlib.Path.replace", side_effect=PermissionError):
                app.save_ideas("two", {"text": "not saved"})
            self.assertEqual(list(app.read_saved_ideas()), ["one"])

    def test_every_sample_can_be_read(self):
        for incident in app.load_incidents():
            clues = {name: "\n".join(incident[name]) for name in ("alerts", "logs", "changes")}
            self.assertEqual(build_timeline(clues)["untimed"], [])


if __name__ == "__main__":
    unittest.main()
