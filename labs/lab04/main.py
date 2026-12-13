"""Командний інтерфейс: перегляд запису CVE з NVD і формування JSON-звіту.

Запуск:
    python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
    python -m labs.lab04.main --cve CVE-2021-44228
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")

EXIT_OK = 0
EXIT_DATA_ERROR = 1
EXIT_USAGE_ERROR = 2


def cve_id_type(value: str) -> str:
    """Тип argparse: повний збіг з CVE-YYYY-NNNN(...), з урахуванням регістру."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"неправильний ідентифікатор {value!r}; очікується формат CVE-YYYY-NNNN"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab04.main",
        description="Перегляд запису CVE з NVD та аналіз за правилом варіанта.",
    )
    parser.add_argument(
        "--cve", required=True, type=cve_id_type, help="ідентифікатор CVE"
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="шлях до локальної відповіді NVD (JSON); без мережевих запитів",
    )
    return parser


def load_response(path: Path | str) -> Any:
    """Читає UTF-8 JSON-файл із відповіддю NVD.

    Raises:
        OSError: файл не вдалося прочитати.
        UnicodeDecodeError: файл не в UTF-8.
        json.JSONDecodeError: вміст не є коректним JSON.
    """
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _error(message: str) -> None:
    print(f"Помилка: {message}", file=sys.stderr)


def _variant_is_valid(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 15


def _obtain_payload(args: argparse.Namespace) -> tuple[Any, bool]:
    """Повертає (payload, успіх). Повідомлення про помилки пише у stderr."""
    if args.input is not None:
        try:
            return load_response(args.input), True
        except FileNotFoundError:
            _error(f"файл не знайдено: {args.input}")
        except UnicodeDecodeError:
            _error(f"файл {args.input} не є текстом у кодуванні UTF-8")
        except json.JSONDecodeError as exc:
            _error(f"файл {args.input} містить некоректний JSON (рядок {exc.lineno})")
        except OSError as exc:
            _error(f"не вдалося прочитати файл {args.input} ({exc.strerror})")
        return None, False

    try:
        return api_client.fetch_response(args.cve), True
    except requests.exceptions.Timeout:
        _error("перевищено час очікування відповіді NVD")
    except requests.exceptions.ConnectionError:
        _error("не вдалося з'єднатися з NVD")
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "невідомий"
        _error(f"NVD повернув HTTP-помилку, статус {status}")
    except api_client.UnexpectedStatusError as exc:
        _error(f"неочікуваний HTTP-статус {exc.status_code} (очікувався 200)")
    except requests.exceptions.JSONDecodeError:
        _error("відповідь NVD не є коректним JSON")
    except requests.exceptions.RequestException:
        _error("запит до NVD не виконано")
    return None, False


def main(argv: list[str] | None = None) -> int:
    """Точка входу CLI. Повертає код завершення 0, 1 або 2."""
    args = build_parser().parse_args(argv)

    variant = VARIANT_NUMBER
    if not _variant_is_valid(variant):
        _error("VARIANT_NUMBER у shared/student.py має бути цілим числом від 1 до 15")
        return EXIT_USAGE_ERROR

    payload, ok = _obtain_payload(args)
    if not ok:
        return EXIT_DATA_ERROR

    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, variant)
    except ValueError as exc:
        _error(f"некоректні дані NVD: {exc}")
        return EXIT_DATA_ERROR

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
