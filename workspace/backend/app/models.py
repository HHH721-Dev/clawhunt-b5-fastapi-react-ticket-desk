from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

Status = Literal["open", "in_progress", "resolved"]
Priority = Literal["low", "medium", "high"]
Sort = Literal["created_desc", "priority_desc", "updated_desc"]


class TicketOut(BaseModel):
    id: int
    title: str
    description: str
    status: Status
    priority: Priority
    assignee: str
    version: int
    created_at: str
    updated_at: str


class TicketListOut(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int
    pages: int


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    priority: Priority = "medium"
    assignee: str = Field(default="未分配", max_length=40)

    @field_validator("title", mode="before")
    @classmethod
    def title_not_blank(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def description_strip(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return value.strip()

    @field_validator("assignee", mode="before")
    @classmethod
    def assignee_fallback(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip()
        return value or "未分配"


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[Status] = None
    priority: Optional[Priority] = None
    assignee: Optional[str] = Field(default=None, max_length=40)
    version: int = Field(ge=1)

    @field_validator("title", mode="before")
    @classmethod
    def title_not_blank(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def description_strip(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("assignee", mode="before")
    @classmethod
    def assignee_strip(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return value.strip() or "未分配"


class CommentOut(BaseModel):
    id: int
    ticket_id: int
    author: str
    body: str
    created_at: str


class CommentListOut(BaseModel):
    items: list[CommentOut]


class CommentCreate(BaseModel):
    author: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("author", mode="before")
    @classmethod
    def author_not_blank(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            raise ValueError("author must not be blank")
        return value

    @field_validator("body", mode="before")
    @classmethod
    def body_not_blank(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            raise ValueError("body must not be blank")
        return value


class StatsOut(BaseModel):
    by_status: dict[str, int]
    by_priority: dict[str, int]
