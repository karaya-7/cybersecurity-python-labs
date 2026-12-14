"""Очищення первинної таблиці, групові зведення, NumPy-показники та кореляція.

Функції модуля працюють лише з переданими таблицями: не читають і не записують
файлів, нічого не друкують і не змінюють вхідних DataFrame.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from labs.lab05.parsing import RAW_COLUMNS

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_MARKERS = frozenset({"", "—"})
DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"
MIN_PAIRS = 3

CLEAN_COLUMNS = [
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
    "source_file",
    "card_index",
]
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


class AnalysisError(Exception):
    """Обчислення дало NaN чи нескінченність або порушено баланс кількостей."""


@dataclass(frozen=True)
class CleaningResult:
    """Результат очищення: чиста таблиця, відхилені рядки та показники якості."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    quality: dict[str, int]


def _to_number(text: pd.Series) -> pd.Series:
    """Рядки -> float: прибирає крайні пробіли, кому замінює крапкою; помилка -> NaN."""
    normalized = text.str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(normalized, errors="coerce").astype(float)


def _invalid_number(values: pd.Series) -> pd.Series:
    """Маска непридатних чисел: не число, NaN, нескінченність або від'ємне."""
    finite = np.isfinite(values.to_numpy(dtype=float))
    return ~pd.Series(finite, index=values.index) | (values < 0)


def clean_records(raw: pd.DataFrame) -> CleaningResult:
    """Застосовує правила очищення розділу 3.3 до первинної таблиці.

    Порядок: обов'язкові поля -> числа x та y -> відхилення непридатних рядків
    -> видалення дублікатів за record_id (залишається перша поява в порядку
    рядків таблиці, тобто page_1.html, потім page_2.html).

    Raises:
        AnalysisError: не виконується raw = rejected + duplicate + clean.
    """
    table = raw.reindex(columns=RAW_COLUMNS).copy()
    for column in ("record_id", "observed_at", "group", "x", "y"):
        table[column] = table[column].fillna("").astype(str).str.strip()

    dates = pd.to_datetime(
        table["observed_at"], format="%Y-%m-%d", errors="coerce"
    )
    date_format_ok = table["observed_at"].str.fullmatch(DATE_PATTERN)
    x_values = _to_number(table["x"])
    y_missing = table["y"].isin(MISSING_Y_MARKERS)
    y_values = _to_number(table["y"].where(~y_missing, ""))

    checks = [
        (table["record_id"] == "", "порожній record_id"),
        (table["observed_at"] == "", "відсутня дата observed_at"),
        (~date_format_ok | dates.isna(), "некоректна дата observed_at"),
        (table["group"] == "", "відсутня група"),
        (~table["group"].isin(GROUPS), "невідома група"),
        (table["x"] == "", "відсутнє значення x"),
        (x_values < 0, "від'ємне значення x"),
        (_invalid_number(x_values), "некоректне числове значення x"),
        (~y_missing & (y_values < 0), "від'ємне значення y"),
        (
            ~y_missing & _invalid_number(y_values),
            "некоректне числове значення y",
        ),
    ]
    reason = pd.Series(
        np.select(
            [mask.fillna(True).to_numpy(dtype=bool) for mask, _ in checks],
            [text for _, text in checks],
            default="",
        ),
        index=table.index,
    )
    bad = reason != ""

    rejected = raw.reindex(columns=RAW_COLUMNS).loc[bad].copy()
    rejected["reason"] = reason[bad]

    valid = table.loc[~bad].copy()
    valid["observed_at"] = dates[~bad]
    valid["x"] = x_values[~bad]
    valid["y"] = y_values[~bad].where(~y_missing[~bad])
    duplicated = valid["record_id"].duplicated(keep="first")
    clean = valid.loc[~duplicated, CLEAN_COLUMNS].reset_index(drop=True)
    clean["card_index"] = clean["card_index"].astype(int)

    quality = {
        "raw_count": len(table),
        "rejected_count": int(bad.sum()),
        "duplicate_count": int(duplicated.sum()),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    lost = quality["rejected_count"] + quality["duplicate_count"]
    if quality["raw_count"] != lost + quality["clean_count"]:
        raise AnalysisError(
            "порушено баланс raw = rejected + duplicate + clean"
        )
    return CleaningResult(
        clean=clean, rejected=rejected.reset_index(drop=True), quality=quality
    )


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення за групами: кількості, середнє й медіана відомих y, y >= threshold."""
    if clean.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    grouped = clean.groupby("group", sort=True)
    summary = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    above = clean["y"].ge(threshold) & clean["y"].notna()
    summary["above_count"] = above.groupby(clean["group"]).sum().astype(int)
    return summary.reset_index()[SUMMARY_COLUMNS].sort_values(
        "group", ignore_index=True
    )


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) усіх відомих y; без значень -> None.

    Raises:
        AnalysisError: результат NaN або нескінченність.
    """
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise AnalysisError("масив y містить нескінченні значення")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise AnalysisError(
            "середнє або стандартне відхилення не є скінченним"
        )
    return {"mean_y": mean, "std_y": std}


def pearson(x: pd.Series, y: pd.Series) -> dict[str, Any]:
    """Кореляція Пірсона для повних пар (x, y) з того самого рядка.

    Статуси: insufficient_data (< 3 пар), constant_input (сталий стовпець), ok.

    Raises:
        AnalysisError: бібліотека повернула нескінченний чи невизначений коефіцієнт.
    """
    complete = x.notna() & y.notna()
    x_pairs = x[complete].to_numpy(dtype=float)
    y_pairs = y[complete].to_numpy(dtype=float)
    pairs = int(complete.sum())
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}
    if np.ptp(x_pairs) == 0 or np.ptp(y_pairs) == 0:
        return {"pairs": pairs, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(x_pairs, y_pairs).statistic)
    if not math.isfinite(r):
        raise AnalysisError("коефіцієнт кореляції не є скінченним")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlation_report(clean: pd.DataFrame) -> dict[str, Any]:
    """Кореляція для всього чистого набору та окремо для кожної групи."""
    by_group = {
        str(name): pearson(part["x"], part["y"])
        for name, part in clean.groupby("group", sort=True)
    }
    return {"overall": pearson(clean["x"], clean["y"]), "by_group": by_group}


def build_summary(
    variant: int,
    threshold: float,
    quality: dict[str, int],
    clean: pd.DataFrame,
) -> dict[str, Any]:
    """Збирає вміст summary.json лише з чисел Python і None."""
    return {
        "variant": variant,
        "threshold": threshold,
        "quality": dict(quality),
        "numpy_summary": numpy_summary(clean),
        "correlation": correlation_report(clean),
    }


def top_groups(summary: pd.DataFrame) -> list[str]:
    """Групи з найбільшою кількістю записів y >= T (порожньо, якщо всі нулі)."""
    if summary.empty or summary["above_count"].max() == 0:
        return []
    best = summary["above_count"].max()
    return summary.loc[summary["above_count"] == best, "group"].tolist()
