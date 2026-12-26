
import os
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

MIN_DISCOUNT = 50
DATABASE = Path("prices.json")

MARKETPLACES = [
    "Ozon",
    "Wildberries",
    "Yandex Market",
    "Other stores"
]


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": False
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode()


def load_prices():
    if DATABASE.exists():
        return json.loads(DATABASE.read_text())
    return {}


def save_prices(prices):
    DATABASE.write_text(
        json.dumps(prices, ensure_ascii=False, indent=2)
    )


def check_product(product, prices):
    product_id = str(product["id"])
    current = float(product["price"])
    original = float(product["original_price"])

    if original <= 0 or current <= 0:
        return

    discount = (1 - current / original) * 100
    previous = prices.get(product_id)

    if discount >= MIN_DISCOUNT:
        if previous is None or current < previous:
            message = (
                f"🔥 НАЙДЕНА СКИДКА!\n\n"
                f"🏪 {product['marketplace']}\n"
                f"📦 {product['title']}\n"
                f"💰 Сейчас: {current} ₽\n"
                f"💸 Было: {original} ₽\n"
                f"📉 Скидка: {discount:.0f}%\n"
                f"🔗 {product['url']}"
            )
            send_telegram(message)

    prices[product_id] = current


def main():
    print("SECRET LUGGAGE DEAL HUNTER запущен!")
    print("Минимальная скидка:", MIN_DISCOUNT, "%")
    print("Площадки:", ", ".join(MARKETPLACES))

    prices = load_prices()
    save_prices(prices)

    print("База цен готова.")
    print("Ожидаем подключения бесплатных источников.")


if __name__ == "__main__":
    main()








