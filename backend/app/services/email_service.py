import os
import smtplib
from email.message import EmailMessage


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


def send_auth_email(to_email: str, subject: str, body: str):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_from = os.getenv("SMTP_FROM") or os.getenv("MAIL_FROM")

    if not smtp_host or not smtp_from:
        print(
            "\n--- Fit Buddy auth email ---"
            f"\nTo: {to_email}"
            f"\nSubject: {subject}"
            f"\n\n{body}"
            "\n--- End auth email ---\n"
        )
        return False

    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    use_tls = os.getenv("SMTP_TLS", "true").lower() != "false"

    message = EmailMessage()
    message["From"] = smtp_from
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        if use_tls:
            server.starttls()
        if smtp_user and smtp_password:
            server.login(smtp_user, smtp_password)
        server.send_message(message)

    return True
