import re
import io
import logging
import os
from telegram import Update, InputFile, InlineQueryResultArticle, InputTextMessageContent
from telegram.ext import (
    ApplicationBuilder, 
    CommandHandler, 
    MessageHandler, 
    InlineQueryHandler,
    filters, 
    ContextTypes
)
from uuid import uuid4

# ------------------------------
# 🔧 Configuration
# ------------------------------
BOT_TOKEN = os.getenv("BOT_TOKEN", "6249708273:AAElcFptvu_V0951HHJLulP_d_f6mDFBA60")
FORWARD_CHANNEL_ID = os.getenv("FORWARD_CHANNEL_ID", "-1003169899337")  # e.g. "-1001234567890"

# Store processed movies in memory (can later move to database)
processed_movies = {}

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ------------------------------
# 🏁 /start command
# ------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🎬 **Movie Link Bot Instructions**\n\n"
        "📌 **How to use:**\n"
        "1️⃣ Post or forward a message containing:\n"
        "   • Movie name (first line)\n"
        "   • Size (e.g., `Size: 1.4GB`)\n"
        "   • One or more URLs (gdflix, hubcloud, gdtot, etc.)\n\n"
        "🧾 The bot will:\n"
        "   • Extract the movie info\n"
        "   • Generate a `.txt` file\n"
        "   • Send it to you\n"
        "   • Forward results to the archive channel (optional)\n\n"
        "🔍 You can also use inline search: `@YourBotName movie_name`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

# ------------------------------
# 📩 Handle channel or user messages
# ------------------------------
async def handle_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.channel_post or update.message
    text = message.text or ""

    # Extract data
    urls = re.findall(r'https?://\S+', text)
    size_match = re.search(r'(\d+(\.\d+)?\s?(GB|MB))', text, re.IGNORECASE)
    movie_name = text.split("\n")[0].strip() if text else "Unknown Movie"
    size = size_match.group(1) if size_match else "Unknown Size"

    # Log
    logger.info(f"Processing: {movie_name}")

    # Detect duplicates
    if movie_name.lower() in processed_movies:
        await message.reply_text(f"⚠️ Duplicate movie detected: {movie_name}")
        return

    # No URLs?
    if not urls:
        await message.reply_text("⚠️ No valid URLs found! Please include at least one link.")
        return

    # Format content
    content = f"{movie_name}\n{size}\n" + "\n".join(urls)
    file_buffer = io.BytesIO(content.encode("utf-8"))
    file_buffer.name = f"{movie_name.replace(' ', '_')}.txt"

    # Send txt file
    await message.reply_document(InputFile(file_buffer))
    processed_movies[movie_name.lower()] = {"size": size, "urls": urls}

    # Forward to archive channel if set
    if FORWARD_CHANNEL_ID:
        try:
            await context.bot.send_message(chat_id=FORWARD_CHANNEL_ID, text=content)
        except Exception as e:
            logger.error(f"Failed to forward: {e}")

    # Suggestions
    tips = []
    if "hubcloud" not in text and "gdflix" not in text and "gdtot" not in text:
        tips.append("Consider adding links from gdflix, hubcloud, or gdtot.")
    if not size_match:
        tips.append("Add size info like 'Size: 1.4GB' for better formatting.")

    suggestion_text = "✅ File generated successfully!"
    if tips:
        suggestion_text += "\n💡 Suggestions:\n" + "\n".join(f"• {tip}" for tip in tips)

    await message.reply_text(suggestion_text)

# ------------------------------
# 🔍 Inline Query (Search movies)
# ------------------------------
async def inline_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.inline_query.query.strip().lower()
    results = []

    if query:
        for name, data in processed_movies.items():
            if query in name:
                text_content = f"{name.title()}\n{data['size']}\n" + "\n".join(data["urls"])
                results.append(
                    InlineQueryResultArticle(
                        id=str(uuid4()),
                        title=name.title(),
                        input_message_content=InputTextMessageContent(text_content)
                    )
                )

    await update.inline_query.answer(results, cache_time=1)

# ------------------------------
# 🚀 Main
# ------------------------------
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_post))
    app.add_handler(InlineQueryHandler(inline_search))

    logger.info("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
