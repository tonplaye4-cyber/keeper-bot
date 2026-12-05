import os
import sqlite3
from datetime import datetime, timezone

from telegram import Update, LabeledPrice
from telegram.ext import (
    Application,
    CommandHandler,
    PreCheckoutQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = 8888806642
PRICE = 10

db = sqlite3.connect("keeper.db", check_same_thread=False)
db.execute("""
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    amount INTEGER,
    currency TEXT,
    charge_id TEXT,
    created_at TEXT
)
""")
db.commit()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Добро пожаловать в Keeper!\n\n"
        "⭐ /buy — купить Stars-товар\n"
        "📋 /transactions — история платежей"
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("⛔ Нет доступа.")
        return

    count = db.execute(
        "SELECT COUNT(*) FROM transactions"
    ).fetchone()[0]

    await update.message.reply_text(
        f"👑 KEEPER OWNER PANEL\n\n"
        f"ID владельца: {OWNER_ID}\n"
        f"Подтверждённых платежей: {count}\n\n"
        f"/transactions — журнал операций"
    )


async def buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_invoice(
        chat_id=update.effective_chat.id,
        title="Keeper — цифровой товар",
        description="Тестовый цифровой товар Keeper",
        payload="keeper_product_001",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice("Цифровой товар", PRICE)],
    )


async def precheckout(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    await update.pre_checkout_query.answer(ok=True)


async def successful_payment(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    payment = update.message.successful_payment
    user = update.effective_user

    if payment.currency != "XTR":
        return

    db.execute(
        """INSERT INTO transactions
        (user_id, username, amount, currency, charge_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (
            user.id,
            user.username or "",
            payment.total_amount,
            payment.currency,
            payment.telegram_payment_charge_id,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    db.commit()

    await update.message.reply_text(
        "✅ Оплата подтверждена Telegram!\n"
        f"Сумма: {payment.total_amount} Stars\n"
        f"ID: {payment.telegram_payment_charge_id}"
    )


async def transactions(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("⛔ Нет доступа.")
        return

    rows = db.execute(
        """SELECT user_id, username, amount, created_at
        FROM transactions ORDER BY id DESC LIMIT 15"""
    ).fetchall()

    if not rows:
        await update.message.reply_text("Платежей пока нет.")
        return

    result = "📋 ПОСЛЕДНИЕ ПЛАТЕЖИ\n\n"

    for user_id, username, amount, date in rows:
        result += (
            f"👤 {username or user_id}\n"
            f"⭐ {amount} Stars\n"
            f"🕒 {date}\n\n"
        )

    await update.message.reply_text(result)


app = Application.builder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("admin", admin))
app.add_handler(CommandHandler("buy", buy))
app.add_handler(CommandHandler("transactions", transactions))
app.add_handler(PreCheckoutQueryHandler(precheckout))
app.add_handler(
    MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment)
)

app.run_polling()
