import json
import os
import re
import secrets
from datetime import date

import frappe
from werkzeug.wrappers import Response

DOCTYPE = "Managed Task"
FIELDS = ["title", "description", "status", "priority", "assignee_email", "due_date"]
STATUSES = ("To Do", "In Progress", "Done")
PRIORITIES = ("Low", "Medium", "High")


def reply(data, status=200):
    return Response(json.dumps(data, default=str), status, mimetype="application/json")


def error(message, status):
    return reply({"error": {"message": message}}, status)


def authorized():
    expected = os.getenv("TASK_API_KEY", "")
    supplied = frappe.get_request_header("X-API-Key") or ""
    return bool(expected.strip()) and secrets.compare_digest(expected.encode(), supplied.encode())


def validate(data):
    if not isinstance(data, dict) or set(data) - set(FIELDS):
        raise ValueError("Send a JSON object with task fields only")

    for field in FIELDS:
        value = data.get(field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{field} must be text")

    title = (data.get("title") or "").strip()
    if not 1 <= len(title) <= 140:
        raise ValueError("Title must contain 1 to 140 characters")

    if data.get("status", "To Do") not in STATUSES:
        raise ValueError("Invalid status")
    if data.get("priority", "Medium") not in PRIORITIES:
        raise ValueError("Invalid priority")

    email = data.get("assignee_email")
    if email and (len(email) > 140 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)):
        raise ValueError("Invalid assignee email")

    due = data.get("due_date")
    if due is not None:
        try:
            if date.fromisoformat(due).isoformat() != due:
                raise ValueError
        except ValueError:
            raise ValueError("Expected a valid date in YYYY-MM-DD format") from None

    return {
        "title": title,
        "description": data.get("description") or "",
        "status": data.get("status", "To Do"),
        "priority": data.get("priority", "Medium"),
        "assignee_email": email or None,
        "due_date": due,
    }


def serialize(task):
    result = {"id": task.name, "created_at": task.creation, "updated_at": task.modified}
    for field in FIELDS:
        result[field] = task.get(field)
    return result


def list_tasks(args):
    try:
        page = int(args.get("page", 1))
        size = int(args.get("page_size", 20))
        if not 1 <= page <= 1000000 or not 1 <= size <= 100:
            raise ValueError
    except ValueError:
        return error("Invalid page or page_size", 422)

    filters = {}
    for field, choices in [("status", STATUSES), ("priority", PRIORITIES)]:
        if field in args:
            if args[field] not in choices:
                return error(f"Invalid {field}", 422)
            filters[field] = args[field]

    search = args.get("search", "").strip()
    if search:
        search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters["title"] = ["like", f"%{search}%"]

    rows = frappe.get_all(
        DOCTYPE, fields=FIELDS + ["name", "creation", "modified"],
        filters=filters, order_by="creation desc, name desc",
        limit_start=(page - 1) * size, limit_page_length=size,
    )
    total = frappe.db.count(DOCTYPE, filters=filters)
    return reply({"items": [serialize(row) for row in rows], "total": total,
                  "page": page, "page_size": size})


@frappe.whitelist(allow_guest=True, methods=["GET", "POST", "PUT", "DELETE"])
def tasks():
    request = frappe.request
    method = request.method
    task_id = request.args.get("id")

    if method != "GET" and not authorized():
        return error("Missing or invalid API key", 401)

    if method == "GET" and task_id is None:
        return list_tasks(request.args)

    if method == "POST":
        if task_id is not None:
            return error("The server assigns the task ID", 422)
        task = frappe.new_doc(DOCTYPE)
    else:
        if not task_id or not re.fullmatch("[a-zA-Z0-9]+", task_id):
            return error("A valid task ID is required", 422)
        try:
            task = frappe.get_doc(DOCTYPE, task_id)
        except frappe.DoesNotExistError:
            return error("Task not found", 404)

    if method == "GET":
        return reply(serialize(task))

    try:
        if method == "DELETE":
            frappe.delete_doc(DOCTYPE, task_id, ignore_permissions=True)
            return Response(status=204)

        data = validate(request.get_json(silent=True))
        task.update(data)
        if method == "POST":
            task.insert(ignore_permissions=True)
            return reply(serialize(task), 201)

        task.save(ignore_permissions=True)
        return reply(serialize(task))
    except (ValueError, frappe.ValidationError) as exc:
        frappe.db.rollback()
        return error(str(exc), 422)

