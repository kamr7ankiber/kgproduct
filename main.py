import logging
import os
import sqlite3
from datetime import time
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "data.sqlite3")
TZ = ZoneInfo("Asia/Baku")

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO"),
)
logger = logging.getLogger("kg-product-hunter")


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS subscribers (chat_id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        con.commit()


def add_subscriber(chat_id: int) -> None:
    with sqlite3.connect(DB_PATH) as con:
        con.execute("INSERT OR IGNORE INTO subscribers(chat_id) VALUES (?)", (chat_id,))
        con.commit()


def get_subscribers() -> list[int]:
    with sqlite3.connect(DB_PATH) as con:
        return [row[0] for row in con.execute("SELECT chat_id FROM subscribers").fetchall()]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat:
        add_subscriber(update.effective_chat.id)
    await update.message.reply_text(
        "Salam! Mən KG PRODUCT HUNTER botuyam.\n\n"
        "Avtomobil aksesuarları üzrə gündəlik məhsul araşdırması üçün hazırlanmışam.\n"
        "Komandalar:\n"
        "/status — sistemin vəziyyəti\n"
        "/scan — məhsul axtarışını yoxla\n"
        "/help — kömək\n\n"
        "Qeyd: Məhsul mənbələri hələ qoşulmayıb; real nəticələr hazır olduqda göndəriləcək."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "/start — botu aktivləşdir və hesabat siyahısına qoşul\n"
        "/status — botun işləkliyini yoxla\n"
        "/scan — məhsul analiz modulunun vəziyyətini yoxla"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "KG PRODUCT HUNTER: ONLINE\n"
        "Telegram bağlantısı: aktiv\n"
        "Bazar/trend mənbələri: növbəti mərhələdə qoşulacaq\n"
        "Gündəlik hesabat: mənbələr aktivləşdirildikdən sonra"
    )


async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Məhsul skaneri hələ konfiqurasiya mərhələsindədir. "
        "TikTok Creative Center və təchizatçı mənbələri qoşulmadan məhsul və qiymət uydurmayacağam."
    )


async def daily_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    # Deliberately does not send fabricated products. The real scanner will populate this report.
    message = (
        "KG PRODUCT HUNTER — gündəlik yoxlama\n\n"
        "Bot işləyir, lakin məhsul mənbələri hələ qoşulmayıb. "
        "Mənbələr aktivləşdirilən kimi real məhsul linkləri, qiymətlər və satış mətnləri göndəriləcək."
    )
    for chat_id in get_subscribers():
        try:
            await context.bot.send_message(chat_id=chat_id, text=message)
        except Exception:
            logger.exception("Could not send daily message to chat_id=%s", chat_id)


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is missing")
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("scan", scan))
    app.job_queue.run_daily(daily_job, time=time(hour=9, minute=0, tzinfo=TZ), name="daily-report")
    logger.info("KG PRODUCT HUNTER bot is starting")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
