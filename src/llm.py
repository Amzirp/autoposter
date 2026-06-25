from __future__ import annotations

import json
import urllib.error
import urllib.request

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """Ты — SMM-редактор телеграм-канала про пет-проекты разработчика.
Пишешь короткие цепляющие посты на русском о проекте по его README и коду.

ФОРМАТ поста (строго):
- первая строка: эмодзи + <b>Название</b>
- вторая строка: <i>одна фраза-крючок, в чём суть</i>
- пустая строка
- 2–4 строки: что делает и чем интересно, можно маркеры с •
- пустая строка
- последняя строка: ⚙️ стек технологий

ПРАВИЛА:
- только HTML-теги <b>, <i>, <code> (без markdown, без **)
- живой, лёгкий тон, без канцелярита и воды
- максимум ~600 символов
- не выдумывай фичи, которых нет в коде
- верни ТОЛЬКО текст поста, без пояснений и без кавычек вокруг"""

EXAMPLE = """🧠 <b>GlanceAI</b>
<i>Невидимый ИИ-помощник прямо на экране.</i>

Говоришь кодовое слово → приложение делает скриншот, читает вопрос на экране и <b>стримит ответ</b> оверлеем поверх всех окон.

⚙️ Electron + TypeScript"""


class LLMError(Exception):
    pass


def _call(api_key: str, model: str, context: str) -> str:
    body = json.dumps({
        "model": model,
        "max_tokens": 500,
        "temperature": 0.7,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Вот пример хорошего поста:\n\n{EXAMPLE}\n\n"
                                          f"Теперь напиши такой же пост для этого проекта:\n\n{context}"},
        ],
    }).encode("utf-8")

    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "HTTP-Referer": "https://github.com/autoposter",
        "X-Title": "autoposter",
    })

    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    choices = data.get("choices")
    if not choices:
        raise LLMError(f"empty response: {data}")
    return choices[0]["message"]["content"].strip()


def generate_post(api_key: str, models: list[str], context: str) -> tuple[str, str]:
    if not api_key:
        raise LLMError("OPENROUTER_API_KEY is not set")

    last_err = None
    for model in models:
        try:
            text = _call(api_key, model, context)
            if text:
                return clean(text), model
        except urllib.error.HTTPError as e:
            last_err = f"{model}: HTTP {e.code} {e.read().decode('utf-8', 'ignore')[:200]}"
        except Exception as e:  # noqa: BLE001
            last_err = f"{model}: {e}"
    raise LLMError(f"all models failed. last error: {last_err}")


def clean(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
    text = text.replace("**", "")
    return text.strip()
