import urllib.request
import json
import ssl
import uuid
import os
from rag_search import find_relevant_docs  # Подключаем наш поисковик!

# 1. Читаем ключ из .env
AUTH_KEY = ""
if os.path.exists(".env"):
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("GIGACHAT_AUTH_KEY="):
                AUTH_KEY = line.strip().split("=", 1)[1]

if not AUTH_KEY:
    raise ValueError("Не найден GIGACHAT_AUTH_KEY в файле .env!")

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

# Базовая инструкция без привязки к конкретному документу
base_system_prompt = """
Ты — строгий консультант интернет-магазина «ТехноКот».
Отвечай на вопрос клиента ИСКЛЮЧИТЕЛЬНО на основе переданного ниже фрагмента базы знаний.
Если в переданном фрагменте нет ответа на вопрос, вежливо скажи: «К сожалению, у меня нет этой информации, я передам вопрос оператору».
Ничего не придумывай от себя.
"""

messages = [{"role": "system", "content": base_system_prompt}]

print("RAG-консультант «ТехноКот» запущен! Напишите 'выход', чтобы закончить.\n")

while True:
    user_input = input("Клиент: ")

    if user_input.lower() in ["выход", "exit", "quit"]:
        print("Консультант: Всего доброго!")
        break

    # 3. RETRIEVAL (Поиск): ищем самый подходящий документ под вопрос клиента
    found_docs = find_relevant_docs(user_input, docs_folder="docs", top_k=1)
    score, source_file, context_text = found_docs[0]

    # Если совпадений слов вообще нет (score == 0), не подсовываем случайный документ
    if score < 2:
        context_text = "Подходящих документов в базе знаний не найдено."
        source_file = "не найден"

    # 4. AUGMENTATION (Обогащение): склеиваем вопрос клиента с найденным документом
    augmented_user_message = f"""
Найденный документ из базы знаний (источник: {source_file}):
---
{context_text}
---

Вопрос клиента: {user_input}
"""
    # В историю сохраняем обогащенный запрос (или можно сохранять чистый вопрос, а обогащать только текущий)
    current_messages = messages + [{"role": "user", "content": augmented_user_message}]

    payload = {
        "model": "GigaChat-Pro",
        "messages": current_messages,
        "temperature": 0.0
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

    print(f"Консультант: {bot_reply}")
    print(f"[Отладка RAG: использован файл '{source_file}', совпадений: {score}]\n")

    # В чистую историю диалога сохраняем сам вопрос и ответ
    messages.append({"role": "user", "content": user_input})
    messages.append({"role": "assistant", "content": bot_reply})
