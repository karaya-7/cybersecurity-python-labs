"""FastAPI-застосунок ЛР №3: облік навантаження серверних ресурсів."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

from .config import THRESHOLD, UNIT, VALUE_MAX, VALUE_MIN
from .database import initialize_database
from .routers import categories, records

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
LOG = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ініціалізувати БД під час старту застосунку."""
    initialize_database()
    LOG.info("Базу ініціалізовано")
    yield


app = FastAPI(
    title="Lab 03 — Server Resource Load Monitor",
    description=(
        f"Сервіс обліку вимірювань навантаження серверних ресурсів. "
        f"Одиниця вимірювання: {UNIT}. "
        f"Поріг підвищеного навантаження: {THRESHOLD} % {UNIT}. "
        f"Допустимий діапазон value: {VALUE_MIN}–{VALUE_MAX}."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/ping", tags=["meta"])
def ping() -> dict:
    return {"status": "ok"}


@app.get("/student", tags=["meta"])
def student() -> dict:
    return {
        "student_name": STUDENT_NAME,
        "group_name": GROUP_NAME,
        "variant_number": VARIANT_NUMBER,
    }


app.include_router(categories.router)
app.include_router(records.router)
