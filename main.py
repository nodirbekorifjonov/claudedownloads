"""
main.py — Botni ishga tushirish
"""

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv

from handlers import router

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
LOG_CHANNEL_ID = os.getenv("LOG_CHANNEL_ID")

if not BOT_TOKEN:
    print("❌ XATO: BOT_TOKEN topilmadi! .env faylini tekshiring.")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logging.getLogger("aiogram").setLevel(logging.WARNING)
logging.getLogger("yt_dlp").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


async def main() -> None:
    logger.info("=" * 55)
    logger.info("🤖 All-in-One Downloader Bot ishga tushmoqda...")
    if LOG_CHANNEL_ID:
        logger.info(f"📢 Log kanali: {LOG_CHANNEL_ID}")
    else:
        logger.warning("⚠️  LOG_CHANNEL_ID topilmadi — log yuborilmaydi")
    logger.info("=" * 55)

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)

    bot_info = await bot.get_me()
    logger.info(f"✅ Bot: @{bot_info.username} ({bot_info.full_name})")
    logger.info("🚀 Polling boshlandi!")

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        await bot.session.close()
        logger.info("Bot to'xtatildi.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⛔ To'xtatildi (Ctrl+C)")
    except Exception as e:
        logger.critical(f"Kritik xato: {e}")
        sys.exit(1)
