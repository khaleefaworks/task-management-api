# Task Management API

Frappe v16 stores tasks, IDs and timestamps in the site database. The DocType is called `Managed Task` to avoid a clash with ERPNext's `Task`.

## Install

Run from a v16 Bench. Skip the first command if the site already exists.

```bash
bench new-site tasks.localhost
bench get-app task_manager https://github.com/khaleefaworks/task-management-api.git
bench --site tasks.localhost install-app task_manager
bench use tasks.localhost
read -rs -p "API key: " TASK_API_KEY
export TASK_API_KEY
bench start
```

Use a private, randomly generated key. POST, PUT and DELETE require it in `X-API-Key`. Without a configured key, the server rejects all writes. GET is public and includes assignee emails.

## Create and find a task

In a second terminal, enter the same key from the Bench directory.

```bash
read -rs -p "API key: " TASK_API_KEY
export TASK_API_KEY
export TASK_SITE=http://tasks.localhost:8000
url="$TASK_SITE/api/method/task_manager.api.tasks"

curl -H "X-API-Key: $TASK_API_KEY" -H "Content-Type: application/json" \
  -d '{"title":"Review notes","priority":"High"}' "$url"

curl "$url?priority=High&status=To%20Do&search=notes&page=1&page_size=10"
```

Only `title` is required. Status defaults to `To Do` and also accepts `In Progress` or `Done`. Priority defaults to `Medium` and also accepts `Low` or `High`. Optional fields are `description`, `assignee_email` and `due_date` (YYYY-MM-DD).

Append `?id=<id>` to the URL to read (GET), replace (PUT) or delete (DELETE) a task. PUT resets omitted fields to their defaults.

## Tests

With the server running, use the second terminal. Tests create and clean up their own tasks.

```bash
env/bin/python apps/task_manager/test_tasks.py -v
```
