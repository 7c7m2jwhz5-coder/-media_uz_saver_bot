import asyncio
import logging
import os
import re
import subprocess
import tempfile
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
MAX_FILE_BYTES = int(os.getenv("MAX_FILE_MB", "48")) * 1024 * 1024
URL_RE = re.compile(r"https?://\S+")

dp = Dispatcher()


def download_media(url: str, out_dir: str) -> tuple[str, str]:
    video_template = os.path.join(out_dir, "video.%(ext)s")
    subprocess.run(
        ["yt-dlp", "--no-playlist", "--no-warnings", "-f", "mp4/best", "-o", video_template, url],
        check=True,
        timeout=180,
    )

    video_path = next(
        (
            os.path.join(out_dir, name)
            for name in os.listdir(out_dir)
            if name.startswith("video.") and not name.endswith(".part")
        ),
        None,
    )
    if not video_path or not os.path.exists(video_path):
        raise FileNotFoundError("Video fayl topilmadi")

    audio_path = os.path.join(out_dir, "audio.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-i", video_path, "-vn", "-acodec", "libmp3lame", "-q:a", "2", audio_path],
        check=True,
        timeout=180,
    )
    return video_path, audio_path


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "TikTok yoki Instagram video havolasini yuboring. "
        "Men sizga videoni va alohida MP3 musiqasini chiqarib beraman."
    )


@dp.message(F.text)
async def handle_link(message: Message) -> None:
    match = URL_RE.search(message.text or "")
    if not match:
        await message.answer("Iltimos, TikTok yoki Instagram havolasini yuboring.")
        return

    url = match.group(0)
    status_msg = await message.answer("Yuklab olinmoqda va musiqa ajratilmoqda...")

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            video_path, audio_path = await asyncio.to_thread(download_media, url, tmp_dir)

            if os.path.getsize(video_path) > MAX_FILE_BYTES:
                await message.answer("Video hajmi Telegram bot limitidan katta (50 MB atrofida).")
                return

            await message.answer_video(FSInputFile(video_path), caption="Video tayyor.")

            if os.path.getsize(audio_path) <= MAX_FILE_BYTES:
                await message.answer_audio(FSInputFile(audio_path), caption="Musiqa (MP3).")
            else:
                await message.answer("Audio fayl hajmi limitdan oshib ketdi.")
    except subprocess.TimeoutExpired:
        await message.answer("Yuklab olish vaqti tugadi. Qayta urinib ko‘ring.")
    except Exception as exc:
        logging.exception("Download error: %s", exc)
        await message.answer("Bu havolani yuklab bo‘lmadi.")
    finally:
        try:
            await status_msg.delete()
        except Exception:
            pass


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN topilmadi")
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
