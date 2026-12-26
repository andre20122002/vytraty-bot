"""Telegram-бот для обліку витрат.

Запуск:  TELEGRAM_BOT_TOKEN=... python bot.py
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from vytraty.categories import KEYWORDS, OTHER, categorize, clean_category, normalize
from vytraty.chart import render_chart
from vytraty.parser import format_amount, parse_expense
from vytraty.reports import build_report, format_list, period_bounds
from vytraty.storage import Storage

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # щоб токен не потрапляв у лог із URL запитів
log = logging.getLogger("vytraty")

TZ = ZoneInfo(os.environ.get("BOT_TIMEZONE", "Europe/Kyiv"))
DB_PATH = os.environ.get("DB_PATH", "expenses.db")
# Необов'язково: Telegram ID через кому, яким дозволено користуватися ботом.
ALLOWED = {int(x) for x in os.environ.get("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x}

HELP = """Привіт! Я рахую твої витрати.

Пиши як зручно:
• кава 80
• 80 таксі
• обід 245,50 грн
• квіти 300 #подарунки — категорія вручну (я її запам'ятаю для цього слова)

Команди:
/today — звіт за сьогодні
/week — звіт за тиждень
/month — звіт за місяць
/chart — графік за місяць (можна /chart тиждень або /chart сьогодні)
/last — останні записи (можна /last 20)
/undo — видалити останній запис
/cat Назва — змінити категорію останнього запису
/categories — список категорій"""


def storage(context: ContextTypes.DEFAULT_TYPE) -> Storage:
    return context.application.bot_data["storage"]


def allowed(update: Update) -> bool:
    return not ALLOWED or (update.effective_user is not None and update.effective_user.id in ALLOWED)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    await update.effective_message.reply_text(HELP)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    parsed = parse_expense(update.effective_message.text or "")
    if parsed is None:
        await update.effective_message.reply_text(
            "Не зрозумів 🤔 Напиши назву і суму, наприклад «кава 80» або «80 таксі». "
            "Усі команди: /help"
        )
        return
    db = storage(context)
    user_id = update.effective_user.id
    if parsed.category:
        category = clean_category(parsed.category)
        first_word = normalize(parsed.description).split()[0]
        db.remember_rule(user_id, first_word, category)
    else:
        category = categorize(parsed.description, db.rules(user_id))
    db.add(user_id, parsed.description, parsed.amount_kop, category)
    hint = "" if category != OTHER else "\nЩоб задати категорію: /cat Назва"
    await update.effective_message.reply_text(
        f"✅ {parsed.description} — {format_amount(parsed.amount_kop)} · {category}{hint}"
    )


def report_command(period: str):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not allowed(update):
            return
        text = build_report(storage(context), update.effective_user.id, period, datetime.now(TZ))
        await update.effective_message.reply_text(text)
    return handler


CHART_PERIODS = {"сьогодні": "today", "today": "today", "день": "today",
                 "тиждень": "week", "week": "week", "місяць": "month", "month": "month"}


async def chart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    word = context.args[0].lower() if context.args else "місяць"
    period = CHART_PERIODS.get(word)
    if period is None:
        await update.effective_message.reply_text("Напиши /chart, /chart тиждень або /chart сьогодні")
        return
    now = datetime.now(TZ)
    items = storage(context).between(update.effective_user.id, *period_bounds(period, now))
    picture = render_chart(period, now, items)
    if picture is None:
        await update.effective_message.reply_text("За цей період витрат поки немає, малювати нічого.")
        return
    await update.effective_message.reply_photo(picture)


async def last(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    try:
        limit = max(1, min(int(context.args[0]), 50)) if context.args else 10
    except ValueError:
        limit = 10
    items = storage(context).last(update.effective_user.id, limit)
    await update.effective_message.reply_text(format_list(items, TZ))


async def undo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    removed = storage(context).delete_last(update.effective_user.id)
    if removed is None:
        await update.effective_message.reply_text("Нема чого видаляти.")
    else:
        await update.effective_message.reply_text(
            f"🗑 Видалив: {removed.description} — {format_amount(removed.amount_kop)}"
        )


async def set_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    if not context.args:
        await update.effective_message.reply_text("Напиши так: /cat Транспорт")
        return
    db = storage(context)
    user_id = update.effective_user.id
    items = db.last(user_id, 1)
    if not items:
        await update.effective_message.reply_text("Ще немає жодного запису.")
        return
    category = clean_category(" ".join(context.args).lstrip("#"))
    db.set_category(items[0].id, category)
    db.remember_rule(user_id, normalize(items[0].description).split()[0], category)
    await update.effective_message.reply_text(f"Готово: {items[0].description} → {category}")


async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    names = "\n".join(f"• {name}" for name in [*KEYWORDS, OTHER])
    await update.effective_message.reply_text(f"Категорії:\n{names}\n\nМожна вигадати і свою: «кава 80 #свято»")


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("Не задано TELEGRAM_BOT_TOKEN. Як його отримати, написано в README.md")

    app = Application.builder().token(token).build()
    app.bot_data["storage"] = Storage(DB_PATH)
    # Лише нові повідомлення: якщо відредагувати старе, бот не запише витрату вдруге.
    only_new = filters.UpdateType.MESSAGE
    commands = {
        ("start", "help"): start,
        "today": report_command("today"),
        "week": report_command("week"),
        "month": report_command("month"),
        "chart": chart,
        "last": last,
        "undo": undo,
        "cat": set_category,
        "categories": categories,
    }
    for names, handler in commands.items():
        app.add_handler(CommandHandler(names, handler, filters=only_new))
    app.add_handler(MessageHandler(only_new & filters.TEXT & ~filters.COMMAND, on_text))
    log.info("Бот запущено. Зупинити: Ctrl+C")
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
