# Task Management API

A standalone Frappe v16 app. The Managed Task DocType stores tasks in the site database and uses Frappe's IDs and timestamps. Its name avoids a conflict with ERPNext's Task DocType.

## Setup

From a Frappe v16 Bench, run these commands with a development site named `tasks.localhost`. If needed, create it first with `bench new-site tasks.localhost`.

```bash
git clone https://github.com/khaleefaworks/task-management-api.git apps/task_manager
bench pip install -e apps/task_manager
grep -qxF task_manager sites/apps.txt || printf '\ntask_manager\n' >> sites/apps.txt
bench --site tasks.localhost install-app task_manager
bench use tasks.localhost
read -rs -p "API key: " TASK_API_KEY
export TASK_API_KEY
bench start
```

Enter a private, randomly generated key at the prompt. Reads are public, including assignee emails. Writes require the shared key in `X-API-Key` and fail if the server has no key configured.

## Requests

Open a second shell in the Bench folder and enter the same key.

```bash
read -rs -p "API key: " TASK_API_KEY
export TASK_API_KEY
export TASK_SITE=http://tasks.localhost:8000
url="$TASK_SITE/api/method/task_manager.api.tasks"
curl -H "X-API-Key: $TASK_API_KEY" -H "Content-Type: application/json" \
  -d '{"title":"Review notes","priority":"High"}' "$url"
curl "$url?priority=High&status=To%20Do&search=notes&page=1&page_size=10"
```

Use the returned ID in `?id=...` to read (GET), replace (PUT) or delete (DELETE) a task. PUT resets omitted fields to their defaults.

Only `title` is required. Status defaults to To Do and can also be In Progress or Done. Priority defaults to Medium and can also be Low or High. Optional fields are `description`, `assignee_email` and `due_date` (YYYY-MM-DD).

## Tests

Run this in the second shell with the server running. The tests create and delete their own tasks.

```bash
env/bin/python apps/task_manager/test_tasks.py -v
```
