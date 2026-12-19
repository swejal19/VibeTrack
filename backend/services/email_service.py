import html
import logging

import requests

logger = logging.getLogger(__name__)

BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"
REQUEST_TIMEOUT_SECONDS = 10


def is_brevo_configured(config):
    return all(
        bool(str(config.get(key) or "").strip())
        for key in ("BREVO_API_KEY", "BREVO_SENDER_EMAIL")
    )


def send_password_reset_email(to_email, user_name, reset_link, config):
    """Send a password-reset email via Brevo's HTTPS transactional email API.

    Uses HTTPS port 443 instead of SMTP so delivery works on free-tier hosts
    that block outbound SMTP ports (25/465/587). Never logs API keys or tokens.
    """
    if not is_brevo_configured(config):
        raise RuntimeError("Brevo email service is not configured")

    sender_email = str(config["BREVO_SENDER_EMAIL"]).strip()
    sender_name = str(config.get("BREVO_SENDER_NAME") or "VibeTrack").strip()
    display_name = (user_name or "there").strip()

    safe_name = html.escape(display_name)
    safe_link = html.escape(reset_link, quote=True)

    text_body = (
        f"Hello {display_name},\n\n"
        f"We received a request to reset your VibeTrack password.\n\n"
        f"Click the link below to set a new password:\n"
        f"{reset_link}\n\n"
        f"This link expires in 1 hour and can only be used once.\n\n"
        f"If you did not request this, you can safely ignore this email."
    )

    html_body = (
        f"<p>Hello {safe_name},</p>"
        f"<p>We received a request to reset your VibeTrack password.</p>"
        f'<p><a href="{safe_link}">Reset Your Password</a></p>'
        f"<p>This link expires in <strong>1 hour</strong> and can only be used once.</p>"
        f"<p>If you did not request this, you can safely ignore this email.</p>"
    )

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email, "name": display_name}],
        "subject": "VibeTrack Password Reset Request",
        "textContent": text_body,
        "htmlContent": html_body,
    }

    headers = {
        "api-key": str(config["BREVO_API_KEY"]).strip(),
        "accept": "application/json",
        "content-type": "application/json",
    }

    response = requests.post(
        BREVO_SEND_URL,
        json=payload,
        headers=headers,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    if response.status_code < 200 or response.status_code >= 300:
        logger.error("Brevo API returned non-success status: %s", response.status_code)
        raise RuntimeError(f"Brevo email send failed with status {response.status_code}")

    return True

