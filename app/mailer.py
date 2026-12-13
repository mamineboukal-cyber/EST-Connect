import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)


# Send a plain text email with the SMTP settings from the environment.
# In development SMTP_HOST is usually empty: then we do NOT send anything,
# we only write the email in the server log (so you can copy the link).
def send_email(to_address, subject, text):
    smtp_host = os.environ.get("SMTP_HOST")
    if not smtp_host:
        logger.warning(
            "SMTP_HOST is not set, email NOT sent.\nTo: %s\nSubject: %s\n\n%s",
            to_address,
            subject,
            text,
        )
        return

    message = EmailMessage()
    message["From"] = os.environ.get("SMTP_FROM", "EST Connect <no-reply@localhost>")
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(text)

    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER")

    with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
        # Encrypt the connection when the server supports it (port 587).
        server.ehlo()
        if server.has_extn("starttls"):
            server.starttls()
            server.ehlo()
        if smtp_user:
            server.login(smtp_user, os.environ.get("SMTP_PASSWORD", ""))
        server.send_message(message)

    logger.info("Email sent to %s: %s", to_address, subject)
