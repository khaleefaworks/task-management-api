import secrets
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

import database
from models import Priority, Status, Task, TaskInput, TaskPage


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    api_key: SecretStr
    database_path: str = "tasks.sqlite3"


TaskId = Annotated[int, Path(gt=0, le=2**63 - 1)]
key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def error_response(status, message, details=None, headers=None):
    body = {"error": {"message": message, "details": details or []}}
    return JSONResponse(content=body, status_code=status, headers=headers)


def create_app(settings=None):
    if settings is None:
        settings = Settings()

    api_key = settings.api_key.get_secret_value()
    if not api_key.strip() or not api_key.isascii() or not api_key.isprintable():
        raise ValueError("Set API_KEY to a nonempty printable ASCII key")

    path = settings.database_path
    database.create_table(path)
    app = FastAPI(title="Task Management API")

    def check_api_key(key=Depends(key_header)):
        if not key or not secrets.compare_digest(key.encode(), api_key.encode()):
            raise HTTPException(
                status_code=401,
                detail="Missing or invalid API key",
                headers={"WWW-Authenticate": "APIKey"},
            )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request, error):
        return error_response(error.status_code, error.detail, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request, error):
        details = []
        for problem in error.errors():
            field = ".".join(map(str, problem["loc"]))
            details.append({"field": field, "message": problem["msg"]})
        return error_response(422, "Invalid request", details)

    @app.exception_handler(Exception)
    async def handle_server_error(request, error):
        return error_response(500, "Internal server error")

    @app.post("/tasks", status_code=201, dependencies=[Depends(check_api_key)])
    def create_task(task: TaskInput, response: Response) -> Task:
        saved_task = database.add_task(path, task)
        response.headers["Location"] = f"/tasks/{saved_task['id']}"
        return saved_task

    @app.get("/tasks")
    def list_tasks(
        status: Status | None = None,
        priority: Priority | None = None,
        search: str = Query("", max_length=200),
        page: int = Query(1, ge=1, le=1_000_000),
        page_size: int = Query(20, ge=1, le=100),
    ) -> TaskPage:
        return database.list_tasks(path, status, priority, search, page, page_size)

    @app.get("/tasks/{task_id}")
    def get_task(task_id: TaskId) -> Task:
        task = database.get_task(path, task_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        return task

    @app.put("/tasks/{task_id}", dependencies=[Depends(check_api_key)])
    def update_task(task_id: TaskId, task: TaskInput) -> Task:
        updated_task = database.update_task(path, task_id, task)
        if updated_task is None:
            raise HTTPException(404, "Task not found")
        return updated_task

    @app.delete("/tasks/{task_id}", status_code=204, dependencies=[Depends(check_api_key)])
    def delete_task(task_id: TaskId):
        deleted_count = database.delete_task(path, task_id)
        if deleted_count == 0:
            raise HTTPException(404, "Task not found")
        return Response(status_code=204)

    return app
