"""Маршрути /categories."""

import sqlite3

from fastapi import APIRouter, HTTPException

from .. import repository
from ..schemas import CategoryCreate, CategoryRead

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead], summary="Список категорій")
def list_categories():
    return repository.list_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=201,
    summary="Створити категорію",
)
def create_category(payload: CategoryCreate):
    try:
        return repository.create_category(payload.name)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="Категорія з такою назвою вже існує"
        ) from exc


@router.delete(
    "/{category_id}", status_code=204, summary="Видалити порожню категорію"
)
def delete_category(category_id: int):
    if not repository.category_exists(category_id):
        raise HTTPException(status_code=404, detail="Категорію не знайдено")
    if repository.category_has_records(category_id):
        raise HTTPException(status_code=409, detail="Категорія містить записи")
    repository.delete_category(category_id)
