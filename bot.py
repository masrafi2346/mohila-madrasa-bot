# মহিলা মাদ্রাসা — Telegram গ্রুপ ম্যানেজমেন্ট বট
# নিয়ম: সাধারণ মেম্বার ১৫০ অক্ষরের বেশি মেসেজ দিতে পারবে না।
# অ্যাডমিনদের সব ছাড়। জয়েন/লিভ মেসেজ লুকানো থাকবে।
import asyncio
import html
import logging
import os

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["BOT_TOKEN"]
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")
PORT = int(os.environ.get("PORT", "10000"))

MAX_CHARS = 150
NOTICE_DELETE_AFTER = 30  # নোটিশ ৩০ সেকেন্ড পর মুছে যাবে
last_notice: dict[int, object] = {}


async def is_admin(update: Update, user_id: int) -> bool:
    """ইউজার গ্রুপের অ্যাডমিন/মালিক কিনা। অ্যানোনিমাস অ্যাডমিনও ছাড় পাবে।"""
    msg = update.effective_message
    if msg is None:
        return False
    # অ্যানোনিমাস অ্যাডমিন হিসেবে পোস্ট করলে sender_chat = গ্রুপ নিজেই
    if msg.sender_chat is not None and msg.sender_chat.id == msg.chat.id:
        return True
    if user_id == 1087968824:  # GroupAnonymousBot
        return True
    try:
        member = await msg.chat.get_member(user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


async def _delete_later(message, seconds: int):
    await asyncio.sleep(seconds)
    try:
        await message.delete()
    except Exception:
        pass


async def _send_notice(context, chat_id: int, text: str):
    """গ্রুপে একবারে শুধু একটা নোটিশ থাকবে, ৩০ সেকেন্ড পর মুছবে।"""
    sent = await context.bot.send_message(
        chat_id=chat_id, text=text, parse_mode=ParseMode.HTML,
    )
    prev = last_notice.get(chat_id)
    if prev is not None:
        try:
            await prev.delete()
        except Exception:
            pass
    last_notice[chat_id] = sent
    asyncio.create_task(_delete_later(sent, NOTICE_DELETE_AFTER))
    return sent


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "আসসালামু আলাইকুম! আমি মহিলা মাদ্রাসা বট। আমাকে গ্রুপে অ্যাড করে "
        "অ্যাডমিন করলেই নিয়মগুলো চালু হবে: ১৫০ অক্ষরের বেশি মেসেজ নয়, "
        "ফরওয়ার্ড নয়, বট অ্যাড নয়, স্লাশ কমান্ড নয়।"
    )


async def hide_join_left(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """জয়েন/লিভ সার্ভিস মেসেজ লুকিয়ে রাখো।
    সাধারণ মেম্বার বট অ্যাড করলে সেই বটকে বের করে দাও।"""
    msg = update.effective_message
    if msg is not None and msg.new_chat_members:
        adder = update.effective_user
        if adder is not None and not await is_admin(update, adder.id):
            for member in msg.new_chat_members:
                if member.is_bot:
                    try:
                        await msg.chat.ban_member(member.id)
                        await msg.chat.unban_member(member.id)
                    except Exception as e:
                        logger.warning("bot remove failed: %s", e)
    try:
        await msg.delete()
    except Exception:
        pass


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """সাধারণ মেম্বারের স্লাশ কমান্ড মেসেজ মুছে দাও।"""
    msg = update.effective_message
    if msg is None or msg.chat.type == "private":
        return
    user = update.effective_user
    if user is not None and await is_admin(update, user.id):
        return
    try:
        await msg.delete()
    except Exception:
        pass


async def check_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if msg is None or msg.chat.type == "private":
        return
    user = update.effective_user
    if user is None:
        return
    if await is_admin(update, user.id):
        return
    # ফরওয়ার্ড করা মেসেজ চলবে না
    if msg.forward_origin is not None:
        try:
            await msg.delete()
        except Exception as e:
            logger.warning("delete failed: %s", e)
            return
        name = html.escape(user.first_name or "বন্ধু")
        mention = f'<a href="tg://user?id={user.id}">{name}</a>'
        await _send_notice(
            context,
            msg.chat.id,
            f"🚫 {mention}, গ্রুপে ফরওয়ার্ড করা মেসেজ দেওয়া যাবে না।",
        )
        return
    text = msg.text or msg.caption or ""
    if len(text) > MAX_CHARS:
        try:
            await msg.delete()
        except Exception as e:
            logger.warning("delete failed: %s", e)
            return
        name = html.escape(user.first_name or "বন্ধু")
        mention = f'<a href="tg://user?id={user.id}">{name}</a>'
        await _send_notice(
            context,
            msg.chat.id,
            f"✂️ {mention}, ১৫০ অক্ষরের বেশি মেসেজ দেওয়া যাবে না। "
            f"ছোট করে আবার লিখুন।",
        )


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, hide_join_left))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, hide_join_left))
    app.add_handler(MessageHandler(filters.COMMAND, delete_command))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND & ~filters.StatusUpdate.ALL, check_message))
    if WEBHOOK_URL:
        app.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            url_path="webhook",
            webhook_url=WEBHOOK_URL.rstrip("/") + "/webhook",
        )
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
