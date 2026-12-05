import asyncio
import logging
import os
import sqlite3
from datetime import time
from zoneinfo import ZoneInfo

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
EVERYINFRA_API_KEY = os.getenv("EVERYINFRA_API_KEY", "").strip()
EVERYINFRA_URL = "https://api.everyinfra.com/api/v1/social"
EVERYINFRA_ACCOUNT_URL = "https://api.everyinfra.com/api/v1/account"
DB_PATH = os.getenv("DB_PATH", "data.sqlite3")
TZ = ZoneInfo("Asia/Baku")

SEARCH_TERMS = [
    ("Автомобильные аксессуары", "автомобильные аксессуары"),
    ("Автомобильный органайзер", "车载收纳"),
    ("Аксессуары салона авто", "汽车内饰"),
]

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


def taobao_search(keyword: str) -> dict:
    response = requests.post(
        EVERYINFRA_URL,
        headers={
            "Authorization": f"Bearer {EVERYINFRA_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "platform": "taobao",
            "action": "search",
            "params": {"keyword": keyword},
        },
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"EveryInfra HTTP {response.status_code}: {response.text[:500]}")
    data = response.json()
    if not isinstance(data, dict):
        raise RuntimeError("EveryInfra returned an unexpected response format")
    return data


def get_account_balance() -> dict:
    response = requests.get(
        EVERYINFRA_ACCOUNT_URL,
        headers={"Authorization": f"Bearer {EVERYINFRA_API_KEY}"},
        timeout=20,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"EveryInfra HTTP {response.status_code}")
    data = response.json()
    if not isinstance(data, dict):
        raise RuntimeError("EveryInfra returned an unexpected response format")
    return data


def format_products(data: dict, heading: str) -> list[str]:
    results = data.get("results") or []
    lines = [f"🔎 {heading}: {len(results)} nəticə"]
    for index, item in enumerate(results[:10], 1):
        title = str(item.get("title") or item.get("name") or "Ad yoxdur").strip()
        price = item.get("price")
        currency = item.get("currency") or "CNY"
        url = item.get("url") or ""
        sold = item.get("sold_count")
        shop = item.get("shop_name")
        lines.append(f"{index}. {title[:180]}")
        if price is not None:
            lines.append(f"   Qiymət: {price} {currency}")
        if sold is not None:
            lines.append(f"   Satış: {sold}")
        if shop:
            lines.append(f"   Mağaza: {str(shop)[:100]}")
        if url:
            lines.append(f"   {url}")
    billing = data.get("billing") or {}
    charged = billing.get("charged_usd")
    if charged is not None:
        lines.append(f"API xərci: ${charged}")
    return lines


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat:
        add_subscriber(update.effective_chat.id)
    await update.message.reply_text(
        "Salam! Mən KG PRODUCT HUNTER botuyam.\n\n"
        "Avtomobil aksesuarları üzrə məhsul araşdırması aparıram.\n"
        "Komandalar:\n"
        "/status — sistemin vəziyyəti\n"
        "/balance — EveryInfra balansını yoxla (pulsuz)\n"
        "/scan — Taobao-da məhsul axtar\n"
        "/help — kömək"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "/start — botu aktivləşdir və hesabat siyahısına qoşul\n"
        "/status — botun işləkliyini yoxla\n"
        "/balance — EveryInfra balansını yoxla (pulsuz)\n"
        "/scan — Taobao-da üç açar sözlə məhsul axtar"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    key_status = "aktiv" if EVERYINFRA_API_KEY else "təyin edilməyib"
    await update.message.reply_text(
        "KG PRODUCT HUNTER: ONLINE\n"
        "Telegram bağlantısı: aktiv\n"
        f"EveryInfra API açarı: {key_status}\n"
        "Taobao axtarışı: /scan"
    )


async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not EVERYINFRA_API_KEY:
        await update.message.reply_text("EVERYINFRA_API_KEY Railway Variables bölməsində tapılmadı.")
        return
    await update.message.reply_text("Balans yoxlanılır... Bu sorğu pulsuzdur.")
    try:
        data = await asyncio.to_thread(get_account_balance)
        wallet = data.get("balance") or {}
        paid = wallet.get("paid_usd", 0)
        bonus = wallet.get("bonus_usd", 0)
        total = wallet.get("total_usd", 0)
        await update.message.reply_text(
            "💳 EveryInfra balansı\n\n"
            f"Ödənişli balans: ${paid}\n"
            f"Bonus balans: ${bonus}\n"
            f"Ümumi balans: ${total}\n\n"
            "Bu yoxlama pulsuzdur."
        )
    except Exception as exc:
        logger.exception("EveryInfra balance check failed")
        await update.message.reply_text(
            f"Balansı yoxlamaq alınmadı: {str(exc)[:180]}\n"
            "API açarını və Railway Variables bölməsini yoxlamaq lazımdır."
        )


async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not EVERYINFRA_API_KEY:
        await update.message.reply_text("EVERYINFRA_API_KEY Railway Variables bölməsində tapılmadı.")
        return

    await update.message.reply_text(
        "Taobao axtarışı başlayır. Üç sorğu göndəriləcək; uğurlu hər sorğunun ödənişi hesab balansından çıxıla bilər."
    )
    report = ["KG PRODUCT HUNTER — Taobao nəticələri", ""]
    total = 0
    for heading, keyword in SEARCH_TERMS:
        try:
            data = await asyncio.to_thread(taobao_search, keyword)
            products = data.get("results") or []
            total += len(products)
            report.extend(format_products(data, heading))
            report.append("")
        except Exception as exc:
            logger.exception("Taobao search failed for %s", keyword)
            report.append(f"⚠️ {heading}: axtarış alınmadı ({str(exc)[:250]})")
            report.append("")

    if total == 0:
        report.append("Hələ məhsul nəticəsi alınmadı. API cavabını və balansı yoxlamaq lazımdır.")
    message = "\n".join(report)
    for start_at in range(0, len(message), 3800):
        await update.message.reply_text(message[start_at:start_at + 3800])


async def daily_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    # Daily product searches are intentionally not enabled until the user confirms recurring API spend.
    message = (
        "KG PRODUCT HUNTER — gündəlik yoxlama\n\n"
        "Bot işləyir. Taobao məhsul axtarışını başlatmaq üçün /scan yaz."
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
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("scan", scan))
    app.job_queue.run_daily(daily_job, time=time(hour=9, minute=0, tzinfo=TZ), name="daily-report")
    logger.info("KG PRODUCT HUNTER bot is starting")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
