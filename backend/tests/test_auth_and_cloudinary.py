import hashlib
import io
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from tests._test_helpers import install_offline_stubs, make_conn, make_image_bytes

install_offline_stubs()

import pymysql
from flask_jwt_extended import create_access_token
from werkzeug.datastructures import FileStorage
from werkzeug.security import check_password_hash, generate_password_hash

import app as app_module
from routes.auth_routes import GENERIC_RESET_MESSAGE
from services.cloudinary_service import ImageValidationError, format_profile_photo_url, validate_image_file
from services.email_service import send_password_reset_email


class AuthAndCloudinaryTests(unittest.TestCase):
    def setUp(self):
        self.app = app_module.create_app(
            test_config={
                "FLASK_ENV": "testing",
                "FRONTEND_URL": "https://vibetrackk.vercel.app",
                "BACKEND_URL": "https://vibetrack-backend.onrender.com",
                "CLOUDINARY_CLOUD_NAME": "demo",
                "CLOUDINARY_API_KEY": "key",
                "CLOUDINARY_API_SECRET": "secret",
                "BREVO_API_KEY": "xkeysib-test",
                "BREVO_SENDER_EMAIL": "noreply@vibetrack.example",
                "BREVO_SENDER_NAME": "VibeTrack",
            }
        )
        self.app.testing = False
        self.client = self.app.test_client()
        with self.app.app_context():
            self.token = create_access_token(identity="1")
        self.auth_headers = {"Authorization": f"Bearer {self.token}"}

    def test_login_handles_malformed_json_and_normalizes_email(self):
        self.assertEqual(
            self.client.post("/api/auth/login", data="bad", content_type="application/json").status_code,
            401,
        )
        cur = MagicMock()
        cur.fetchone.return_value = {
            "id": 1,
            "name": "Swejal",
            "email": "user@example.com",
            "password": generate_password_hash("StrongPass1"),
        }
        with patch.object(pymysql, "connect", return_value=make_conn(cur)):
            res = self.client.post(
                "/api/auth/login",
                json={"email": "  USER@Example.COM ", "password": "StrongPass1"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertIn("token", res.get_json())
        self.assertEqual(cur.execute.call_args[0][1], ("user@example.com",))

    def test_signup_validation(self):
        self.assertEqual(
            self.client.post("/api/auth/signup", json={"name": "A", "email": "a@b.com", "password": "Password1"}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/auth/signup", json={"name": "Alice", "email": "bad", "password": "Password1"}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/auth/signup", json={"name": "Alice", "email": "a@b.com", "password": "weak"}).status_code,
            400,
        )

    def test_forgot_and_reset_password_flow(self):
        # Unknown email returns generic 200
        cur_unk = MagicMock()
        cur_unk.fetchone.return_value = None
        with patch.object(pymysql, "connect", return_value=make_conn(cur_unk)):
            r_unk = self.client.post("/api/auth/forgot-password", json={"email": "missing@example.com"})
        self.assertEqual(r_unk.status_code, 200)
        self.assertEqual(r_unk.get_json()["message"], GENERIC_RESET_MESSAGE)

        # Known email stores SHA-256 hash and sends URL-encoded link
        cur_known = MagicMock()
        cur_known.fetchone.return_value = {"id": 1, "name": "Swejal", "email": "u+tag@example.com"}
        captured = {}
        with patch.object(pymysql, "connect", return_value=make_conn(cur_known)), \
             patch("routes.auth_routes.send_password_reset_email", side_effect=lambda **kw: captured.update(kw)):
            r_known = self.client.post("/api/auth/forgot-password", json={"email": "u+tag@example.com"})
        self.assertEqual(r_known.status_code, 200)
        raw_token = parse_qs(urlparse(captured["reset_link"]).query)["token"][0]
        stored_hash = cur_known.execute.call_args_list[1][0][1][0]
        self.assertEqual(stored_hash, hashlib.sha256(raw_token.encode("utf-8")).hexdigest())

        # Valid reset updates password hash and clears token
        future = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
        cur_reset = MagicMock()
        cur_reset.fetchone.return_value = {"id": 1, "reset_token": stored_hash, "reset_expiry": future}
        conn_reset = make_conn(cur_reset)
        with patch.object(pymysql, "connect", return_value=conn_reset):
            r_reset = self.client.post(
                "/api/auth/reset-password",
                json={"email": "u+tag@example.com", "token": raw_token, "new_password": "NewPassword1"},
            )
        self.assertEqual(r_reset.status_code, 200)
        self.assertTrue(conn_reset.commit.called)
        new_pw_hash = cur_reset.execute.call_args_list[1][0][1][0]
        self.assertTrue(check_password_hash(new_pw_hash, "NewPassword1"))

    def test_brevo_email_escapes_html(self):
        cfg = {"BREVO_API_KEY": "k", "BREVO_SENDER_EMAIL": "no-reply@example.com", "BREVO_SENDER_NAME": "VibeTrack"}
        with patch("services.email_service.requests.post", return_value=MagicMock(status_code=201)) as mp:
            send_password_reset_email("u@example.com", "<b>Bad</b>", "https://x/reset?a=1&b=2", cfg)
        body = mp.call_args.kwargs["json"]["htmlContent"]
        self.assertNotIn("<b>Bad</b>", body)
        self.assertIn("&lt;b&gt;Bad&lt;/b&gt;", body)

    def test_cloudinary_url_and_validation(self):
        cloud_url = "https://res.cloudinary.com/demo/image/upload/v1/avatar.jpg"
        self.assertEqual(format_profile_photo_url(cloud_url, "https://api.example.com"), cloud_url)

        valid_bytes = make_image_bytes("PNG")
        fs = FileStorage(stream=io.BytesIO(valid_bytes), filename="../../evil.png", content_type="image/png")
        self.assertEqual(validate_image_file(fs), valid_bytes)

        bad_fs = FileStorage(stream=io.BytesIO(b"not-image"), filename="bad.jpg", content_type="image/jpeg")
        with self.assertRaises(ImageValidationError):
            validate_image_file(bad_fs)


if __name__ == "__main__":
    unittest.main()
