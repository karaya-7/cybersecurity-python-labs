"""Спільні фікстури тестів ЛР №4."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"
CVE_ID = "CVE-2099-10001"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture
def sample_path() -> Path:
    return SAMPLE_PATH


@pytest.fixture
def sample_payload() -> dict[str, Any]:
    """Нова копія синтетичної відповіді для кожного тесту."""
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def make_metric(
    score: Any = 9.8,
    privileges: Any = "LOW",
    *,
    metric_type: str = "Primary",
    source: str = "nvd@nist.gov",
) -> dict[str, Any]:
    """Будує один елемент cvssMetricV31 (новий словник при кожному виклику)."""
    return {
        "source": source,
        "type": metric_type,
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
            "baseScore": score,
            "attackVector": "NETWORK",
            "privilegesRequired": privileges,
        },
    }


def make_payload(
    metrics: list[dict[str, Any]] | None = None,
    *,
    status: str | None = "Analyzed",
    cve_id: str = CVE_ID,
) -> dict[str, Any]:
    """Будує відповідь NVD з одним записом. metrics=None — без поля metrics."""
    cve: dict[str, Any] = {
        "id": cve_id,
        "descriptions": [{"lang": "en", "value": "Test vulnerability."}],
    }
    if status is not None:
        cve["vulnStatus"] = status
    if metrics is not None:
        cve["metrics"] = {"cvssMetricV31": metrics}
    return {"startIndex": 0, "totalResults": 1, "vulnerabilities": [{"cve": cve}]}
