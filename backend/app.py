import logging
import os

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from werkzeug.middleware.proxy_fix import ProxyFix

# Import config before route blueprints so .env is loaded prior to route imports.
from config import build_config
from db import get_cursor, init_db
from extensions import limiter

from routes.auth_routes import auth_bp
from routes.ml_routes import ml_bp
from routes.mood_routes import mood_bp
from routes.spotify_oauth import spotify_oauth_bp
from routes.spotify_routes import spotify_bp


def _configure_logging(app):
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    app.logger.setLevel(level)


def create_app(test_config=None):
    app = Flask(__name__)

    loaded_config = build_config(overrides=test_config)
    app.config.update(loaded_config)

    if app.config.get("APP_ENV") in {"staging", "production"}:
        # Trust a single reverse proxy hop (e.g. Render) so client IP and HTTPS scheme are accurate.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _configure_logging(app)

    CORS(
        app,
        resources={r"/*": {"origins": app.config["ALLOWED_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
        expose_headers=["Content-Type"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    )

    init_db(app)

    JWTManager(app)

    limiter.init_app(app)

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(404)
    def handle_not_found(_error):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(413)
    def handle_payload_too_large(_error):
        return jsonify({"error": "Request payload too large"}), 413

    @app.errorhandler(429)
    def handle_rate_limit_exceeded(_error):
        return jsonify({"error": "Too many requests. Please try again later."}), 429

    @app.errorhandler(500)
    def handle_internal_error(error):
        app.logger.exception("Unhandled server error: %s", error)
        return jsonify({"error": "Internal server error"}), 500

    @app.route("/")
    def home():
        return {"message": "Server running"}, 200

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.route("/ready")
    def ready():
        try:
            with get_cursor() as (_conn, cursor):
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return jsonify({"status": "ready", "database": "ok"}), 200
        except Exception as exc:
            app.logger.warning("Readiness check failed: %s", type(exc).__name__)
            return jsonify({"status": "not_ready", "database": "unavailable"}), 503

    app.register_blueprint(ml_bp, url_prefix="/api")
    app.register_blueprint(spotify_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(mood_bp, url_prefix="/api/mood")
    app.register_blueprint(spotify_oauth_bp, url_prefix="/api")

    @app.route("/uploads/<path:filename>")
    def serve_upload(filename):
        # Local disk uploads are disabled in staging/production (photos live on Cloudinary).
        if app.config.get("APP_ENV") in {"staging", "production"}:
            return jsonify({"error": "Resource not found"}), 404
        safe_name = os.path.basename(filename)
        if not safe_name or safe_name != filename:
            return jsonify({"error": "Resource not found"}), 404
        upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
        return send_from_directory(upload_dir, safe_name)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=app.config["DEBUG"])