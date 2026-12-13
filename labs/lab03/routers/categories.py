"""Маршрути для категорій."""

import sqlite3

from fastapi import APIRouter, HTTPException, status

from .. import repository
from ..schemas import CategoryCreate, CategoryRead

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
def list_categories() -> list[dict]:
    return repository.list_categories()


@router.post(
    "", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
def create_category(payload: CategoryCreate) -> dict:
    try:
        return repository.create_category(payload.name)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категорія з такою назвою вже існує",
        ) from exc


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int) -> None:
    if not repository.category_exists(category_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Категорію не знайдено",
        )
    if repository.category_has_records(category_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категорія містить записи і не може бути видалена",
        )
    try:
        repository.delete_category(category_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категорія містить записи",
        ) from exc
