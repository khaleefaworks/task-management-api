# Task Management API

A FastAPI app for creating, updating, searching and deleting tasks. SQLite stores tasks locally without a separate database server.

## Run locally

From the project folder, run these commands in PowerShell with Python 3.13 installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `API_KEY` in `.env` to a private, randomly generated value, then start the server.

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:create_app --factory --reload
```

## Try the API

Open [Swagger UI](http://127.0.0.1:8000/docs) and select **Authorize** to enter your key. Reads are public. Creating, updating and deleting tasks require the `X-API-Key` header.

Create a task with `POST /tasks`. Only `title` is required. Status defaults to `To Do` and priority to `Medium`.

```json
{
  "title": "Review release notes",
  "priority": "High"
}
```

Find matching tasks with filters and pagination.

```http
GET /tasks?status=To%20Do&priority=High&search=release&page=1&page_size=10
```

Use the returned ID with `GET /tasks/{id}`, `PUT /tasks/{id}` or `DELETE /tasks/{id}`. PUT replaces the full task, so omitted fields reset to their defaults.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
