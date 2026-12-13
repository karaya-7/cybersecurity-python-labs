"""Pydantic-моделі запитів і відповідей (Pydantic 2)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .config import VALUE_MAX, VALUE_MIN

Status = Literal["new", "in_progress", "done"]


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=40)


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class RecordCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    code: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=3, max_length=120)
    category_id: int = Field(gt=0)
    value: float = Field(ge=VALUE_MIN, le=VALUE_MAX, allow_inf_nan=False)
    status: Status


class RecordRead(RecordCreate):
    id: int
    category_name: str


class BulkRecordsCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[RecordCreate] = Field(min_length=1, max_length=50)
