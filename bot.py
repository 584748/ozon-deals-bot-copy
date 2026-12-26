import os
import json
import re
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


TELEGRAM


TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


SETTINGS


MIN_DISCOUNT = 50
MIN_PRICE_DROP = 50
DATABASE = Path("prices.json")


SEARCH_QUERIES = [
"наушники",
"электроника",
"инструменты",
"бытовая техника",
"аксессуары",
]


MARKETPLACES = {
"ozon": "Ozon",
"wildberries": "Wildberries",
"yandex_market": "Яндекс Маркет",
}


def send_telegram(message):
url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"


data = urllib.parse.urlencode({
    "chat_id": CHAT_ID,
    "text": message,
    "disable_web_page_preview": False,
}).encode()

request = urllib.request.Request(url, data=data)

with urllib.request.urlopen(request, timeout=30) as response:
    return response.read().decode()



def load_prices():
if DATABASE.exists():
try:
return json.loads(DATABASE.read_text(encoding="utf-8"))
except (json.JSONDecodeError, OSError):
print("Не удалось прочитать prices.json. Создаём новую базу.")


return {}



def save_prices(prices):
DATABASE.write_text(
json.dumps(prices, ensure_ascii=False, indent=2),
encoding="utf-8",
)


def product_id(product):
url = str(getattr(product, "url", "") or "")
match = re.search(r"/(\d+)(?:/|$)", url)


if match:
    return match.group(1)

return url



def check_product(product, prices):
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
title = str(getattr(product, "title", "") or "Без названия")
marketplace = str(getattr(product, "marketplace", "") or "")
key = f"{marketplace}:{product_id(product)}"

previous = prices.get(key)

discount = 0
if original > current:
    discount = (1 - current / original) * 100

price_drop = 0
if previous:
    try:
        previous = float(previous)
        if previous > current:
            price_drop = (1 - current / previous) * 100
    except (TypeError, ValueError):
        previous = None

big_discount = discount >= MIN_DISCOUNT
big_price_drop = price_drop >= MIN_PRICE_DROP

if big_discount or big_price_drop:
    if previous is None or current < previous:

        old_price_text = (
            f"💸 Было: {original:.0f} ₽\n"
            if original > current else ""
        )

        discount_text = (
            f"📉 Скидка: {discount:.0f}%\n"
            if big_discount else ""
        )

        drop_text = (
            f"⚡ Падение цены: {price_drop:.0f}%\n"
            if big_price_drop else ""
        )

        message = (
            "🔥 НАЙДЕНА ВЫГОДНАЯ ЦЕНА!\n\n"
            f"🏪 {MARKETPLACES.get(marketplace, marketplace)}\n"
            f"📦 {title}\n"
            f"💰 Сейчас: {current:.0f} ₽\n"
            f"{old_price_text}"
            f"{discount_text}"
            f"{drop_text}"
            f"🔗 {url}"
        )

        try:
            send_telegram(message)
            print("Отправлено:", title)
        except Exception as exc:
            print("Ошибка Telegram:", exc)

prices[key] = current



async def search_marketplace(adapter, marketplace, query, prices):
print(f"\nПоиск {marketplace}: {query}")


try:
    products, warnings, source_url = await adapter.search(
        query=query,
        limit=10,
        strategy="auto",
    )

    for warning in warnings:
        print("Предупреждение:", warning)

    print("Получено товаров:", len(products))

    for product in products:
        check_product(product, prices)

except Exception as exc:
    print(f"Ошибка поиска {marketplace}: {type(exc).__name__}: {exc}")



async def main():
print("SECRET LUGGAGE DEAL HUNTER запущен!")
print("Минимальная скидка:", MIN_DISCOUNT, "%")


prices = load_prices()

settings = get_settings()

adapters = {
    "ozon": OzonAdapter(settings),
    "wildberries": WildberriesAdapter(settings),
    "yandex_market": YandexMarketAdapter(settings),
}

for marketplace, adapter in adapters.items():
    print(f"\n========== {MARKETPLACES[marketplace]} ==========")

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



if name == "main":
asyncio.run(main())


