import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


Status = Literal["To Do", "In Progress", "Done"]
Priority = Literal["Low", "Medium", "High"]


class TaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    status: Status = "To Do"
    priority: Priority = "Medium"
    assignee_email: EmailStr | None = None
    due_date: date | None = None

    @field_validator("due_date", mode="before")
    @classmethod
    def check_date_format(cls, value):
        if value is None:
            return None
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", str(value)):
            raise ValueError("Expected YYYY-MM-DD")
        return value


class Task(TaskInput):
    id: int
    created_at: datetime
    updated_at: datetime


class TaskPage(BaseModel):
    items: list[Task]
    total: int
    page: int
    page_size: int
