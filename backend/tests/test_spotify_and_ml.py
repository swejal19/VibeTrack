import base64
import hashlib
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from tests._test_helpers import install_offline_stubs, make_conn, make_image_bytes

install_offline_stubs()

import pymysql
import requests
from flask_jwt_extended import create_access_token

import app as app_module


class SpotifyAndMlTests(unittest.TestCase):
    def setUp(self):
        self.app = app_module.create_app(
            test_config={
                "FLASK_ENV": "testing",
                "FRONTEND_URL": "https://vibetrackk.vercel.app",
                "SPOTIFY_CLIENT_ID": "cid",
                "SPOTIFY_CLIENT_SECRET": "csecret",
                "SPOTIFY_REDIRECT_URI": "https://vibetrack-backend.onrender.com/api/callback/spotify",
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            self.token = create_access_token(identity="5")
        self.auth_headers = {"Authorization": f"Bearer {self.token}"}

    def test_spotify_init_and_callback(self):
        cur = MagicMock()
        with patch.object(pymysql, "connect", return_value=make_conn(cur)):
            r = self.client.post("/api/spotify/init", headers=self.auth_headers)
        self.assertEqual(r.status_code, 200)
        auth_url = r.get_json()["auth_url"]
        self.assertNotIn(self.token, auth_url)
        raw_state = parse_qs(urlparse(auth_url).query)["state"][0]
        stored_hash = cur.execute.call_args_list[1][0][1][0]
        self.assertEqual(stored_hash, hashlib.sha256(raw_state.encode("utf-8")).hexdigest())

        # Cancel callback
        with patch.object(pymysql, "connect", return_value=make_conn(MagicMock())):
            r_cancel = self.client.get(f"/api/callback/spotify?error=access_denied&state={raw_state}")
        self.assertEqual(r_cancel.status_code, 302)
        self.assertTrue(r_cancel.headers["Location"].endswith("/profile?spotify=cancelled"))

        # Valid callback
        cur_ok = MagicMock()
        cur_ok.fetchone.return_value = (5, datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=5))
        tok_resp = MagicMock(status_code=200)
        tok_resp.json.return_value = {"access_token": "a", "refresh_token": "r", "expires_in": 3600}
        with patch.object(pymysql, "connect", side_effect=[make_conn(cur_ok), make_conn(MagicMock())]), \
             patch("routes.spotify_oauth.requests.post", return_value=tok_resp):
            r_ok = self.client.get(f"/api/callback/spotify?code=xyz&state={raw_state}")
        self.assertEqual(r_ok.status_code, 302)
        self.assertTrue(r_ok.headers["Location"].endswith("/profile?spotify=connected"))

    def test_recommendations_tamil_retry_and_timeout(self):
        future_ts = int(time.time()) + 3600
        cur = MagicMock()
        cur.fetchone.return_value = ("acc", "ref", future_ts)
        r429 = MagicMock(status_code=429, headers={"Retry-After": "0.1"})
        r200 = MagicMock(status_code=200)
        r200.json.return_value = {"tracks": {"items": []}}

        with patch.object(pymysql, "connect", return_value=make_conn(cur)), \
             patch("routes.spotify_oauth.requests.request", side_effect=[r429, r200]) as mr, \
             patch("routes.spotify_oauth.time.sleep"):
            res = self.client.get("/api/recommendations?emotion=happy&language=tamil", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(mr.call_count, 2)
        self.assertIn("tamil kollywood", mr.call_args.kwargs["params"]["q"])

        cur_to = MagicMock()
        cur_to.fetchone.return_value = ("acc", "ref", future_ts)
        with patch.object(pymysql, "connect", return_value=make_conn(cur_to)), \
             patch("routes.spotify_oauth.requests.request", side_effect=requests.Timeout("slow")):
            res_to = self.client.get("/api/recommendations?emotion=happy", headers=self.auth_headers)
        self.assertEqual(res_to.status_code, 504)

    def test_mood_history_pagination_and_detect_emotion_validation(self):
        cur = MagicMock()
        cur.fetchall.return_value = []
        with patch.object(pymysql, "connect", return_value=make_conn(cur)):
            res = self.client.get("/api/mood/history?limit=250&offset=0", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(cur.execute.call_args[0][1], (5, 100, 0))

        # Invalid image rejected BEFORE invoking predict_emotion
        predict_mock = sys.modules["ml.emotion_model"].predict_emotion
        predict_mock.reset_mock()
        self.assertEqual(
            self.client.post("/api/detect-emotion", json={"image": "data:image/svg+xml;base64,PHN2Zz4="}, headers=self.auth_headers).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/detect-emotion", json={"image": base64.b64encode(b"plain").decode()}, headers=self.auth_headers).status_code,
            400,
        )
        self.assertFalse(predict_mock.called)

        # Valid JPEG calls predict_emotion with exact unmodified bytes
        raw = make_image_bytes("JPEG", size=(48, 48))
        b64 = base64.b64encode(raw).decode()
        conn_em = make_conn(MagicMock())
        with patch.object(pymysql, "connect", return_value=conn_em):
            r_ok = self.client.post("/api/detect-emotion", json={"image": f"data:image/jpeg;base64,{b64}"}, headers=self.auth_headers)
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.get_json(), {"status": "success", "emotion": "happy"})
        self.assertEqual(predict_mock.call_args[0][0], raw)
        self.assertTrue(conn_em.commit.called)


if __name__ == "__main__":
    unittest.main()
