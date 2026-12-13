# Login rate limiting: stop someone from trying thousands of passwords.
# Every failed login is saved in the login_attempts table. If a username has
# too many recent failures, we refuse new tries for a while (429).

MAX_FAILED_LOGINS = 5
WINDOW_MINUTES = 15


# Delete attempts older than one day: we never need them again.
def delete_old_attempts(conn):
    conn.execute(
        "DELETE FROM login_attempts WHERE created_at < now() - interval '1 day'"
    )


# True if this username already failed MAX_FAILED_LOGINS times in the window.
def too_many_failed_logins(conn, username):
    row = conn.execute(
        "SELECT COUNT(*) AS failures FROM login_attempts "
        "WHERE username = %s AND created_at > now() - %s * interval '1 minute'",
        (username, WINDOW_MINUTES),
    ).fetchone()
    return row["failures"] >= MAX_FAILED_LOGINS


# Remember one failed login (with the IP address, useful in the logs/database).
def record_failed_login(conn, username, ip):
    conn.execute(
        "INSERT INTO login_attempts (username, ip) VALUES (%s, %s)",
        (username, ip),
    )


# After a successful login, forget the previous failures of this username.
def clear_failed_logins(conn, username):
    conn.execute("DELETE FROM login_attempts WHERE username = %s", (username,))
