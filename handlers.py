"""
handlers.py — Telegram bot handlerlari

Yangi imkoniyatlar:
1. Resolution tanlash (480p, 720p, audio...)
2. Instagram videosida "Musiqani topish" tugmasi
3. Barcha foydalanuvchi so'rovlari log kanaliga yuboriladi
"""

import os
import logging
import hashlib
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from aiogram import Router, F
from aiogram.types import (
    Message, FSInputFile, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.filters import CommandStart, Command
from aiogram.utils.markdown import hbold, hcode

from downloader import (
    is_valid_url,
    detect_platform,
    get_video_info,
    download_video_resolution,
    download_audio_only,
    download_media,
    find_music_in_video,
    search_and_download_music,
    cleanup_file,
)

logger = logging.getLogger(__name__)
router = Router()

# Log kanalining ID si — .env dan olinadi
LOG_CHANNEL_ID = os.getenv("LOG_CHANNEL_ID")

PLATFORM_ICONS = {
    "youtube": "🎬 YouTube",
    "instagram": "📸 Instagram",
    "yandex_music": "🎵 Yandex Music",
    "vk": "💙 VK",
    "facebook": "👥 Facebook",
    "tiktok": "🎵 TikTok",
    "soundcloud": "🎧 SoundCloud",
    "generic": "🌐 Sayt",
}

# Callback ma'lumotlarini saqlash (xotira ichida)
# Format: {callback_key: url}
url_cache: dict[str, str] = {}


# ──────────────────────────────────────────────
# Log kanalga yuborish
# ──────────────────────────────────────────────

async def log_to_channel(bot, user: object, url: str, platform: str) -> None:
    """Foydalanuvchi so'rovini log kanaliga yuboradi."""
    if not LOG_CHANNEL_ID:
        return
    try:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        text = (
            f"📥 <b>Yangi so'rov</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👤 Foydalanuvchi: <a href='tg://user?id={user.id}'>{user.full_name}</a>\n"
            f"🆔 ID: <code>{user.id}</code>\n"
            f"🔗 Username: @{user.username or 'yo\'q'}\n"
            f"📡 Platforma: {PLATFORM_ICONS.get(platform, platform)}\n"
            f"🔗 Link: {url}\n"
            f"🕐 Vaqt: {now}"
        )
        await bot.send_message(
            chat_id=int(LOG_CHANNEL_ID),
            text=text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
    except Exception as e:
        logger.warning(f"Log kanalga yuborishda xato: {e}")


# ──────────────────────────────────────────────
# /start
# ──────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        f"👋 Salom, {hbold(message.from_user.full_name)}!\n\n"
        f"🤖 {hbold('All-in-One Video Downloader')}\n\n"
        f"{hbold('Imkoniyatlar:')}\n"
        "• 🎬 YouTube — sifat tanlash (480p/720p/...)\n"
        "• 📸 Instagram — video + musiqa topish\n"
        "• 🎵 TikTok, Facebook, VK, Pinterest\n"
        "• 🎧 Yandex Music, SoundCloud\n"
        "• 🌐 1000+ sayt\n\n"
        f"{hbold('Foydalanish:')}\n"
        "📎 Link yuboring → sifat tanlang → yuklab oling!\n\n"
        "/audio [link] — faqat MP3\n"
        "/help — yordam",
        parse_mode="HTML",
    )


# ──────────────────────────────────────────────
# /help
# ──────────────────────────────────────────────

@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        f"{hbold('📖 Yordam')}\n\n"
        f"{hbold('Video yuklash:')}\n"
        "1. Link yuboring\n"
        "2. Sifat tugmasini bosing (480p, 720p...)\n"
        "3. Video yuklanadi!\n\n"
        f"{hbold('Audio yuklash:')}\n"
        f"• {hcode('/audio https://youtu.be/...')}\n"
        "• Yoki sifat tanlashda '🎵 Audio' tugmasini bosing\n\n"
        f"{hbold('Instagram musiqa:')}\n"
        "1. Instagram link yuboring\n"
        "2. Video yuboriladi\n"
        "3. '🎵 Musiqani topish' tugmasini bosing\n\n"
        f"{hbold('Cheklov:')} max 50 MB",
        parse_mode="HTML",
    )


# ──────────────────────────────────────────────
# /audio komandasi
# ──────────────────────────────────────────────

@router.message(Command("audio"))
async def cmd_audio(message: Message) -> None:
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(
            f"🎵 Link ham yozing:\n{hcode('/audio https://youtu.be/...')}",
            parse_mode="HTML",
        )
        return

    url = parts[1].strip()
    platform = detect_platform(url)

    # Kanalga log
    await log_to_channel(message.bot, message.from_user, url, platform)

    await _send_audio(message, url, platform)


# ──────────────────────────────────────────────
# URL xabar handleri
# ──────────────────────────────────────────────

@router.message(F.text)
async def handle_url(message: Message) -> None:
    url = message.text.strip()

    # 1. URL tekshiruvi
    if not url.startswith(("http://", "https://")):
        await message.answer(
            "🔗 To'liq URL yuboring.\nMasalan: https://youtu.be/...",
        )
        return

    if not is_valid_url(url):
        await message.answer(
            "❌ Bu URL qo'llab-quvvatlanmaydi.\n"
            "YouTube, Instagram, TikTok va boshqalarni sinab ko'ring."
        )
        return

    platform = detect_platform(url)

    # 2. Kanalga log yuborish
    await log_to_channel(message.bot, message.from_user, url, platform)

    # 3. Ma'lumot olish jarayoni
    status = await message.answer("⏳ Ma'lumot olinmoqda...")

    try:
        info = await get_video_info(url)
    except Exception as e:
        logger.error(f"Info olishda xato: {e}")
        await status.edit_text("❌ Ma'lumotlarni olib bo'lmadi.")
        return

    # 4. Sifat tanlash imkoniyati bormi?
    if not info or not info.get("resolutions"):
        await status.edit_text(f"⏳ Yuklanmoqda... {PLATFORM_ICONS.get(platform, '')}")
        await _download_and_send_video(message, status, url, platform, height=None)
        return

    # 5. O'zgaruvchilarni xavfsiz olish
    resolutions = info.get("resolutions", [])
    title = info.get("title", "Video")[:50]
    duration = info.get("duration") # Pylance xatosi shu yerda tuzatildi

    # Vaqtni formatlash (masalan: 125 soniya -> 2:05)
    if duration:
        try:
            duration_int = int(duration)
            minutes = duration_int // 60
            seconds = duration_int % 60
            dur_str = f"{minutes}:{seconds:02d}"
        except:
            dur_str = "Noma'lum"
    else:
        dur_str = "Noma'lum"

    # 6. Tugmalarni yaratish va xabarni yangilash
    reply_markup = _build_resolution_keyboard(url, resolutions)
    
    await status.edit_text(
        f"🎬 <b>{title}</b>\n\n"
        f"🌐 Platforma: {platform.capitalize()}\n"
        f"⏱ Davomiyligi: {dur_str}\n\n"
        "Sifatni tanlang:",
        reply_markup=reply_markup,
        parse_mode="HTML"
    )


# ──────────────────────────────────────────────
# Resolution va Klaviatura yordamchilari
# ──────────────────────────────────────────────

def _build_resolution_keyboard(url: str, resolutions: list) -> InlineKeyboardMarkup:
    """Resolution tugmalarini yaratadi."""
    url_key = hashlib.md5(url.encode()).hexdigest()[:12]
    url_cache[url_key] = url

    buttons = []
    row = []

    for h in resolutions:
        label = f"{'🔥' if h >= 720 else '📱'} {h}p"
        row.append(InlineKeyboardButton(
            text=label,
            callback_data=f"res:{url_key}:{h}"
        ))
        if len(row) == 3:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    # Audio tugmasi
    buttons.append([
        InlineKeyboardButton(text="🎵 Faqat Audio (MP3)", callback_data=f"res:{url_key}:audio")
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data.startswith("res:"))
async def callback_resolution(call: CallbackQuery) -> None:
    """Foydalanuvchi resolution tanladi."""
    await call.answer()

    parts = call.data.split(":")
    if len(parts) < 3:
        await call.message.edit_text("❌ Xato callback.")
        return

    url_key = parts[1]
    choice = parts[2]  # "audio" yoki raqam (masalan "720")

    url = url_cache.get(url_key)
    if not url:
        await call.message.edit_text("❌ Havola muddati o'tdi. Linkni qayta yuboring.")
        return

    platform = detect_platform(url)

    if choice == "audio":
        await call.message.edit_text("⏳ Audio yuklanmoqda... 🎵")
        await _send_audio(call.message, url, platform, edit_mode=True)
    else:
        height = int(choice)
        await call.message.edit_text(f"⏳ {height}p yuklanmoqda...")
        await _download_and_send_video(
            call.message, call.message, url, platform, height=height, edit_mode=True
        )


# ──────────────────────────────────────────────
# Musiqa topish callback (Instagram)
# ──────────────────────────────────────────────

@router.callback_query(F.data.startswith("music:"))
async def callback_find_music(call: CallbackQuery) -> None:
    """Instagram videosidagi musiqani topib yuboradi."""
    await call.answer("🎵 Musiqa qidirilmoqda...")

    url_key = call.data.split(":", 1)[1]
    url = url_cache.get(url_key)

    if not url:
        await call.message.answer("❌ Havola muddati o'tdi. Linkni qayta yuboring.")
        return

    status = await call.message.answer("🎵 Musiqa topilmoqda...")

    # Musiqa metadata ni olish
    music_info = await find_music_in_video(url)
    
    if not music_info:
        await status.edit_text("❌ Musiqa ma'lumoti topilmadi.")
        return

    search_query = music_info.get("search_query", "")
    track = music_info.get("track")
    artist = music_info.get("artist")

    if track and artist:
        await status.edit_text(
            f"🎵 Shazam topdi!\n"
            f"🎤 Artist: {hbold(artist)}\n"
            f"🎼 Qo'shiq: {hbold(track)}\n\n"
            f"⏳ Yuklanmoqda...",
            parse_mode="HTML",
        )
    elif search_query:
        await status.edit_text(
            f"🔍 Qidirilmoqda: {hcode(search_query)}\n⏳ Yuklanmoqda...",
            parse_mode="HTML",
        )
    else:
        await status.edit_text("❌ Musiqa aniqlanmadi. Video da musiqa bo'lmasligi mumkin.")
        return

    # YouTube dan yuklab olish
    filepath, found_title, error = await search_and_download_music(search_query)

    if error:
        await status.edit_text(error)
        return

    try:
        input_file = FSInputFile(filepath)
        caption = f"🎵 {found_title}" if found_title else "🎵 Musiqa"
        await call.message.answer_audio(audio=input_file, caption=caption)
        await status.delete()
    except Exception as e:
        await status.edit_text(f"❌ Audio yuborishda xato: {str(e)[:200]}")
    finally:
        if filepath:
            cleanup_file(filepath)


# ──────────────────────────────────────────────
# Ichki yordamchi funksiyalar
# ──────────────────────────────────────────────

async def _download_and_send_video(
    message: Message,
    status_msg,
    url: str,
    platform: str,
    height: int = None,
    edit_mode: bool = False,
) -> None:
    """Videoni yuklab Telegram ga yuboradi."""

    if height:
        filepath, error = await download_video_resolution(url, height)
    else:
        filepath, error = await download_media(url, audio_only=False)

    if error:
        await status_msg.edit_text(error, parse_mode="HTML")
        return

    try:
        size_mb = Path(filepath).stat().st_size / 1024 / 1024

        input_file = FSInputFile(filepath)
        icon = PLATFORM_ICONS.get(platform, "🌐")
        res_label = f"{height}p" if height else "best"

        # Instagram uchun musiqa topish tugmasi
        reply_markup = None
        if platform == "instagram":
            url_key = hashlib.md5(url.encode()).hexdigest()[:12]
            url_cache[url_key] = url
            reply_markup = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(
                    text="🎵 Musiqani topish",
                    callback_data=f"music:{url_key}"
                )
            ]])

        await message.bot.send_video(
            chat_id=message.chat.id,
            video=input_file,
            caption=f"{icon} | {res_label} | ✅ ({size_mb:.1f} MB)",
            supports_streaming=True,
            reply_markup=reply_markup,
        )
        
        await status_msg.delete()

    except Exception as e:
        err = str(e)
        msg = (
            "❌ Fayl 50 MB dan katta. Pastroq sifat tanlang."
            if "too big" in err.lower() or "413" in err
            else f"❌ Yuborishda xato: {err[:200]}"
        )
        await status_msg.edit_text(msg)
    finally:
        if filepath:
            cleanup_file(filepath)


async def _send_audio(message: Message, url: str, platform: str, edit_mode: bool = False) -> None:
    """Audio yuklab yuboradi."""
    filepath, error = await download_audio_only(url)

    if error:
        await message.answer(error, parse_mode="HTML")
        return

    try:
        size_mb = Path(filepath).stat().st_size / 1024 / 1024
        input_file = FSInputFile(filepath)
        icon = PLATFORM_ICONS.get(platform, "🌐")
        await message.bot.send_audio(
            chat_id=message.chat.id,
            audio=input_file,
            caption=f"{icon} | 🎵 Audio | ✅ ({size_mb:.1f} MB)",
        )
    except Exception as e:
        await message.answer(f"❌ Audio yuborishda xato: {str(e)[:200]}")
    finally:
        if filepath:
            cleanup_file(filepath)