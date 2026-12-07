"""FocusFlow – user accounts API (Flask + PostgreSQL).

Run locally:
    pip install -r requirements.txt
    python app.py

Then open http://localhost:5000
"""

import os
import re
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

import psycopg
import resend
from psycopg.rows import dict_row
from dotenv import load_dotenv

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    request,
    send_from_directory,
    session,
)
from werkzeug.security import check_password_hash, generate_password_hash


# ---------- configuration ----------

BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent / "frontend"

load_dotenv(BASE / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")

resend.api_key = os.environ.get("RESEND_API_KEY")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = Flask(__name__, static_folder=None)

app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("VERCEL") == "1",
)


# ---------- database ----------

def db():
    if "db" not in g:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL environment variable is missing.")

        g.db = psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row,
        )

    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)

    if conn:
        conn.close()


def init_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable is missing.")

    with psycopg.connect(DATABASE_URL) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT 'Medium'
                    CHECK (priority IN ('Low', 'Medium', 'High')),
                due_date TEXT,
                completed INTEGER NOT NULL DEFAULT 0
                    CHECK (completed IN (0, 1)),
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS notification_settings (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                sound_alerts INTEGER NOT NULL DEFAULT 1,
                visual_alerts INTEGER NOT NULL DEFAULT 1,
                focus_end INTEGER NOT NULL DEFAULT 1,
                break_start INTEGER NOT NULL DEFAULT 1,
                break_end INTEGER NOT NULL DEFAULT 1
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS focus_sessions (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
                session_id TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL DEFAULT 25,
                completed_at TEXT NOT NULL,
                UNIQUE (user_id, session_id)
            )
        """)

        # Add task_id to older focus_sessions tables if needed.
        conn.execute("""
            ALTER TABLE focus_sessions
            ADD COLUMN IF NOT EXISTS task_id INTEGER
            REFERENCES tasks(id) ON DELETE SET NULL
        """)


# ---------- helpers ----------

def now():
    return datetime.now(timezone.utc)


def public_user(row):
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def error(message, status=400):
    return jsonify(error=message), status


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        uid = session.get("user_id")

        user = None

        if uid:
            user = db().execute(
                "SELECT * FROM users WHERE id = %s",
                (uid,),
            ).fetchone()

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
            """
            INSERT INTO users
            (full_name, email, password_hash, created_at)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (
                name,
                email,
                generate_password_hash(password),
                now().isoformat(),
            ),
        )

        user_id = cur.fetchone()["id"]
        db().commit()

    except psycopg.errors.UniqueViolation:
        db().rollback()
        return error(
            "An account with that email already exists. Try signing in.",
            409,
        )

    session.clear()
    session["user_id"] = user_id

    user = db().execute(
        "SELECT * FROM users WHERE id = %s",
        (user_id,),
    ).fetchone()

    return jsonify(user=public_user(user)), 201


# ---------- login ----------

@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")

    user = db().execute(
        "SELECT * FROM users WHERE email = %s",
        (email,),
    ).fetchone()

    if not user or not check_password_hash(
        user["password_hash"], password
    ):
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
    email = (
        (request.get_json(silent=True) or {}).get("email") or ""
    ).strip().lower()

    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.")

    user = db().execute(
        "SELECT id FROM users WHERE email = %s",
        (email,),
    ).fetchone()

    if user:
        token = secrets.token_urlsafe(32)

        cur = db().execute(
            """
            INSERT INTO password_resets
            (user_id, token_hash, expires_at)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (
                user["id"],
                hash_token(token),
                (now() + timedelta(hours=1)).isoformat(),
            ),
        )

        reset_id = cur.fetchone()["id"]
        db().commit()

        link = f"{request.host_url}reset-password.html?token={token}"

        try:
            if not resend.api_key:
                raise RuntimeError("RESEND_API_KEY is missing.")

            resend.Emails.send({
                "from": "FocusFlow <onboarding@resend.dev>",
                "to": [email],
                "subject": "Reset your FocusFlow password",
                "html": f"""
                    <div style="font-family: Arial, sans-serif;
                                max-width: 550px; margin: auto;">
                        <h2 style="color: #207461;">FocusFlow</h2>
                        <h3>Reset your password</h3>
                        <p>We received a request to reset your FocusFlow password.</p>
                        <p>Click the button below to choose a new password.</p>
                        <a href="{link}"
                           style="display: inline-block;
                                  background: #207461;
                                  color: white;
                                  padding: 12px 22px;
                                  text-decoration: none;
                                  border-radius: 5px;">
                            Reset Password
                        </a>
                        <p>This link expires in one hour and can only be used once.</p>
                        <p>If you did not request this, you can ignore this email.</p>
                    </div>
                """,
                "text": (
                    f"Reset your FocusFlow password using this link: "
                    f"{link}. It expires in one hour."
                ),
            })

        except Exception:
            app.logger.exception("Failed to send password reset email")

            db().execute(
                "DELETE FROM password_resets WHERE id = %s",
                (reset_id,),
            )
            db().commit()

            return error(
                "Unable to send the reset email. Please try again.",
                503,
            )

    return jsonify(
        ok=True,
        message="If that email has an account, a reset link has been sent.",
    )


@app.post("/api/reset-password")
def reset_password():
    data = request.get_json(silent=True) or {}

    token = data.get("token") or ""
    password = data.get("password") or ""

    if len(password) < 8:
        return error("Password must be at least 8 characters.")

    row = db().execute(
        """
        SELECT * FROM password_resets
        WHERE token_hash = %s AND used = 0
        """,
        (hash_token(token),),
    ).fetchone()

    if not row or datetime.fromisoformat(row["expires_at"]) < now():
        return error(
            "This reset link is invalid or has expired. Request a new one.",
            400,
        )

    db().execute(
        "UPDATE users SET password_hash = %s WHERE id = %s",
        (generate_password_hash(password), row["user_id"]),
    )

    db().execute(
        "UPDATE password_resets SET used = 1 WHERE id = %s",
        (row["id"],),
    )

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
            SET full_name = %s, email = %s
            WHERE id = %s
            """,
            (full_name, email, user_id),
        )

        db().commit()

    except psycopg.errors.UniqueViolation:
        db().rollback()
        return error("This email address is already in use.", 409)

    user = db().execute(
        "SELECT * FROM users WHERE id = %s",
        (user_id,),
    ).fetchone()

    return jsonify(user=public_user(user))


# ---------- logout ----------

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


# ---------- task management ----------

@app.get("/api/tasks")
@login_required
def get_tasks():
    sort = request.args.get("sort", "newest")

    sort_options = {
        "newest": "created_at DESC",
        "priority": """
            CASE priority
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'Low' THEN 3
            END, created_at DESC
        """,
        "due_date": "due_date IS NULL, due_date ASC",
        "alphabetical": "LOWER(title) ASC",
    }

    order = sort_options.get(sort, sort_options["newest"])

    tasks = db().execute(
        f"""
        SELECT * FROM tasks
        WHERE user_id = %s
        ORDER BY {order}
        """,
        (g.user["id"],),
    ).fetchall()

    return jsonify(tasks=tasks)


@app.post("/api/tasks")
@login_required
def create_task():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Invalid task data.")

    title = data.get("title", "")
    description = data.get("description", "")
    priority = data.get("priority", "Medium")
    due_date = data.get("due_date")

    if not isinstance(title, str) or not title.strip():
        return error("Task title is required.")

    if len(title.strip()) > 150:
        return error("Task title cannot exceed 150 characters.")

    if not isinstance(description, str):
        return error("Invalid description.")

    if priority not in ("Low", "Medium", "High"):
        return error("Invalid priority.")

    if due_date is not None and due_date != "":
        try:
            if not isinstance(due_date, str):
                raise ValueError()

            parsed_date = datetime.strptime(due_date, "%Y-%m-%d")

            if parsed_date.date().isoformat() != due_date:
                raise ValueError()

        except ValueError:
            return error("Invalid due date.")

    cur = db().execute(
        """
        INSERT INTO tasks
        (user_id, title, description, priority, due_date, created_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            g.user["id"],
            title.strip(),
            description.strip(),
            priority,
            due_date or None,
            now().isoformat(),
        ),
    )

    task = cur.fetchone()
    db().commit()

    return jsonify(task=task), 201


@app.put("/api/tasks/<int:task_id>")
@login_required
def update_task(task_id):
    task = db().execute(
        "SELECT * FROM tasks WHERE id = %s AND user_id = %s",
        (task_id, g.user["id"]),
    ).fetchone()

    if not task:
        return error("Task not found.", 404)

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Invalid task data.")

    title = data.get("title", task["title"])
    description = data.get("description", task["description"])
    priority = data.get("priority", task["priority"])
    due_date = data.get("due_date", task["due_date"])

    if not isinstance(title, str) or not title.strip():
        return error("Task title is required.")

    if len(title.strip()) > 150:
        return error("Task title cannot exceed 150 characters.")

    if not isinstance(description, str):
        return error("Invalid description.")

    if priority not in ("Low", "Medium", "High"):
        return error("Invalid priority.")

    if due_date is not None and due_date != "":
        try:
            if not isinstance(due_date, str):
                raise ValueError()

            parsed_date = datetime.strptime(due_date, "%Y-%m-%d")

            if parsed_date.date().isoformat() != due_date:
                raise ValueError()

        except ValueError:
            return error("Invalid due date.")

    db().execute(
        """
        UPDATE tasks
        SET title = %s, description = %s, priority = %s, due_date = %s
        WHERE id = %s AND user_id = %s
        """,
        (
            title.strip(),
            description.strip(),
            priority,
            due_date or None,
            task_id,
            g.user["id"],
        ),
    )

    db().commit()

    updated_task = db().execute(
        "SELECT * FROM tasks WHERE id = %s AND user_id = %s",
        (task_id, g.user["id"]),
    ).fetchone()

    return jsonify(task=updated_task)


@app.delete("/api/tasks/<int:task_id>")
@login_required
def delete_task(task_id):
    cur = db().execute(
        "DELETE FROM tasks WHERE id = %s AND user_id = %s",
        (task_id, g.user["id"]),
    )

    if cur.rowcount == 0:
        return error("Task not found.", 404)

    db().commit()

    return jsonify(ok=True)


@app.patch("/api/tasks/<int:task_id>/complete")
@login_required
def complete_task(task_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Invalid task data.")

    completed = data.get("completed")

    if not isinstance(completed, bool):
        return error("Completion status must be true or false.")

    cur = db().execute(
        """
        UPDATE tasks SET completed = %s
        WHERE id = %s AND user_id = %s
        """,
        (int(completed), task_id, g.user["id"]),
    )

    if cur.rowcount == 0:
        return error("Task not found.", 404)

    db().commit()

    task = db().execute(
        "SELECT * FROM tasks WHERE id = %s AND user_id = %s",
        (task_id, g.user["id"]),
    ).fetchone()

    return jsonify(task=task)


# ---------- dashboard ----------

@app.get("/api/dashboard")
@login_required
def dashboard():
    user_id = g.user["id"]

    completed_tasks = db().execute(
        """
        SELECT * FROM tasks
        WHERE user_id = %s AND completed = 1
        ORDER BY created_at DESC
        """,
        (user_id,),
    ).fetchall()

    focus_stats = db().execute(
        """
        SELECT COUNT(*) AS total_sessions,
        COALESCE(SUM(duration_minutes), 0) AS total_minutes
        FROM focus_sessions
        WHERE user_id = %s
        """,
        (user_id,),
    ).fetchone()

    return jsonify({
        "completed_tasks": completed_tasks,
        "focus_sessions": focus_stats["total_sessions"],
        "focus_time": str(focus_stats["total_minutes"]),
    })


# ---------- notification settings ----------

@app.get("/api/settings")
@login_required
def get_settings():
    user_id = g.user["id"]
    conn = db()

    conn.execute(
        """
        INSERT INTO notification_settings (user_id)
        VALUES (%s)
        ON CONFLICT (user_id) DO NOTHING
        """,
        (user_id,),
    )

    conn.commit()

    settings = conn.execute(
        "SELECT * FROM notification_settings WHERE user_id = %s",
        (user_id,),
    ).fetchone()

    return jsonify({
        "sound_alerts": bool(settings["sound_alerts"]),
        "visual_alerts": bool(settings["visual_alerts"]),
        "focus_end": bool(settings["focus_end"]),
        "break_start": bool(settings["break_start"]),
        "break_end": bool(settings["break_end"]),
    })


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
        "break_end",
    ]

    if not isinstance(data, dict):
        return error("Invalid settings.")

    for field in fields:
        if field not in data or not isinstance(data[field], bool):
            return error("Invalid notification preferences.")

    conn = db()

    conn.execute(
        """
        INSERT INTO notification_settings (user_id)
        VALUES (%s)
        ON CONFLICT (user_id) DO NOTHING
        """,
        (user_id,),
    )

    conn.execute(
        """
        UPDATE notification_settings
        SET sound_alerts = %s,
            visual_alerts = %s,
            focus_end = %s,
            break_start = %s,
            break_end = %s
        WHERE user_id = %s
        """,
        (
            int(data["sound_alerts"]),
            int(data["visual_alerts"]),
            int(data["focus_end"]),
            int(data["break_start"]),
            int(data["break_end"]),
            user_id,
        ),
    )

    conn.commit()

    return jsonify({"ok": True})


# ---------- focus sessions ----------

@app.post("/api/focus-sessions")
@login_required
def save_focus_session():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Invalid focus session data.")

    session_id = data.get("session_id")
    task_id = data.get("task_id")

    if not isinstance(session_id, str) or not session_id.strip():
        return error("Invalid session ID.")

    if len(session_id) > 100:
        return error("Session ID is too long.")

    conn = db()

    # Verify that the selected task belongs to the current user.
    if task_id is not None:
        if type(task_id) is not int or task_id <= 0:
            return error("Invalid task ID.")

        task = conn.execute(
            "SELECT id FROM tasks WHERE id = %s AND user_id = %s",
            (task_id, g.user["id"]),
        ).fetchone()

        if not task:
            return error("Task not found.", 404)

    conn.execute(
        """
        INSERT INTO focus_sessions
        (user_id, task_id, session_id, duration_minutes, completed_at)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (user_id, session_id) DO NOTHING
        """,
        (
            g.user["id"],
            task_id,
            session_id,
            25,
            now().isoformat(),
        ),
    )

    conn.commit()

    return jsonify({"ok": True})


# ---------- serve frontend ----------

@app.get("/")
def index():
    return redirect("/login.html")


@app.get("/<path:filename>")
def static_files(filename):
    return send_from_directory(FRONTEND, filename)


# Initialize database when application is loaded.
init_db()


if __name__ == "__main__":
    app.run(debug=True)

