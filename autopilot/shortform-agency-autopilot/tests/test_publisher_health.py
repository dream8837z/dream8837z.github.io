"""H-02: needs_reauth classification, token masking, plan 7.4 duplicate lookup (all network mocked)."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE))

from agency_engine import youtube_publisher as yp  # noqa: E402
from agency_engine.config import AgencyConfig  # noqa: E402

REFRESH = "1//refresh-SECRET-value-abc"
CLIENT_SECRET = "client-SECRET-xyz"
ACCESS = "ya29.ACCESS-token-123"


def _http_error(code: int, body: dict) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", code, "err", {}, io.BytesIO(json.dumps(body).encode()))


class _Resp:
    def __init__(self, data: dict, headers: dict | None = None):
        self._d = json.dumps(data).encode(); self.headers = headers or {}

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestPublisherHealth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.cfg = AgencyConfig()
        self.cfg.output_dir = root / "output"
        q = self.cfg.output_dir / "publish_queue"; q.mkdir(parents=True)
        mp4 = root / "a.mp4"; mp4.write_bytes(b"\x00" * 10)
        items = [{"client_id": "clinic01", "mp4_path": str(mp4), "youtube_title": "t", "youtube_description": "d", "funnel_utm_url": "u"}]
        (q / "20261203_youtube_shorts_queue.json").write_text(json.dumps(items))
        self.env = patch.dict(os.environ, {"YOUTUBE_CLIENT_ID": "cid", "YOUTUBE_CLIENT_SECRET": CLIENT_SECRET,
                                           "YOUTUBE_REFRESH_TOKEN": REFRESH, "RUNNER_TEMP": str(root)})
        self.env.start()
        self.root = root

    def tearDown(self):
        self.env.stop(); self.tmp.cleanup()

    def _run(self, side_effect):
        with patch.object(yp.urllib.request, "urlopen", side_effect=side_effect) as m:
            out = yp.publish_latest_queue(max_uploads=1, config=self.cfg)
        return out, m

    def _no_secrets(self, out):
        blob = json.dumps(out) + (self.root / "token_health.json").read_text()
        blob += (self.cfg.output_dir / "publish_queue" / "last_publish_result.json").read_text()
        for sec in (REFRESH, CLIENT_SECRET, ACCESS):
            self.assertNotIn(sec, blob)

    def test_invalid_grant_400(self):
        out, _ = self._run([_http_error(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})])
        self.assertEqual(out["token_health"]["status"], "needs_reauth")
        self.assertEqual(out["token_health"]["reason"], "invalid_grant")
        health = json.loads((self.root / "token_health.json").read_text())
        self.assertEqual(set(health), {"status", "reason", "ts"})
        self._no_secrets(out)

    def test_insufficient_scope_403(self):
        def se(req, timeout=0):
            if req.full_url.startswith(yp.OAUTH_TOKEN_URL):
                return _Resp({"access_token": ACCESS})
            raise _http_error(403, {"error": {"errors": [{"reason": "insufficientPermissions"}]}})
        out, m = self._run(se)
        self.assertEqual(out["token_health"], dict(out["token_health"], status="needs_reauth", reason="insufficient_scope"))
        self.assertFalse(any("upload" in c.args[0].full_url for c in m.call_args_list))
        self._no_secrets(out)

    def test_lookup_failure_uploads_nothing(self):
        def se(req, timeout=0):
            if req.full_url.startswith(yp.OAUTH_TOKEN_URL):
                return _Resp({"access_token": ACCESS})
            return _Resp({"unexpected": True})
        out, m = self._run(se)
        self.assertEqual(out["mode"], "LOOKUP_FAILED")
        self.assertEqual(out["token_health"]["status"], "unknown")
        self.assertFalse(any("upload" in c.args[0].full_url for c in m.call_args_list))

    def test_same_day_second_run_skips(self):
        day = datetime.now(yp.KST).strftime("%Y%m%d")
        now_iso = datetime.now(yp.KST).isoformat()

        def se(req, timeout=0):
            u = req.full_url
            if u.startswith(yp.OAUTH_TOKEN_URL):
                return _Resp({"access_token": ACCESS})
            if u.startswith(yp.YOUTUBE_CHANNELS_URL):
                return _Resp({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
            if u.startswith(yp.YOUTUBE_PLAYLIST_ITEMS_URL):
                return _Resp({"items": [{"snippet": {"publishedAt": now_iso, "description": f"x\n\nref:{yp.REF_REPO}-{day}-clinic01"}}]})
            raise AssertionError("upload must not be called: " + u)
        out, _ = self._run(se)
        self.assertEqual(out["results"][0]["status"], "SKIPPED_DUPLICATE")
        self.assertEqual(out["token_health"]["status"], "ok")

    def test_mask(self):
        self.assertNotIn("ya29", yp.mask("Authorization: Bearer ya29.abc.def"))
        self.assertEqual(yp.mask("x 1//abcdef y"), "x *** y")


if __name__ == "__main__":
    unittest.main()
