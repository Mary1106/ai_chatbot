import urllib.request
import json
import ssl
import uuid
import os

# Читаем ключ из файла .env без сторонних библиотек
AUTH_KEY = ""
if os.path.exists(".env"):
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("GIGACHAT_AUTH_KEY="):
                AUTH_KEY = line.strip().split("=", 1)[1]

if not AUTH_KEY:
    raise ValueError("Не найден GIGACHAT_AUTH_KEY в файле .env!")

# 1. Читаем нашу закрытую базу знаний из файла
with open("knowledge.txt", "r", encoding="utf-8") as f:
    knowledge_base = f.read()

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

# 2. Получаем токен доступа
auth_host = "ngw.devices." + "sberbank.ru:9443"
auth_url = f"https://{auth_host}/api/v2/oauth"
auth_headers = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "application/json",
    "RqUID": str(uuid.uuid4()),
    "Authorization": f"Basic {AUTH_KEY}"
}
auth_req = urllib.request.Request(auth_url, data=b"scope=GIGACHAT_API_PERS", headers=auth_headers, method="POST")

with urllib.request.urlopen(auth_req, context=ctx) as res:
    access_token = json.loads(res.read().decode("utf-8"))["access_token"]

chat_host = "gigachat.devices." + "sberbank.ru"
chat_url = f"https://{chat_host}/api/v1/chat/completions"

# 3. Зашиваем базу знаний и жесткие правила в системный промпт
system_prompt = f"""
Ты — строгий консультант интернет-магазина «ТехноКот».
Отвечай ИСКЛЮЧИТЕЛЬНО на основе блока «База знаний».

Алгоритм ответа:
1. Сначала проверь, не попадает ли товар или город клиента под ИСКЛЮЧЕНИЯ и ограничения в базе знаний.
2. Если клиент хочет вернуть наушники или умные часы, но не написал, вскрыта ли заводская упаковка — ОБЯЗАТЕЛЬНО предупреди, что возврат возможен только при невскрытой упаковке, и уточни этот момент.
3. Доставка осуществляется строго по территории РФ (города других стран, включая Минск, Астану, Нью-Йорк и др., не обслуживаются).
4. Если ответа нет в базе знаний, скажи: «К сожалению, у меня нет этой информации, я передам вопрос оператору».

База знаний:
---
{knowledge_base}
---
"""

messages = [
    {"role": "system", "content": system_prompt}
]

print("Консультант «ТехноКот» запущен! Напишите 'выход', чтобы закончить.\n")

while True:
    user_input = input("Клиент: ")

    if user_input.lower() in ["выход", "exit", "quit"]:
        print("Консультант: Всего доброго!")
        break

    messages.append({"role": "user", "content": user_input})

    payload = {
        "model": "GigaChat",
        "messages": messages,
        "temperature": 0.1  # Снижаем "фантазию" модели, чтобы отвечала максимально точно по тексту
    }
    chat_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    chat_req = urllib.request.Request(
        chat_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=chat_headers,
        method="POST"
    )

    with urllib.request.urlopen(chat_req, context=ctx) as res:
        result = json.loads(res.read().decode("utf-8"))
        bot_reply = result["choices"][0]["message"]["content"]

    print(f"Консультант: {bot_reply}\n")
    messages.append({"role": "assistant", "content": bot_reply})
