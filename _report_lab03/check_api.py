"""Перевірка API ЛР №3 (сценарії 2-13 із завдання 3).

Запуск (сервер має працювати на 127.0.0.1:8000):
    python _report_lab03/check_api.py log.txt 2 3 4
"""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method: str, path: str, body=None) -> tuple[int, object]:
    """Виконати HTTP-запит і повернути код та JSON-відповідь."""
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        BASE + path, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw) if raw else None


def short(obj: object, width: int = 150) -> str:
    """Скоротити JSON для виводу."""
    if obj is None:
        return "(порожнє тіло)"
    if isinstance(obj, dict) and isinstance(obj.get("detail"), list):
        obj = {"detail": [d.get("msg") for d in obj["detail"]]}
    text = json.dumps(obj, ensure_ascii=False)
    return text if len(text) <= width else text[: width - 3] + "..."


def show(method: str, path: str, body=None) -> tuple[int, object]:
    """Виконати запит і надрукувати результат."""
    status, payload = call(method, path, body)
    print(f"  {method} {urllib.parse.unquote(path)}")
    if body is not None:
        print(f"    body: {short(body)}")
    print(f"    -> {status}: {short(payload)}")
    return status, payload


def all_codes() -> list[str]:
    """Отримати code усіх записів, проходячи сторінки через offset."""
    codes: list[str] = []
    offset = 0
    while True:
        _, page = call("GET", f"/records?limit=100&offset={offset}")
        codes += [r["code"] for r in page]
        if len(page) < 100:
            return codes
        offset += 100


def header(title: str) -> None:
    """Надрукувати заголовок сценарію."""
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def rec(code: str, cat: int = 1, value: float = 50.0, **extra) -> dict:
    """Сформувати тіло запису."""
    body = {
        "code": code,
        "title": f"Тестове вимірювання {code}",
        "category_id": cat,
        "value": value,
        "status": "new",
    }
    body.update(extra)
    return body


class Tee:
    """Дублювати вивід у консоль і файл журналу."""

    def __init__(self, path: str) -> None:
        self.file = open(path, "a", encoding="utf-8")  # noqa: SIM115
        self.stdout = sys.stdout

    def write(self, text: str) -> None:
        self.stdout.write(text)
        self.file.write(text)

    def flush(self) -> None:
        self.stdout.flush()
        self.file.flush()


def s2() -> None:
    header("Сценарій 2. GET /ping, /student, /categories")
    show("GET", "/ping")
    show("GET", "/student")
    show("GET", "/categories")


def s3() -> None:
    header("Сценарій 3. CRUD окремого запису")
    _, created = show("POST", "/records", rec("V10-TEST", value=72.5))
    rid = created["id"]
    show("GET", f"/records/{rid}")
    show(
        "PUT",
        f"/records/{rid}",
        rec("V10-TEST", cat=3, value=95.0, status="done"),
    )
    show("DELETE", f"/records/{rid}")
    show("GET", f"/records/{rid}")


def s4() -> None:
    header("Сценарій 4. Фільтри, два фільтри, limit і offset")
    show("GET", "/records?category_id=1")
    show("GET", "/records?status=new&min_value=85")
    show("GET", "/records?limit=3&offset=0")
    show("GET", "/records?limit=3&offset=3")
    show("GET", "/records?category_id=99")
    show("GET", "/records?q=" + urllib.parse.quote("сервера 0") + "&limit=2")


def s5() -> None:
    before = len(all_codes())
    header("Сценарій 5. Некоректні дані -> 422")
    show("POST", "/records", rec("V10-NEG", value=-5))
    show("POST", "/records", rec("V10-EMPTY", title="   "))
    show("POST", "/records", rec("V10-ST", status="closed"))
    show("GET", "/records?limit=0")
    show("POST", "/records", rec("V10-EXTRA", id=100))
    print(f"  Кількість записів до/після: {before}/{len(all_codes())}")


def s6() -> None:
    before = len(all_codes())
    header("Сценарій 6. Значення за верхньою межею (0..100) -> 422")
    show("POST", "/records", rec("V10-BIG", value=100.5))
    show("POST", "/records", rec("V10-TYPE", value="багато"))
    print(f"  Кількість записів до/після: {before}/{len(all_codes())}")


def s7() -> None:
    header("Сценарій 7. Неіснуючі ресурси -> 404")
    show("GET", "/records/9999")
    show("POST", "/records", rec("V10-NOCAT", cat=99))
    show("PUT", "/records/9999", rec("V10-NONE"))


def s8() -> None:
    header("Сценарій 8. Дублікати -> 409")
    show("POST", "/records", rec("V10-01"))
    show("POST", "/categories", {"name": "cpu"})
    show("GET", "/records/1")
    show("GET", "/categories")


def s9() -> None:
    header("Сценарій 9. Видалення непорожньої і порожньої категорій")
    show("DELETE", "/categories/1")
    _, cat = show("POST", "/categories", {"name": "network"})
    show("DELETE", f"/categories/{cat['id']}")
    show("GET", "/categories")
    show("GET", "/records?category_id=1")


def s10() -> None:
    header("Сценарій 10. Коректний пакет із двох записів -> 201")
    show(
        "POST",
        "/records/bulk",
        [rec("V10-B01", cat=1, value=81.0), rec("V10-B02", cat=3)],
    )
    codes = all_codes()
    print(
        f"  V10-B01 і V10-B02 у базі: {'V10-B01' in codes}, "
        f"{'V10-B02' in codes}; усього записів: {len(codes)}"
    )


def s11() -> None:
    header("Сценарій 11. Пакет: другий code вже є в базі -> 409")
    before = all_codes()
    show("POST", "/records/bulk", [rec("V10-ROLLBACK"), rec("V10-01", cat=2)])
    after = all_codes()
    print(
        f"  Записів до/після: {len(before)}/{len(after)}; "
        f"V10-ROLLBACK у базі: {'V10-ROLLBACK' in after}"
    )


def s12() -> None:
    header("Сценарій 12. Пакет: друга категорія не існує -> 404")
    before = all_codes()
    show(
        "POST",
        "/records/bulk",
        [rec("V10-ROLLBACK2"), rec("V10-NOCAT2", cat=99)],
    )
    after = all_codes()
    print(
        f"  Записів до/після: {len(before)}/{len(after)}; "
        f"V10-ROLLBACK2 у базі: {'V10-ROLLBACK2' in after}"
    )


def s13() -> None:
    header("Сценарій 13. Спроба SQL-ін'єкції у параметрі q")
    before = all_codes()
    show("GET", "/records?q=" + urllib.parse.quote("' OR 1=1 --"))
    show("GET", "/ping")
    print(f"  Записів до/після: {len(before)}/{len(all_codes())}")


def s14a() -> None:
    header("Сценарій 14 (1/2). Створення запису перед перезапуском сервера")
    show("POST", "/records", rec("V10-PERSIST", cat=2, value=66.6))


def s14b() -> None:
    header("Сценарій 14 (2/2). Після перезапуску сервера")
    show("GET", "/records?q=V10-PERSIST")


if __name__ == "__main__":
    sys.stdout = Tee(sys.argv[1])
    for name in sys.argv[2:]:
        globals()["s" + name]()
