
import pytest
import app as app_module


# ---------- Test Setup ----------

@pytest.fixture
def client(tmp_path, monkeypatch):
    # Use a temporary database to protect real user data.
    monkeypatch.setattr(
        app_module,
        "DB_PATH",
        tmp_path / "test_tasks.db"
    )

    monkeypatch.setitem(
        app_module.app.config,
        "TESTING",
        True
    )

    app_module.init_db()

    with app_module.app.test_client() as client:
        yield client


@pytest.fixture
def authenticated_client(client):
    response = client.post("/api/register", json={
        "full_name": "Test User",
        "email": "test@example.com",
        "password": "password123"
    })

    assert response.status_code == 201

    return client


def create_sample_task(client, **changes):
    task_data = {
        "title": "Study for final exam",
        "description": "Review notes",
        "priority": "High",
        "due_date": "2026-12-08"
    }

    task_data.update(changes)

    response = client.post("/api/tasks", json=task_data)

    assert response.status_code == 201

    return response.get_json()["task"]


# ---------- Task Creation ----------

def test_create_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    assert task["title"] == "Study for final exam"
    assert task["priority"] == "High"
    assert task["completed"] == 0


def test_get_tasks(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.get("/api/tasks")

    assert response.status_code == 200
    assert len(response.get_json()["tasks"]) == 1
    assert response.get_json()["tasks"][0]["id"] == task["id"]


# ---------- Input Validation ----------

def test_empty_title(authenticated_client):
    response = authenticated_client.post(
        "/api/tasks",
        json={"title": ""}
    )

    assert response.status_code == 400


def test_invalid_priority(authenticated_client):
    response = authenticated_client.post("/api/tasks", json={
        "title": "Test task",
        "priority": "Urgent"
    })

    assert response.status_code == 400


def test_invalid_due_date(authenticated_client):
    response = authenticated_client.post("/api/tasks", json={
        "title": "Test task",
        "due_date": "2026-02-30"
    })

    assert response.status_code == 400


# ---------- Edit and Delete ----------

def test_edit_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.put(
        f"/api/tasks/{task['id']}",
        json={
            "title": "Updated task",
            "priority": "Low"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["task"]["title"] == "Updated task"
    assert response.get_json()["task"]["priority"] == "Low"


def test_delete_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.delete(
        f"/api/tasks/{task['id']}"
    )

    assert response.status_code == 200

    response = authenticated_client.get("/api/tasks")

    assert response.get_json()["tasks"] == []


# ---------- Completion ----------

def test_complete_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    response = authenticated_client.patch(
        f"/api/tasks/{task['id']}/complete",
        json={"completed": True}
    )

    assert response.status_code == 200
    assert response.get_json()["task"]["completed"] == 1


def test_reopen_task(authenticated_client):
    task = create_sample_task(authenticated_client)

    authenticated_client.patch(
        f"/api/tasks/{task['id']}/complete",
        json={"completed": True}
    )

    response = authenticated_client.patch(
        f"/api/tasks/{task['id']}/complete",
        json={"completed": False}
    )

    assert response.status_code == 200
    assert response.get_json()["task"]["completed"] == 0


# ---------- Sorting ----------

def test_sort_by_priority(authenticated_client):
    create_sample_task(authenticated_client, priority="Low")
    create_sample_task(authenticated_client, priority="High")
    create_sample_task(authenticated_client, priority="Medium")

    response = authenticated_client.get(
        "/api/tasks?sort=priority"
    )

    priorities = [
        task["priority"]
        for task in response.get_json()["tasks"]
    ]

    assert response.status_code == 200
    assert priorities == ["High", "Medium", "Low"]


def test_sort_by_due_date(authenticated_client):
    create_sample_task(
        authenticated_client,
        due_date="2026-12-10"
    )

    create_sample_task(
        authenticated_client,
        due_date="2026-12-06"
    )

    create_sample_task(
        authenticated_client,
        due_date="2026-12-08"
    )

    response = authenticated_client.get(
        "/api/tasks?sort=due_date"
    )

    dates = [
        task["due_date"]
        for task in response.get_json()["tasks"]
    ]

    assert response.status_code == 200
    assert dates == [
        "2026-12-06",
        "2026-12-08",
        "2026-12-10"
    ]


# ---------- Authentication and Security ----------

def test_unauthenticated_access(client):
    response = client.get("/api/tasks")

    assert response.status_code == 401


def test_account_isolation(authenticated_client):
    client = authenticated_client
    task = create_sample_task(client)

    client.post("/api/logout")

    response = client.post("/api/register", json={
        "full_name": "Second User",
        "email": "second@example.com",
        "password": "password123"
    })

    assert response.status_code == 201

    response = client.get("/api/tasks")
    assert response.get_json()["tasks"] == []

    response = client.put(
        f"/api/tasks/{task['id']}",
        json={"title": "Unauthorized change"}
    )

    assert response.status_code == 404

    response = client.patch(
        f"/api/tasks/{task['id']}/complete",
        json={"completed": True}
    )

    assert response.status_code == 404

    response = client.delete(
        f"/api/tasks/{task['id']}"
    )

    assert response.status_code == 404


# ---------- Data Persistence ----------

def test_task_persistence(authenticated_client):
    client = authenticated_client
    task = create_sample_task(client)

    client.post("/api/logout")

    response = client.post("/api/login", json={
        "email": "test@example.com",
        "password": "password123"
    })

    assert response.status_code == 200

    response = client.get("/api/tasks")
    saved_tasks = response.get_json()["tasks"]

    assert len(saved_tasks) == 1
    assert saved_tasks[0]["id"] == task["id"]
