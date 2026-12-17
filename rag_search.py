import os
import re


def clean_words(text):
    """Разбивает текст на слова, убирает знаки препинания и отрезает окончания."""
    words = re.findall(r'[а-яёa-z0-9]+', text.lower())
    # Оставляем слова длиннее 3 букв и отрезаем 2 последних символа (простой стемминг)
    stems = set()
    for w in words:
        if len(w) > 4:
            stems.add(w[:-2])
        elif len(w) > 2:
            stems.add(w)
    return stems


def find_relevant_docs(query, docs_folder="docs", top_k=1):
    """Ищет самые подходящие документы в папке docs под вопрос пользователя."""
    query_stems = clean_words(query)
    scored_docs = []

    for filename in os.listdir(docs_folder):
        if not filename.endswith(".txt"):
            continue
        filepath = os.path.join(docs_folder, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        doc_stems = clean_words(content)
        # Считаем, сколько общих основ слов нашлось в вопросе и в документе
        score = len(query_stems.intersection(doc_stems))
        scored_docs.append((score, filename, content))

    # Сортируем документы от самого подходящего к наименее подходящему
    scored_docs.sort(key=lambda x: x[0], reverse=True)
    return scored_docs[:top_k]

# Небольшая проверка работы поиска при прямом запуске файла
if __name__ == "__main__":
    test_q = "Можно ли оплатить заказ по СБП или криптой?"
    best = find_relevant_docs(test_q)
    for score, fname, text in best:
        print(f"Найден файл: {fname} (совпадений слов: {score})")
        print(text)