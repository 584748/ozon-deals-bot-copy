
  
import os
import json
import urllib.request
import urllib.parse
import urllib.error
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

    print("Бот запущен!")

    send_telegram(
        "🚀 Ozon Deals Bot запущен!\n"
        "Начинаю поиск выгодных товаров."
    )

    for query in SEARCH_QUERIES:
        print(f"Поиск категории: {query}")

        try:
            result = search_products(query)
            products = result.get("products", [])

            print(f"Получено товаров: {len(products)}")

            for product in products:
                product_id = str(product.get("id", ""))

                if not product_id or product_id in seen:
                    continue

                try:
                    price = float(product.get("price", 0))
                    discount = float(product.get("discount", 0))
                    rating = float(product.get("rating") or 0)
                except (ValueError, TypeError):
                    continue

                if discount < 70 or rating < 4:
                    continue

                if price <= 0:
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

                new_seen.add(product_id)
                found += 1

                print(f"Отправлен товар: {title}")

                time.sleep(1)

        except Exception as error:
            print(f"Ошибка категории {query}: {error}")

    save_seen(new_seen)

    if found == 0:
        send_telegram(
            "🔎 Поиск завершён.\n"
            "Новых подходящих товаров пока нет."
        )

    else:
        send_telegram(
            f"✅ Поиск завершён!\n"
            f"Найдено новых товаров: {found}"
        )

    print(f"Поиск завершён. Новых товаров: {found}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"КРИТИЧЕСКАЯ ОШИБКА: {error}")

        try:
            send_telegram(f"❌ Ошибка бота:\n{error}")
        except Exception:
            pass

        raise




