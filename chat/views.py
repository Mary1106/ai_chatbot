import urllib.request
import json
import ssl
import uuid
import os

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from rag_search import find_relevant_docs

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


def get_token():
    auth_host = "ngw.devices." + "sberbank.ru:9443"
    auth_url = f"https://{auth_host}/api/v2/oauth"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "RqUID": str(uuid.uuid4()),
        "Authorization": f"Basic {AUTH_KEY}"
    }
    req = urllib.request.Request(auth_url, data=b"scope=GIGACHAT_API_PERS", headers=headers, method="POST")
    with urllib.request.urlopen(req, context=ctx) as res:
        return json.loads(res.read().decode("utf-8"))["access_token"]


ACCESS_TOKEN = get_token()

# История диалога для веб-сессии
base_system_prompt = """
Ты — строгий консультант интернет-магазина «ТехноКот».
Отвечай на вопрос клиента ИСКЛЮЧИТЕЛЬНО на основе переданного ниже фрагмента базы знаний.
Если в переданном фрагменте нет ответа, скажи: «К сожалению, у меня нет этой информации, я передам вопрос оператору».
"""
chat_history = [{"role": "system", "content": base_system_prompt}]


def ask_rag_bot(user_text):
    global ACCESS_TOKEN
    found_docs = find_relevant_docs(user_text, docs_folder="docs", top_k=1)
    score, source_file, context_text = found_docs[0]

    if score == 0:
        context_text = "Подходящих документов не найдено."
        source_file = "не найден"

    augmented_msg = f"Документ (источник: {source_file}):\n---\n{context_text}\n---\nВопрос клиента: {user_text}"
    current_messages = chat_history + [{"role": "user", "content": augmented_msg}]

    chat_host = "gigachat.devices." + "sberbank.ru"
    chat_url = f"https://{chat_host}/api/v1/chat/completions"
    payload = {"model": "GigaChat-Pro", "messages": current_messages, "temperature": 0.0}
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }
    req = urllib.request.Request(chat_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")

    with urllib.request.urlopen(req, context=ctx) as res:
        result = json.loads(res.read().decode("utf-8"))
        reply = result["choices"][0]["message"]["content"]

    chat_history.append({"role": "user", "content": user_text})
    chat_history.append({"role": "assistant", "content": reply})
    return reply, source_file


def index(request):
    """Отдает главную HTML-страницу с окошком чата."""
    return render(request, 'chat/index.html')


@csrf_exempt
def ask_api(request):
    """Принимает вопрос от браузера и возвращает JSON с ответом бота."""
    if request.method == "POST":
        # 1. Достаем текст вопроса из тела запроса от браузера
        data = json.loads(request.body.decode("utf-8"))
        user_message = data.get("message", "")

        # 2. Получаем ответ от нашей RAG-функции
        reply, source = ask_rag_bot(user_message)

        # 3. Отправляем ответ обратно в браузер в формате JSON
        return JsonResponse({"reply": reply, "source": source})

    return JsonResponse({"error": "Метод не поддерживается"}, status=405)