"""FocusFlow – user accounts API (Flask + SQLite).  Step 1: login.

Run:  pip install -r requirements.txt && python app.py
Then open http://localhost:5000
"""
import os
import re
import sqlite3
from functools import wraps
from pathlib import Path
import resend
from dotenv import load_dotenv

from flask import Flask, g, jsonify, redirect, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash   # was: check_password_hash only
import hashlib
import secrets
from datetime import datetime, timedelta, timezone   # was: datetime, timezone
BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent / "frontend"
DB_PATH = BASE / "focusflow.db"

# Load environment variables
load_dotenv(BASE / ".env")

# Configure Resend
resend.api_key = os.environ.get("RESEND_API_KEY")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


# ---------- database ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS password_resets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS notification_settings (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                sound_alerts INTEGER NOT NULL DEFAULT 1,
                visual_alerts INTEGER NOT NULL DEFAULT 1,
                focus_end INTEGER NOT NULL DEFAULT 1,
                break_start INTEGER NOT NULL DEFAULT 1,
                break_end INTEGER NOT NULL DEFAULT 1
            );
            """
        )


# ---------- helpers ----------
def now():
    return datetime.now(timezone.utc)
def public_user(row):
    return {"id": row["id"], "full_name": row["full_name"], "email": row["email"], "created_at": row["created_at"]}


def error(message, status=400):
    return jsonify(error=message), status


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        uid = session.get("user_id")
        user = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone() if uid else None
        if not user:
            session.clear()
            return error("Please log in.", 401)
        g.user = user
        return fn(*a, **kw)

    return wrapper

# ---------- register ----------
@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not name:
        return error("Enter your full name.")
    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")
    if len(password) < 8:
        return error("Password must be at least 8 characters.")
    try:
        cur = db().execute(
            "INSERT INTO users (full_name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), now().isoformat()),
        )
        db().commit()
    except sqlite3.IntegrityError:
        return error("An account with that email already exists. Try signing in.", 409)
    session.clear()
    session["user_id"] = cur.lastrowid
    user = db().execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(user=public_user(user)), 201
# ---------- login ----------
@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")
    user = db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return error("Email or password is incorrect.", 401)
    session.clear()
    session["user_id"] = user["id"]
    return jsonify(user=public_user(user))


@app.get("/api/me")
@login_required
def me():
    return jsonify(user=public_user(g.user))

# ---------- forgot / reset password ----------
def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()



@app.post("/api/forgot-password")
def forgot_password():
    email = ((request.get_json(silent=True) or {}).get("email") or "").strip().lower()

    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")

    user = db().execute(
        "SELECT id FROM users WHERE email = ?", (email,)
    ).fetchone()

    if user:
        token = secrets.token_urlsafe(32)

        cur = db().execute(
            """
            INSERT INTO password_resets
            (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (
                user["id"],
                hash_token(token),
                (now() + timedelta(hours=1)).isoformat()
            )
        )
        db().commit()

        link = f"{request.host_url}reset-password.html?token={token}"

        try:
            resend.Emails.send({
                "from": "FocusFlow <onboarding@resend.dev>",
                "to": [email],
                "subject": "Reset your FocusFlow password",
                "html": f"""
                    <div style="font-family: Arial, sans-serif; max-width: 550px; margin: auto;">
                        <h2 style="color: #207461;">FocusFlow</h2>
                        <h3>Reset your password</h3>
                        <p>We received a request to reset your FocusFlow password.</p>
                        <p>Click the button below to choose a new password.</p>
                        <a href="{link}"
                           style="display: inline-block; background: #207461;
                           color: white; padding: 12px 22px;
                           text-decoration: none; border-radius: 5px;">
                            Reset Password
                        </a>
                        <p>This link expires in one hour and can only be used once.</p>
                        <p>If you did not request this, you can ignore this email.</p>
                    </div>
                """,
                "text": f"Reset your FocusFlow password using this link: {link}. It expires in one hour."
            })

        except Exception:
            app.logger.exception("Failed to send password reset email")

            # Remove the unused token if email delivery fails
            db().execute(
                "DELETE FROM password_resets WHERE id = ?",
                (cur.lastrowid,)
            )
            db().commit()

            return error("Unable to send the reset email. Please try again.", 503)

    return jsonify(
        ok=True,
        message="If that email has an account, a reset link has been sent."
    )



@app.post("/api/reset-password")
def reset_password():
    data = request.get_json(silent=True) or {}
    token, password = data.get("token") or "", data.get("password") or ""
    if len(password) < 8:
        return error("Password must be at least 8 characters.")
    row = db().execute(
        "SELECT * FROM password_resets WHERE token_hash = ? AND used = 0", (hash_token(token),)
    ).fetchone()
    if not row or datetime.fromisoformat(row["expires_at"]) < now():
        return error("This reset link is invalid or has expired. Request a new one.", 400)
    db().execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(password), row["user_id"]))
    db().execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
    db().commit()
    return jsonify(ok=True)

# ---------- update profile ----------

@app.put("/api/profile")
def update_profile():

    user_id = session.get("user_id")

    if not user_id:
        return error("Please log in first.", 401)

    data = request.get_json(silent=True) or {}

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()

    if not full_name:
        return error("Full name is required.")

    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")

    try:
        db().execute(
            """
            UPDATE users
            SET full_name = ?, email = ?
            WHERE id = ?
            """,
            (full_name, email, user_id)
        )

        db().commit()

    except sqlite3.IntegrityError:
        return error("This email address is already in use.", 409)

    user = db().execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    return jsonify(user=public_user(user))


# ---------- logout ----------

@app.post("/api/logout")
def logout():

    session.clear()

    return jsonify(ok=True)


# Notification Settings
@app.get("/api/settings")
@login_required
def get_settings():
    user_id = g.user["id"]
    conn = db()

    # Create default settings for new users
    conn.execute(
        "INSERT OR IGNORE INTO notification_settings (user_id) VALUES (?)",
        (user_id,)
    )
    conn.commit()

    settings = conn.execute(
        "SELECT * FROM notification_settings WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    return jsonify({
        "sound_alerts": bool(settings["sound_alerts"]),
        "visual_alerts": bool(settings["visual_alerts"]),
        "focus_end": bool(settings["focus_end"]),
        "break_start": bool(settings["break_start"]),
        "break_end": bool(settings["break_end"])
    })


# Update Notification Settings
@app.put("/api/settings")
@login_required
def update_settings():
    user_id = g.user["id"]
    data = request.get_json(silent=True)

    fields = [
        "sound_alerts",
        "visual_alerts",
        "focus_end",
        "break_start",
        "break_end"
    ]

    # Validate notification preferences
    if not isinstance(data, dict):
        return error("Invalid settings.")

    for field in fields:
        if field not in data or not isinstance(data[field], bool):
            return error("Invalid notification preferences.")

    conn = db()

    conn.execute(
        "INSERT OR IGNORE INTO notification_settings (user_id) VALUES (?)",
        (user_id,)
    )

    conn.execute("""
        UPDATE notification_settings
        SET sound_alerts = ?,
            visual_alerts = ?,
            focus_end = ?,
            break_start = ?,
            break_end = ?
        WHERE user_id = ?
    """, (
        int(data["sound_alerts"]),
        int(data["visual_alerts"]),
        int(data["focus_end"]),
        int(data["break_start"]),
        int(data["break_end"]),
        user_id
    ))

    conn.commit()

    return jsonify({"ok": True})



# ---------- serve the frontend ----------
@app.get("/")
def index():
    return redirect("/login.html")


@app.get("/<path:filename>")
def static_files(filename):
    return send_from_directory(FRONTEND, filename)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
