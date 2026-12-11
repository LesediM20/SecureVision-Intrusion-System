import sqlite3
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "intrusion_data" / "intrusion.db"


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_connection():
    DATABASE_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_FILE, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def initialise_database():
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS intrusion_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            event_type TEXT NOT NULL, description TEXT, image_path TEXT,
            video_path TEXT, notification_status TEXT DEFAULT 'PENDING')""")
        conn.execute("""CREATE TABLE IF NOT EXISTS authorised_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        # Safe migrations for databases created by the earlier application.
        cols = _columns(conn, "authorised_users")
        if "embedding" not in cols:
            conn.execute("ALTER TABLE authorised_users ADD COLUMN embedding BLOB")
        if "photo_path" not in cols:
            conn.execute("ALTER TABLE authorised_users ADD COLUMN photo_path TEXT")
        if "active" not in cols:
            conn.execute("ALTER TABLE authorised_users ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        conn.execute("""CREATE TABLE IF NOT EXISTS owner_profile (
            id INTEGER PRIMARY KEY CHECK (id=1), name TEXT NOT NULL DEFAULT 'System Owner',
            photo_path TEXT, registered_at TEXT)""")
        conn.execute("INSERT OR IGNORE INTO owner_profile (id, name) VALUES (1, 'System Owner')")
        conn.execute("""CREATE TABLE IF NOT EXISTS security_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            category TEXT NOT NULL, message TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS notification_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER,
            timestamp TEXT NOT NULL, channel TEXT NOT NULL,
            status TEXT NOT NULL, details TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS recognition_failures (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            confidence REAL, description TEXT NOT NULL, event_id INTEGER)""")
 
        # Administrator account for dashboard login
        conn.execute("""CREATE TABLE IF NOT EXISTS admin_account (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")

        # Password reset tokens
        conn.execute("""CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT,
            created_at TEXT NOT NULL
        )""")

def log_activity(category, message):
    with get_connection() as conn:
        conn.execute("INSERT INTO security_activity (timestamp, category, message) VALUES (?, ?, ?)",
                     (now_utc(), category, message))


def get_activity(limit=100):
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM security_activity ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def add_event(event_type, description, image_path=None, video_path=None):
    with get_connection() as conn:
        cur = conn.execute("""INSERT INTO intrusion_events
            (timestamp, event_type, description, image_path, video_path)
            VALUES (?, ?, ?, ?, ?)""", (now_utc(), event_type, description, image_path, video_path))
        event_id = cur.lastrowid
    log_activity("INTRUSION", description or event_type)
    return event_id


def update_video_path(event_id, video_path):
    with get_connection() as conn:
        conn.execute("UPDATE intrusion_events SET video_path=? WHERE id=?", (video_path, event_id))


def update_notification_status(event_id, status):
    with get_connection() as conn:
        conn.execute("UPDATE intrusion_events SET notification_status=? WHERE id=?", (status, event_id))


def record_notification(event_id, channel, status, details=None):
    with get_connection() as conn:
        conn.execute("INSERT INTO notification_history (event_id, timestamp, channel, status, details) VALUES (?, ?, ?, ?, ?)",
                     (event_id, now_utc(), channel, status, details))


def get_notifications(limit=100):
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM notification_history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]


def get_events(limit=100):
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM intrusion_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]


def get_authorised_users():
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name, created_at, photo_path, active, CASE WHEN embedding IS NOT NULL THEN 1 ELSE 0 END AS enrolled FROM authorised_users ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def get_authorised_embeddings():
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name, embedding FROM authorised_users WHERE active=1 AND embedding IS NOT NULL").fetchall()
        return [(r["id"], r["name"], bytes(r["embedding"])) for r in rows]


def add_authorised_user(name, embedding, photo_path=None):
    with get_connection() as conn:
        cur = conn.execute("INSERT INTO authorised_users (name, created_at, embedding, photo_path, active) VALUES (?, ?, ?, ?, 1)",
                           (name, now_utc(), sqlite3.Binary(embedding), photo_path))
        return cur.lastrowid


def delete_authorised_user(user_id):
    with get_connection() as conn:
        row = conn.execute("SELECT photo_path FROM authorised_users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM authorised_users WHERE id=?", (user_id,))
        return row["photo_path"]


def get_owner_profile():
    with get_connection() as conn:
        row = conn.execute("SELECT name, photo_path, registered_at FROM owner_profile WHERE id=1").fetchone()
        return dict(row) if row else {"name": "System Owner", "photo_path": None, "registered_at": None}


def update_owner_profile(name, photo_path=None):
    with get_connection() as conn:
        row = conn.execute("SELECT photo_path FROM owner_profile WHERE id=1").fetchone()
        old_path = row["photo_path"] if row else None
        conn.execute("UPDATE owner_profile SET name=?, photo_path=COALESCE(?, photo_path), registered_at=? WHERE id=1",
                     (name, photo_path, now_utc()))
        return old_path


def get_dashboard_stats():
    with get_connection() as conn:
        incidents = conn.execute("SELECT COUNT(*) FROM intrusion_events").fetchone()[0]
        today = conn.execute("SELECT COUNT(*) FROM intrusion_events WHERE date(timestamp)=date('now')").fetchone()[0]
        people = conn.execute("SELECT COUNT(*) FROM authorised_users WHERE active=1 AND embedding IS NOT NULL").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM intrusion_events WHERE notification_status='PENDING'").fetchone()[0]
        return {"incidents": incidents, "incidents_today": today, "authorised_people": people, "pending_notifications": pending}


def get_report_counts():
    with get_connection() as conn:
        rows = conn.execute("SELECT date(timestamp) AS day, COUNT(*) AS total FROM intrusion_events GROUP BY date(timestamp) ORDER BY day DESC LIMIT 14").fetchall()
        return [{"day": r["day"], "total": r["total"]} for r in rows][::-1]


def update_authorised_user(user_id, name, embedding, photo_path=None):
    with get_connection() as conn:
        row = conn.execute("SELECT photo_path FROM authorised_users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            return None
        old_path = row["photo_path"]
        conn.execute("UPDATE authorised_users SET name=?, embedding=?, photo_path=?, active=1 WHERE id=?",
                     (name, sqlite3.Binary(embedding), photo_path, user_id))
        return old_path


def add_recognition_failure(confidence, description, event_id=None):
    with get_connection() as conn:
        conn.execute("INSERT INTO recognition_failures (timestamp, confidence, description, event_id) VALUES (?, ?, ?, ?)",
                     (now_utc(), confidence, description, event_id))


def get_recognition_failures(limit=200):
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM recognition_failures ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]

# ==========================================
# ADMINISTRATOR AUTHENTICATION
# ==========================================

def get_admin_account():
    """Retrieve the single administrator account."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM admin_account WHERE id = 1"
        ).fetchone()


def create_admin_account(email, password_hash):
    """Create the administrator account if one does not exist."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO admin_account
            (id, email, password_hash, created_at)
            VALUES (1, ?, ?, ?)
            """,
            (email, password_hash, now_utc())
        )

        return cursor.rowcount == 1


# ==========================================
# PASSWORD RESET
# ==========================================

def create_password_reset_token(token_hash, expires_at):
    """Store a new password reset token."""
    with get_connection() as conn:

        # Remove previous unused reset tokens.
        conn.execute(
            "DELETE FROM password_reset_tokens WHERE used_at IS NULL"
        )

        conn.execute(
            """
            INSERT INTO password_reset_tokens
            (token_hash, expires_at, created_at)
            VALUES (?, ?, ?)
            """,
            (token_hash, expires_at, now_utc())
        )


def get_valid_password_reset_token(token_hash):
    """Find a token that has not expired or been used."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM password_reset_tokens
            WHERE token_hash = ?
            AND used_at IS NULL
            AND expires_at > ?
            """,
            (token_hash, now_utc())
        ).fetchone()


def reset_admin_password(token_hash, new_password_hash):
    """Reset the administrator password using a valid token."""

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        token = conn.execute(
            """
            SELECT id FROM password_reset_tokens
            WHERE token_hash = ?
            AND used_at IS NULL
            AND expires_at > ?
            """,
            (token_hash, now_utc())
        ).fetchone()

        if token is None:
            return False

        conn.execute(
            """
            UPDATE admin_account
            SET password_hash = ?
            WHERE id = 1
            """,
            (new_password_hash,)
        )

        conn.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = ?
            WHERE id = ?
            """,
            (now_utc(), token["id"])
        )

        # Invalidate any other reset tokens.
        conn.execute(
            """
            DELETE FROM password_reset_tokens
            WHERE id != ?
            """,
            (token["id"],)
        )

        return True