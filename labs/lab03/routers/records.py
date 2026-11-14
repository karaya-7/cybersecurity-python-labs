"""Маршрути /records."""

import sqlite3

from fastapi import APIRouter, HTTPException, Query

from .. import repository
from ..config import VALUE_MAX, VALUE_MIN
from ..schemas import RecordCreate, RecordRead, RecordReplace

router = APIRouter(prefix="/records", tags=["records"])


@router.get("", response_model=list[RecordRead], summary="Список записів")
def list_records(
    category_id: int | None = Query(default=None, gt=0),
    status: str | None = Query(default=None),
    min_value: float | None = Query(default=None, ge=VALUE_MIN, le=VALUE_MAX),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return repository.list_records(
        category_id, status, min_value, q, limit, offset
    )


@router.get("/{record_id}", response_model=RecordRead, summary="Один запис")
def get_record(record_id: int):
    record = repository.get_record(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Запис не знайдено")
    return record


@router.post(
    "", response_model=RecordRead, status_code=201, summary="Створити запис"
)
def create_record(payload: RecordCreate):
    if not repository.category_exists(payload.category_id):
        raise HTTPException(status_code=404, detail="Категорію не знайдено")
    try:
        return repository.create_record(payload.model_dump())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="Запис із таким code вже існує"
        ) from exc


@router.put(
    "/{record_id}", response_model=RecordRead, summary="Повна заміна запису"
)
def replace_record(record_id: int, payload: RecordReplace):
    if not repository.category_exists(payload.category_id):
        raise HTTPException(status_code=404, detail="Категорію не знайдено")
    try:
        record = repository.replace_record(record_id, payload.model_dump())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="Запис із таким code вже існує"
        ) from exc
    if record is None:
        raise HTTPException(status_code=404, detail="Запис не знайдено")
    return record


@router.delete("/{record_id}", status_code=204, summary="Видалити запис")
def delete_record(record_id: int):
    if not repository.delete_record(record_id):
        raise HTTPException(status_code=404, detail="Запис не знайдено")


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=201,
    summary="Пакетне створення (атомарно)",
)
def bulk_create(payload: list[RecordCreate]):
    if not 1 <= len(payload) <= 100:
        raise HTTPException(
            status_code=422, detail="Кількість елементів 1..100"
        )
    for item in payload:
        if not repository.category_exists(item.category_id):
            raise HTTPException(
                status_code=404, detail="Категорію не знайдено"
            )
    codes = [p.code for p in payload]
    if len(codes) != len(set(codes)):
        raise HTTPException(status_code=409, detail="Дублікат code у пакеті")
    try:
        return repository.bulk_create_records(
            [p.model_dump() for p in payload]
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="Дублікат code з базою"
        ) from exc
