
import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# =========================
# CONFIGURATION
# =========================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB_PATH = os.getenv("DB_PATH", "bot.db")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row

# =========================
# DATABASE
# =========================

def init_db():
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT DEFAULT '',
            first_name TEXT DEFAULT '',
            bio TEXT DEFAULT '',
            joined TEXT,
            last_seen TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS action_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT,
            created_at TEXT
        )
    """)

    db.commit()


def now():
    return datetime.now(timezone.utc).isoformat()


def log_action(user_id, action):
    db.execute("""
        INSERT INTO action_logs (user_id, action, created_at)
        VALUES (?, ?, ?)
    """, (user_id, action, now()))
    db.commit()


def save_user(user):
    timestamp = now()

    db.execute("""
        INSERT INTO users
        (user_id, username, first_name, joined, last_seen)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username=excluded.username,
            first_name=excluded.first_name,
            last_seen=excluded.last_seen
    """, (
        user.id,
        user.username or "",
        user.first_name or "",
        timestamp,
        timestamp
    ))

    db.commit()


def prepare(update, action):
    user = update.effective_user

    if user:
        save_user(user)
        log_action(user.id, action)

    return user


def is_admin(user):
    return user is not None and ADMIN_ID != 0 and user.id == ADMIN_ID


def get_user_count():
    return db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]


# =========================
# TEXT MENU
# =========================

MENU = """
🤖 HARRAMM BOT 2.0

👋 Добро пожаловать!

МОИ ВОЗМОЖНОСТИ:

👤 Профиль — твои данные
📊 Статистика — информация о боте
⚙️ Настройки — управление профилем
🛡️ Защита — безопасность
📚 Помощь — список команд

КОМАНДЫ:

/start — главное меню
/help — помощь
/profile — твой профиль
/setbio текст — описание профиля
/clearbio — очистить описание
/id — твой Telegram ID

Введи нужную команду сообщением.
"""


# =========================
# USER COMMANDS
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "start")

    await update.message.reply_text(MENU)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prepare(update, "help")

    await update.message.reply_text(
        "📚 СПИСОК КОМАНД\n\n"
        "/start — главное меню\n"
        "/help — помощь\n"
        "/profile — профиль\n"
        "/setbio текст — изменить описание\n"
        "/clearbio — очистить описание\n"
        "/id — Telegram ID\n"
        "/admin — админ-меню (для администратора)"
    )


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "profile")

    row = db.execute(
        "SELECT * FROM users WHERE user_id=?",
        (user.id,)
    ).fetchone()

    username = f"@{user.username}" if user.username else "не указан"

    await update.message.reply_text(
        "👤 ТВОЙ ПРОФИЛЬ\n\n"
        f"Имя: {user.first_name}\n"
        f"Username: {username}\n"
        f"ID: {user.id}\n"
        f"Описание: {row['bio'] or 'не задано'}\n"
        f"Дата регистрации: {row['joined']}\n"
        f"Последняя активность: {row['last_seen']}"
    )


async def set_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "set_bio")

    bio = " ".join(context.args).strip()

    if not bio:
        await update.message.reply_text(
            "Использование: /setbio Мой текст"
        )
        return

    if len(bio) > 200:
        await update.message.reply_text(
            "Описание не должно превышать 200 символов."
        )
        return

    db.execute(
        "UPDATE users SET bio=? WHERE user_id=?",
        (bio, user.id)
    )
    db.commit()

    await update.message.reply_text(
        "✅ Описание профиля обновлено!"
    )


async def clear_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "clear_bio")

    db.execute(
        "UPDATE users SET bio='' WHERE user_id=?",
        (user.id,)
    )
    db.commit()

    await update.message.reply_text(
        "✅ Описание профиля очищено."
    )


async def get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "get_id")

    await update.message.reply_text(
        f"🆔 Твой Telegram ID: {user.id}"
    )


# =========================
# ADMIN COMMANDS
# =========================

async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "admin_menu")

    if not is_admin(user):
        await update.message.reply_text(
            "⛔ Доступ запрещён."
        )
        return

    await update.message.reply_text(
        "🛡️ ПАНЕЛЬ АДМИНИСТРАТОРА\n\n"
        "/stats — расширенная статистика\n"
        "/users — список пользователей\n"
        "/history ID — история пользователя\n"
        "/logs — журнал действий\n\n"
        "Управление доступно только администратору."
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "admin_stats")

    if not is_admin(user):
        await update.message.reply_text("⛔ Доступ запрещён.")
        return

    users = db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    actions = db.execute(
        "SELECT COUNT(*) FROM action_logs"
    ).fetchone()[0]

    today = datetime.now(timezone.utc).date().isoformat()

    today_users = db.execute(
        "SELECT COUNT(*) FROM users WHERE joined LIKE ?",
        (today + "%",)
    ).fetchone()[0]

    active_today = db.execute(
        "SELECT COUNT(*) FROM users WHERE last_seen LIKE ?",
        (today + "%",)
    ).fetchone()[0]

    await update.message.reply_text(
        "📊 СТАТИСТИКА HARRAMM BOT\n\n"
        f"👥 Всего пользователей: {users}\n"
        f"🆕 Регистраций сегодня: {today_users}\n"
        f"🟢 Активных сегодня: {active_today}\n"
        f"📝 Всего действий: {actions}\n"
        f"🛡️ Администратор ID: {ADMIN_ID}"
    )


async def users_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "admin_users")

    if not is_admin(user):
        await update.message.reply_text("⛔ Доступ запрещён.")
        return

    rows = db.execute("""
        SELECT user_id, username, first_name, joined
        FROM users
        ORDER BY joined DESC
        LIMIT 20
    """).fetchall()

    if not rows:
        await update.message.reply_text("Пользователей пока нет.")
        return

    result = "👥 ПОСЛЕДНИЕ ПОЛЬЗОВАТЕЛИ\n\n"

    for row in rows:
        username = "@" + row["username"] if row["username"] else "нет username"

        result += (
            f"👤 {row['first_name']}\n"
            f"ID: {row['user_id']}\n"
            f"Username: {username}\n"
            f"Регистрация: {row['joined']}\n\n"
        )

    result += f"Всего пользователей: {get_user_count()}"

    await update.message.reply_text(result)


async def user_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin = prepare(update, "admin_history")

    if not is_admin(admin):
        await update.message.reply_text("⛔ Доступ запрещён.")
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Использование: /history ID"
        )
        return

    target_id = int(context.args[0])

    target = db.execute(
        "SELECT * FROM users WHERE user_id=?",
        (target_id,)
    ).fetchone()

    if not target:
        await update.message.reply_text(
            "Пользователь не найден."
        )
        return

    events = db.execute("""
        SELECT action, created_at
        FROM action_logs
        WHERE user_id=?
        ORDER BY id DESC
        LIMIT 15
    """, (target_id,)).fetchall()

    result = (
        "📖 ИСТОРИЯ ПОЛЬЗОВАТЕЛЯ\n\n"
        f"Имя: {target['first_name']}\n"
        f"ID: {target_id}\n"
        f"Username: @{target['username'] or 'не указан'}\n"
        f"Регистрация: {target['joined']}\n"
        f"Последняя активность: {target['last_seen']}\n\n"
        "ПОСЛЕДНИЕ СОБЫТИЯ:\n"
    )

    if events:
        for event in events:
            result += (
                f"• {event['action']} — "
                f"{event['created_at']}\n"
            )
    else:
        result += "Событий пока нет."

    await update.message.reply_text(result)


async def logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "admin_logs")

    if not is_admin(user):
        await update.message.reply_text("⛔ Доступ запрещён.")
        return

    rows = db.execute("""
        SELECT user_id, action, created_at
        FROM action_logs
        ORDER BY id DESC
        LIMIT 20
    """).fetchall()

    if not rows:
        await update.message.reply_text("Журнал пока пуст.")
        return

    result = "📋 ЖУРНАЛ ДЕЙСТВИЙ\n\n"

    for row in rows:
        result += (
            f"👤 ID: {row['user_id']}\n"
            f"Действие: {row['action']}\n"
            f"Время: {row['created_at']}\n\n"
        )

    await update.message.reply_text(result)


# =========================
# AUTOMATIC REPLIES
# =========================

async def auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = prepare(update, "message")

    message = update.message.text.lower().strip()

    if message in ["привет", "здравствуйте", "хай"]:
        answer = "👋 Привет! Рад тебя видеть."

    elif message in ["спасибо", "спс"]:
        answer = "😊 Всегда пожалуйста!"

    elif message in ["как дела", "как ты"]:
        answer = "🤖 Всё отлично! Harramm Bot работает."

    else:
        answer = (
            "🤔 Я пока не знаю, как ответить.\n"
            "Напиши /help, чтобы посмотреть команды."
        )

    await update.message.reply_text(answer)


# =========================
# ERROR HANDLER
# =========================

async def error_handler(update, context):
    logger.error(
        "Ошибка обработки обновления",
        exc_info=context.error
    )


# =========================
# MAIN
# =========================

def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN!")

    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("setbio", set_bio))
    app.add_handler(CommandHandler("clearbio", clear_bio))
    app.add_handler(CommandHandler("id", get_id))

    app.add_handler(CommandHandler("admin", admin_menu))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("users", users_list))
    app.add_handler(CommandHandler("history", user_history))
    app.add_handler(CommandHandler("logs", logs))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            auto_reply
        )
    )

    app.add_error_handler(error_handler)

    logger.info("Harramm Bot 2.0 запущен!")

    app.run_polling()


if __name__ == "__main__":
    main()
