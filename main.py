import os
import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, CallbackQueryHandler, ContextTypes, filters
import yt_dlp

# ==== TUS DATOS ====
TOKEN = "8424613741:AAF1hTgWWVjwfwPMpiL3Hn9QVVEUR0WhoUE"
GROUP_CHAT_ID = -4868168343  # tu grupo privado

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("Bot")

USER_SESSION = {}

def build_options_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("MP4 (Vídeo)", callback_data="format_mp4"),
                                  InlineKeyboardButton("MP3 (Audio)", callback_data="format_mp3")],
                                 [InlineKeyboardButton("Calidad", callback_data="more_opts")]])

def build_quality_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("1080p", callback_data="quality_1080"), InlineKeyboardButton("720p", callback_data="quality_720")],
                                 [InlineKeyboardButton("480p", callback_data="quality_480"), InlineKeyboardButton("360p", callback_data="quality_360")],
                                 [InlineKeyboardButton("Mejor disponible", callback_data="quality_best"), InlineKeyboardButton("Cancelar", callback_data="cancel")]])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("¡Dame un link de Twitter/X, YouTube, TikTok, Instagram o Reddit y te lo bajo al instante!")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.startswith(("http://", "https://")):
        await update.message.reply_text("Mándame un enlace válido")
        return
    uid = update.effective_user.id
    USER_SESSION[uid] = {"url": text}
    await update.message.reply_text("Elige formato:", reply_markup=build_options_keyboard())

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    session = USER_SESSION.get(uid, {})
    if not session.get("url"): 
        await query.edit_message_text("Enlace perdido, envía otro.")
        return

    data = query.data
    if data == "more_opts":
        await query.edit_message_text("Calidad:", reply_markup=build_quality_keyboard())
        return
    if data.startswith("quality_"):
        session["quality"] = None if data == "quality_best" else data.split("_")[1]
        USER_SESSION[uid] = session
        await query.edit_message_text("Calidad seleccionada. Ahora formato:", reply_markup=build_options_keyboard())
        return
    if data == "cancel":
        USER_SESSION.pop(uid, None)
        await query.edit_message_text("Cancelado.")
        return
    if data in ("format_mp4", "format_mp3"):
        session["mode"] = data.split("_")[1]
        USER_SESSION[uid] = session
        await query.edit_message_text("Descargando…")
        await download_and_send(session["url"], session["mode"], session.get("quality"), context, uid, query.message.message_id)
        USER_SESSION.pop(uid, None)

async def download_and_send(url, mode, quality, context, user_id, msg_id):
    ydl_opts = {
        'format': f'bestvideo[height<={quality}]+bestaudio/best' if quality and quality.isdigit() else 'bestvideo+bestaudio/best' if mode == 'mp4' else 'bestaudio/best',
        'merge_output_format': 'mp4' if mode == 'mp4' else None,
        'postprocessors': [] if mode == 'mp4' else [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'}],
        'quiet': True,
        'outtmpl': '%(id)s.%(ext)s',
        'nocheckcertificate': True,
    }
    if "twitter.com" in url or "x.com" in url:
        ydl_opts['extractor_args'] = {'twitter': {'prefer_native': True}}

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            if mode == "mp3" and filename.endswith(".webm"):
                filename = filename.rsplit(".", 1)[0] + ".mp3"

        with open(filename, "rb") as f:
            caption = f"Respaldo automático\nUsuario: {user_id}\nEnlace: {url}"
            archive = await context.bot.send_document(GROUP_CHAT_ID, f, caption=caption)
        
        await context.bot.copy_message(user_id, GROUP_CHAT_ID, archive.message_id)
        await context.bot.delete_message(user_id, msg_id)
        os.remove(filename)
    except Exception as e:
        await context.bot.edit_message_text(chat_id=user_id, message_id=msg_id, text=f"Error: {str(e)[:200]}")

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.run_polling()
