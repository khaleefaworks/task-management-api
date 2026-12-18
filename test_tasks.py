import json
import os
import unittest
import uuid
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = os.getenv("TASK_SITE", "http://localhost:8000") + "/api/method/task_manager.api.tasks"


def request(method, data=None, key=True, **params):
    headers = {"Content-Type": "application/json"}
    if key and method != "GET":
        headers["X-API-Key"] = os.environ["TASK_API_KEY"]
    body = json.dumps(data).encode() if data is not None else None
    url = URL + "?" + urlencode(params)
    try:
        response = urlopen(Request(url, body, headers, method=method), timeout=15)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        return response.status, json.loads(raw) if raw else None


class TestTasks(unittest.TestCase):
    def setUp(self):
        self.title = "Review " + uuid.uuid4().hex

    def create(self, priority="High"):
        data = {"title": self.title, "priority": priority, "due_date": "2028-02-29"}
        status, task = request("POST", data)
        self.assertEqual(status, 201, task)
        self.addCleanup(request, "DELETE", id=task["id"])
        return task

    def test_create_and_read(self):
        task = self.create()
        self.assertEqual(task["status"], "To Do")
        self.assertTrue(task["created_at"])
        self.assertEqual(request("GET", id=task["id"]), (200, task))

    def test_validation(self):
        for data in [{"title": " "}, {"title": self.title, "due_date": "2027-02-29"},
                     {"title": self.title, "assignee_email": "invalid"}]:
            status, result = request("POST", data)
            self.assertEqual(status, 422, result)
            self.assertIn("message", result["error"])

    def test_filters(self):
        high = self.create()
        self.create("Low")
        status, page = request("GET", search=self.title, status="To Do", priority="High")
        self.assertEqual(status, 200, page)
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["id"], high["id"])
        status, page = request("GET", search=self.title, page=2, page_size=1)
        self.assertEqual(status, 200, page)
        self.assertEqual(page["total"], 2)
        self.assertEqual(len(page["items"]), 1)
        self.assertEqual(page["items"][0]["id"], high["id"])

    def test_unauthorized(self):
        for method in ["POST", "PUT", "DELETE"]:
            status, result = request(method, {"title": self.title}, key=False)
            self.assertEqual(status, 401, result)
            self.assertIn("message", result["error"])

    def test_invalid_filters(self):
        for params in [{"page": 0}, {"page_size": 101}, {"status": "Pending"}, {"priority": "Urgent"}]:
            status, result = request("GET", **params)
            self.assertEqual(status, 422, result)
            self.assertIn("message", result["error"])

    def test_fields(self):
        data = {
            "title": self.title,
            "description": "Check examples",
            "status": "In Progress",
            "assignee_email": "dev@example.com",
            "due_date": "2028-02-29",
        }
        status, task = request("POST", data)
        self.assertEqual(status, 201, task)
        self.addCleanup(request, "DELETE", id=task["id"])
        status, saved = request("GET", id=task["id"])
        self.assertEqual(status, 200, saved)
        for field in data:
            self.assertEqual(saved[field], data[field])
        self.assertEqual(saved["priority"], "Medium")
        self.assertTrue(saved["updated_at"])

    def test_update_and_delete(self):
        task = self.create()
        data = {"title": self.title, "status": "Done"}
        status, updated = request("PUT", data, id=task["id"])
        self.assertEqual(status, 200, updated)
        self.assertEqual(updated["status"], "Done")
        self.assertEqual(request("DELETE", id=task["id"]), (204, None))
        self.assertEqual(request("GET", id=task["id"])[0], 404)


if __name__ == "__main__":
    unittest.main()
