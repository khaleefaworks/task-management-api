import secrets

import pytest
from fastapi.testclient import TestClient

from main import Settings, create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        api_key=secrets.token_hex(32),
        database_path=str(tmp_path / "test.sqlite3"),
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def auth(settings):
    return {"X-API-Key": settings.api_key.get_secret_value()}


def test_create_and_read(client, auth, settings):
    data = {
        "title": "  Review PR  ",
        "description": "Check tests",
        "assignee_email": "dev@example.com",
        "due_date": "2028-02-29",
    }
    response = client.post("/tasks", json=data, headers=auth)
    assert response.status_code == 201

    task = response.json()
    assert task["title"] == "Review PR"
    assert task["status"] == "To Do"
    assert task["priority"] == "Medium"
    assert task["created_at"] == task["updated_at"]

    url = response.headers["location"]
    assert url == f"/tasks/{task['id']}"
    with TestClient(create_app(settings)) as restarted:
        assert restarted.get(url).json() == task


def test_update(client, auth):
    data = {"title": "Review PR", "due_date": "2028-02-29"}
    created = client.post("/tasks", json=data, headers=auth)
    url = created.headers["location"]

    changes = {"title": "Reviewed", "status": "Done"}
    response = client.put(url, json=changes, headers=auth)
    assert response.status_code == 200
    updated = response.json()
    assert updated["created_at"] == created.json()["created_at"]
    assert updated["status"] == "Done"
    assert updated["due_date"] is None
    assert client.get(url).json() == updated


def test_delete(client, auth):
    data = {"title": "Remove me"}
    created = client.post("/tasks", json=data, headers=auth)
    url = created.headers["location"]

    response = client.delete(url, headers=auth)
    assert response.status_code == 204
    assert response.content == b""

    missing = client.get(url)
    assert missing.status_code == 404
    assert missing.json()["error"]["message"] == "Task not found"
    assert client.delete(url, headers=auth).status_code == 404
    assert client.put(url, json=data, headers=auth).status_code == 404


@pytest.mark.parametrize("field, value", [
    ("title", "   "),
    ("priority", "Urgent"),
    ("status", "Open"),
    ("assignee_email", "invalid"),
    ("due_date", "2027-02-29"),
    ("due_date", 0),
    ("created_at", "yesterday"),
])
def test_invalid_task(client, auth, field, value):
    data = {"title": "Test"}
    data[field] = value
    response = client.post("/tasks", json=data, headers=auth)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["details"][0]["field"] == "body." + field
    assert client.get("/tasks").json()["total"] == 0


def test_filters_and_pagination(client, auth):
    tasks = [
        {"title": "Fix 10%", "status": "Done", "priority": "High"},
        {"title": "Fix UI", "status": "Done", "priority": "High"},
        {"title": "Fix API", "status": "To Do", "priority": "High"},
        {"title": "Fix typo", "status": "Done", "priority": "Low"},
        {"title": "Deploy", "status": "Done", "priority": "High"},
    ]
    for task in tasks:
        response = client.post("/tasks", json=task, headers=auth)
        assert response.status_code == 201

    filters = {"status": "Done", "priority": "High", "search": "FIX", "page_size": 1}
    first = client.get("/tasks", params=filters).json()
    assert first["total"] == 2
    assert len(first["items"]) == 1
    assert first["items"][0]["title"] == "Fix UI"

    filters["page"] = 2
    second = client.get("/tasks", params=filters).json()
    assert second["total"] == 2
    assert len(second["items"]) == 1
    assert second["items"][0]["title"] == "Fix 10%"

    search = client.get("/tasks", params={"search": "%"})
    assert search.json()["total"] == 1
    assert client.get("/tasks?page=0").status_code == 422
    assert client.get("/tasks?page_size=101").status_code == 422


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "invalid"}])
def test_protected_writes(client, auth, headers):
    created = client.post("/tasks", json={"title": "Original"}, headers=auth)
    url = created.headers["location"]
    data = {"title": "Changed"}

    post = client.post("/tasks", json=data, headers=headers)
    put = client.put(url, json=data, headers=headers)
    delete = client.delete(url, headers=headers)

    for response in [post, put, delete]:
        assert response.status_code == 401
        assert response.json()["error"]["message"]

    assert client.get("/tasks").json()["items"] == [created.json()]
