import hashlib
import logging
import os
import secrets
import smtplib

from .mailer import send_email

logger = logging.getLogger(__name__)

# A verification link works for 24 hours.
TOKEN_LIFETIME_HOURS = 24


# The email domain students must use. It comes from the environment so it
# can be changed without touching the code.
def allowed_email_domain():
    return os.environ.get("ALLOWED_EMAIL_DOMAIN", "etu.uae.ac.ma").lower()


# True if the email looks like "name@<allowed domain>".
# (The email was already trimmed and lowercased by RegisterIn.)
def is_allowed_email(email):
    if " " in email:
        return False
    parts = email.split("@")
    if len(parts) != 2:
        return False
    local_part, domain = parts
    return local_part != "" and domain == allowed_email_domain()


# Hash a token with SHA-256. We store only the hash in the database:
# if the database leaks, the links in it cannot be used.
def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


# Create a new random token for this user and save its hash.
# Older tokens of this user are deleted, so only the newest link works.
# Returns the token itself (it goes in the link of the email).
def create_verification_token(conn, user_id):
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM email_verifications WHERE user_id = %s", (user_id,))
    conn.execute(
        "INSERT INTO email_verifications (user_id, token_hash, expires_at) "
        "VALUES (%s, %s, now() + %s * interval '1 hour')",
        (user_id, hash_token(token), TOKEN_LIFETIME_HOURS),
    )
    return token


# Send the email with the verification link.
# If the email server fails, we log the error but do not crash: the student
# can use "Resend verification email" later.
def send_verification_email(email, token):
    app_url = os.environ.get("APP_URL", "http://localhost:8000")
    link = app_url + "/api/auth/verify?token=" + token
    text = (
        "Welcome to EST Connect!\n\n"
        "Click this link to verify your email address:\n"
        + link
        + "\n\nThe link works for 24 hours."
    )
    try:
        send_email(email, "Verify your EST Connect email", text)
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not send the verification email to %s", email)


# Return the user id for a valid, not expired token, or None.
def find_user_for_token(conn, token):
    row = conn.execute(
        "SELECT user_id FROM email_verifications "
        "WHERE token_hash = %s AND expires_at > now()",
        (hash_token(token),),
    ).fetchone()
    if row is None:
        return None
    return row["user_id"]


# Mark the email of this user as verified and delete their tokens.
def mark_email_verified(conn, user_id):
    conn.execute("UPDATE users SET email_verified = true WHERE id = %s", (user_id,))
    conn.execute("DELETE FROM email_verifications WHERE user_id = %s", (user_id,))


# True if we already sent this user an email in the last minute.
def email_sent_recently(conn, user_id):
    row = conn.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM email_verifications"
        "  WHERE user_id = %s AND created_at > now() - interval '1 minute'"
        ") AS recent",
        (user_id,),
    ).fetchone()
    return row["recent"]


# A tiny HTML page for the result of the verification link.
# Only fixed texts go in it (no user data), so building it with an
# f-string is safe here.
def result_page(title, message):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{title} · EST Connect</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <nav class="nav"><a class="brand" href="/index.html">EST Connect</a></nav>
  <main class="container">
    <div class="card">
      <h1>{title}</h1>
      <p>{message}</p>
      <p><a href="/login.html">Log in</a> · <a href="/index.html">Home</a></p>
    </div>
  </main>
</body>
</html>"""
