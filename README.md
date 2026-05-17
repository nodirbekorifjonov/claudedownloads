# 🤖 All-in-One Video Downloader Telegram Bot

YouTube, Instagram, Facebook, TikTok, Pinterest, VK, Yandex Music va 1000+ saytdan video/audio yuklovchi Telegram bot.

## 📁 Loyiha tuzilmasi

```
telegram_downloader_bot/
├── main.py          # Botni ishga tushirish, logging
├── handlers.py      # Telegram komandalar va xabar handlerlari
├── downloader.py    # Yuklab olish logikasi (yt-dlp + instaloader)
├── requirements.txt # Kutubxonalar
├── .env             # Bot tokeni (o'zingiz yaratisiz)
├── .env.example     # .env namunasi
└── README.md        # Ushbu fayl
```

## ⚙️ O'rnatish

### 1. Talablar
- Python 3.9+
- ffmpeg (video birlashtirish uchun)

### 2. ffmpeg o'rnatish

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install ffmpeg -y
```

**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
[ffmpeg.org](https://ffmpeg.org/download.html) dan yuklab, PATH ga qo'shing.

### 3. Kutubxonalarni o'rnatish

```bash
pip install -r requirements.txt
```

### 4. .env fayl yaratish

```bash
cp .env.example .env
```

`.env` faylini tahrirlang:

```env
BOT_TOKEN=1234567890:ABCdef-your-bot-token-here

# Instagram private kontentlar uchun (ixtiyoriy)
INSTAGRAM_USERNAME=your_instagram_username
INSTAGRAM_PASSWORD=your_instagram_password
```

> **Bot token olish:** [@BotFather](https://t.me/BotFather) ga `/newbot` yuboring.

### 5. Botni ishga tushirish

```bash
python main.py
```

## 🚀 Foydalanish

| Harakat | Misol |
|---------|-------|
| Video yuklash | Link yuboring |
| Audio (MP3) yuklash | `/audio https://youtu.be/...` |
| Yordam | `/help` |

## ✅ Qo'llab-quvvatlanadigan saytlar

| Platforma | Kontent turlari |
|-----------|----------------|
| 🎬 YouTube | Video, Short, Playlist, Audio |
| 📸 Instagram | Reels, Post, Story |
| 🎵 TikTok | Video |
| 👥 Facebook | Video |
| 📌 Pinterest | Video |
| 💙 VKontakte | Video |
| 🎵 Yandex Music | Audio |
| 🎧 SoundCloud | Audio |
| 🌐 Boshqalar | 1000+ sayt |

## ⚠️ Muhim

- **Fayl hajmi:** Maksimum 50 MB (Telegram cheklovi)
- **Private kontent:** Yuklab bo'lmaydi
- **Instagram:** Login kiritilsa ko'proq kontent ochiladi

## 🛠️ Arxitektura

```
Foydalanuvchi URL yuboradi
        ↓
handlers.py — URL qabul qilish va validatsiya
        ↓
downloader.py — Platform aniqlash
        ↓
    ┌───────────────────────┐
    │  Instagram?           │
    │  → instaloader ishga  │
    │    tushadi            │
    │  Boshqa sayt?         │
    │  → yt-dlp ishga       │
    │    tushadi            │
    └───────────────────────┘
        ↓
Fayl o'lchami tekshiriladi (≤50MB?)
        ↓
Telegram ga video/audio sifatida yuboriladi
        ↓
Vaqtinchalik fayl o'chiriladi
```
# claudedownloads
# claudedownloads
# claudedownloads
