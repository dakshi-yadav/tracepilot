"""Tests for Module 3. They use a pretend Tavily, so they need no key and use no credits."""

import os
import unittest
from unittest.mock import patch

import tavily

import search

EVENT = {"text": "ERROR database connection pool full order=1044"}


class SearchTests(unittest.TestCase):
    def setUp(self):
        search._cache.clear()
        for patcher in (patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}), patch("builtins.print")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_query_keeps_only_useful_words(self):
        self.assertEqual(search.make_query(EVENT), "database connection pool full")
        self.assertEqual(search.make_query({"text": "ERROR login password=[hidden] for [hidden email]"}), "login for")

    def test_no_key_means_no_search(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "your_key_here"}), patch("search.TavilyClient") as client:
            result = search.search_web(EVENT)
        client.assert_not_called()
        self.assertIn("Web search is off", result["message"])

    @patch("search.TavilyClient")
    def test_good_links_are_kept_and_repeats_use_the_cache(self, client):
        client.return_value.search.return_value = {"results": [
            {"title": "Pool full", "url": "https://github.com/a/b/issues/7", "content": "x"},
            {"title": "Bad", "url": "javascript:alert(1)", "content": "x"},
        ]}
        first, second = search.search_web(EVENT), search.search_web(EVENT)
        self.assertEqual([link["kind"] for link in first["links"]], ["Reported issue"])
        self.assertEqual(first, second)
        self.assertEqual(client.return_value.search.call_count, 1)

    @patch("search.TavilyClient")
    def test_failures_give_a_message_and_are_tried_again(self, client):
        for error, words in (
            (ConnectionError("down"), "couldn't be reached"),
            (tavily.InvalidAPIKeyError("bad"), "didn't accept the key"),
            (tavily.UsageLimitExceededError("limit"), "usage limit"),
        ):
            client.return_value.search.side_effect = error
            result = search.search_web(EVENT)
            self.assertEqual(result["links"], [])
            self.assertIn(words, result["message"])
        self.assertEqual(client.return_value.search.call_count, 3)


if __name__ == "__main__":
    unittest.main()
