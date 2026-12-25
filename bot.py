import os
import json
import urllib.request
import urllib.parse
import urllib.error

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
APISH_KEY = os.environ["APISH_KEY"]

def get_deals():
    params = urllib.parse.urlencode({
        "q": "наушники",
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
    items = get_deals()

    if not items:
        send_message("🔎 Новых товаров пока нет.")
        return

    for item in items[:8]:
        title = item.get("title", "Товар")
        price = item.get("price", "—")
        old_price = item.get("original_price", "—")
        discount = item.get("discount", "—")
        rating = item.get("rating", "—")
        reviews = item.get("reviews", "—")
        link = item.get("url", "")

        message = (
            f"🔥 {title}\n"
            f"💰 Цена: {price} ₽\n"
            f"🏷 Старая цена: {old_price} ₽\n"
            f"📉 Скидка: {discount}\n"
            f"⭐ Рейтинг: {rating}\n"
            f"💬 Отзывов: {reviews}\n"
            f"🔗 {link}\n\n"
            f"Проверь цену на Ozon перед покупкой."
        )

        send_message(message)

if __name__ == "__main__":
    main()
