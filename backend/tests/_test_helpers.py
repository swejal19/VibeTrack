import io
import os
import sys
import types
from unittest.mock import MagicMock

from PIL import Image

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class FakeIntegrityError(Exception):
    pass


def install_offline_stubs():
    """Install lightweight stubs only for unavailable deps or the CNN module during unit tests."""
    if "pymysql" not in sys.modules:
        fake_pymysql = types.ModuleType("pymysql")
        fake_err = types.ModuleType("pymysql.err")
        fake_err.IntegrityError = FakeIntegrityError
        fake_cursors = types.ModuleType("pymysql.cursors")
        fake_cursors.Cursor = type("Cursor", (), {})
        fake_cursors.DictCursor = type("DictCursor", (), {})
        fake_pymysql.cursors = fake_cursors
        fake_pymysql.err = fake_err
        fake_pymysql.connect = MagicMock()
        sys.modules["pymysql"] = fake_pymysql
        sys.modules["pymysql.err"] = fake_err
        sys.modules["pymysql.cursors"] = fake_cursors

    if "flask_limiter" not in sys.modules:
        fake_mod = types.ModuleType("flask_limiter")
        fake_util = types.ModuleType("flask_limiter.util")
        fake_util.get_remote_address = lambda: "127.0.0.1"

        class FakeLimiter:
            def __init__(self, **_kwargs):
                self.limits = []

            def init_app(self, _app):
                pass

            def limit(self, rule):
                def decorator(fn):
                    self.limits.append((fn.__name__, rule))
                    return fn
                return decorator

        fake_mod.Limiter = FakeLimiter
        sys.modules["flask_limiter"] = fake_mod
        sys.modules["flask_limiter.util"] = fake_util

    if "cloudinary" not in sys.modules:
        fake_cloud = types.ModuleType("cloudinary")
        fake_cloud.config = MagicMock()
        fake_uploader = types.ModuleType("cloudinary.uploader")
        fake_uploader.upload = MagicMock(
            return_value={
                "secure_url": "https://res.cloudinary.com/demo/image/upload/v1/vibetrack/profile_photos/user_1_test.jpg",
                "public_id": "vibetrack/profile_photos/user_1_test",
            }
        )
        fake_uploader.destroy = MagicMock(return_value={"result": "ok"})
        fake_cloud.uploader = fake_uploader
        sys.modules["cloudinary"] = fake_cloud
        sys.modules["cloudinary.uploader"] = fake_uploader

    # Avoid loading TensorFlow / CNN weights in fast unit tests (model itself is never modified).
    if "ml.emotion_model" not in sys.modules:
        stub_ml = types.ModuleType("ml.emotion_model")
        stub_ml.predict_emotion = MagicMock(return_value="happy")
        sys.modules["ml.emotion_model"] = stub_ml


def make_conn(cursor):
    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn


def make_image_bytes(fmt="JPEG", size=(64, 64)):
    buf = io.BytesIO()
    Image.new("RGB", size, color=(100, 120, 200)).save(buf, format=fmt)
    return buf.getvalue()

