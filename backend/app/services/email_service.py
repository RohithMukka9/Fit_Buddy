import html
import os

import requests


SENDGRID_URL = "https://api.sendgrid.com/v3/mail/send"


def get_frontend_base_url():
    configured = os.getenv("FRONTEND_BASE_URL")
    if configured:
        return configured.rstrip("/")

    origins = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )

    for origin in origins.split(","):
        cleaned = origin.strip()
        if cleaned:
            return cleaned.rstrip("/")

    return "http://localhost:3000"


def frontend_url(path: str):
    normalized_path = path if path.startswith("/") else f"/{path}"
    return f"{get_frontend_base_url()}{normalized_path}"


def reset_email_html(reset_link: str):
    safe_link = html.escape(reset_link, quote=True)

    return f"""
    <div style="font-family: Arial, sans-serif; background: #0a0a0a; color: #f5f5f2; padding: 32px;">
      <div style="max-width: 560px; margin: 0 auto; background: #121212; border: 1px solid #2a2a2a; border-radius: 18px; padding: 28px;">
        <p style="margin: 0 0 10px; color: #f97316; font-weight: 800; letter-spacing: 2px; text-transform: uppercase;">Fit Buddy</p>
        <h1 style="margin: 0 0 16px; font-size: 28px; line-height: 1.15;">Reset your password</h1>
        <p style="color: #c5c9ac; line-height: 1.6;">Use the secure link below to choose a new password for your Fit Buddy account. This link expires soon.</p>
        <p style="margin: 28px 0;">
          <a href="{safe_link}" style="display: inline-block; background: #caf300; color: #171e00; padding: 14px 20px; border-radius: 12px; font-weight: 900; text-decoration: none;">Reset password</a>
        </p>
        <p style="color: #8f9378; font-size: 13px; line-height: 1.6;">If the button does not work, copy and paste this link into your browser:<br><a href="{safe_link}" style="color: #f97316;">{safe_link}</a></p>
        <p style="color: #8f9378; font-size: 13px; line-height: 1.6;">If you did not request this, you can ignore this email.</p>
      </div>
    </div>
    """


def send_auth_email(to_email: str, subject: str, body: str):
    api_key = os.getenv("SENDGRID_API_KEY")
    from_email = os.getenv("SENDGRID_FROM")

    print(f"SendGrid from email: {from_email or 'not configured'}")

    if not api_key or not from_email:
        print("SendGrid email send failure: missing SENDGRID_API_KEY or SENDGRID_FROM")
        return False

    reset_link = ""
    for line in body.splitlines():
        if line.strip().startswith("http"):
            reset_link = line.strip()
            break

    text_content = body
    html_content = reset_email_html(reset_link) if reset_link else html.escape(body)
    payload = {
        "personalizations": [
            {
                "to": [{"email": to_email}],
            }
        ],
        "from": {"email": from_email},
        "subject": "Fit Buddy Password Reset",
        "content": [
            {
                "type": "text/plain",
                "value": text_content,
            },
            {
                "type": "text/html",
                "value": html_content,
            },
        ],
    }

    try:
        response = requests.post(
            SENDGRID_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
    except requests.RequestException as exc:
        print(f"SendGrid email send failure: {exc.__class__.__name__}")
        return False

    print(f"SendGrid status code: {response.status_code}")

    if response.status_code == 202:
        print("SendGrid email send success")
        return True

    print(f"SendGrid email send failure: {response.status_code} {response.text}")
    return False
