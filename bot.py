
import os
import json
import urllib.request
import urllib.parse
import urllib.error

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

SEEN_FILE = "seen.json"


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as file:
        json.dump(list(seen), file, ensure_ascii=False, indent=2)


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
            print("Telegram:", result.get("ok"))
    except Exception as error:
        print("Ошибка Telegram:", error)


def main():
    print("OZON PRICE HUNTER запущен!")

    seen = load_seen()
    new_seen = set(seen)
    found = 0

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

            if not MIN_PRICE <= price <= MAX_PRICE:
                continue

            if discount < MIN_DISCOUNT:
                continue

            if rating < MIN_RATING:
                continue

            if product_id in seen:
                continue

            message = (
                f"🔥 НАЙДЕНА СКИДКА НА OZON!\n\n"
                f"📦 {title}\n"
                f"💰 Цена: {price:g} ₽\n"
                f"📉 Скидка: {discount:g}%\n"
                f"⭐ Рейтинг: {rating:g}\n\n"
                f"🔗 {product_url}"
            )

            send_telegram(message)
            new_seen.add(product_id)
            found += 1

    save_seen(new_seen)

    print("\nПоиск завершён!")
    print(f"Новых товаров отправлено: {found}")


if __name__ == "__main__":
    main()







