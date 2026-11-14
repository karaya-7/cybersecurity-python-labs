"""FastAPI-застосунок ЛР №3 (Варіант 10)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

from .config import THRESHOLD, UNIT
from .database import initialize_database
from .routers import categories, records


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Lab 03 — Server Resource Load Monitor",
    description=f"Облік навантаження серверних ресурсів. Одиниця: {UNIT}. "
    f"Поріг: {THRESHOLD}%.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(categories.router)
app.include_router(records.router)


@app.get("/ping", summary="Перевірка доступності")
def ping() -> dict:
    return {"status": "ok"}


@app.get("/student", summary="Дані студента")
def student() -> dict:
    return {
        "student_name": STUDENT_NAME,
        "group_name": GROUP_NAME,
        "variant_number": VARIANT_NUMBER,
    }
