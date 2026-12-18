import sqlite3
from contextlib import closing
from datetime import datetime, timezone


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    return db


def create_table(path):
    with closing(connect(path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL,
                priority TEXT NOT NULL,
                assignee_email TEXT,
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        db.commit()


def add_task(path, task):
    data = task.model_dump(mode="json")
    data["now"] = datetime.now(timezone.utc).isoformat()

    sql = """
        INSERT INTO tasks (title, description, status, priority, assignee_email,
                           due_date, created_at, updated_at)
        VALUES (:title, :description, :status, :priority, :assignee_email,
                :due_date, :now, :now)
        RETURNING *
    """
    with closing(connect(path)) as db:
        row = db.execute(sql, data).fetchone()
        db.commit()
        return dict(row)


def get_task(path, task_id):
    with closing(connect(path)) as db:
        row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            return None
        return dict(row)


def list_tasks(path, status, priority, search, page, page_size):
    filters = []
    values = []

    if status:
        filters.append("status = ?")
        values.append(status)

    if priority:
        filters.append("priority = ?")
        values.append(priority)

    if search:
        filters.append("instr(lower(title), lower(?)) > 0")
        values.append(search.strip())

    where = ""
    if filters:
        where = " WHERE " + " AND ".join(filters)

    count_sql = "SELECT COUNT(*) FROM tasks" + where
    tasks_sql = "SELECT * FROM tasks" + where + " ORDER BY id DESC LIMIT ? OFFSET ?"
    offset = (page - 1) * page_size

    with closing(connect(path)) as db:
        db.execute("BEGIN")
        total = db.execute(count_sql, values).fetchone()[0]
        rows = db.execute(tasks_sql, values + [page_size, offset]).fetchall()

    items = []
    for row in rows:
        items.append(dict(row))

    return {"items": items, "total": total, "page": page, "page_size": page_size}


def update_task(path, task_id, task):
    data = task.model_dump(mode="json")
    data["id"] = task_id
    data["now"] = datetime.now(timezone.utc).isoformat()

    sql = """
        UPDATE tasks SET
            title = :title,
            description = :description,
            status = :status,
            priority = :priority,
            assignee_email = :assignee_email,
            due_date = :due_date,
            updated_at = :now
        WHERE id = :id
        RETURNING *
    """
    with closing(connect(path)) as db:
        row = db.execute(sql, data).fetchone()
        db.commit()
        if row is None:
            return None
        return dict(row)


def delete_task(path, task_id):
    with closing(connect(path)) as db:
        result = db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        db.commit()
        return result.rowcount
