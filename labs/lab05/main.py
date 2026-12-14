"""CLI ЛР №5: дві HTML-сторінки -> чисті дані, зведення, кореляція, summary.json.

Запуск:
    python -m labs.lab05.main --input-dir labs/lab05/data/variant_10 \
        --output-dir labs/lab05/results/run_01
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from labs.lab05 import analysis
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page
from shared.student import VARIANT_NUMBER

INPUT_FILES = ("page_1.html", "page_2.html")

# Реалізовано лише власний варіант (методичка, розділ 5).
VARIANT_SETTINGS: dict[int, dict[str, Any]] = {
    10: {
        "domain": "Енергоспоживання: добове спостереження будівлі",
        "x": "Кількість активних приладів",
        "y": "Споживання, кВт·год",
        "threshold": 20,
    },
}

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


class InputError(Exception):
    """Вхідні файли відсутні, не читаються або не в UTF-8."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab05.main",
        description="Аналіз HTML-сторінок вимірювань за правилами ЛР №5.",
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="каталог із page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="новий або порожній каталог для результатів",
    )
    return parser


def read_pages(input_dir: Path) -> pd.DataFrame:
    """Читає page_1.html і page_2.html (UTF-8) у визначеному порядку та розбирає їх."""
    records: list[dict[str, object]] = []
    for name in INPUT_FILES:
        path = input_dir / name
        try:
            html = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise InputError(f"файл не знайдено: {path}") from exc
        except UnicodeDecodeError as exc:
            raise InputError(f"файл не є коректним UTF-8: {path}") from exc
        except OSError as exc:
            raise InputError(
                f"не вдалося прочитати {path} ({exc.strerror})"
            ) from exc
        records.extend(parse_page(html, name))
    return pd.DataFrame(records, columns=RAW_COLUMNS)


def check_output_dir(output_dir: Path) -> str | None:
    """Повертає текст помилки, якщо каталог результатів не можна використати."""
    if not output_dir.exists():
        return None
    if not output_dir.is_dir():
        return f"шлях результатів існує і не є каталогом: {output_dir}"
    if any(output_dir.iterdir()):
        return (
            f"каталог результатів не порожній: {output_dir}; "
            "оберіть новий або порожній каталог"
        )
    return None


def write_outputs(
    output_dir: Path,
    cleaning: analysis.CleaningResult,
    summary_table: pd.DataFrame,
    summary: dict[str, Any],
) -> None:
    """Записує чотири вихідні файли в UTF-8."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cleaning.clean.to_csv(
        output_dir / "clean.csv",
        index=False,
        encoding="utf-8",
        date_format="%Y-%m-%d",
    )
    cleaning.rejected.to_csv(
        output_dir / "rejected.csv", index=False, encoding="utf-8"
    )
    summary_table.to_csv(
        output_dir / "group_summary.csv", index=False, encoding="utf-8"
    )
    text = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
    (output_dir / "summary.json").write_text(text + "\n", encoding="utf-8")


def _error(message: str) -> None:
    print(f"Помилка: {message}", file=sys.stderr)


def conclusion(summary_table: pd.DataFrame, summary: dict[str, Any]) -> str:
    """Короткий текстовий висновок для консолі."""
    threshold = summary["threshold"]
    groups = analysis.top_groups(summary_table)
    if groups:
        best = int(summary_table["above_count"].max())
        lead = f"Найбільше записів із y >= {threshold}: {', '.join(groups)} ({best})."
    else:
        lead = f"Жоден запис не досяг порога y >= {threshold}."
    overall = summary["correlation"]["overall"]
    if overall["status"] == "ok":
        corr = f"Загальна кореляція Пірсона r = {overall['r']:.3f} (повних пар: {overall['pairs']})."
    else:
        corr = f"Загальна кореляція: {overall['status']} (повних пар: {overall['pairs']})."
    return f"{lead} {corr}"


def main(argv: list[str] | None = None) -> int:
    """Точка входу. Коди: 0 — успіх, 1 — помилка даних/запису, 2 — використання."""
    args = build_parser().parse_args(argv)

    settings = VARIANT_SETTINGS.get(VARIANT_NUMBER)
    if isinstance(VARIANT_NUMBER, bool) or settings is None:
        _error(
            f"для VARIANT_NUMBER={VARIANT_NUMBER!r} у shared/student.py "
            "немає налаштувань (реалізовано варіант 10)"
        )
        return EXIT_USAGE
    threshold = settings["threshold"]

    problem = check_output_dir(args.output_dir)
    if problem:
        _error(problem)
        return EXIT_USAGE

    try:
        raw = read_pages(args.input_dir)
        cleaning = analysis.clean_records(raw)
        if cleaning.clean.empty:
            _error("після очищення не залишилося жодного придатного рядка")
            return EXIT_ERROR
        summary_table = analysis.group_summary(cleaning.clean, threshold)
        summary = analysis.build_summary(
            VARIANT_NUMBER, threshold, cleaning.quality, cleaning.clean
        )
    except InputError as exc:
        _error(str(exc))
        return EXIT_ERROR
    except PageStructureError as exc:
        _error(f"неправильна структура сторінки: {exc}")
        return EXIT_ERROR
    except analysis.AnalysisError as exc:
        _error(f"помилка обчислення: {exc}")
        return EXIT_ERROR

    try:
        write_outputs(args.output_dir, cleaning, summary_table, summary)
    except (OSError, ValueError) as exc:
        detail = (
            exc.strerror if isinstance(exc, OSError) and exc.strerror else exc
        )
        _error(
            f"не вдалося записати результати в {args.output_dir} ({detail}); "
            "результат неповний"
        )
        return EXIT_ERROR

    quality = cleaning.quality
    print(
        f"Готово: результати записано в {args.output_dir} "
        f"(карток {quality['raw_count']}, відхилено {quality['rejected_count']}, "
        f"дублікатів {quality['duplicate_count']}, чистих {quality['clean_count']})."
    )
    print(conclusion(summary_table, summary))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
