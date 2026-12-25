
import os
import json
import re
import urllib.request
import urllib.parse
from datetime import datetime, timezone

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
APISH_KEY = os.environ["APISH_KEY"]

SEEN_FILE = "seen.json"

MIN_DISCOUNT = 70
MIN_RATING = 4.0

SEARCH_QUERIES = [
    "наушники",
    "электроника",
    "инструменты",
    "товары для дома",
    "аксессуары",
    "аксессуары для авто"
]

BLOCKED_WORDS = [
    "сим-карта",
    "сим карта",
    "тариф",
    "подписка",
    "цифровой товар",
    "электронный сертификат"
]


def get_current_query():
    slot = int(datetime.now(timezone.utc).timestamp() // 900)
    return SEARCH_QUERIES[slot % len(SEARCH_QUERIES)]


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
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

        discount_text = str(item.get("discount", ""))
        match = re.search(r"\d+", discount_text)

        if not match:
            continue

        discount = int(match.group())

        if discount < MIN_DISCOUNT:
            continue

        try:
            rating = float(item.get("rating") or 0)
        except (ValueError, TypeError):
            rating = 0

        if rating < MIN_RATING:
            continue

        product_id = str(item.get("id", ""))

        if not product_id or product_id in seen:
            continue

        price = item.get("price", "—")
        old_price = item.get("original_price", "—")
        reviews = item.get("reviews", "—")
        link = item.get("url", "")

        message = (
            f"🔥 СКИДКА {discount_text}\n\n"
            f"📦 {title}\n"
            f"💰 Цена: {price} ₽\n"
            f"🏷 Старая цена: {old_price} ₽\n"
            f"⭐ Рейтинг: {rating}\n"
            f"💬 Отзывов: {reviews}\n"
            f"🔗 {link}\n\n"
            f"Проверь цену на Ozon перед покупкой."
        )

        send_message(message)
        seen.add(product_id)
        sent += 1

    save_seen(seen)

    print(f"Отправлено товаров: {sent}")


if __name__ == "__main__":
    main()


