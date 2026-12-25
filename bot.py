
import os
import json
import urllib.request
import urllib.parse
import urllib.error

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

message = "🚀 Отлично! Ozon Deals Bot подключён к GitHub!"

url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

data = urllib.parse.urlencode({
    "chat_id": CHAT_ID,
    "text": message
}).encode()

request = urllib.request.Request(url, data=data)

try:
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError("Telegram не принял сообщение")

    print("Сообщение успешно отправлено!")

except urllib.error.HTTPError as e:
    print("Ответ Telegram:", e.read().decode("utf-8"))
    raise

except urllib.error.URLError as e:
    print("Ошибка соединения:", e)
    raise
