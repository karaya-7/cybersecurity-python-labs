"""Розбір HTML-сторінки з картками вимірювань у первинні записи."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


class PageStructureError(ValueError):
    """Сторінка не містить очікуваного контейнера або карток."""


def _field_text(card: Tag, selector: str) -> str:
    """Текст елемента всередині картки без крайніх пробілів або "" за його відсутності."""
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def _attribute(element: Tag | None, name: str) -> str:
    """Значення атрибута без крайніх пробілів або "" за відсутності елемента чи атрибута."""
    if element is None:
        return ""
    value = element.get(name)
    if not isinstance(value, str):
        return ""
    return value.strip()


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Перетворює HTML-текст сторінки на список первинних записів.

    Шукаються лише картки ``article.measurement`` усередині ``main#measurements``;
    елементи поза контейнером ігноруються. Поля x та y залишаються рядками
    (з десятковими комами та позначеннями пропусків), відсутнє поле — порожній рядок.
    Функція не читає файлів і не перетворює чисел.

    Raises:
        PageStructureError: немає контейнера або в ньому немає жодної картки.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток {CARD_SELECTOR}"
        )

    records: list[dict[str, object]] = []
    for index, card in enumerate(cards, start=1):
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": _attribute(card, "data-id"),
                "observed_at": _attribute(card.select_one("time"), "datetime"),
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records
