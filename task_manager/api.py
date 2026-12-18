import json
import os
import re
import secrets
from datetime import date

import frappe
from werkzeug.wrappers import Response

DOCTYPE = "Managed Task"
FIELDS = ["title", "description", "status", "priority", "assignee_email", "due_date"]


def reply(data, status=200):
    return Response(json.dumps(data, default=str), status, mimetype="application/json")


def error(message, status):
    return reply({"error": {"message": message}}, status)


def authorized():
    expected = os.getenv("TASK_API_KEY", "")
    supplied = frappe.get_request_header("X-API-Key") or ""
    return bool(expected.strip()) and secrets.compare_digest(expected.encode(), supplied.encode())


def check_choice(field, value):
    options = frappe.get_meta(DOCTYPE).get_field(field).options.splitlines()
    if value not in options:
        raise ValueError(f"Invalid {field}")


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

    status = data.get("status", "To Do")
    priority = data.get("priority", "Medium")
    check_choice("status", status)
    check_choice("priority", priority)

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
        "status": status,
        "priority": priority,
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
    for field in ("status", "priority"):
        if field in args:
            check_choice(field, args[field])
            filters[field] = args[field]

    search = args.get("search", "").strip()
    if search:
        search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters["title"] = ["like", f"%{search}%"]

    rows = frappe.get_all(
        DOCTYPE,
        fields=FIELDS + ["name", "creation", "modified"],
        filters=filters,
        order_by="creation desc, name desc",
        limit_start=(page - 1) * size,
        limit_page_length=size,
    )
    total = frappe.db.count(DOCTYPE, filters=filters)
    return reply({
        "items": [serialize(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": size,
    })


def get_task(task_id):
    if not task_id or not re.fullmatch("[a-zA-Z0-9]+", task_id):
        raise ValueError("A valid task ID is required")
    return frappe.get_doc(DOCTYPE, task_id)


@frappe.whitelist(allow_guest=True, methods=["GET", "POST", "PUT", "DELETE"])
def tasks():
    request = frappe.request
    method = request.method
    task_id = request.args.get("id")

    if method != "GET" and not authorized():
        return error("Missing or invalid API key", 401)

    try:
        if method == "GET":
            if task_id is None:
                return list_tasks(request.args)
            return reply(serialize(get_task(task_id)))

        if method == "POST":
            if task_id is not None:
                return error("The server assigns the task ID", 422)
            data = validate(request.get_json(silent=True))
            task = frappe.new_doc(DOCTYPE)
            task.update(data)
            task.insert(ignore_permissions=True)
            return reply(serialize(task), 201)

        task = get_task(task_id)
        if method == "DELETE":
            frappe.delete_doc(DOCTYPE, task.name, ignore_permissions=True)
            return Response(status=204)

        task.update(validate(request.get_json(silent=True)))
        task.save(ignore_permissions=True)
        return reply(serialize(task))
    except frappe.DoesNotExistError:
        return error("Task not found", 404)
    except (ValueError, frappe.ValidationError) as exc:
        frappe.db.rollback()
        return error(str(exc), 422)
