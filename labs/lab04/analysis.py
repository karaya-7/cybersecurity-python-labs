"""Перевірка відповіді NVD та аналіз оцінки CVSS v3.1 за правилом варіанта.

Функції модуля працюють лише з переданими аргументами: не читають файлів,
змінних середовища чи часу, не виконують HTTP-запитів, нічого не друкують і не
змінюють отриманих даних. Порушення контракту даних спричиняє ValueError.
"""

from __future__ import annotations

import math
from typing import Any

# variant -> (threshold, field, expected)
RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}

ALLOWED_VALUES: dict[str, frozenset[str]] = {
    "attackVector": frozenset({"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"}),
    "attackComplexity": frozenset({"LOW", "HIGH"}),
    "privilegesRequired": frozenset({"NONE", "LOW", "HIGH"}),
    "userInteraction": frozenset({"NONE", "REQUIRED"}),
    "scope": frozenset({"UNCHANGED", "CHANGED"}),
    "confidentialityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "integrityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "availabilityImpact": frozenset({"NONE", "LOW", "HIGH"}),
}

REJECTED_STATUS = "Rejected"


def _require(condition: bool, message: str) -> None:
    """Піднімає ValueError, якщо умову контракту даних порушено."""
    if not condition:
        raise ValueError(message)


def _optional_string(container: dict[str, Any], key: str, where: str) -> str | None:
    """Повертає None для відсутнього поля або непорожній рядок для наявного."""
    if key not in container:
        return None
    value = container[key]
    _require(
        isinstance(value, str) and bool(value.strip()),
        f"{where}.{key} має бути непорожнім рядком",
    )
    return value


def _is_valid_score(value: Any) -> bool:
    """Скінченне число 0–10, не bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and 0 <= value <= 10


def _extract_description(cve: dict[str, Any]) -> str | None:
    """Перший непорожній англійський опис або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    _require(isinstance(descriptions, list), "cve.descriptions має бути списком")
    result = None
    for item in descriptions:
        _require(
            isinstance(item, dict), "Елементи cve.descriptions мають бути об'єктами"
        )
        lang, value = item.get("lang"), item.get("value")
        _require(
            isinstance(lang, str) and isinstance(value, str),
            "Опис має містити рядки lang і value",
        )
        if result is None and lang == "en" and value.strip():
            result = value
    return result


def _select_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Вибирає першу оцінку Primary або першу оцінку списку; None — оцінки немає."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    _require(isinstance(metrics, dict), "cve.metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    _require(isinstance(items, list), "metrics.cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("Елементи cvssMetricV31 мають бути об'єктами")
    for item in items:
        if item.get("type") == "Primary":
            return item
    return items[0]


def _empty_score() -> dict[str, Any]:
    return {
        "score": None,
        "score_source": None,
        "cvss_version": None,
        "vector": None,
        "cvss_data": None,
    }


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевіряє відповідь NVD і повертає внутрішній запис або None, якщо запису немає.

    Формат запису (словник):
        vuln_status  -- str | None, статус NVD;
        description  -- str | None, перший непорожній англійський опис;
        score        -- int | float | None, baseScore вибраної оцінки v3.1;
        score_source -- str | None, source вибраної оцінки;
        cvss_version -- "3.1" | None, cvssData.version;
        vector       -- str | None, cvssData.vectorString;
        cvss_data    -- dict | None, поверхнева копія cvssData вибраної оцінки
                        (з неї build_report бере поле варіанта).
    Для статусу Rejected або відсутнього статусу оцінки не аналізуються, і поля
    оцінки мають значення None. Значення None для cvss_data за іншого статусу
    означає, що оцінки v3.1 немає.

    Raises:
        ValueError: структура, типи чи значення порушують контракт.
    """
    _require(isinstance(payload, dict), "Відповідь має бути JSON-об'єктом")
    vulnerabilities = payload.get("vulnerabilities")
    _require(isinstance(vulnerabilities, list), "Поле vulnerabilities має бути списком")
    if len(vulnerabilities) > 1:
        raise ValueError("Для одного ідентифікатора очікується не більше одного запису")
    if not vulnerabilities:
        return None

    item = vulnerabilities[0]
    _require(
        isinstance(item, dict) and isinstance(item.get("cve"), dict),
        "Елемент vulnerabilities має містити об'єкт cve",
    )
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise ValueError("cve.id не збігається із запитаним ідентифікатором")

    record: dict[str, Any] = {
        "vuln_status": _optional_string(cve, "vulnStatus", "cve"),
        "description": _extract_description(cve),
        **_empty_score(),
    }
    if record["vuln_status"] is None or record["vuln_status"] == REJECTED_STATUS:
        return record

    metric = _select_metric(cve)
    if metric is None:
        return record

    cvss_data = metric.get("cvssData")
    _require(isinstance(cvss_data, dict), "cvssData має бути об'єктом")
    score = cvss_data.get("baseScore")
    if not _is_valid_score(score):
        raise ValueError("baseScore має бути скінченним числом від 0 до 10")
    version = _optional_string(cvss_data, "version", "cvssData")
    if version is not None and version != "3.1":
        raise ValueError('cvssData.version має дорівнювати "3.1"')

    record.update(
        score=score,
        score_source=_optional_string(metric, "source", "cvssMetricV31"),
        cvss_version=version,
        vector=_optional_string(cvss_data, "vectorString", "cvssData"),
        cvss_data=dict(cvss_data),
    )
    return record


def get_rule(variant: Any) -> tuple[float, str, str]:
    """Повертає (threshold, field, expected) для варіанта 1–15."""
    if (
        isinstance(variant, bool)
        or not isinstance(variant, int)
        or variant not in RULES
    ):
        raise ValueError("Номер варіанта має бути цілим числом від 1 до 15")
    return RULES[variant]


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта до запису й повертає словник звіту.

    Стани: not_found, rejected, insufficient_data, review, other.

    Raises:
        ValueError: неправильний варіант або недопустиме значення поля варіанта.
    """
    threshold, field, expected = get_rule(variant)
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    if record["vuln_status"] == REJECTED_STATUS:
        report["decision"] = "rejected"
        return report
    if record["vuln_status"] is None or record["cvss_data"] is None:
        report["decision"] = "insufficient_data"
        return report

    for key in ("cvss_version", "score", "score_source", "vector"):
        report[key] = record[key]

    cvss_data = record["cvss_data"]
    if field not in cvss_data:
        report["decision"] = "insufficient_data"
        return report
    observed = cvss_data[field]
    if not isinstance(observed, str) or observed not in ALLOWED_VALUES[field]:
        raise ValueError(f"cvssData.{field} має недопустиме значення")

    report["observed"] = observed
    matches = record["score"] >= threshold and observed == expected
    report["decision"] = "review" if matches else "other"
    return report
