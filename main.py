
import os
import sqlite3
import logging
from datetime import datetime

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# НАСТРОЙКИ
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

logging.basicConfig(level=logging.INFO)
db = sqlite3.connect("bot.db", check_same_thread=False)

# БАЗА ДАННЫХ
db.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    joined TEXT
)
""")
db.commit()


def save_user(user):
    db.execute("""
    INSERT OR IGNORE INTO users
    (user_id, username, first_name, joined)
    VALUES (?, ?, ?, ?)
    """, (
        user.id,
        user.username or "",
        user.first_name or "",
        datetime.now().isoformat()
    ))

    db.execute("""
    UPDATE users SET username=?, first_name=?
    WHERE user_id=?
    """, (user.username or "", user.first_name or "", user.id))

    db.commit()


# ГЛАВНОЕ МЕНЮ
MENU = """
👋 Добро пожаловать в Harramm Bot!

🤖 Я многофункциональный Telegram-бот.

📌 МОИ ВОЗМОЖНОСТИ:

👤 Профиль — информация о тебе
📊 Статистика — информация о боте
🔎 Поиск — справка по открытым источникам
🛡️ Защита — советы по безопасности
⚙️ Настройки — настройки аккаунта

📚 СПИСОК КОМАНД:

/start — главное меню
/help — помощь
/profile — твой профиль
/stats — статистика
/id — твой Telegram ID

Выбери команду, написав её сообщением.
"""


# START
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)

    await update.message.reply_text(MENU)


# HELP
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❓ ПОМОЩЬ\n\n"
        "/start — главное меню\n"
        "/profile — профиль\n"
        "/stats — статистика\n"
        "/id — Telegram ID\n\n"
        "Все команды вводятся обычным текстом."
    )


# PROFILE
async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)

    count = db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    await update.message.reply_text(
        "👤 ТВОЙ ПРОФИЛЬ\n\n"
        f"Имя: {user.first_name}\n"
        f"Username: @{user.username or 'не указан'}\n"
        f"ID: {user.id}\n"
        f"Пользователей бота: {count}"
    )


# ID
async def get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"🆔 Твой Telegram ID: {user.id}"
    )


# STATS
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if ADMIN_ID == 0 or user.id != ADMIN_ID:
        await update.message.reply_text(
            "⛔ Эта команда доступна только администратору."
        )
        return

    count = db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    await update.message.reply_text(
        "📊 СТАТИСТИКА БОТА\n\n"
        f"👥 Всего пользователей: {count}\n"
        "🟢 Статус: работает"
    )


# АВТОМАТИЧЕСКИЕ ОТВЕТЫ
async def auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)

    message = update.message.text.lower().strip()

    if message in ["привет", "здравствуйте", "хай"]:
        answer = "👋 Привет! Напиши /help, чтобы посмотреть команды."

    elif message in ["спасибо", "спс"]:
        answer = "😊 Всегда пожалуйста!"

    elif message in ["как дела", "как ты"]:
        answer = "🤖 Всё отлично! Я работаю."

    else:
        answer = (
            "🤔 Я пока не знаю, как ответить на это сообщение.\n"
            "Напиши /help для списка команд."
        )

    await update.message.reply_text(answer)


# ЗАПУСК
def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN в переменных окружения!")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("id", get_id))
    app.add_handler(CommandHandler("stats", stats))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, auto_reply)
    )

    print("Harramm Bot запущен!")

    app.run_polling()


if __name__ == "__main__":
    main()
