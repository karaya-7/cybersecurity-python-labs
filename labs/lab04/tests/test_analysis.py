"""Модульні тести перевірки даних і правила варіанта 10 (score >= 6.0, PR == LOW)."""

from __future__ import annotations

import copy

import pytest

from labs.lab04.analysis import build_report, extract_record
from labs.lab04.tests.conftest import CVE_ID, make_metric, make_payload

VARIANT = 10
RULE = {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"}


def analyze(payload, variant=VARIANT):
    return build_report(extract_record(payload, CVE_ID), CVE_ID, variant)


# --- Межа порога та ознака ---------------------------------------------------


@pytest.mark.parametrize(
    "score, privileges, expected",
    [
        (5.9, "LOW", "other"),  # нижче порога
        (6.0, "LOW", "review"),  # рівно на порозі
        (6.1, "LOW", "review"),  # вище порога
        (10, "LOW", "review"),  # максимальна оцінка, ціле число
        (0, "LOW", "other"),  # мінімальна оцінка
        (9.8, "NONE", "other"),  # висока оцінка, невідповідна ознака
        (9.8, "HIGH", "other"),
    ],
)
def test_threshold_and_field(score, privileges, expected):
    report = analyze(make_payload([make_metric(score, privileges)]))
    assert report["decision"] == expected
    assert report["score"] == score
    assert report["observed"] == privileges


def test_full_report_for_review():
    report = analyze(make_payload([make_metric(6.0, "LOW")]))
    assert report == {
        "cve_id": CVE_ID,
        "variant": 10,
        "description": "Test vulnerability.",
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 6.0,
        "score_source": "nvd@nist.gov",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
        "rule": RULE,
        "observed": "LOW",
        "decision": "review",
    }


# --- Особливі стани --------------------------------------------------------


def test_not_found():
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    assert extract_record(payload, CVE_ID) is None
    assert build_report(None, CVE_ID, VARIANT) == {
        "cve_id": CVE_ID,
        "variant": 10,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": RULE,
        "observed": None,
        "decision": "not_found",
    }


def test_rejected_ignores_high_score():
    report = analyze(make_payload([make_metric(9.8, "LOW")], status="Rejected"))
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Test vulnerability."
    assert report["score"] is None
    assert report["observed"] is None


def test_rejected_does_not_validate_metrics():
    payload = make_payload(status="Rejected")
    payload["vulnerabilities"][0]["cve"]["metrics"] = None
    assert analyze(payload)["decision"] == "rejected"


def test_missing_status_is_insufficient_data():
    report = analyze(make_payload([make_metric(9.8, "LOW")], status=None))
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["description"] == "Test vulnerability."
    assert report["score"] is None


def test_missing_metrics_is_insufficient_data():
    assert analyze(make_payload())["decision"] == "insufficient_data"


def test_missing_cvss_v31_is_insufficient_data():
    payload = make_payload()
    payload["vulnerabilities"][0]["cve"]["metrics"] = {"cvssMetricV2": []}
    assert analyze(payload)["decision"] == "insufficient_data"


def test_empty_cvss_v31_is_insufficient_data():
    report = analyze(make_payload([]))
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None


def test_missing_variant_field_is_insufficient_data():
    metric = make_metric(9.8)
    del metric["cvssData"]["privilegesRequired"]
    report = analyze(make_payload([metric]))
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


# --- Вибір оцінки ------------------------------------------------------------


def test_primary_has_priority_over_earlier_secondary():
    metrics = [
        make_metric(9.0, "LOW", metric_type="Secondary", source="vendor@example.com"),
        make_metric(5.0, "LOW", metric_type="Primary", source="nvd@nist.gov"),
    ]
    report = analyze(make_payload(metrics))
    assert report["score"] == 5.0
    assert report["score_source"] == "nvd@nist.gov"
    assert report["decision"] == "other"


def test_first_metric_selected_without_primary():
    metrics = [
        make_metric(7.0, "LOW", metric_type="Secondary", source="first@example.com"),
        make_metric(3.0, "NONE", metric_type="Secondary", source="second@example.com"),
    ]
    report = analyze(make_payload(metrics))
    assert report["score"] == 7.0
    assert report["score_source"] == "first@example.com"
    assert report["decision"] == "review"


def test_optional_fields_absent_give_null():
    metric = make_metric(7.0, "LOW")
    del metric["source"]
    del metric["cvssData"]["version"]
    del metric["cvssData"]["vectorString"]
    report = analyze(make_payload([metric]))
    assert report["score_source"] is None
    assert report["cvss_version"] is None
    assert report["vector"] is None
    assert report["decision"] == "review"


def test_first_nonempty_english_description():
    payload = make_payload([make_metric()])
    payload["vulnerabilities"][0]["cve"]["descriptions"] = [
        {"lang": "es", "value": "Descripción"},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "Second English."},
    ]
    assert analyze(payload)["description"] == "Second English."


def test_payload_not_modified():
    payload = make_payload([make_metric(6.0, "LOW")])
    original = copy.deepcopy(payload)
    analyze(payload)
    assert payload == original


# --- Помилки даних -------------------------------------------------------


@pytest.mark.parametrize("privileges", [None, "low", "ADMIN", 1, ["LOW"]])
def test_invalid_variant_field_raises(privileges):
    record = extract_record(make_payload([make_metric(9.8, privileges)]), CVE_ID)
    with pytest.raises(ValueError):
        build_report(record, CVE_ID, VARIANT)


@pytest.mark.parametrize(
    "score", ["9.8", True, False, None, float("nan"), float("inf"), -0.1, 10.1]
)
def test_invalid_base_score_raises(score):
    with pytest.raises(ValueError):
        extract_record(make_payload([make_metric(score, "LOW")]), CVE_ID)


def test_missing_base_score_raises():
    metric = make_metric()
    del metric["cvssData"]["baseScore"]
    with pytest.raises(ValueError):
        extract_record(make_payload([metric]), CVE_ID)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda cve: cve.update(metrics=None),
        lambda cve: cve.update(metrics=[]),
        lambda cve: cve.update(metrics={"cvssMetricV31": None}),
        lambda cve: cve.update(metrics={"cvssMetricV31": {}}),
        lambda cve: cve.update(metrics={"cvssMetricV31": ["bad"]}),
        lambda cve: cve.update(metrics={"cvssMetricV31": [{"cvssData": None}]}),
        lambda cve: cve.update(vulnStatus=""),
        lambda cve: cve.update(vulnStatus=5),
        lambda cve: cve.update(descriptions="text"),
        lambda cve: cve.update(descriptions=[{"lang": "en"}]),
        lambda cve: cve.update(id="CVE-2099-99999"),
        lambda cve: cve["metrics"]["cvssMetricV31"][0]["cvssData"].update(
            version="3.0"
        ),
        lambda cve: cve["metrics"]["cvssMetricV31"][0]["cvssData"].update(
            vectorString=""
        ),
        lambda cve: cve["metrics"]["cvssMetricV31"][0].update(source=None),
    ],
)
def test_invalid_structure_raises(mutate):
    payload = make_payload([make_metric()])
    mutate(payload["vulnerabilities"][0]["cve"])
    with pytest.raises(ValueError):
        extract_record(payload, CVE_ID)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        None,
        {},
        {"vulnerabilities": None},
        {"vulnerabilities": [{}]},
        {"vulnerabilities": ["text"]},
        {"vulnerabilities": [{"cve": None}]},
        {"vulnerabilities": [{"cve": {"id": CVE_ID}}, {"cve": {"id": CVE_ID}}]},
    ],
)
def test_invalid_wrapper_raises(payload):
    with pytest.raises(ValueError):
        extract_record(payload, CVE_ID)


@pytest.mark.parametrize("variant", [0, 16, True, "10", 10.0])
def test_invalid_variant_raises(variant):
    with pytest.raises(ValueError):
        build_report(None, CVE_ID, variant)


# --- Інтеграція із синтетичним файлом -------------------------------------


def test_sample_file_variant_10_is_other(sample_payload):
    report = analyze(sample_payload)
    assert report["decision"] == "other"
    assert report["observed"] == "NONE"
    assert report["score"] == 9.8
    assert report["score_source"] == "nvd@nist.gov"


@pytest.mark.parametrize(
    "variant, expected",
    [(1, "review"), (7, "review"), (8, "other"), (15, "other")],
)
def test_sample_file_matches_documented_decisions(sample_payload, variant, expected):
    assert analyze(sample_payload, variant)["decision"] == expected


@pytest.mark.parametrize("score, expected", [(5.9, "other"), (6.0, "review")])
def test_sample_copy_boundary(sample_payload, score, expected):
    """Змінюємо лише baseScore та ознаку в копії: це тест порівняння, а не перерахунок CVSS."""
    cvss = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]
    cvss["baseScore"] = score
    cvss["privilegesRequired"] = "LOW"
    assert analyze(sample_payload)["decision"] == expected
