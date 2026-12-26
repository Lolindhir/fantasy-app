import io
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from nfl_source_data_lib import common as common_mod


class NflSourceCommonTests(unittest.TestCase):
    def test_load_json_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bom.json"
            path.write_bytes(b'\xef\xbb\xbf{"a": 1}\n')
            self.assertEqual({"a": 1}, common_mod.load_json(path))

    def test_load_json_still_accepts_plain_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plain.json"
            path.write_text('{"a": 1}\n', encoding="utf-8")
            self.assertEqual({"a": 1}, common_mod.load_json(path))


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def _http_error(code):
    return urllib.error.HTTPError("https://example.invalid/x", code, "err", {}, None)


class DownloadRetryTests(unittest.TestCase):
    def _run(self, outcomes):
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request)
            outcome = outcomes[len(calls) - 1]
            if isinstance(outcome, BaseException):
                raise outcome
            return _Response(outcome)

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(common_mod.urllib.request, "urlopen", fake_urlopen), \
                mock.patch.object(common_mod.time, "sleep") as sleep:
            target = Path(tmp) / "out.bin"
            try:
                common_mod.download("https://example.invalid/x", target)
                content = target.read_bytes()
            except Exception as error:  # noqa: BLE001
                return calls, sleep, error, None
            return calls, sleep, None, content

    def test_503_is_retried_and_then_succeeds(self):
        calls, sleep, error, content = self._run([_http_error(503), _http_error(503), b"ok"])
        self.assertIsNone(error)
        self.assertEqual(b"ok", content)
        self.assertEqual(3, len(calls))
        self.assertEqual(2, sleep.call_count)

    def test_persistent_503_fails_after_three_retries(self):
        calls, sleep, error, _ = self._run([_http_error(503)] * 4)
        self.assertIsInstance(error, urllib.error.HTTPError)
        self.assertEqual(4, len(calls))
        self.assertEqual(3, sleep.call_count)

    def test_404_fails_immediately_without_retry(self):
        calls, sleep, error, _ = self._run([_http_error(404)])
        self.assertIsInstance(error, urllib.error.HTTPError)
        self.assertEqual(1, len(calls))
        self.assertEqual(0, sleep.call_count)

    def test_timeout_is_retried(self):
        calls, _, error, content = self._run([TimeoutError("t"), b"ok"])
        self.assertIsNone(error)
        self.assertEqual(2, len(calls))


if __name__ == "__main__":
    unittest.main()
