import unittest
from unittest.mock import MagicMock, patch

from tests._test_helpers import install_offline_stubs, make_conn

install_offline_stubs()

import certifi
import pymysql
import app as app_module
from config import build_config
from db import build_connect_kwargs


VALID_PROD_CONFIG = {
    "FLASK_ENV": "production",
    "SECRET_KEY": "s" * 40,
    "JWT_SECRET_KEY": "j" * 40,
    "MYSQL_HOST": "gateway01.aws.tidbcloud.com",
    "MYSQL_USER": "prefix.root",
    "MYSQL_PASSWORD": "strong-password",
    "MYSQL_DB": "vibetrack_db",
    "FRONTEND_URL": "https://vibetrackk.vercel.app/",
    "BACKEND_URL": "https://vibetrack-backend.onrender.com/",
    "ALLOWED_ORIGINS": "https://vibetrackk.vercel.app/",
    "CLOUDINARY_CLOUD_NAME": "demo",
    "CLOUDINARY_API_KEY": "key",
    "CLOUDINARY_API_SECRET": "secret",
    "BREVO_API_KEY": "brevo-key",
    "BREVO_SENDER_EMAIL": "noreply@vibetrack.example",
    "SPOTIFY_CLIENT_ID": "cid",
    "SPOTIFY_CLIENT_SECRET": "csecret",
    "SPOTIFY_REDIRECT_URI": "https://vibetrack-backend.onrender.com/api/callback/spotify",
}


class ConfigAndHealthTests(unittest.TestCase):
    def test_production_rejects_missing_secrets(self):
        bad = dict(VALID_PROD_CONFIG, SECRET_KEY="", JWT_SECRET_KEY="short")
        with self.assertRaises(RuntimeError) as ctx:
            build_config(overrides=bad)
        self.assertIn("FLASK_SECRET_KEY", str(ctx.exception))
        self.assertIn("JWT_SECRET_KEY", str(ctx.exception))

    def test_production_rejects_localhost_and_wildcard_cors(self):
        bad_local = dict(VALID_PROD_CONFIG, ALLOWED_ORIGINS=["http://localhost:3000"])
        with self.assertRaises(RuntimeError):
            build_config(overrides=bad_local)

        bad_wild = dict(VALID_PROD_CONFIG, ALLOWED_ORIGINS=["*"])
        with self.assertRaises(RuntimeError):
            build_config(overrides=bad_wild)

    def test_production_rejects_insecure_spotify_redirect(self):
        bad = dict(VALID_PROD_CONFIG, SPOTIFY_REDIRECT_URI="http://example.com/api/callback/spotify")
        with self.assertRaises(RuntimeError) as ctx:
            build_config(overrides=bad)
        self.assertIn("SPOTIFY_REDIRECT_URI", str(ctx.exception))

    def test_tidb_cloud_auto_tls_kwargs(self):
        cfg = build_config(overrides=VALID_PROD_CONFIG)
        kw = build_connect_kwargs(cfg)
        self.assertEqual(cfg["MYSQL_PORT"], 4000)
        self.assertTrue(cfg["MYSQL_SSL_ENABLED"])
        self.assertEqual(kw["ssl_ca"], certifi.where())
        self.assertTrue(kw["ssl_verify_cert"])
        self.assertTrue(kw["ssl_verify_identity"])
        self.assertEqual(kw["init_command"], "SET time_zone = '+00:00'")

    def test_health_ready_headers_and_cors(self):
        prod_app = app_module.create_app(test_config=VALID_PROD_CONFIG)
        client = prod_app.test_client()

        r = client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json(), {"status": "ok"})
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(r.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")

        cur = MagicMock()
        cur.fetchone.return_value = (1,)
        with patch.object(pymysql, "connect", return_value=make_conn(cur)):
            rr = client.get("/ready")
            self.assertEqual(rr.status_code, 200)
            self.assertEqual(rr.get_json(), {"status": "ready", "database": "ok"})
            self.assertTrue(cur.close.called)

        with patch.object(pymysql, "connect", side_effect=OSError("db down")):
            rr_down = client.get("/ready")
            self.assertEqual(rr_down.status_code, 503)
            self.assertEqual(rr_down.get_json(), {"status": "not_ready", "database": "unavailable"})
            self.assertNotIn("db down", rr_down.get_data(as_text=True))

        r_ok_cors = client.options(
            "/health",
            headers={"Origin": "https://vibetrackk.vercel.app", "Access-Control-Request-Method": "GET"},
        )
        r_bad_cors = client.options(
            "/health",
            headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
        )
        self.assertEqual(r_ok_cors.headers.get("Access-Control-Allow-Origin"), "https://vibetrackk.vercel.app")
        self.assertIsNone(r_bad_cors.headers.get("Access-Control-Allow-Origin"))

        self.assertEqual(client.get("/uploads/1_test.jpg").status_code, 404)
        self.assertEqual(client.get("/does-not-exist").status_code, 404)


if __name__ == "__main__":
    unittest.main()
