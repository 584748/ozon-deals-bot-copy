import os
import json
import urllib.request
import urllib.parse
import urllib.error

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

print("Проверка настроек:")
print("Токен указан:", bool(TOKEN))
print("Chat ID указан:", bool(CHAT_ID))
print("Chat ID числовой:", CHAT_ID.lstrip("-").isdigit())

if not TOKEN or not CHAT_ID:
    raise RuntimeError("Не заполнен один из GitHub Secrets")

url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

data = urllib.parse.urlencode({
    "chat_id": CHAT_ID,
    "text": "🚀 Ozon Deals Bot: проверка подключения!"
}).encode()

request = urllib.request.Request(url, data=data)

try:
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))
        print("Ответ Telegram:", result)

except urllib.error.HTTPError as e:
    print("Код ошибки:", e.code)
    print("Ответ Telegram:", e.read().decode("utf-8"))
    raise

except urllib.error.URLError as e:
    print("Ошибка соединения:", e)
    raise
