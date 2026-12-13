"""Тести командного інтерфейсу: коди завершення, stdout/stderr, локальний режим."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client, main
from labs.lab04.tests.conftest import CVE_ID, make_metric, make_payload


@pytest.fixture(autouse=True)
def variant_10(monkeypatch):
    """Тести не залежать від значення у shared/student.py."""
    monkeypatch.setattr(main, "VARIANT_NUMBER", 10)


@pytest.fixture
def no_fetch(monkeypatch):
    """Будь-яка спроба отримати дані з мережі провалює тест."""
    fake = Mock(side_effect=AssertionError("мережевий запит у локальному режимі"))
    monkeypatch.setattr(api_client, "fetch_response", fake)
    return fake


def write_json(tmp_path, data):
    path = tmp_path / "response.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


# --- Локальний режим ---------------------------------------------------------


def test_local_sample_run(sample_path, no_fetch, capsys):
    code = main.main(["--cve", CVE_ID, "--input", str(sample_path)])
    out, err = capsys.readouterr()

    assert code == 0
    assert err == ""
    report = json.loads(out)
    assert report["cve_id"] == CVE_ID
    assert report["variant"] == 10
    assert report["score"] == 9.8
    assert report["observed"] == "NONE"
    assert report["decision"] == "other"
    no_fetch.assert_not_called()


def test_local_review_run(tmp_path, no_fetch, capsys):
    path = write_json(tmp_path, make_payload([make_metric(6.0, "LOW")]))
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "review"


def test_local_not_found_is_success(tmp_path, no_fetch, capsys):
    path = write_json(tmp_path, {"vulnerabilities": []})
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "not_found"


def test_local_invalid_json(tmp_path, no_fetch, capsys):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "некоректний JSON" in err
    assert "Traceback" not in err


def test_local_missing_file(tmp_path, no_fetch, capsys):
    path = tmp_path / "missing.json"
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "файл не знайдено" in err


def test_local_non_utf8_file(tmp_path, no_fetch, capsys):
    path = tmp_path / "cp1251.json"
    path.write_bytes('{"опис": "тест"}'.encode("cp1251"))
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 1
    assert "UTF-8" in capsys.readouterr().err


def test_local_invalid_structure(tmp_path, no_fetch, capsys):
    path = write_json(tmp_path, make_payload([make_metric("9.8", "LOW")]))
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "некоректні дані" in err


def test_cve_mismatch_with_input(sample_path, no_fetch, capsys):
    assert main.main(["--cve", "CVE-2099-10002", "--input", str(sample_path)]) == 1
    assert "не збігається" in capsys.readouterr().err


# --- Аргументи та варіант ------------------------------------------------


@pytest.mark.parametrize(
    "cve",
    [
        "cve-2021-44228",
        "CVE-21-44228",
        "CVE-2021-123",
        "CVE-2021-44228x",
        " CVE-2021-44228",
    ],
)
def test_invalid_cve_argument(cve, no_fetch, capsys):
    with pytest.raises(SystemExit) as exc_info:
        main.main(["--cve", cve])
    assert exc_info.value.code == 2
    assert capsys.readouterr().out == ""


def test_missing_cve_argument(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main.main([])
    assert exc_info.value.code == 2


@pytest.mark.parametrize("variant", [0, 16, True, "10", 10.0, None])
def test_invalid_variant_number(monkeypatch, sample_path, no_fetch, capsys, variant):
    monkeypatch.setattr(main, "VARIANT_NUMBER", variant)
    assert main.main(["--cve", CVE_ID, "--input", str(sample_path)]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "VARIANT_NUMBER" in err


# --- Мережевий режим (підміна fetch_response) ----------------------------


def test_network_mode_success(monkeypatch, capsys):
    fake = Mock(return_value=make_payload([make_metric(7.5, "LOW")]))
    monkeypatch.setattr(api_client, "fetch_response", fake)

    assert main.main(["--cve", CVE_ID]) == 0
    fake.assert_called_once_with(CVE_ID)
    assert json.loads(capsys.readouterr().out)["decision"] == "review"


@pytest.mark.parametrize(
    "error, message",
    [
        (requests.exceptions.ConnectTimeout(), "час очікування"),
        (requests.exceptions.ReadTimeout(), "час очікування"),
        (requests.exceptions.ConnectionError(), "з'єднатися"),
        (
            requests.exceptions.JSONDecodeError("Invalid JSON", "{", 1),
            "не є коректним JSON",
        ),
        (api_client.UnexpectedStatusError(302), "302"),
    ],
)
def test_network_errors(monkeypatch, capsys, error, message):
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))
    assert main.main(["--cve", CVE_ID]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert message in err
    assert "Traceback" not in err


def test_http_404_is_error_not_empty_result(monkeypatch, capsys):
    response = Mock(spec=requests.Response)
    response.status_code = 404
    error = requests.HTTPError("404 Client Error", response=response)
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))

    assert main.main(["--cve", CVE_ID]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "404" in err
    assert "not_found" not in err


def test_secret_key_not_printed(monkeypatch, capsys):
    """Справжній клієнт + підмінений requests.get: ключ не потрапляє у виведення."""
    monkeypatch.setenv("NVD_API_KEY", "super-secret-fake-key")
    response = Mock(spec=requests.Response)
    response.status_code = 403
    response.raise_for_status.side_effect = requests.HTTPError(
        "403 Forbidden for url with apiKey=super-secret-fake-key", response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    assert main.main(["--cve", CVE_ID]) == 1
    out, err = capsys.readouterr()
    assert "super-secret-fake-key" not in out + err
    assert "403" in err
