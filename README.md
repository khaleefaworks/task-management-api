# Task Management API

A standalone FastAPI service backed by SQLite. Python 3.13 includes the SQLite support needed for INSERT and UPDATE RETURNING (SQLite 3.35+).

## Windows setup

Run these commands in PowerShell from the repository root with Python 3.13 installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

For a fresh checkout, generate a development key once. This command preserves any existing configuration by failing if `.env` already exists.

```powershell
.\.venv\Scripts\python.exe -c "import pathlib, secrets; open('.env', 'x').write(pathlib.Path('.env.example').read_text().replace('API_KEY=', 'API_KEY=' + secrets.token_urlsafe(32)))"
```

Keep the key private. The default database location is `tasks.sqlite3` in the project directory. Git ignores both local files.

## Run and test

From the repository root, start the server in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:create_app --factory --reload
```

Visit http://127.0.0.1:8000/docs for interactive requests. Use Authorize to enter the key for writes. The application reads API_KEY and DATABASE_PATH from the environment first, then .env. A missing or blank key prevents startup. SQLite creates the table on first run. Use a writable file path whose parent already exists.

Run the tests independently. They use temporary databases and generated keys.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Example requests

In a second PowerShell window at the project root, run the following in order.

```powershell
$base = 'http://127.0.0.1:8000/tasks'
$key = .\.venv\Scripts\python.exe -c "from main import Settings; print(Settings().api_key.get_secret_value())"
$headers = @{ 'X-API-Key' = $key }
$body = @{
    title = 'Review release notes'
    description = 'Check examples'
    priority = 'High'
    assignee_email = 'dev@example.com'
    due_date = '2027-01-31'
}
$task = Invoke-RestMethod -Method Post -Uri $base -Headers $headers -ContentType 'application/json' -Body ($body | ConvertTo-Json)
$url = "$base/$($task.id)"
Invoke-RestMethod -Uri $url
Invoke-RestMethod -Uri "$base`?status=To%20Do&priority=High&search=release&page=1&page_size=10"
$body.status = 'Done'
Invoke-RestMethod -Method Put -Uri $url -Headers $headers -ContentType 'application/json' -Body ($body | ConvertTo-Json)
Invoke-RestMethod -Method Delete -Uri $url -Headers $headers
```

## API contract and assumptions

| Method | Path | Success |
| --- | --- | --- |
| POST | /tasks | 201 with the saved task and a Location header |
| GET | /tasks/{id} | 200 with one task |
| GET | /tasks | 200 with items, total matching before pagination, page and page_size |
| PUT | /tasks/{id} | 200 with the replacement task |
| DELETE | /tasks/{id} | 204 with an empty body |

- Only title is required. It must contain 1 to 200 characters after trimming. Description defaults to an empty string and allows up to 5,000 characters. Unknown fields are rejected.
- Status accepts To Do (default), In Progress or Done. Priority accepts Low, Medium (default) or High. Both filters use exact values.
- Assignee email and due date are nullable. Dates use YYYY-MM-DD. Past dates are allowed for overdue tasks. IDs and UTC timestamps are assigned by the server.
- PUT replaces all editable fields. Omitted fields return to their defaults. The original ID and creation timestamp are preserved.
- Filters combine with AND. Search matches literal title substrings, ignoring ASCII case. Results use descending ID order. Pages start at 1 and default to 20 items, with a maximum of 100. A page beyond the results returns an empty array.
- Reads are public, including assignee addresses. Writes use one shared X-API-Key. Use synthetic data for public demos. This design assumes a small trusted team and a local database file. FastAPI provides input validation and interactive documentation. SQLite keeps setup independent of a database server. Each write runs in a transaction and list counts and rows share a read snapshot.

Missing or incorrect credentials return 401. Missing tasks return 404. Unsupported methods return 405. Invalid input returns 422 with field details. Unexpected server errors return 500 with a generic message. For example, reading a missing task returns this JSON with HTTP 404.

```json
{"error":{"message":"Task not found","details":[]}}
```
