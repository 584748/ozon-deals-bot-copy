import os
import json
import urllib.request
import urllib.parse
import time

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

SEEN_FILE = "seen.json"


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as file:
        json.dump(list(seen), file, ensure_ascii=False)


def get_current_search():
    slot = int(time.time() // 7200)
    category_index = (slot // 2) % len(SEARCH_QUERIES)
    mode = "discount" if slot % 2 == 0 else "cheap"
    return SEARCH_QUERIES[category_index], mode


def search_products(query, mode):
    params = {
        "query": query,
        "page": 1
    }

    if mode == "cheap":
        params["price_min"] = 1
        params["price_max"] = 70
        params["sort"] = "price"
    else:
        params["sort"] = "discount"

    url = API_URL + "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={"x-api-key": API_KEY}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def main():
    seen = load_seen()
    query, mode = get_current_search()

    print(f"Поиск: {query}, режим: {mode}")

    result = search_products(query, mode)

    products = result.get("products", [])

    for product in products:
        product_id = str(product.get("id", ""))

        if not product_id or product_id in seen:
            continue

        price = product.get("price", 0)
        discount = product.get("discount", 0)
        rating = product.get("rating", 0)

        try:
            price = float(price)
            rating = float(rating or 0)
        except (ValueError, TypeError):
            continue

        if mode == "cheap" and not (1 <= price <= 70):
            continue

        if mode == "discount" and float(discount or 0) < 70:
            continue

        if rating < 4:
            continue

        title = product.get("title", "Товар")
        product_url = product.get("url", "")

        message = (
            f"🔥 НАЙДЕН ТОВАР!\n\n"
            f"{title}\n"
            f"💰 Цена: {price} ₽\n"
            f"📉 Скидка: {discount}%\n"
            f"⭐ Рейтинг: {rating}\n\n"
            f"{product_url}"
        )

        send_telegram(message)
        seen.add(product_id)

    save_seen(seen)
    print("Поиск завершён")


if __name__ == "__main__":
    main()
  



