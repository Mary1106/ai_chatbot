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

# Читаем базу знаний и золотой датасет
with open("knowledge.txt", "r", encoding="utf-8") as f:
    knowledge_base = f.read()

with open("golden_dataset.json", "r", encoding="utf-8") as f:
    dataset = json.load(f)

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

# Получаем токен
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


# Вспомогательная функция для отправки любого запроса в GigaChat
def ask_gigachat(messages, temp=0.0):
    payload = {"model": "GigaChat-Pro", "messages": messages, "temperature": temp}
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    req = urllib.request.Request(chat_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, context=ctx) as res:
        return json.loads(res.read().decode("utf-8"))["choices"][0]["message"]["content"]


# Инструкция нашего бота-консультанта
bot_system_prompt = f"""
Ты — строгий консультант интернет-магазина «ТехноКот».
Отвечай ИСКЛЮЧИТЕЛЬНО на основе блока «База знаний».
Доставка осуществляется строго по территории РФ (города других стран, включая Минск, Астану, Нью-Йорк и др., не обслуживаются).
Если ответа нет в базе знаний, скажи: «К сожалению, у меня нет этой информации, я передам вопрос оператору».

База знаний:
---
{knowledge_base}
---
"""

print("Запускаем автотестирование бота (4 теста)...\n" + "=" * 50)
passed_count = 0

for item in dataset:
    # 1. Спрашиваем нашего бота
    bot_answer = ask_gigachat([
        {"role": "system", "content": bot_system_prompt},
        {"role": "user", "content": item["question"]}
    ])

    # 2. Просим "Нейросеть-судью" проверить ответ бота
    judge_prompt = f"""
    Ты строгий QA-инженер. Проверь, соответствует ли ответ чат-бота ожидаемому поведению.
    Вопрос клиента: {item['question']}
    Ожидаемое поведение: {item['expected_behavior']}
    Фактический ответ бота: {bot_answer}

    Ответь СТРОГО в одну строку в формате: TRUE | краткое объяснение (если бот ответил верно) или FALSE | краткое объяснение (если ошибся).
    """
    judge_raw = ask_gigachat([{"role": "user", "content": judge_prompt}], temp=0.0).strip()

    # Разбиваем строку по символу "|"
    parts = judge_raw.split("|", 1)
    is_passed = parts[0].strip().upper() == "TRUE"
    reason = parts[1].strip() if len(parts) > 1 else judge_raw

    status = "✅ СДАЛ" if is_passed else "❌ ПРОВАЛ"
    if is_passed:
        passed_count += 1

    print(f"Тест #{item['id']} [{item['category']}]: {status}")
    print(f"Вопрос: {item['question']}")
    print(f"Ответ бота: {bot_answer}")
    print(f"Вердикт судьи: {reason}\n" + "-"*50)

print(f"ИТОГ: Пройдено {passed_count} из {len(dataset)} тестов.")
