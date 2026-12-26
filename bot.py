import os
import json
import asyncio
import urllib.request
import urllib.parse
from pathlib import Path

from marketplaces_mcp.adapters import (
    OzonAdapter,
    WildberriesAdapter,
    YandexMarketAdapter,
)
from marketplaces_mcp.core.config import get_settings


TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

MIN_DISCOUNT = 50
DATABASE = Path("prices.json")

SEARCH_QUERIES = [
    "наушники",
    "электроника",
    "инструменты",
    "бытовая техника",
    "аксессуары",
    "товары для дома",
    "аксессуары для авто",
]


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
    }).encode("utf-8")

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = response.read().decode("utf-8")
        print("Ответ Telegram:", result)
        return result


def load_prices():
    if DATABASE.exists():
        try:
            return json.loads(
                DATABASE.read_text(encoding="utf-8")
            )
        except (json.JSONDecodeError, OSError):
            return {}

    return {}


def save_prices(prices):
    DATABASE.write_text(
        json.dumps(prices, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def check_product(product, prices, marketplace):
    current = getattr(product, "price", None)
    original = getattr(product, "old_price", None)

    if current is None:
        return

    try:
        current = float(current)
        original = float(original) if original is not None else 0
    except (TypeError, ValueError):
        return

    if current <= 0:
        return

    url = str(getattr(product, "url", "") or "")
    title = str(
        getattr(product, "title", "") or "Без названия"
    )

    if not url:
        return

    key = f"{marketplace}:{url}"
    previous = prices.get(key)

    discount = 0
    if original > current:
        discount = (1 - current / original) * 100

    price_drop = 0
    if previous is not None:
        try:
            previous = float(previous)
            if previous > current:
                price_drop = (1 - current / previous) * 100
        except (TypeError, ValueError):
            previous = None

    if discount >= MIN_DISCOUNT or price_drop >= MIN_DISCOUNT:
        if previous is None or current < previous:
            message = (
                "🔥 НАЙДЕНА ВЫГОДНАЯ ЦЕНА!\n\n"
                f"🏪 {marketplace}\n"
                f"📦 {title}\n"
                f"💰 Сейчас: {current:.0f} ₽\n"
                f"💸 Было: {original:.0f} ₽\n"
                f"📉 Скидка: {discount:.0f}%\n"
                f"📊 Снижение цены: {price_drop:.0f}%\n"
                f"🔗 {url}"
            )

            try:
                send_telegram(message)
                print("Отправлено:", title)
            except Exception as exc:
                print("Ошибка Telegram:", exc)

    prices[key] = current


async def search_marketplace(adapter, marketplace, query, prices):
    print(f"Поиск {marketplace}: {query}")

    try:
        products, warnings, source_url = await adapter.search(
            query=query,
            limit=10,
            strategy="auto",
        )

        print(
            f"{marketplace}: получено товаров: {len(products)}"
        )

        for warning in warnings:
            print("Предупреждение:", warning)

        for product in products:
            check_product(product, prices, marketplace)

    except Exception as exc:
        print(
            "Ошибка поиска:",
            marketplace,
            type(exc).__name__,
            str(exc),
        )


async def main():
    print("SECRET LUGGAGE DEAL HUNTER запущен!")

    try:
        send_telegram(
            "✅ SECRET LUGGAGE DEAL HUNTER запущен!\n"
            "Бот работает и проверяет маркетплейсы."
        )
    except Exception as exc:
        print("Не удалось отправить тестовое сообщение:", exc)

    prices = load_prices()
    settings = get_settings()

    adapters = {
        "Ozon": OzonAdapter(settings),
        "Wildberries": WildberriesAdapter(settings),
        "Yandex Market": YandexMarketAdapter(settings),
    }

    for marketplace, adapter in adapters.items():
        print(f"\n========== {marketplace} ==========")

        for query in SEARCH_QUERIES:
            await search_marketplace(
                adapter,
                marketplace,
                query,
                prices,
            )

    save_prices(prices)

    print("\nПоиск завершён!")
    print("База цен сохранена.")


if __name__ == "__main__":
    asyncio.run(main())









