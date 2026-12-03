import asyncio
import random
import html
from typing import Dict

from pyrogram import filters
from pyrogram.types import Message
from pyrogram.enums import ParseMode
from pyrogram.errors import FloodWait

import database

MAX_MENTION_TEXT = 10
MAX_MENTION_MEDIA = 5
TAGALL_DURATION_SECONDS = 300
AUTO_CLEAR_SECONDS = 60
DELAY_RANGE = (3, 5)

_running: Dict[int, asyncio.Task] = {}
app = None

def esc(t: str) -> str:
    return html.escape(t or "")

def make_mention(u) -> str:
    if u.username:
        return f"@{u.username}"
    name = u.first_name or u.last_name or str(u.id)
    return f'<a href="tg://user?id={u.id}">{esc(name)}</a>'

def keep_original_text(text: str) -> str:
    return esc(text) if text else ""

def extract_user_text(text: str) -> str:
    if not text:
        return ""
    parts = text.split("\n\n", 1)
    return parts[1].strip() if len(parts) == 2 else text.strip()

def format_mentions(mentions):
    lines = ["┌ ✨"]
    lines.extend(f"│ • {mention}" for mention in mentions)
    lines.append("└ ✨")
    return "\n".join(lines)

async def gather_members(client, chat_id: int):
    users = []
    async for member in client.get_chat_members(chat_id):
        if not member.user.is_bot:
            users.append(member.user)
    return users

async def send_status(text: str):
    group_id, topic_id = database.get_livechat_destination()
    if group_id is None or topic_id is None:
        return
    await app.send_message(group_id, text, message_thread_id=topic_id)

async def auto_cancel(gid: int):
    await asyncio.sleep(TAGALL_DURATION_SECONDS)
    if database.is_session_active(gid):
        database.stop_session(gid)
        await send_status(f"⛔ Tagall otomatis dihentikan setelah 5 menit di grup {gid}.")
        asyncio.create_task(auto_clear(gid))

async def auto_clear(gid: int):
    await asyncio.sleep(AUTO_CLEAR_SECONDS)
    database.stop_session(gid)
    _running.pop(gid, None)

async def safe_send(target, original: Message, text: str):
    try:
        if original and original.media:
            return await app.copy_message(
                target, original.chat.id, original.id,
                caption=text, parse_mode=ParseMode.HTML
            )
        return await app.send_message(
            target, text, parse_mode=ParseMode.HTML,
            disable_web_page_preview=True
        )
    except FloodWait as error:
        await asyncio.sleep(error.value + 1)
    except Exception as error:
        print("[TAGALL SEND ERROR]", error)

def setup(client):
    global app
    app = client

    def in_livechat_topic(message: Message) -> bool:
        group_id, topic_id = database.get_livechat_destination()
        return (
            group_id is not None and topic_id is not None
            and message.chat and message.chat.id == group_id
            and message.is_topic_message
            and message.message_thread_id == topic_id
        )

    @app.on_message(filters.command("cancel"))
    async def cancel_all(_, message: Message):
        if not in_livechat_topic(message):
            return
        for gid, task in list(_running.items()):
            task.cancel()
            database.stop_session(gid)
            asyncio.create_task(auto_clear(gid))
        _running.clear()
        await message.reply("⛔ Semua tagall dihentikan.")

    @app.on_message(filters.command("tagall"))
    async def remote_tagall(_, message: Message):
        if not in_livechat_topic(message):
            return
        target_id = database.get_tagall_group_id()
        if target_id is None:
            return await message.reply("⚠️ Target belum diatur. Jalankan /setgc di grup target terlebih dahulu.")

        if target_id in _running and not _running[target_id].done():
            return await message.reply("⚠️ Tagall untuk grup target ini masih berjalan.")

        reply = message.reply_to_message
        text = " ".join((message.text or "").split()[1:])
        original = None
        if reply:
            original = reply

        await message.reply("🚀 Tagall dimulai. Target: " + str(target_id))
        try:
            users = await gather_members(app, target_id)
            if not users:
                return await message.reply("❌ Tidak ada anggota yang dapat diambil dari grup target.")

            database.start_session(target_id)
            _running[target_id] = asyncio.create_task(auto_cancel(target_id))

            mentions = [make_mention(user) for user in users]
            per_chunk = MAX_MENTION_MEDIA if original and original.media else MAX_MENTION_TEXT

            for index in range(0, len(mentions), per_chunk):
                if not database.is_session_active(target_id):
                    break
                chunk = mentions[index:index + per_chunk]
                body = []
                if original:
                    clean = extract_user_text(original.caption or original.text)
                    if clean:
                        body.append(keep_original_text(clean))
                if text:
                    body.append(keep_original_text(text))
                body.append(format_mentions(chunk))
                await safe_send(target_id, original, "\n\n".join(filter(None, body)))
                await asyncio.sleep(random.uniform(*DELAY_RANGE))

            asyncio.create_task(auto_clear(target_id))
            await send_status(f"✅ Tagall selesai di grup {target_id}.")
        except Exception as error:
            database.stop_session(target_id)
            _running.pop(target_id, None)
            await message.reply(f"❌ Tagall gagal: {error}")
