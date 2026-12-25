
import os
import json
import re
import urllib.request
import urllib.parse

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
APISH_KEY = os.environ["APISH_KEY"]

SEEN_FILE = "seen.json"

MIN_DISCOUNT = 70
MIN_RATING = 4.0
MIN_PRICE = 1
MAX_PRICE = 70

SEARCH_QUERIES = [
    "наушники",
    "электроника",
    "инструменты",
    "товары для дома",
    "аксессуары",
    "аксессуары для авто"
]

BLOCKED_WORDS = [
    "сим-карта", "сим карта", "тариф",
    "подписка", "цифровой товар",
    "электронный сертификат"
]


def get_current_query():
    import time
    slot = int(time.time() // 900)
    return SEARCH_QUERIES[slot % len(SEARCH_QUERIES)]


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return set(data) if isinstance(data, list) else set()
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(seen)[-1000:], file, ensure_ascii=False)


def get_deals():
    query = get_current_query()

    params = urllib.parse.urlencode({
        "q": query,
        "sort": "discount",
        "page": "1",
        "is_promo": "true"
    })

    url = "https://api.api.sh/ozon/v1/search?" + params

    request = urllib.request.Request(
        url,
        headers={"x-api-key": APISH_KEY}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    print(f"Категория поиска: {query}")
    return data.get("items", [])


def send_message(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": "true"
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def main():
    seen = load_seen()
    items = get_deals()
    sent = 0

    for item in items:
        title = item.get("title", "Товар")
        title_lower = title.lower()

        if any(word in title_lower for word in BLOCKED_WORDS):
            continue

        product_id = str(item.get("id", ""))

        if not product_id or product_id in seen:
            continue

        try:
            price = float(item.get("price") or 0)
            rating = float(item.get("rating") or 0)
        except (ValueError, TypeError):
            continue

        if price <= 0 or rating < MIN_RATING:
            continue

        discount_text = str(item.get("discount", ""))
        match = re.search(r"\d+", discount_text)
        discount = int(match.group()) if match else 0

        cheap_item = MIN_PRICE <= price <= MAX_PRICE
        big_discount = discount >= MIN_DISCOUNT

        if not cheap_item and not big_discount:
            continue

        if cheap_item:
            mode = "🚨 ВОЗМОЖНО НИЗКАЯ ЦЕНА"
        else:
            mode = f"🔥 СКИДКА {discount_text}"

        old_price = item.get("original_price", "—")
        reviews = item.get("reviews", "—")
        link = item.get("url", "")

        message = (
            f"{mode}\n\n"
            f"📦 {title}\n"
            f"💰 Цена: {price:g} ₽\n"
            f"🏷 Старая цена: {old_price} ₽\n"
            f"⭐ Рейтинг: {rating}\n"
            f"💬 Отзывов: {reviews}\n"
            f"🔗 {link}\n\n"
            f"Проверь цену, комплектацию и условия заказа на Ozon."
        )

        send_message(message)
        seen.add(product_id)
        sent += 1

    save_seen(seen)
    print(f"Отправлено товаров: {sent}")


if __name__ == "__main__":
    main()



