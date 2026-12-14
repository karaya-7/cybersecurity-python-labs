"""Тести ЛР №5: парсинг, очищення, зведення, NumPy, кореляція та CLI (варіант 10)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import analysis, main
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "variant_10"


def card(
    record_id="A-1",
    date="2026-10-19",
    group="group-1",
    x="1",
    y="10",
    *,
    tag="article",
):
    """HTML однієї картки; None для поля означає, що елемента немає."""
    parts = []
    if date is not None:
        parts.append(f'<time datetime="{date}">Дата: {date}</time>')
    for name, value in (("group", group), ("x", x), ("y", y)):
        if value is not None:
            parts.append(f'<span class="{name}"> {value} </span>')
    id_attr = "" if record_id is None else f' data-id="{record_id}"'
    return f'<{tag} class="measurement"{id_attr}><h2>Obs <span>1</span></h2>{"".join(parts)}</{tag}>'


def page(*cards: str, outside: str = "") -> str:
    return f'<html><body>{outside}<main id="measurements">{"".join(cards)}</main></body></html>'


def raw_table(rows: list[dict[str, object]]) -> pd.DataFrame:
    """Первинна таблиця з мінімальних словників (бракуючі поля -> значення за замовчуванням)."""
    base = {
        "source_file": "page_1.html",
        "record_id": "",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "1",
        "y": "1",
    }
    records = [
        {**base, "card_index": i, **row} for i, row in enumerate(rows, start=1)
    ]
    return pd.DataFrame(records, columns=RAW_COLUMNS)


def control_table() -> pd.DataFrame:
    """Контрольний приклад 6.2: x = [1, 2, 3], y = [10, None, 30]."""
    return raw_table(
        [
            {"record_id": "C-1", "x": "1", "y": "10"},
            {"record_id": "C-2", "x": "2", "y": ""},
            {"record_id": "C-3", "x": "3", "y": "30"},
        ]
    )


# --- Розбір HTML ----------------------------------------------------------


def test_card_inside_container_is_parsed():
    html = page(card("V10-001", "2026-10-19", "group-2", "12,5", "3,25"))
    assert parse_page(html, "page_1.html") == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "V10-001",
            "observed_at": "2026-10-19",
            "group": "group-2",
            "x": "12,5",
            "y": "3,25",
        }
    ]


def test_element_outside_container_is_skipped():
    outside = '<aside><span class="y">999999</span></aside>' + card("OUT-1")
    records = parse_page(
        page(card("IN-1"), card("IN-2"), outside=outside), "p.html"
    )
    assert [r["record_id"] for r in records] == ["IN-1", "IN-2"]
    assert [r["card_index"] for r in records] == [1, 2]
    assert "999999" not in [r["y"] for r in records]


def test_missing_fields_become_empty_strings():
    records = parse_page(
        page(card(record_id=None, date=None, group=None, y=None)), "p.html"
    )
    assert records[0]["record_id"] == ""
    assert records[0]["observed_at"] == ""
    assert records[0]["group"] == ""
    assert records[0]["y"] == ""
    assert records[0]["x"] == "1"


def test_non_measurement_article_is_ignored():
    other = '<article class="note" data-id="N-1"><span class="y">5</span></article>'
    assert len(parse_page(page(card("A-1"), other), "p.html")) == 1


@pytest.mark.parametrize(
    "html",
    [
        "<html><body><p>Нічого</p></body></html>",
        "<html><body><main id='other'>" + card() + "</main></body></html>",
        "<html><body><main id='measurements'><p>порожньо</p></main></body></html>",
    ],
)
def test_page_structure_error(html):
    with pytest.raises(PageStructureError):
        parse_page(html, "p.html")


# --- Очищення ----------------------------------------------------------------


def test_decimal_comma_is_converted():
    result = analysis.clean_records(
        raw_table([{"record_id": "A", "x": " 12,5 ", "y": "3,75"}])
    )
    assert result.clean.loc[0, "x"] == pytest.approx(12.5)
    assert result.clean.loc[0, "y"] == pytest.approx(3.75)
    assert result.clean["x"].dtype == float
    assert pd.api.types.is_datetime64_any_dtype(result.clean["observed_at"])


@pytest.mark.parametrize("missing", ["", "—", "  —  "])
def test_missing_y_row_is_kept(missing):
    result = analysis.clean_records(
        raw_table([{"record_id": "A", "y": missing}])
    )
    assert result.quality["clean_count"] == 1
    assert result.quality["missing_y_count"] == 1
    assert result.quality["rejected_count"] == 0
    assert pd.isna(result.clean.loc[0, "y"])


def test_zero_is_known_value():
    result = analysis.clean_records(
        raw_table([{"record_id": "A", "x": "0", "y": "0"}])
    )
    assert result.clean.loc[0, "y"] == 0
    assert result.quality["missing_y_count"] == 0


@pytest.mark.parametrize(
    "row, reason",
    [
        ({"record_id": "A", "y": "abc"}, "некоректне числове значення y"),
        ({"record_id": "A", "y": "помилка"}, "некоректне числове значення y"),
        ({"record_id": "A", "y": "-0,5"}, "від'ємне значення y"),
        ({"record_id": "A", "y": "nan"}, "некоректне числове значення y"),
        ({"record_id": "A", "y": "inf"}, "некоректне числове значення y"),
        ({"record_id": "A", "x": "-1"}, "від'ємне значення x"),
        ({"record_id": "A", "x": ""}, "відсутнє значення x"),
        ({"record_id": "A", "x": "—"}, "некоректне числове значення x"),
        ({"record_id": "A", "x": "Infinity"}, "некоректне числове значення x"),
        ({"record_id": "   "}, "порожній record_id"),
        ({"record_id": "A", "observed_at": ""}, "відсутня дата observed_at"),
        (
            {"record_id": "A", "observed_at": "2026-02-30"},
            "некоректна дата observed_at",
        ),
        (
            {"record_id": "A", "observed_at": "2026-1-5"},
            "некоректна дата observed_at",
        ),
        (
            {"record_id": "A", "observed_at": "19.10.2026"},
            "некоректна дата observed_at",
        ),
        ({"record_id": "A", "group": ""}, "відсутня група"),
        ({"record_id": "A", "group": "group-5"}, "невідома група"),
    ],
)
def test_invalid_row_is_rejected(row, reason):
    result = analysis.clean_records(raw_table([row]))
    assert result.quality["rejected_count"] == 1
    assert result.quality["clean_count"] == 0
    assert result.rejected.loc[0, "reason"] == reason


def test_rejected_keeps_raw_fields():
    result = analysis.clean_records(
        raw_table([{"record_id": "A", "x": "1,5", "y": "abc"}])
    )
    row = result.rejected.loc[0]
    assert row["x"] == "1,5"
    assert row["y"] == "abc"
    assert list(result.rejected.columns) == [*RAW_COLUMNS, "reason"]


def test_rejected_table_has_headers_when_empty():
    result = analysis.clean_records(control_table())
    assert result.rejected.empty
    assert list(result.rejected.columns) == [*RAW_COLUMNS, "reason"]


# --- Дублікати ----------------------------------------------------------------


def test_duplicate_keeps_first_valid_appearance():
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 3,
                "record_id": "D",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "1",
                "y": "5",
            },
            {
                "source_file": "page_2.html",
                "card_index": 7,
                "record_id": "D",
                "observed_at": "2026-10-20",
                "group": "group-2",
                "x": "9",
                "y": "9",
            },
        ],
        columns=RAW_COLUMNS,
    )
    result = analysis.clean_records(raw)
    assert result.quality == {
        "raw_count": 2,
        "rejected_count": 0,
        "duplicate_count": 1,
        "clean_count": 1,
        "missing_y_count": 0,
    }
    kept = result.clean.loc[0]
    assert (kept["source_file"], kept["card_index"], kept["y"]) == (
        "page_1.html",
        3,
        5.0,
    )


def test_invalid_first_appearance_does_not_hide_valid_one():
    raw = raw_table(
        [{"record_id": "D", "y": "abc"}, {"record_id": "D", "y": "7"}]
    )
    result = analysis.clean_records(raw)
    assert result.quality["rejected_count"] == 1
    assert result.quality["duplicate_count"] == 0
    assert result.clean.loc[0, "y"] == 7.0


# --- Контрольний приклад 6.2 --------------------------------------------------


def test_control_example_group_summary():
    clean = analysis.clean_records(control_table()).clean
    summary = analysis.group_summary(clean, threshold=30)
    assert summary.to_dict("records") == [
        {
            "group": "group-1",
            "rows": 3,
            "known_y": 2,
            "missing_y": 1,
            "mean_y": 20.0,
            "median_y": 20.0,
            "above_count": 1,
        }
    ]


def test_control_example_summary_json():
    cleaning = analysis.clean_records(control_table())
    summary = analysis.build_summary(1, 30, cleaning.quality, cleaning.clean)
    assert summary == {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {
            "mean_y": pytest.approx(20.0),
            "std_y": pytest.approx(10.0),
        },
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {
                    "pairs": 2,
                    "r": None,
                    "status": "insufficient_data",
                }
            },
        },
    }
    json.dumps(summary, allow_nan=False)


@pytest.mark.parametrize(
    "threshold, expected", [(29.99, 1), (30, 1), (30.01, 0), (10, 2)]
)
def test_threshold_boundary(threshold, expected):
    clean = analysis.clean_records(control_table()).clean
    assert analysis.group_summary(clean, threshold)[
        "above_count"
    ].tolist() == [expected]


def test_group_without_known_y():
    clean = analysis.clean_records(
        raw_table([{"record_id": "A", "y": ""}, {"record_id": "B", "y": "—"}])
    ).clean
    row = analysis.group_summary(clean, 20).iloc[0]
    assert (
        row["rows"],
        row["known_y"],
        row["missing_y"],
        row["above_count"],
    ) == (
        2,
        0,
        2,
        0,
    )
    assert pd.isna(row["mean_y"]) and pd.isna(row["median_y"])
    assert analysis.numpy_summary(clean) == {"mean_y": None, "std_y": None}
    assert (
        analysis.correlation_report(clean)["overall"]["status"]
        == "insufficient_data"
    )


def test_numpy_std_uses_ddof_0():
    clean = analysis.clean_records(
        raw_table(
            [
                {"record_id": str(i), "y": str(v)}
                for i, v in enumerate([2, 4, 6, 8])
            ]
        )
    ).clean
    assert analysis.numpy_summary(clean) == {
        "mean_y": 5.0,
        "std_y": pytest.approx(2.2360679775),
    }


# --- Кореляція -----------------------------------------------------------------


def test_negative_correlation():
    result = analysis.pearson(
        pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0])
    )
    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_constant_x_gives_constant_input():
    result = analysis.pearson(
        pd.Series([100.0] * 4), pd.Series([1.0, 2.0, 3.0, 4.0])
    )
    assert result == {"pairs": 4, "r": None, "status": "constant_input"}


def test_pairs_count_before_constant_check():
    result = analysis.pearson(pd.Series([5.0, 5.0]), pd.Series([1.0, 2.0]))
    assert result == {"pairs": 2, "r": None, "status": "insufficient_data"}


def test_pairs_come_from_same_rows():
    x = pd.Series([1.0, 2.0, np.nan, 4.0, 5.0])
    y = pd.Series([2.0, np.nan, 6.0, 8.0, 10.0])
    result = analysis.pearson(x, y)
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(1.0)


def test_top_groups():
    table = pd.DataFrame(
        {"group": ["group-1", "group-2", "group-3"], "above_count": [2, 5, 5]}
    )
    assert analysis.top_groups(table) == ["group-2", "group-3"]


# --- Повний запуск на даних варіанта 10 ----------------------------------------


@pytest.fixture
def variant_10(monkeypatch):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 10)


def run(input_dir: Path, output_dir: Path) -> int:
    return main.main(
        ["--input-dir", str(input_dir), "--output-dir", str(output_dir)]
    )


def test_full_run_on_variant_data(tmp_path, variant_10, capsys):
    out = tmp_path / "run_01"
    assert run(DATA_DIR, out) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "clean.csv",
        "group_summary.csv",
        "rejected.csv",
        "summary.json",
    ]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 10
    assert summary["threshold"] == 20
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["overall"]["pairs"] == 32
    assert summary["correlation"]["by_group"]["group-4"] == {
        "pairs": 8,
        "r": None,
        "status": "constant_input",
    }
    groups = pd.read_csv(out / "group_summary.csv")
    assert groups["rows"].tolist() == [9, 9, 8, 8]
    assert groups["known_y"].tolist() == [8, 8, 8, 8]
    clean = pd.read_csv(out / "clean.csv", keep_default_na=False)
    assert clean["y"].tolist().count("") == 2
    assert "Готово" in capsys.readouterr().out


def test_non_empty_output_dir_is_not_overwritten(tmp_path, variant_10, capsys):
    out = tmp_path / "busy"
    out.mkdir()
    (out / "old.txt").write_text("старе", encoding="utf-8")
    assert run(DATA_DIR, out) == 2
    assert sorted(p.name for p in out.iterdir()) == ["old.txt"]
    assert "не порожній" in capsys.readouterr().err


def test_missing_input_file(tmp_path, variant_10, capsys):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "page_1.html").write_text(
        page(card()), encoding="utf-8"
    )
    assert run(tmp_path / "in", tmp_path / "out") == 1
    err = capsys.readouterr().err
    assert "page_2.html" in err and "Traceback" not in err
    assert not (tmp_path / "out").exists()


def test_invalid_utf8(tmp_path, variant_10, capsys):
    src = tmp_path / "in"
    src.mkdir()
    (src / "page_1.html").write_bytes(
        page(card(group="група")).encode("cp1251")
    )
    (src / "page_2.html").write_text(page(card()), encoding="utf-8")
    assert run(src, tmp_path / "out") == 1
    assert "UTF-8" in capsys.readouterr().err


def test_bad_structure(tmp_path, variant_10, capsys):
    src = tmp_path / "in"
    src.mkdir()
    (src / "page_1.html").write_text(
        "<html><body>нема</body></html>", encoding="utf-8"
    )
    (src / "page_2.html").write_text(page(card()), encoding="utf-8")
    assert run(src, tmp_path / "out") == 1
    assert "структура" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_no_valid_rows(tmp_path, variant_10, capsys):
    src = tmp_path / "in"
    src.mkdir()
    (src / "page_1.html").write_text(page(card(x="-1")), encoding="utf-8")
    (src / "page_2.html").write_text(
        page(card(group="group-9")), encoding="utf-8"
    )
    assert run(src, tmp_path / "out") == 1
    assert "придатного" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_all_y_missing_still_writes(tmp_path, variant_10):
    src = tmp_path / "in"
    src.mkdir()
    (src / "page_1.html").write_text(
        page(card("A", y="—"), card("B", y="")), encoding="utf-8"
    )
    (src / "page_2.html").write_text(page(card("C", y=None)), encoding="utf-8")
    assert run(src, tmp_path / "out") == 0
    summary = json.loads(
        (tmp_path / "out" / "summary.json").read_text(encoding="utf-8")
    )
    assert summary["numpy_summary"] == {"mean_y": None, "std_y": None}
    assert summary["correlation"]["overall"]["status"] == "insufficient_data"


def test_unsupported_variant(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 3)
    assert run(DATA_DIR, tmp_path / "out") == 2
    assert "VARIANT_NUMBER" in capsys.readouterr().err
