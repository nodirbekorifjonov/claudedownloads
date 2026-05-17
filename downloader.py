import sys
from types import ModuleType

# Python 3.13+ uchun audioop muammosini hal qilish
try:
    import audioop
except ImportError:
    # Soxta audioop moduli yaratish
    mock_audioop = ModuleType("audioop")
    
    # pydub va shazamio talab qiladigan asosiy funksiyalarni qo'shish
    mock_audioop.getsample = lambda *args, **kwargs: 0
    mock_audioop.max = lambda *args, **kwargs: 0
    mock_audioop.minmax = lambda *args, **kwargs: (0, 0)
    mock_audioop.avg = lambda *args, **kwargs: 0
    mock_audioop.rms = lambda *args, **kwargs: 0
    mock_audioop.mul = lambda *args, **kwargs: b""
    mock_audioop.add = lambda *args, **kwargs: b""
    mock_audioop.bias = lambda *args, **kwargs: b""
    mock_audioop.lin2lin = lambda *args, **kwargs: b""
    mock_audioop.adpcm2lin = lambda *args, **kwargs: (b"", None)
    mock_audioop.lin2adpcm = lambda *args, **kwargs: (b"", None)
    
    # Tizim modullari ro'yxatiga qo'shish
    sys.modules["audioop"] = mock_audioop
    print("⚠️  Python 3.13+ uchun audioop soxtalashtirildi (Mocked)")

"""
downloader.py — Yuklab olish logikasi
"""

import re
import uuid
import logging
import asyncio
import tempfile
from pathlib import Path
from typing import Optional, Tuple, Dict
import yt_dlp

logger = logging.getLogger(__name__)

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
TEMP_DIR = Path(tempfile.gettempdir()) / "tg_downloader"
TEMP_DIR.mkdir(exist_ok=True)

SUPPORTED_DOMAINS = re.compile(
    r"(youtube\.com|youtu\.be|instagram\.com|facebook\.com|fb\.watch"
    r"|pinterest\.(com|ru)|vk\.com|music\.yandex\.(ru|com|kz|by|uz)"
    r"|tiktok\.com|twitter\.com|x\.com|soundcloud\.com|vimeo\.com"
    r"|dailymotion\.com|twitch\.tv|reddit\.com|t\.me)",
    re.IGNORECASE,
)

YDL_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def is_valid_url(url: str) -> bool:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return False
    return bool(SUPPORTED_DOMAINS.search(url))


def detect_platform(url: str) -> str:
    u = url.lower()
    if "instagram.com" in u: return "instagram"
    elif "youtu" in u: return "youtube"
    elif "music.yandex" in u: return "yandex_music"
    elif "vk.com" in u: return "vk"
    elif "facebook.com" in u or "fb.watch" in u: return "facebook"
    elif "tiktok.com" in u: return "tiktok"
    elif "soundcloud.com" in u: return "soundcloud"
    else: return "generic"


# ──────────────────────────────────────────────
# 1. Video ma'lumotlari + mavjud resolutionlar
# ──────────────────────────────────────────────

async def get_video_info(url: str) -> Optional[Dict]:
    """URL haqida ma'lumot: sarlavha, mavjud resolutionlar."""
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "http_headers": YDL_HEADERS}
    loop = asyncio.get_event_loop()

    def _extract():
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    try:
        info = await loop.run_in_executor(None, _extract)
        if not info:
            return None

        formats = info.get("formats", [])
        heights = set()
        for f in formats:
            h = f.get("height")
            if h and f.get("vcodec") not in (None, "none"):
                heights.add(h)

        # Standart resolutionlardan filtrlash
        standard = [144, 240, 360, 480, 720, 1080, 1440, 2160]
        resolutions = sorted([h for h in heights if h in standard], reverse=True)

        return {
            "title": info.get("title", "Video"),
            "duration": info.get("duration", 0),
            "uploader": info.get("uploader", ""),
            "resolutions": resolutions,
        }
    except Exception as e:
        logger.error(f"get_video_info xato: {e}")
        return None


# ──────────────────────────────────────────────
# 2. Aniq resolution bo'yicha yuklab olish
# ──────────────────────────────────────────────

async def download_video_resolution(url: str, height: int) -> Tuple[Optional[str], Optional[str]]:
    """Berilgan height (masalan 720) bo'yicha video yuklab oladi."""
    unique_id = uuid.uuid4().hex[:8]
    output_template = str(TEMP_DIR / f"{unique_id}.%(ext)s")

    fmt = (
        f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]"
        f"/bestvideo[height<={height}]+bestaudio"
        f"/best[height<={height}]/best"
    )
    opts = {
        "format": fmt,
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "http_headers": YDL_HEADERS,
    }
    return await _run_download(url, opts, unique_id)


# ──────────────────────────────────────────────
# 3. Faqat audio (MP3)
# ──────────────────────────────────────────────

async def download_audio_only(url: str) -> Tuple[Optional[str], Optional[str]]:
    """Eng yaxshi sifatda faqat MP3 yuklab oladi."""
    unique_id = uuid.uuid4().hex[:8]
    output_template = str(TEMP_DIR / f"{unique_id}.%(ext)s")

    opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "http_headers": YDL_HEADERS,
    }
    return await _run_download(url, opts, unique_id, expect_mp3=True)


# ──────────────────────────────────────────────
# 4. Eng yaxshi sifat (oddiy yuklash)
# ──────────────────────────────────────────────

async def download_media(url: str, audio_only: bool = False) -> Tuple[Optional[str], Optional[str]]:
    if audio_only:
        return await download_audio_only(url)

    unique_id = uuid.uuid4().hex[:8]
    output_template = str(TEMP_DIR / f"{unique_id}.%(ext)s")

    opts = {
        "format": "best[filesize<45M]/bestvideo[filesize<45M]+bestaudio/best",
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "http_headers": YDL_HEADERS,
    }
    return await _run_download(url, opts, unique_id)


# ──────────────────────────────────────────────
# 5. Instagram/TikTok videosidagi musiqa topish
# ──────────────────────────────────────────────

# ──────────────────────────────────────────────
# Shazam orqali musiqa aniqlash
# ──────────────────────────────────────────────

async def find_music_in_video(url: str) -> Optional[Dict]:
    """
    Videoni yuklab, Shazam orqali musiqani aniqLaydi.
    """
    from shazamio import Shazam

    # Avval metadata tekshiramiz
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "http_headers": YDL_HEADERS}
    loop = asyncio.get_event_loop()

    def _extract():
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    try:
        info = await loop.run_in_executor(None, _extract)
        track = info.get("track") if info else None
        artist = info.get("artist") if info else None

        if track and artist:
            return {
                "track": track,
                "artist": artist,
                "search_query": f"{artist} - {track}",
                "source": "metadata",
            }
    except Exception:
        pass

    # Metadata yo'q — Shazam orqali aniqlaymiz
    # Avval videoni audio sifatida yuklab olamiz
    unique_id = uuid.uuid4().hex[:8]
    audio_path = TEMP_DIR / f"shazam_{unique_id}.mp3"
    output_template = str(TEMP_DIR / f"shazam_{unique_id}.%(ext)s")

    opts_dl = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "128"}],
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "http_headers": YDL_HEADERS,
    }

    def _download_audio():
        with yt_dlp.YoutubeDL(opts_dl) as ydl:
            ydl.extract_info(url, download=True)

    try:
        await loop.run_in_executor(None, _download_audio)

        # mp3 faylni topamiz
        mp3_file = None
        for f in TEMP_DIR.glob(f"shazam_{unique_id}*"):
            if f.suffix in (".mp3", ".m4a", ".opus"):
                mp3_file = f
                break

        if not mp3_file or not mp3_file.exists():
            return None

        # Shazam orqali aniqlaymiz
        shazam = Shazam()
        result = await shazam.recognize(str(mp3_file))

        # Faylni tozalaymiz
        mp3_file.unlink(missing_ok=True)

        if not result or "track" not in result:
            return {"track": None, "artist": None, "search_query": None, "source": "shazam_failed"}

        shazam_track = result["track"]
        track_title = shazam_track.get("title", "")
        track_artist = shazam_track.get("subtitle", "")

        logger.info(f"Shazam topdi: {track_artist} - {track_title}")

        return {
            "track": track_title,
            "artist": track_artist,
            "search_query": f"{track_artist} - {track_title}",
            "source": "shazam",
        }

    except Exception as e:
        logger.error(f"Shazam xato: {e}")
        # Faylni tozalaymiz
        for f in TEMP_DIR.glob(f"shazam_{unique_id}*"):
            f.unlink(missing_ok=True)
        return None

# ──────────────────────────────────────────────
# Ichki yuklab olish
# ──────────────────────────────────────────────

async def _run_download(
    url: str, opts: dict, unique_id: str, expect_mp3: bool = False
) -> Tuple[Optional[str], Optional[str]]:
    loop = asyncio.get_event_loop()

    def _download():
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                return None
            filepath = ydl.prepare_filename(info)

            if expect_mp3:
                for candidate in [
                    Path(filepath).with_suffix(".mp3"),
                    TEMP_DIR / f"{unique_id}.mp3",
                ]:
                    if candidate.exists() and candidate.stat().st_size > 0:
                        return str(candidate)

            if Path(filepath).exists():
                return filepath

            for ext in [".mp4", ".mkv", ".webm"]:
                p = TEMP_DIR / f"{unique_id}{ext}"
                if p.exists() and p.stat().st_size > 0:
                    return str(p)

            files = sorted(
                TEMP_DIR.glob(f"{unique_id}.*"),
                key=lambda x: x.stat().st_size, reverse=True
            )
            return str(files[0]) if files else None

    try:
        filepath = await loop.run_in_executor(None, _download)
        if not filepath:
            return None, "❌ Fayl topilmadi."

        p = Path(filepath)
        size = p.stat().st_size
        if size > MAX_FILE_SIZE_BYTES:
            p.unlink(missing_ok=True)
            return None, (
                f"❌ Fayl hajmi juda katta ({size/1024/1024:.1f} MB).\n"
                f"Pastroq sifat tanlang."
            )

        logger.info(f"Yuklandi: {filepath} ({size/1024/1024:.1f} MB)")
        return filepath, None

    except yt_dlp.utils.DownloadError as e:
        err = str(e)
        logger.error(f"yt-dlp xato: {err}")
        if "private" in err.lower(): return None, "❌ Bu kontent xususiy (private)."
        elif "unavailable" in err.lower(): return None, "❌ Video mavjud emas."
        elif "429" in err: return None, "❌ Juda ko'p so'rov. Biroz kuting."
        return None, f"❌ Yuklab olishda xato:\n<code>{err[:300]}</code>"
    except Exception as e:
        logger.exception(f"Kutilmagan xato: {e}")
        return None, f"❌ Xato: {str(e)[:200]}"


async def cleanup_file(filepath):
    if filepath and os.path.exists(filepath):
        await asyncio.sleep(2)  # 2 soniya kuting, tizim faylni to'liq bo'shatsin
        try:
            os.remove(filepath)
            print(f"O'chirildi: {filepath}")
        except Exception as e:
            print(f"O'chirishda xato: {e}")

# ──────────────────────────────────────────────
# 6. YouTube'dan musiqa qidirish va yuklash
# ──────────────────────────────────────────────

async def search_and_download_music(query: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Berilgan matn (query) bo'yicha YouTube'dan qidiradi va birinchi natijani MP3 qilib yuklaydi.
    Return: (filepath, found_title, error_message)
    """
    if not query:
        return None, None, "❌ Qidiruv uchun matn topilmadi."

    unique_id = uuid.uuid4().hex[:8]
    output_template = str(TEMP_DIR / f"music_{unique_id}.%(ext)s")
    
    # ytsearch:1 — YouTube'dan faqat 1-chi natijani olish
    search_url = f"ytsearch1:{query}"
    
    opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "http_headers": YDL_HEADERS,
    }

    loop = asyncio.get_event_loop()
    
    def _download_search():
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(search_url, download=True)
            if not info or 'entries' not in info or not info['entries']:
                return None, None
            
            entry = info['entries'][0]
            # yt-dlp prepare_filename entries bilan biroz boshqacha ishlaydi
            # Shuning uchun qo'lda tekshiramiz
            return entry.get('title'), entry.get('id')

    try:
        found_title, video_id = await loop.run_in_executor(None, _download_search)
        
        # Yuklangan faylni qidiramiz
        mp3_filepath = None
        for f in TEMP_DIR.glob(f"music_{unique_id}*"):
            if f.suffix == ".mp3":
                mp3_filepath = str(f)
                break
        
        if not mp3_filepath:
            return None, None, "❌ Musiqa yuklanmadi."

        # Fayl hajmini tekshirish
        p = Path(mp3_filepath)
        if p.stat().st_size > MAX_FILE_SIZE_BYTES:
            p.unlink()
            return None, None, "❌ Topilgan audio fayl juda katta."

        return mp3_filepath, found_title, None

    except Exception as e:
        logger.error(f"search_and_download_music xato: {e}")
        return None, None, f"❌ Qidiruvda xato: {str(e)[:100]}"