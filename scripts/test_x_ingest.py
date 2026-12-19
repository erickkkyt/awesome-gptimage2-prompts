import os
import unittest
import urllib.error
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import ingest_latest_x_gptimage2 as ingest


@patch.dict(os.environ, {"TWITTERAPI_IO_API_KEY": "old"}, clear=True)
@patch("urllib.request.urlopen")
class XReaderTest(unittest.TestCase):
    def test_both_paths_use_the_selected_key(self, get):
        os.environ["BLIPBIRD_API_KEY"] = "new"
        get.return_value.__enter__.return_value.read.return_value = b'{"tweets":[]}'
        reader = ingest.x_reader()
        ingest.request_json("AI & art", "cursor=", reader)
        ingest.request_tweets_by_ids(["12", "34"], reader)
        for call in get.call_args_list:
            req = call.args[0]
            self.assertEqual(urlparse(req.full_url).hostname, "api.blipbird.com")
            self.assertEqual(req.unredirected_hdrs["X-api-key"], "new")
        params = [parse_qs(urlparse(call.args[0].full_url).query) for call in get.call_args_list]
        self.assertEqual(params[0]["cursor"], ["cursor="])
        self.assertEqual(params[1]["tweet_ids"], ["12,34"])

    def test_legacy_gone(self, get):
        get.side_effect = urllib.error.HTTPError(ingest.LEGACY_HOST, 410, "Gone", {}, None)
        with self.assertRaisesRegex(SystemExit, "410"):
            ingest.request_json("news", None, ingest.x_reader())
        self.assertEqual(get.call_args.args[0].unredirected_hdrs["X-api-key"], "old")

    def test_provider_error_is_not_an_empty_batch(self, get):
        get.return_value.__enter__.return_value.read.return_value = b'{"status":"error","tweets":[]}'
        with self.assertRaises(ValueError):
            ingest.request_json("news", None, ingest.x_reader())
