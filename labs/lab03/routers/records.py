"""Маршрути для записів."""

import sqlite3

from fastapi import APIRouter, HTTPException, Query, status

from .. import repository
from ..config import DEFAULT_LIMIT, MAX_LIMIT
from ..schemas import RecordCreate, RecordRead, Status

router = APIRouter(prefix="/records", tags=["records"])


@router.get("", response_model=list[RecordRead])
def list_records(
    category_id: int | None = Query(default=None, gt=0),
    status_filter: Status | None = Query(default=None, alias="status"),  # noqa: B008
    min_value: float | None = Query(default=None, ge=0, le=100),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    return repository.list_records(
        category_id=category_id,
        status=status_filter,
        min_value=min_value,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.get("/{record_id}", response_model=RecordRead)
def get_record(record_id: int) -> dict:
    record = repository.get_record(record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запис не знайдено",
        )
    return record


@router.post(
    "", response_model=RecordRead, status_code=status.HTTP_201_CREATED
)
def create_record(payload: RecordCreate) -> dict:
    if not repository.category_exists(payload.category_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Категорію не знайдено",
        )
    try:
        return repository.create_record(payload.model_dump())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Порушено унікальність або обмеження даних",
        ) from exc


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
)
def bulk_create(payload: list[RecordCreate]) -> list[dict]:
    if not 1 <= len(payload) <= 100:
        raise HTTPException(
            status_code=422,
            detail="Пакет має містити від 1 до 100 записів",
        )
    codes = [item.code for item in payload]
    if len(codes) != len(set(codes)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пакет містить повторювані code",
        )
    for item in payload:
        if not repository.category_exists(item.category_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Категорію {item.category_id} не знайдено",
            )
    try:
        return repository.bulk_create_records(
            [i.model_dump() for i in payload]
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пакет містить дублікат або порушує обмеження",
        ) from exc


@router.put("/{record_id}", response_model=RecordRead)
def replace_record(record_id: int, payload: RecordCreate) -> dict:
    if not repository.category_exists(payload.category_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Категорію не знайдено",
        )
    try:
        updated = repository.replace_record(record_id, payload.model_dump())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Порушено унікальність або обмеження даних",
        ) from exc
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запис не знайдено",
        )
    return updated


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(record_id: int) -> None:
    if not repository.delete_record(record_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запис не знайдено",
        )
