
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

MIN_PRICE = 1
MAX_PRICE = 50
MIN_DISCOUNT = 50
MIN_PRICE_DROP = 50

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


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
    }).encode("utf-8")

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram не принял сообщение")

    print("Telegram: сообщение отправлено")
    return result


def load_prices():
    if not DATABASE.exists():
        return {}

    try:
        data = json.loads(DATABASE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_prices(prices):
    DATABASE.write_text(
        json.dumps(prices, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_seen():
    if not SEEN_DATABASE.exists():
        return set()

    try:
        data = json.loads(
            SEEN_DATABASE.read_text(encoding="utf-8")
        )

        if isinstance(data, list):
            return set(str(item) for item in data)

        if isinstance(data, dict):
            return set(str(item) for item in data)

        return set()

    except (json.JSONDecodeError, OSError):
        return set()


def save_seen(seen):
    SEEN_DATABASE.write_text(
        json.dumps(sorted(seen), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def check_product(product, prices, seen, marketplace):
    current = getattr(product, "price", None)
    original = getattr(product, "old_price", None)

    try:
        current = float(current)

        if original is not None:
            original = float(original)
        else:
            original = 0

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

    if previous is not None:
        try:
            previous = float(previous)
        except (TypeError, ValueError):
            previous = None

    discount = 0

    if original > current:
        discount = (1 - current / original) * 100

    price_drop = 0

    if previous is not None and previous > current:
        price_drop = (1 - current / previous) * 100

    # Историю сохраняем даже для товаров дороже 50 рублей.
    # Так можно заметить последующее сильное снижение цены.
    prices[key] = current

    # Уведомления только для товаров стоимостью 1–50 рублей.
    if not MIN_PRICE <= current <= MAX_PRICE:
        return

    is_new_deal = (
        discount >= MIN_DISCOUNT
        and f"deal:{key}" not in seen
    )

    is_big_price_drop = (
        price_drop >= MIN_PRICE_DROP
    )

    if not is_new_deal and not is_big_price_drop:
        return

    if is_new_deal:
        event_key = f"deal:{key}"
    else:
        event_key = (
            f"drop:{key}:{previous:.2f}:{current:.2f}"
        )

    if event_key in seen:
        return

    message = (
        "🔥 SECRET LUGGAGE — НАЙДЕНА СКИДКА!\n\n"
        f"🏪 Маркетплейс: {marketplace}\n"
        f"📦 Товар: {title}\n"
        f"💰 Сейчас: {current:.2f} ₽\n"
        f"💸 Первоначальная цена: "
        f"{original:.2f} ₽\n"
        f"📉 Скидка: {discount:.0f}%\n"
        f"📊 Снижение цены: {price_drop:.0f}%\n"
        f"🔗 {url}"
    )

    try:
        send_telegram(message)
        seen.add(event_key)
        print("Найдена выгодная цена:", title)

    except Exception as exc:
        print("Ошибка Telegram:", exc)


async def search_marketplace(
    adapter,
    marketplace,
    query,
    prices,
    seen,
):
    print(f"\nПоиск {marketplace}: {query}")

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

        # Не используем результаты, если источник прямо
        # сообщает, что цены не подтверждены.
        untrusted = {
            "PRICE_UNVERIFIED",
            "INDEX_DISCOVERY_ONLY",
        }

        if any(str(w).split(":")[0] in untrusted for w in warnings):
            print("Пропуск: цены не подтверждены источником")
            return

        for product in products:
            check_product(
                product,
                prices,
                seen,
                marketplace,
            )

    except Exception as exc:
        print(
            "Ошибка поиска:",
            marketplace,
            type(exc).__name__,
            str(exc),
        )


async def main():
    print("SECRET LUGGAGE DEAL HUNTER запущен!")

    prices = load_prices()
    seen = load_seen()

    settings = get_settings()

    adapters = {
        "Ozon": OzonAdapter(settings),
        "Wildberries": WildberriesAdapter(settings),
        "Yandex Market": YandexMarketAdapter(settings),
    }

    try:
        send_telegram(
            "✅ SECRET LUGGAGE DEAL HUNTER запущен!\n"
            "🔍 Проверяю три маркетплейса.\n"
            "💰 Цены: 1–50 ₽.\n"
            "📉 Скидки: от 50%."
        )
    except Exception as exc:
        print("Ошибка стартового сообщения:", exc)

    for marketplace, adapter in adapters.items():
        print(f"\n========== {marketplace} ==========")

        for query in SEARCH_QUERIES:
            await search_marketplace(
                adapter,
                marketplace,
                query,
                prices,
                seen,
            )

    save_prices(prices)
    save_seen(seen)

    print("\nПоиск завершён!")
    print("История цен сохранена.")
    print("История отправленных находок сохранена.")


if __name__ == "__main__":
    asyncio.run(main())
