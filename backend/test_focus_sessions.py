
import sqlite3
import pytest
import app as app_module

from test_tasks import (
    client,
    authenticated_client,
    create_sample_task
)


# ---------- Helper ----------

def get_saved_sessions():
    with sqlite3.connect(app_module.DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        sessions = conn.execute(
            "SELECT * FROM focus_sessions"
        ).fetchall()

        return [dict(session) for session in sessions]


# ---------- Task and Timer Integration ----------

def test_focus_session_with_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.post(
        "/api/focus-sessions",
        json={
            "session_id": "session-1",
            "task_id": task["id"]
        }
    )

    assert response.status_code == 200

    sessions = get_saved_sessions()

    assert len(sessions) == 1
    assert sessions[0]["task_id"] == task["id"]
    assert sessions[0]["duration_minutes"] == 25


def test_focus_session_without_task(authenticated_client):
    response = authenticated_client.post(
        "/api/focus-sessions",
        json={"session_id": "session-2"}
    )

    assert response.status_code == 200

    sessions = get_saved_sessions()

    assert len(sessions) == 1
    assert sessions[0]["task_id"] is None


# ---------- Validation and Security ----------

@pytest.mark.parametrize("invalid_id", [0, -1, "abc", True])
def test_invalid_task_id(authenticated_client, invalid_id):
    response = authenticated_client.post(
        "/api/focus-sessions",
        json={
            "session_id": "invalid-task-session",
            "task_id": invalid_id
        }
    )

    assert response.status_code == 400
    assert get_saved_sessions() == []


def test_nonexistent_task(authenticated_client):
    response = authenticated_client.post(
        "/api/focus-sessions",
        json={
            "session_id": "missing-task-session",
            "task_id": 99999
        }
    )

    assert response.status_code == 404
    assert get_saved_sessions() == []


def test_other_users_task(authenticated_client):
    client = authenticated_client
    task = create_sample_task(client)

    client.post("/api/logout")

    response = client.post("/api/register", json={
        "full_name": "Second User",
        "email": "second@example.com",
        "password": "password123"
    })

    assert response.status_code == 201

    response = client.post(
        "/api/focus-sessions",
        json={
            "session_id": "unauthorized-session",
            "task_id": task["id"]
        }
    )

    assert response.status_code == 404
    assert get_saved_sessions() == []


def test_session_requires_login(client):
    response = client.post(
        "/api/focus-sessions",
        json={"session_id": "unauthenticated-session"}
    )

    assert response.status_code == 401
    assert get_saved_sessions() == []


# ---------- Session Persistence ----------

def test_duplicate_focus_session(authenticated_client):
    task = create_sample_task(authenticated_client)

    session_data = {
        "session_id": "duplicate-session",
        "task_id": task["id"]
    }

    first = authenticated_client.post(
        "/api/focus-sessions",
        json=session_data
    )

    second = authenticated_client.post(
        "/api/focus-sessions",
        json=session_data
    )

    assert first.status_code == 200
    assert second.status_code == 200

    sessions = get_saved_sessions()

    assert len(sessions) == 1
    assert sessions[0]["task_id"] == task["id"]


def test_session_preserved_after_task_deletion(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.post(
        "/api/focus-sessions",
        json={
            "session_id": "deleted-task-session",
            "task_id": task["id"]
        }
    )

    assert response.status_code == 200

    response = authenticated_client.delete(
        f"/api/tasks/{task['id']}"
    )

    assert response.status_code == 200

    sessions = get_saved_sessions()

    assert len(sessions) == 1
    assert sessions[0]["task_id"] is None
    assert sessions[0]["duration_minutes"] == 25
