
import os
import json
import urllib.request
import urllib.parse
import time
import re

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
API_KEY = os.environ["APISH_KEY"]

API_URL = "https://api.api.sh/ozon/v1/search"

SEARCH_QUERIES = [
    "наушники",
    "электроника",
    "инструменты",
    "товары для дома",
    "аксессуары",
    "аксессуары для авто"
]

# Настройки поиска
MIN_PRICE_DROP = 1
MAX_PRICE_DROP = 50

MIN_DISCOUNT = 50
MIN_RATING = 4.0

SEEN_FILE = "seen.json"


def number(value):
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value)

    value = str(value).strip()
    value = value.replace(" ", "").replace(",", ".")

    match = re.search(r"-?\d+(?:\.\d+)?", value)

    if not match:
        return None

    return float(match.group())


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode())

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as file:
        json.dump(list(seen), file, ensure_ascii=False)


def search_products(query):
    params = {
        "query": query,
        "page": 1,
        "sort": "discount"
    }

    url = API_URL + "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={"x-api-key": API_KEY}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def main():
    seen = load_seen()
    new_seen = set(seen)
    found = 0
    price_drops = 0
    big_discounts = 0

    print("OZON PRICE HUNTER запущен!")

    send_telegram(
        "🚀 OZON PRICE HUNTER запущен!\n\n"
        "🔍 Ищу выгодные предложения:\n"
        "🔥 Слёты цен: 1–50 ₽\n"
        "💥 Скидки: от 50%\n"
        "⭐ Рейтинг: от 4.0 для больших скидок\n\n"
        "Начинаю поиск!"
    )

    for query in SEARCH_QUERIES:
        print(f"Поиск категории: {query}")

        try:
            result = search_products(query)
            products = result.get("products", [])

            print(f"Получено товаров: {len(products)}")

            for product in products:
                product_id = str(product.get("id", ""))

                if not product_id or product_id in new_seen:
                    continue

                price = number(product.get("price"))

                if price is None or price <= 0:
                    continue

                discount = number(product.get("discount"))

                if discount is None:
                    original_price = number(
                        product.get("original_price")
                    )

                    if original_price and original_price > price:
                        discount = (
                            (original_price - price)
                            / original_price * 100
                        )
                    else:
                        discount = 0

                discount = abs(discount)

                rating = number(product.get("rating")) or 0

                # Проверяем два типа предложений
                is_price_drop = (
                    MIN_PRICE_DROP <= price <= MAX_PRICE_DROP
                )

                is_big_discount = (
                    discount >= MIN_DISCOUNT
                    and rating >= MIN_RATING
                )

                if not is_price_drop and not is_big_discount:
                    continue

                title = product.get("title", "Товар")
                product_url = product.get("url", "")

                if is_price_drop:
                    category = "🔥 ВОЗМОЖНЫЙ СЛЁТ ЦЕНЫ!"
                    price_drops += 1
                else:
                    category = "💥 БОЛЬШАЯ СКИДКА!"
                    big_discounts += 1

                message = (
                    f"{category}\n\n"
                    f"📦 {title}\n\n"
                    f"💰 Цена: {price:g} ₽\n"
                    f"📉 Скидка: {discount:g}%\n"
                    f"⭐ Рейтинг: {rating:g}\n\n"
                    f"🔗 {product_url}\n\n"
                    f"⚠️ Проверь наличие и условия покупки."
                )

                send_telegram(message)

                new_seen.add(product_id)
                found += 1

                print(f"Отправлен товар: {title}")

                time.sleep(1)

        except Exception as error:
            print(f"Ошибка категории {query}: {error}")

    save_seen(new_seen)

    if found == 0:
        send_telegram(
            "🔎 Поиск завершён.\n\n"
            "Новых подходящих товаров пока нет.\n"
            "Продолжаю поиск при следующем запуске."
        )
    else:
        send_telegram(
            "✅ ПОИСК ЗАВЕРШЁН!\n\n"
            f"📦 Всего найдено: {found}\n"
            f"🔥 Слётов цен: {price_drops}\n"
            f"💥 Больших скидок: {big_discounts}"
        )

    print(f"Всего найдено: {found}")


if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        print(f"КРИТИЧЕСКАЯ ОШИБКА: {error}")

        try:
            send_telegram(
                f"❌ Ошибка Ozon Price Hunter:\n{error}"
            )
        except Exception:
            pass

        raise





