
import os
import json
import urllib.request
import urllib.parse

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
MAX_PRICE = 1000
MIN_DISCOUNT = 50
MIN_RATING = 4.0

PRICES_FILE = "prices.json"


def load_prices():
    try:
        with open(PRICES_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_prices(prices):
    with open(PRICES_FILE, "w", encoding="utf-8") as file:
        json.dump(prices, file, ensure_ascii=False, indent=2)


def number(value):
    if isinstance(value, (int, float)):
        return float(value)

    if value is None:
        return 0.0

    text = str(value).replace("%", "").replace(",", ".")
    text = text.replace("-", "").strip()

    try:
        return float(text)
    except ValueError:
        return 0.0


def search_products(query):
    params = urllib.parse.urlencode({"query": query})

    request = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={
            "x-api-key": API_KEY,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))

        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            return data.get("items", data.get("products", []))

        return []

    except Exception as error:
        print(f"Ошибка поиска '{query}': {error}")
        return []


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": "true"
    }).encode()

    request = urllib.request.Request(url, data=data)

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result.get("ok", False)

    except Exception as error:
        print("Ошибка Telegram:", error)
        return False


def main():
    print("OZON PRICE HUNTER запущен!")

    prices = load_prices()
    updated_prices = dict(prices)

    processed = set()
    new_products = 0
    price_drops = 0

    for query in SEARCH_QUERIES:
        print(f"\nПоиск: {query}")

        products = search_products(query)
        print(f"Получено товаров: {len(products)}")

        for product in products:
            if not isinstance(product, dict):
                continue

            product_id = str(product.get("id", ""))
            title = product.get("title", "Товар без названия")
            price = number(product.get("price"))
            discount = number(product.get("discount"))
            rating = number(product.get("rating"))
            product_url = product.get("url", "")

            if not product_id or price <= 0:
                continue

            # Не обрабатываем один товар дважды за запуск
            if product_id in processed:
                continue

            processed.add(product_id)

            if not MIN_PRICE <= price <= MAX_PRICE:
                continue

            if discount < MIN_DISCOUNT:
                continue

            if rating < MIN_RATING:
                continue

            old_price = number(updated_prices.get(product_id))

            if old_price == 0:
                message = (
                    f"🔥 НОВАЯ НАХОДКА OZON!\n\n"
                    f"📦 {title}\n"
                    f"💰 Цена: {price:g} ₽\n"
                    f"📉 Скидка: {discount:g}%\n"
                    f"⭐ Рейтинг: {rating:g}\n\n"
                    f"🔗 {product_url}"
                )

                if send_telegram(message):
                    new_products += 1
                    updated_prices[product_id] = price

            elif price < old_price:
                difference = old_price - price
                percent = difference / old_price * 100

                message = (
                    f"📉 ЦЕНА СТАЛА НИЖЕ!\n\n"
                    f"📦 {title}\n"
                    f"❌ Было: {old_price:g} ₽\n"
                    f"✅ Стало: {price:g} ₽\n"
                    f"💸 Экономия: {difference:g} ₽ "
                    f"({percent:.1f}%)\n"
                    f"⭐ Рейтинг: {rating:g}\n\n"
                    f"🔗 {product_url}"
                )

                if send_telegram(message):
                    price_drops += 1
                    updated_prices[product_id] = price

            else:
                updated_prices[product_id] = price

    save_prices(updated_prices)

    print("\nПоиск завершён!")
    print(f"Новых товаров: {new_products}")
    print(f"Снижений цены: {price_drops}")
    print(f"Товаров в истории: {len(updated_prices)}")


if __name__ == "__main__":
    main()







