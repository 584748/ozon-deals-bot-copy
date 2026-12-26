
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

MIN_PRICE = 1
MAX_PRICE = 50
MIN_DISCOUNT = 50
MIN_RATING = 4.0

SEEN_FILE = "seen.json"
PRICES_FILE = "prices.json"


def number(value):
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value)

    value = str(value).strip()
    value = value.replace(" ", "").replace(",", ".")

    match = re.search(r"-?\d+(?:\.\d+)?", value)

    return float(match.group()) if match else None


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


def load_json(filename, default):
    try:
        with open(filename, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(filename, data):
    with open(filename, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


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
        raw = response.read().decode("utf-8")

    # Диагностика ответа API
    print("\n========== ОТВЕТ APISH ==========")
    print("Категория:", query)
    print(raw[:3000])
    print("========== КОНЕЦ ОТВЕТА ==========\n")

    return json.loads(raw)


def main():
    seen_data = load_json(SEEN_FILE, [])
    seen = set(str(x) for x in seen_data)

    prices = load_json(PRICES_FILE, {})

    found = 0
    price_drops = 0
    big_discounts = 0

    print("OZON PRICE HUNTER запущен!")

    send_telegram(
        "🚀 OZON PRICE HUNTER запущен!\n\n"
        "🔥 Поиск товаров за 1–50 ₽\n"
        "💥 Скидки от 50%\n"
        "📉 Отслеживание изменения цен\n"
        "🔍 Проверка ответа APISH"
    )

    for query in SEARCH_QUERIES:
        print(f"Поиск: {query}")

        try:
            result = search_products(query)

            if isinstance(result, list):
                products = result
            elif isinstance(result, dict):
                products = result.get("products", [])
            else:
                products = []

            print("Получено товаров:", len(products))

            for product in products:
                if not isinstance(product, dict):
                    continue

                product_id = str(product.get("id", ""))

                if not product_id:
                    continue

                price = number(product.get("price"))

                if price is None or price <= 0:
                    continue

                discount = number(product.get("discount"))

                if discount is None:
                    original = number(
                        product.get("original_price")
                    )

                    if original and original > price:
                        discount = (
                            (original - price) / original * 100
                        )
                    else:
                        discount = 0

                discount = abs(discount)
                rating = number(product.get("rating")) or 0

                title = product.get("title", "Товар")
                product_url = product.get("url", "")

                previous_price = number(prices.get(product_id))

                # Отслеживание падения цены
                if (
                    previous_price is not None
                    and previous_price - price >= 1
                ):
                    difference = previous_price - price
                    percent = difference / previous_price * 100

                    send_telegram(
                        "📉 ЦЕНА СНИЗИЛАСЬ!\n\n"
                        f"📦 {title}\n\n"
                        f"Было: {previous_price:g} ₽\n"
                        f"Стало: {price:g} ₽\n"
                        f"Экономия: {difference:.2f} ₽\n"
                        f"Снижение: {percent:.1f}%\n\n"
                        f"🔗 {product_url}"
                    )

                    price_drops += 1
                    time.sleep(1)

                prices[product_id] = price

                is_cheap = MIN_PRICE <= price <= MAX_PRICE

                is_discount = (
                    discount >= MIN_DISCOUNT
                    and rating >= MIN_RATING
                )

                if product_id in seen:
                    continue

                if not is_cheap and not is_discount:
                    continue

                category = (
                    "🔥 ВОЗМОЖНЫЙ СЛЁТ ЦЕНЫ!"
                    if is_cheap
                    else "💥 БОЛЬШАЯ СКИДКА!"
                )

                send_telegram(
                    f"{category}\n\n"
                    f"📦 {title}\n\n"
                    f"💰 Цена: {price:g} ₽\n"
                    f"📉 Скидка: {discount:g}%\n"
                    f"⭐ Рейтинг: {rating:g}\n\n"
                    f"🔗 {product_url}\n\n"
                    "⚠️ Проверь наличие и условия покупки."
                )

                seen.add(product_id)
                found += 1

                if is_discount:
                    big_discounts += 1

                time.sleep(1)

        except Exception as error:
            print(f"Ошибка категории {query}: {error}")

    save_json(SEEN_FILE, sorted(seen))
    save_json(PRICES_FILE, prices)

    send_telegram(
        "✅ ДИАГНОСТИКА ЗАВЕРШЕНА!\n\n"
        f"🆕 Новых находок: {found}\n"
        f"📉 Снижения цен: {price_drops}\n"
        f"💥 Больших скидок: {big_discounts}\n"
        f"📊 Цен в истории: {len(prices)}"
    )

    print("Поиск завершён!")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("КРИТИЧЕСКАЯ ОШИБКА:", error)

        try:
            send_telegram(f"❌ Ошибка бота:\n{error}")
        except Exception:
            pass

        raise






