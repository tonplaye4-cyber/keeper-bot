```python
import os
import sqlite3
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = 8888806642

db = sqlite3.connect("keeper.db", check_same_thread=False)

db.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    stars INTEGER DEFAULT 0,
    gram INTEGER DEFAULT 0
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT,
    currency TEXT,
    amount INTEGER,
    created_at TEXT
)
""")

db.commit()


def register(user):
    db.execute(
        "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
        (user.id, user.username or "")
    )
    db.commit()


def owner(user):
    return user.id == OWNER_ID


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register(user)

    await update.message.reply_text(
        "👋 Добро пожаловать в Keeper!\n\n"
        "⭐ /balance — мой баланс\n"
        "📋 /transactions — история операций"
    )


async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register(user)

    row = db.execute(
        "SELECT stars, gram FROM users WHERE user_id=?",
        (user.id,)
    ).fetchone()

    await update.message.reply_text(
        f"⭐ Stars: {row[0]}\n"
        f"💎 GRAM: {row[1]}\n\n"
        "Это внутренние баллы Keeper."
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner(update.effective_user):
        await update.message.reply_text("⛔ Доступ запрещён.")
        return

    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    await update.message.reply_text(
        "👑 KEEPER OWNER PANEL\n\n"
        f"👥 Пользователей: {count}\n\n"
        "/users — пользователи\n"
        "/give ID stars 100 — начислить\n"
        "/take ID stars 100 — списать\n"
        "/balance_id ID — баланс пользователя\n"
        "/transactions — журнал"
    )


async def users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner(update.effective_user):
        return

    rows = db.execute(
        "SELECT user_id, username FROM users ORDER BY user_id DESC LIMIT 30"
    ).fetchall()

    if not rows:
        await update.message.reply_text("Пользователей пока нет.")
        return

    result = "👥 ПОЛЬЗОВАТЕЛИ\n\n"

    for uid, username in rows:
        result += f"ID: {uid} | @{username or 'нет'}\n"

    await update.message.reply_text(result)


async def change_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner(update.effective_user):
        return

    if len(context.args) != 3:
        await update.message.reply_text(
            "Формат: /give ID stars 100\n"
            "Или: /take ID gram 50"
        )
        return

    try:
        uid = int(context.args[0])
        currency = context.args[1].lower()
        amount = int(context.args[2])

        if currency not in ("stars", "gram") or amount <= 0:
            raise ValueError

    except ValueError:
        await update.message.reply_text("Неверные параметры.")
        return

    register_user = db.execute(
        "SELECT user_id FROM users WHERE user_id=?",
        (uid,)
    ).fetchone()

    if not register_user:
        await update.message.reply_text("Пользователь не найден.")
        return

    action = update.message.text.split()[0].lower()

    if action == "/take":
        current = db.execute(
            f"SELECT {currency} FROM users WHERE user_id=?",
            (uid,)
        ).fetchone()[0]

        if current < amount:
            await update.message.reply_text("Недостаточно баллов.")
            return

        amount_to_add = -amount
        label = "Списание"
    else:
        amount_to_add = amount
        label = "Начисление"

    db.execute(
        f"UPDATE users SET {currency} = {currency} + ? WHERE user_id=?",
        (amount_to_add, uid)
    )

    db.execute(
        """INSERT INTO transactions
        (user_id, action, currency, amount, created_at)
        VALUES (?, ?, ?, ?, ?)""",
        (
            uid,
            label,
            currency,
            amount,
            datetime.now(timezone.utc).isoformat()
        )
    )

    db.commit()

    await update.message.reply_text(
        f"✅ {label} выполнено!\n"
        f"Пользователь: {uid}\n"
        f"Валюта: {currency}\n"
        f"Количество: {amount}"
    )


async def balance_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner(update.effective_user):
        return

    if len(context.args) != 1:
        await update.message.reply_text("Формат: /balance_id ID")
        return

    try:
        uid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Неверный ID.")
        return

    row = db.execute(
        "SELECT stars, gram FROM users WHERE user_id=?",
        (uid,)
    ).fetchone()

    if not row:
        await update.message.reply_text("Пользователь не найден.")
        return

    await update.message.reply_text(
        f"👤 ID: {uid}\n"
        f"⭐ Stars: {row[0]}\n"
        f"💎 GRAM: {row[1]}"
    )


async def transactions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner(update.effective_user):
        return

    rows = db.execute(
        """SELECT user_id, action, currency, amount, created_at
        FROM transactions ORDER BY id DESC LIMIT 20"""
    ).fetchall()

    if not rows:
        await update.message.reply_text("Операций пока нет.")
        return

    result = "📋 ИСТОРИЯ ОПЕРАЦИЙ\n\n"

    for uid, action, currency, amount, date in rows:
        result += (
            f"ID: {uid}\n"
            f"{action}: {amount} {currency}\n"
            f"{date}\n\n"
        )

    await update.message.reply_text(result)


app = Application.builder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("balance", balance))
app.add_handler(CommandHandler("admin", admin))
app.add_handler(CommandHandler("users", users))
app.add_handler(CommandHandler("give", change_balance))
app.add_handler(CommandHandler("take", change_balance))
app.add_handler(CommandHandler("balance_id", balance_id))
app.add_handler(CommandHandler("transactions", transactions))

app.run_polling()
```
