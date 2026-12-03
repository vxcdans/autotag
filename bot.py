import os
import shutil
import asyncio
from datetime import datetime, timedelta

from config import API_ID, API_HASH, BOT_TOKEN, OWNER_ID, DB_PATH
import database
from database import save_message_map, get_user_by_admin_message
from pyrogram import Client, filters
from pyrogram.types import Message
from tagall import setup as tagall_setup

app = Client(
    "livegram_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)

tagall_setup(app)
print("Module TagAll Loaded.")

def is_owner(message: Message) -> bool:
    return getattr(message.from_user, "id", None) == OWNER_ID

def get_livechat_destination():
    return database.get_livechat_destination()

# ============================
# /setgc - pilih grup target Tagall
# ============================
@app.on_message(filters.command("setgc") & filters.group)
async def set_tagall_group(_, message: Message):
    if not is_owner(message):
        return await message.reply("⛔ Hanya owner bot yang dapat mengatur target Tagall.")
    database.set_tagall_group_id(message.chat.id)
    database.add_group(message.chat.id, message.chat.title or "")
    await message.reply(
        "✅ Grup ini sekarang menjadi target Tagall.\n"
        f"Group ID: `{message.chat.id}`\n"
        "Pengaturan tersimpan dan tetap berlaku setelah bot restart."
    )

# ============================
# /setp - pilih grup + topic LiveChat
# ============================
@app.on_message(filters.command("setp") & filters.group)
async def set_livechat_topic(_, message: Message):
    if not is_owner(message):
        return await message.reply("⛔ Hanya owner bot yang dapat mengatur tujuan LiveChat.")
    if not message.is_topic_message or not message.message_thread_id:
        return await message.reply(
            "⚠️ Jalankan /setp di dalam topic forum yang akan digunakan untuk LiveChat."
        )
    database.set_livechat_destination(message.chat.id, message.message_thread_id)
    await message.reply(
        "✅ Tujuan LiveChat berhasil diatur.\n"
        f"Group ID: `{message.chat.id}`\n"
        f"Topic ID: `{message.message_thread_id}`\n"
        "Pesan pengguna dan balasan admin akan menggunakan topic ini."
    )

@app.on_message(filters.private & filters.command("start"))
async def start_command(_, message: Message):
    await message.reply(
        "👋 Halo! Selamat datang.\n\n"
        "Silakan kirim pesan melalui chat ini.\n"
        "Admin akan membalas secepat mungkin 😊"
    )

# ============================
# User mengirim pesan -> topic LiveChat tersimpan
# ============================
@app.on_message(filters.private & ~filters.command(["start"]))
async def handle_user_message(_, message: Message):
    user = message.from_user
    group_id, topic_id = get_livechat_destination()
    if group_id is None or topic_id is None:
        return await message.reply("⚠️ LiveChat belum dikonfigurasi oleh owner.")

    caption = (
        f"📩 Pesan dari:\n"
        f"Nama: {user.first_name} (@{user.username or 'tidak_ada'})\n"
        f"ID: {user.id}\n\n"
    )

    sent = None
    try:
        if message.photo:
            sent = await app.send_photo(
                group_id, message.photo.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.video:
            sent = await app.send_video(
                group_id, message.video.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.voice:
            sent = await app.send_voice(
                group_id, message.voice.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.audio:
            sent = await app.send_audio(
                group_id, message.audio.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.document:
            sent = await app.send_document(
                group_id, message.document.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.animation:
            sent = await app.send_animation(
                group_id, message.animation.file_id,
                caption=caption + (message.caption or ""),
                message_thread_id=topic_id
            )
        elif message.sticker:
            sent = await app.send_sticker(
                group_id, message.sticker.file_id,
                message_thread_id=topic_id
            )
        elif message.text:
            sent = await app.send_message(
                group_id, caption + message.text,
                message_thread_id=topic_id
            )
        else:
            return await message.reply("❗ Jenis pesan ini belum didukung.")

        save_message_map(sent.id, user.id)
        await message.reply("📨 Pesanmu telah dikirim ke admin. Tunggu balasannya ya!")
    except Exception as error:
        print("ERROR:", error)
        await message.reply(f"❗ Gagal mengirim ke admin.\n{error}")

# ============================
# Admin membalas pesan dari topic LiveChat aktif
# ============================
@app.on_message(filters.reply & filters.group)
async def handle_admin_reply(_, message: Message):
    group_id, topic_id = get_livechat_destination()
    if group_id is None or topic_id is None:
        return
    if message.chat.id != group_id:
        return
    if not message.is_topic_message or message.message_thread_id != topic_id:
        return

    replied = message.reply_to_message
    if not replied or not replied.from_user or not replied.from_user.is_self:
        return

    user_id = get_user_by_admin_message(replied.id)
    if not user_id:
        return await message.reply("⚠️ Data user tidak ditemukan.")

    try:
        if message.text:
            await app.send_message(user_id, f"💬 Balasan admin:\n\n{message.text}")
        elif message.sticker:
            await app.send_sticker(user_id, message.sticker.file_id)
        elif message.photo:
            await app.send_photo(user_id, message.photo.file_id, caption=message.caption or "")
        elif message.video:
            await app.send_video(user_id, message.video.file_id, caption=message.caption or "")
        elif message.voice:
            await app.send_voice(user_id, message.voice.file_id, caption=message.caption or "")
        elif message.audio:
            await app.send_audio(user_id, message.audio.file_id, caption=message.caption or "")
        elif message.document:
            await app.send_document(user_id, message.document.file_id, caption=message.caption or "")
        elif message.animation:
            await app.send_animation(user_id, message.animation.file_id, caption=message.caption or "")
        else:
            await message.reply("❗ Jenis pesan ini belum bisa diteruskan ke user.")
    except Exception as error:
        await message.reply(f"❗ Gagal mengirim ke user.\n{error}")

@app.on_message(filters.command("backup"))
async def cmd_backup(client, message: Message):
    if not is_owner(message):
        return
    if not os.path.exists(DB_PATH):
        return await message.reply("❗ Database tidak ditemukan.")
    try:
        await message.reply_document(document=DB_PATH, caption="📦 Backup database saat ini.")
    except Exception as error:
        await message.reply(f"❗ Gagal mengirim backup:\n`{error}`")

@app.on_message(filters.command("restore"))
async def cmd_restore(client, message: Message):
    if not is_owner(message):
        return
    if not message.reply_to_message or not message.reply_to_message.document:
        return await message.reply("❗ Balas file `.db` dengan command ini.")
    doc = message.reply_to_message.document
    if not doc.file_name.lower().endswith(".db"):
        return await message.reply("❗ File harus berformat `.db`.")
    try:
        temp_file = await message.reply_to_message.download(file_name="restore_temp.db")
        shutil.copy(temp_file, DB_PATH)
        await message.reply(
            "✅ Database berhasil di-restore.\n"
            "🔄 Silakan restart bot untuk menerapkan perubahan.\n"
            "Gunakan /reboot jika ingin restart otomatis."
        )
    except Exception as error:
        await message.reply(f"❗ Gagal restore:\n`{error}`")

@app.on_message(filters.command("reboot"))
async def cmd_reboot(client, message: Message):
    if not is_owner(message):
        return
    await message.reply("🔄 Bot sedang restart...")
    os.execvp("bash", ["bash", "start.sh"])

async def auto_backup_task():
    await asyncio.sleep(5)
    while True:
        now = datetime.now()
        tomorrow = now + timedelta(days=1)
        next_midnight = datetime(tomorrow.year, tomorrow.month, tomorrow.day)
        wait = (next_midnight - now).total_seconds()
        print(f"[AUTO BACKUP] waiting {wait} seconds until midnight...")
        await asyncio.sleep(wait)
        try:
            await app.send_document(OWNER_ID, DB_PATH, caption="📦 Auto-backup database (00:00)")
            print("[AUTO BACKUP] sent backup to owner")
        except Exception as error:
            print("[AUTO BACKUP ERROR]", error)

asyncio.get_event_loop().create_task(auto_backup_task())
print("🤖 Bot LiveChat aktif...")
app.run()
