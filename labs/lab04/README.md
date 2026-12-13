# ЛР №4. Інтеграція з NVD API та автоматизоване тестування

Консольна утиліта шукає запис CVE у National Vulnerability Database (NVD CVE API 2.0),
перевіряє відповідь, вибирає оцінку CVSS v3.1 і формує JSON-звіт за правилом варіанта.

## Варіант

**Варіант 10.** Низькі потрібні попередні привілеї:
`baseScore >= 6.0` і `cvssData.privilegesRequired == "LOW"` у тій самій вибраній оцінці.
Номер варіанта береться з `shared/student.py` (`VARIANT_NUMBER = 10`).

## Встановлення

З кореня репозиторію, у віртуальному середовищі з Python 3.12+:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # або: pip install requests pytest ruff
```

## Запуск

Локальний режим (без мережі):

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

Запит до NVD (лише поодинокі ручні запити):

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

Необов'язковий ключ NVD передається через змінну середовища (у заголовку `apiKey`,
не в URL):

```bash
export NVD_API_KEY="ваш-ключ"      # Windows PowerShell: $env:NVD_API_KEY="ваш-ключ"
```

Аргументи:

| Аргумент | Опис |
|---|---|
| `--cve` | Обов'язковий ідентифікатор, повний збіг з `CVE-[0-9]{4}-[0-9]{4,}` (регістр важливий) |
| `--input` | Шлях до локальної відповіді NVD (UTF-8 JSON); мережевих запитів не виконується |

Коди завершення: `0` — звіт сформовано (зокрема `not_found`, `insufficient_data`);
`1` — помилка отримання, читання чи перевірки даних; `2` — неправильні аргументи
або номер варіанта.

## Формат звіту

```json
{
  "cve_id": "CVE-2099-10001",
  "variant": 10,
  "description": "Synthetic vulnerability for offline API testing.",
  "vuln_status": "Analyzed",
  "cvss_version": "3.1",
  "score": 9.8,
  "score_source": "nvd@nist.gov",
  "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
  "rule": {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"},
  "observed": "NONE",
  "decision": "other"
}
```

`decision`: `not_found` → `rejected` → `insufficient_data` → `review` / `other`
(у такому порядку). Вибирається перша оцінка `cvssMetricV31` з `type="Primary"`,
а за її відсутності — перша оцінка списку.

## Структура

| Файл | Призначення |
|---|---|
| `api_client.py` | `build_headers()`, `fetch_response(cve_id)` — один GET-запит |
| `analysis.py` | `extract_record()`, `build_report()` — перевірка даних і правило |
| `main.py` | `load_response()`, `main()` — CLI, повідомлення, коди завершення |
| `data/nvd_sample.json` | Синтетичний запис CVE-2099-10001 |
| `tests/` | Тести аналізу, клієнта та CLI (без мережі) |

## Перевірка

```bash
python -m pytest labs/lab04/tests -q
ruff check labs/lab04
ruff format --check labs/lab04
```

`tests/conftest.py` автоматично видаляє `NVD_API_KEY` і забороняє справжні запити
Requests перед кожним тестом.
