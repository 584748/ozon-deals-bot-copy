
from __future__ import annotations

import os
import json
import asyncio
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Any

from marketplaces_mcp.adapters import (
    OzonAdapter,
    WildberriesAdapter,
    YandexMarketAdapter,
)
from marketplaces_mcp.core.config import get_settings


# =========================
# НАСТРОЙКИ
# =========================

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

MIN_PRICE = 1
MAX_PRICE = 50
MIN_DISCOUNT = 50
MIN_PRICE_DROP = 50

DETAILS_PER_QUERY = 5

DATABASE = Path("prices.json")
SEEN_DATABASE = Path("seen.json")

SEARCH_QUERIES = [
    "наушники",
    "электроника",
    "инструменты",
    "бытовая техника",
    "аксессуары",
    "товары для дома",
    "аксессуары для авто",
]

MARKETPLACES = {
    "Ozon": OzonAdapter,
    "Wildberries": WildberriesAdapter,
    "Yandex Market": YandexMarketAdapter,
}


# =========================
# TELEGRAM
# =========================

def send_telegram(message: str) -> None:
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": "true",
    }).encode("utf-8")

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram не принял сообщение")

    print("Telegram: сообщение отправлено")


# =========================
# ИСТОРИЯ
# =========================

def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, data: Any) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_prices() -> dict:
    data = load_json(DATABASE, {})
    return data if isinstance(data, dict) else {}


def load_seen() -> set:
    data = load_json(SEEN_DATABASE, [])
    if isinstance(data, list):
        return set(str(item) for item in data)
    return set()


# =========================
# ПРОВЕРКА ЦЕН
# =========================

def to_number(value: Any) -> float | None:
    if value is None:
        return None

    try:
        number = float(value)
        if number <= 0:
            return None
        return number
    except (TypeError, ValueError):
        return None


def product_data(product: Any) -> dict:
    return {
        "title": str(getattr(product, "title", "") or "Без названия"),
        "url": str(getattr(product, "url", "") or ""),
        "price": to_number(getattr(product, "price", None)),
        "old_price": to_number(getattr(product, "old_price", None)),
    }


async def verify_product(adapter: Any, product: Any) -> dict:
    data = product_data(product)

    if data["price"] is not None:
        return data

    url = data["url"]

    if not url:
        return data

    print("Цена не подтверждена. Проверяю карточку:", url)

    try:
        details, warnings, _ = await adapter.product_details(
            url=url,
            strategy="auto",
        )

        for warning in warnings:
            print("Проверка карточки:", warning)

        if details is not None:
            verified = product_data(details)

            if verified["price"] is not None:
                if verified["title"] != "Без названия":
                    data["title"] = verified["title"]

                data["price"] = verified["price"]

                if verified["old_price"] is not None:
                    data["old_price"] = verified["old_price"]

                print("Цена подтверждена:", data["price"])

    except Exception as exc:
        print("Не удалось проверить карточку:", type(exc).__name__, str(exc))

    return data


# =========================
# УВЕДОМЛЕНИЯ
# =========================

def check_product(
    data: dict,
    prices: dict,
    seen: set,
    marketplace: str,
) -> None:

    current = data["price"]
    original = data["old_price"]
    url = data["url"]
    title = data["title"]

    # Без подтверждённой цены товар не обрабатываем.
    if current is None or not url:
        print("Пропуск: цена не подтверждена")
        return

    key = f"{marketplace}:{url}"

    previous = to_number(prices.get(key))

    discount = 0

    if original is not None and original > current:
        discount = (1 - current / original) * 100

    price_drop = 0

    if previous is not None and previous > current:
        price_drop = (1 - current / previous) * 100

    # История сохраняется даже для товаров дороже 50 ₽.
    prices[key] = current

    # Уведомления только для выбранного диапазона.
    if not MIN_PRICE <= current <= MAX_PRICE:
        return

    is_new_deal = (
        discount >= MIN_DISCOUNT
        and f"deal:{key}" not in seen
    )

    is_big_drop = price_drop >= MIN_PRICE_DROP

    if not is_new_deal and not is_big_drop:
        return

    if is_new_deal:
        event_key = f"deal:{key}"
    else:
        event_key = f"drop:{key}:{previous:.2f}:{current:.2f}"

    if event_key in seen:
        return

    message = (
        "🔥 SECRET LUGGAGE — НАЙДЕНА ВЫГОДНАЯ ЦЕНА!\n\n"
        f"🏪 Маркетплейс: {marketplace}\n"
        f"📦 Товар: {title}\n"
        f"💰 Сейчас: {current:.2f} ₽\n"
        f"💸 Первоначальная цена: "
        f"{original:.2f} ₽\n"
        f"📉 Скидка: {discount:.0f}%\n"
        f"📊 Снижение цены: {price_drop:.0f}%\n\n"
        f"🔗 {url}"
    )

    try:
        send_telegram(message)
        seen.add(event_key)
        print("Найдена выгодная цена:", title)

    except Exception as exc:
        print("Ошибка Telegram:", type(exc).__name__, str(exc))


# =========================
# ПОИСК
# =========================

async def search_marketplace(
    adapter: Any,
    marketplace: str,
    query: str,
    prices: dict,
    seen: set,
) -> None:

    print(f"\nПоиск {marketplace}: {query}")

    try:
        products, warnings, source_url = await adapter.search(
            query=query,
            limit=10,
            strategy="auto",
        )

        print(f"Получено товаров: {len(products)}")

        for warning in warnings:
            print("Предупреждение:", warning)

        # Не пропускаем целый запрос из-за одного предупреждения.
        checked = 0

        for product in products:
            data = product_data(product)

            # Если цена отсутствует, проверяем карточку.
            if data["price"] is None:
                if checked >= DETAILS_PER_QUERY:
                    print("Лимит дополнительных проверок достигнут")
                    continue

                checked += 1
                data = await verify_product(adapter, product)

            check_product(
                data=data,
                prices=prices,
                seen=seen,
                marketplace=marketplace,
            )

    except Exception as exc:
        print(
            "Ошибка поиска:",
            marketplace,
            type(exc).__name__,
            str(exc),
        )


# =========================
# ЗАПУСК
# =========================

async def main() -> None:

    print("SECRET LUGGAGE DEAL HUNTER запущен!")

    prices = load_prices()
    seen = load_seen()

    settings = get_settings()

    adapters = {
        name: adapter_class(settings)
        for name, adapter_class in MARKETPLACES.items()
    }

    try:
        send_telegram(
            "✅ SECRET LUGGAGE DEAL HUNTER запущен!\n"
            "🔍 Проверяю три маркетплейса.\n"
            "💰 Цены: 1–50 ₽.\n"
            "📉 Скидки: от 50%.\n"
            "📊 Снижение цены: от 50%."
        )
    except Exception as exc:
        print("Ошибка стартового сообщения:", exc)

    for marketplace, adapter in adapters.items():

        print(f"\n========== {marketplace} ==========")

        for query in SEARCH_QUERIES:
            await search_marketplace(
                adapter=adapter,
                marketplace=marketplace,
                query=query,
                prices=prices,
                seen=seen,
            )

    save_json(DATABASE, prices)
    save_json(SEEN_DATABASE, sorted(seen))

    print("\nПоиск завершён!")
    print("История цен сохранена.")
    print("История отправленных находок сохранена.")


if __name__ == "__main__":
    asyncio.run(main())
