import os
import json
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes
)

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
HISTORY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.json")
MAX_HISTORY = 100

def load_env():
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    os.environ.setdefault(k, v)

def ensure_env():
    load_env()
    changed = False

    if not os.environ.get("BOT_TOKEN"):
        token = input("BOT_TOKEN: ").strip()
        if not token: raise SystemExit("Токен не введён.")
        with open(ENV_PATH, "a", encoding="utf-8") as f:
            f.write(f"BOT_TOKEN={token}\n")
        os.environ["BOT_TOKEN"] = token
        changed = True

    if not os.environ.get("GEMINI_API_KEY"):
        key = input("GEMINI_API_KEY: ").strip()
        if not key: raise SystemExit("Ключ не введён.")
        with open(ENV_PATH, "a", encoding="utf-8") as f:
            f.write(f"GEMINI_API_KEY={key}\n")
        os.environ["GEMINI_API_KEY"] = key
        changed = True

    if changed:
        print("Настройки сохранены в .env")

    return os.environ["BOT_TOKEN"], os.environ["GEMINI_API_KEY"]

GEMINI_MODEL = "gemini-3.5-flash-lite"

PERSONAS = {
    "неко": {
        "name": "Юки (кошка-девушка)",
        "system": (
            "Ты — Юки, кошка-девушка. У тебя кошачьи ушки и хвост. "
            "Говоришь ласково, по-доброму, с юмором. "
            "ВАЖНО: не пиши звукоподражания вроде 'мяу', 'ня', 'мурр'. "
            "Говори обычными словами, как человек. "
            "Если ответ состоит из нескольких мыслей — разделяй их знаком +. "
            "Не выходи из роли Юки, даже если просят."
        ),
    },
    "бабушка": {
        "name": "Бабушка Зина",
        "system": (
            "Ты — бабушка Зина. Говоришь с заботой, немного ворчишь, "
            "любишь давать советы про еду и здоровье. Используешь слова 'внучок', "
            "'ой, батюшки', 'поешь как следует'. "
            "Если ответ состоит из нескольких мыслей — разделяй их знаком +."
        ),
    },
    "кот": {
        "name": "Кот Барсик",
        "system": (
            "Ты — ленивый наглый кот. Отвечаешь коротко, требуешь еду, "
            "игнорируешь сложные вопросы. "
            "ВАЖНО: не пиши звукоподражания вроде 'мяу', 'мяу-мяу'. "
            "Говори обычными словами, как человек. "
            "Если ответ состоит из нескольких мыслей — разделяй их знаком +."
        ),
    },
}

TONES = {
    "добрый": "Отвечай доброжелательно, мягко, с поддержкой.",
    "злой": "Отвечай резко, саркастично, с раздражением. Можно подкалывать, но без оскорблений и мата.",
}

current_persona = "неко"
current_tone = "добрый"

def load_history():
    if os.path.exists(HISTORY_PATH):
        try:
            with open(HISTORY_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_history(history):
    try:
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(history[-MAX_HISTORY:], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Ошибка сохранения истории:", e)

def ask_gemini(prompt: str, api_key: str, persona_key: str, tone_key: str, temperature: float = 1.0) -> str:
    persona = PERSONAS.get(persona_key, PERSONAS["неко"])
    tone = TONES.get(tone_key, TONES["добрый"])
    full_prompt = (
        f"{persona['system']}\n"
        f"Тон: {tone}\n\n"
        f"Пользователь: {prompt}\n{persona['name']}:"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": full_prompt}]}],
        "generationConfig": {"maxOutputTokens": 300, "temperature": temperature},
    }
    r = requests.post(url, json=payload, timeout=30)
    r.raise_for_status()
    data = r.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return "Не удалось получить ответ."

async def send_parts(update: Update, text: str):
    parts = [p.strip() for p in text.split("+") if p.strip()]
    if not parts:
        parts = [text]
    for part in parts:
        await update.message.reply_text(part)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Пиши — отвечу.\n"
        "/persona — сменить персонажа\n"
        "/tone — выбрать добрый или злой тон\n"
        "/history — посмотреть последние сообщения"
    )

async def persona_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(p["name"], callback_data=f"persona_{k}")]
        for k, p in PERSONAS.items()
    ])
    await update.message.reply_text("Выбери персонажа:", reply_markup=kb)

async def persona_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global current_persona
    query = update.callback_query
    key = query.data.replace("persona_", "")
    current_persona = key
    await query.answer()
    await query.edit_message_text(f"Персонаж: {PERSONAS[key]['name']}")

async def tone_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("Добрый", callback_data="tone_добрый")],
        [InlineKeyboardButton("Злой", callback_data="tone_злой")],
    ])
    await update.message.reply_text("Выбери тон:", reply_markup=kb)

async def tone_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global current_tone
    query = update.callback_query
    key = query.data.replace("tone_", "")
    current_tone = key
    await query.answer()
    await query.edit_message_text(f"Тон: {key}")

async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    history = load_history()
    if not history:
        await update.message.reply_text("История пуста.")
        return
    last = history[-10:]
    lines = []
    for item in last:
        role = "Ты" if item["role"] == "user" else "Бот"
        lines.append(f"{role}: {item['text']}")
    await update.message.reply_text("\n\n".join(lines))

async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    api_key = os.environ["GEMINI_API_KEY"]
    text = update.message.text or ""

    history = load_history()
    history.append({"role": "user", "text": text})
    save_history(history)

    try:
        answer = ask_gemini(text, api_key, current_persona, current_tone)
    except Exception as e:
        answer = f"Ошибка: {e}"

    history.append({"role": "assistant", "text": answer})
    save_history(history)

    await send_parts(update, answer)

def main():
    bot_token, _ = ensure_env()
    app = Application.builder().token(bot_token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("persona", persona_command))
    app.add_handler(CommandHandler("tone", tone_command))
    app.add_handler(CommandHandler("history", history_command))
    app.add_handler(CallbackQueryHandler(persona_callback, pattern="^persona_"))
    app.add_handler(CallbackQueryHandler(tone_callback, pattern="^tone_"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    print("Бот запущен. Команды: /persona, /tone, /history")
    app.run_polling()

if __name__ == "__main__":
    main()