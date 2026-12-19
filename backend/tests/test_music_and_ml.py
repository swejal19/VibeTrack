import base64
import sys
import unittest
from unittest.mock import MagicMock, patch

from tests._test_helpers import install_offline_stubs, make_conn, make_image_bytes

install_offline_stubs()

import pymysql
import requests
from flask_jwt_extended import create_access_token

import app as app_module
from services.itunes_service import (
    ItunesSearchError,
    ItunesTimeoutError,
    build_itunes_query,
    clear_cache,
    search_itunes_tracks,
)

SAMPLE_ITUNES_PAYLOAD = {
    "resultCount": 4,
    "results": [
        {
            "wrapperType": "track",
            "kind": "song",
            "trackId": 1440857781,
            "trackName": "Sunshine Pop",
            "artistName": "Artist One",
            "collectionName": "Summer Album",
            "artworkUrl100": "https://is1-ssl.mzstatic.com/image/thumb/Music/v4/aa/100x100bb.jpg",
            "previewUrl": "https://audio-ssl.itunes.apple.com/itunes-assets/preview1.m4a",
            "trackViewUrl": "https://music.apple.com/us/album/sunshine-pop/1440857781",
        },
        {
            "wrapperType": "track",
            "kind": "song",
            "trackId": 1440857781,
            "trackName": "Sunshine Pop Duplicate",
            "artistName": "Artist One",
        },
        {
            "wrapperType": "track",
            "kind": "song",
            "trackId": 999888777,
            "trackName": "Minimal Track",
            "artistName": "Artist Two",
            "trackViewUrl": "https://music.apple.com/us/album/minimal/999888777",
        },
        {
            "wrapperType": "collection",
            "collectionId": 123,
            "collectionName": "Album Only",
        },
    ],
}


class MusicAndMlTests(unittest.TestCase):
    def setUp(self):
        clear_cache()
        self.app = app_module.create_app(
            test_config={
                "FLASK_ENV": "testing",
                "FRONTEND_URL": "https://vibetrackk.vercel.app",
                "ITUNES_COUNTRY": "US",
                "ITUNES_SEARCH_LIMIT": 18,
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            self.token = create_access_token(identity="5")
        self.auth_headers = {"Authorization": f"Bearer {self.token}"}

    def test_build_itunes_query_regions_and_overrides(self):
        term_hi, c_hi = build_itunes_query("happy", "hindi")
        self.assertIn("bollywood", term_hi)
        self.assertEqual(c_hi, "IN")

        term_tm, c_tm = build_itunes_query("sad", "tamil")
        self.assertIn("tamil", term_tm)
        self.assertEqual(c_tm, "IN")

        term_kr, c_kr = build_itunes_query("sad", "korean")
        self.assertIn("kpop", term_kr)
        self.assertEqual(c_kr, "US")

        _term_all, c_all = build_itunes_query("neutral", "all", default_country="US")
        self.assertEqual(c_all, "US")

    def test_search_itunes_normalizes_upscales_deduplicates_and_caches(self):
        resp = MagicMock(status_code=200)
        resp.json.return_value = SAMPLE_ITUNES_PAYLOAD

        with patch("services.itunes_service.requests.get", return_value=resp) as mg:
            t1 = search_itunes_tracks("happy", "english", limit=18)
            t2 = search_itunes_tracks("happy", "english", limit=18)

        self.assertEqual(mg.call_count, 1)
        self.assertEqual(mg.call_args.kwargs["timeout"], 10)
        self.assertEqual(len(t1), 2)
        self.assertEqual(t1, t2)

        self.assertEqual(t1[0]["id"], "itunes:1440857781")
        self.assertEqual(t1[0]["source"], "itunes")
        self.assertEqual(t1[0]["album"], "Summer Album")
        self.assertTrue(t1[0]["image"].endswith("/600x600bb.jpg"))
        self.assertTrue(t1[0]["preview"].startswith("https://"))
        self.assertIsNone(t1[1]["album"])
        self.assertEqual(t1[1]["image"], "")
        self.assertIsNone(t1[1]["preview"])

    def test_recommendations_success_empty_timeout_and_error(self):
        ok_resp = MagicMock(status_code=200)
        ok_resp.json.return_value = SAMPLE_ITUNES_PAYLOAD
        with patch("services.itunes_service.requests.get", return_value=ok_resp):
            res = self.client.get("/api/recommendations?emotion=happy&language=hindi", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["source"], "itunes")
        self.assertEqual(len(body["tracks"]), 2)

        clear_cache()
        empty_resp = MagicMock(status_code=200)
        empty_resp.json.return_value = {"resultCount": 0, "results": []}
        with patch("services.itunes_service.requests.get", return_value=empty_resp):
            res_empty = self.client.get("/api/recommendations?emotion=fear&language=french", headers=self.auth_headers)
        self.assertEqual(res_empty.status_code, 200)
        self.assertEqual(res_empty.get_json()["tracks"], [])

        clear_cache()
        with patch("services.itunes_service.requests.get", side_effect=requests.Timeout("slow")):
            res_to = self.client.get("/api/recommendations?emotion=angry", headers=self.auth_headers)
        self.assertEqual(res_to.status_code, 504)

        clear_cache()
        with patch("services.itunes_service.requests.get", return_value=MagicMock(status_code=503)):
            res_err = self.client.get("/api/recommendations?emotion=sad", headers=self.auth_headers)
        self.assertEqual(res_err.status_code, 502)

    def test_itunes_error_subclasses(self):
        with patch("services.itunes_service.requests.get", side_effect=requests.Timeout("t")):
            with self.assertRaises(ItunesTimeoutError):
                search_itunes_tracks("happy", "english")
        with patch("services.itunes_service.requests.get", return_value=MagicMock(status_code=500)):
            with self.assertRaises(ItunesSearchError):
                search_itunes_tracks("happy", "english")

    def test_like_list_delete_itunes_tracks(self):
        cur_like = MagicMock()
        cur_like.rowcount = 1
        conn_like = make_conn(cur_like)
        payload = {
            "track_id": "itunes:1440857781",
            "track_name": "Sunshine Pop",
            "artist_name": "Artist One",
            "album_name": "Summer Album",
            "artwork_url": "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg",
            "preview_url": None,
            "track_url": "https://music.apple.com/us/album/sunshine-pop/1440857781",
        }
        with patch.object(pymysql, "connect", return_value=conn_like):
            r_add = self.client.post("/api/like-song", json=payload, headers=self.auth_headers)
        self.assertEqual(r_add.status_code, 201)
        params = cur_like.execute.call_args[0][1]
        self.assertEqual(params[1], "itunes:1440857781")
        self.assertEqual(params[3], "Artist One")
        self.assertEqual(params[4], "Summer Album")
        self.assertIsNone(params[6])

        # Missing track_id rejected with 400
        self.assertEqual(self.client.post("/api/like-song", json={"track_name": "X"}, headers=self.auth_headers).status_code, 400)

        cur_dup = MagicMock()
        cur_dup.rowcount = 0
        with patch.object(pymysql, "connect", return_value=make_conn(cur_dup)):
            r_dup = self.client.post("/api/like-song", json=payload, headers=self.auth_headers)
        self.assertEqual(r_dup.status_code, 200)

        from datetime import datetime
        cur_get = MagicMock()
        cur_get.fetchall.return_value = [(
            "itunes:1440857781", "Sunshine Pop", "Artist One", "Summer Album",
            "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg", None,
            "https://music.apple.com/us/album/sunshine-pop/1440857781",
            datetime(2026, 12, 19),
        )]
        with patch.object(pymysql, "connect", return_value=make_conn(cur_get)):
            r_get = self.client.get("/api/liked-songs", headers=self.auth_headers)
        self.assertEqual(r_get.status_code, 200)
        item = r_get.get_json()["liked_songs"][0]
        self.assertEqual(item["track_id"], "itunes:1440857781")
        self.assertEqual(item["artist_name"], "Artist One")
        self.assertEqual(item["album_name"], "Summer Album")
        self.assertIsNone(item["preview_url"])

        cur_del = MagicMock()
        with patch.object(pymysql, "connect", return_value=make_conn(cur_del)):
            r_del = self.client.delete("/api/liked-songs/itunes%3A1440857781", headers=self.auth_headers)
        self.assertEqual(r_del.status_code, 200)
        self.assertEqual(cur_del.execute.call_args[0][1], (5, "itunes:1440857781"))

    def test_legacy_spotify_routes_removed(self):
        self.assertEqual(self.client.post("/api/spotify/init", headers=self.auth_headers).status_code, 404)
        self.assertEqual(self.client.get("/api/login/spotify").status_code, 404)
        self.assertEqual(self.client.get("/api/check-spotify", headers=self.auth_headers).status_code, 404)
        self.assertEqual(self.client.get("/api/spotify/me", headers=self.auth_headers).status_code, 404)

    def test_mood_history_pagination_and_detect_emotion_validation(self):
        cur = MagicMock()
        cur.fetchall.return_value = []
        with patch.object(pymysql, "connect", return_value=make_conn(cur)):
            res = self.client.get("/api/mood/history?limit=250&offset=0", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(cur.execute.call_args[0][1], (5, 100, 0))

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
