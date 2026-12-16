"""Oddiy foydalanuvchilar uchun: /start, menyu, konkurs, AI, maxsus tugmalar."""
import re
import time

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

import ai
import config
import db
from common import (bot, contest_kb, contest_text, esc, is_admin, kb, log, main_menu,
                    missing_subs, send_long)

router = Router()

AI_MODE = set()
AI_HIST = {}
LAST_AI = {}


# ---------- bosh sahifa ----------
def welcome_text(name):
    t = db.get_setting("welcome_text") or db.DEFAULT_WELCOME
    return t.replace("{name}", esc(name))


async def show_home(chat_id, name):
    text, photo, markup = welcome_text(name), db.get_setting("welcome_photo"), main_menu()
    try:
        if photo:
            await bot.send_photo(chat_id, photo, caption=text[:1024], reply_markup=markup)
        else:
            await bot.send_message(chat_id, text, reply_markup=markup)
    except TelegramBadRequest:
        plain = re.sub(r"<[^>]+>", "", text)
        await bot.send_message(chat_id, plain, reply_markup=markup, parse_mode=None)


async def send_game(chat_id, gid):
    g = db.get_game(gid)
    if not g or g["status"] != "approved" or not g.get("source_message_id"):
        return await bot.send_message(chat_id, "😕 Bu material topilmadi yoki hali tasdiqlanmagan.")
    try:
        await bot.copy_message(chat_id, g["source_chat_id"], g["source_message_id"])
    except Exception:
        log.exception("Faylni yuborib bo'lmadi")
        return await bot.send_message(chat_id, "⚠️ Faylni yuborib bo'lmadi. Keyinroq urinib ko'ring.")
    db.inc_download(gid)
    await bot.send_message(chat_id, f"✅ <b>{esc(g['title'])}</b>\n⚠️ Faylni o'rnatishdan oldin manbasi va qurilmangizga mosligini tekshiring.")


async def handle_start(chat_id, user, payload=""):
    db.upsert_user(user.id, user.username, user.first_name)
    if payload.startswith("g_") and payload[2:].isdigit():
        return await send_game(chat_id, int(payload[2:]))
    if payload.startswith("c_"):
        return await show_contests(chat_id)
    await show_home(chat_id, user.first_name or "do'st")


@router.message(Command("start"))
async def cmd_start(msg: Message, command: CommandObject):
    AI_MODE.discard(msg.from_user.id)
    await handle_start(msg.chat.id, msg.from_user, (command.args or "").strip())


@router.message(Command("help"))
async def cmd_help(msg: Message):
    await msg.answer(
        "❓ <b>Yordam</b>\n━━━━━━━━━━━━━━━\n"
        "/start — bosh sahifa\n/katalog — o'yinlar katalogi\n/ai — AI yordamchi bilan suhbat\n/stop — AI rejimidan chiqish\n\n"
        "📚 O'yinlar uchun <b>Katalog</b> tugmasini bosing.", reply_markup=main_menu())


@router.callback_query(F.data.startswith("chk_sub"))
async def chk_sub(call: CallbackQuery):
    if await missing_subs(call.from_user.id):
        return await call.answer("❌ Hali hamma kanalga obuna bo'lmadingiz!", show_alert=True)
    await call.answer("✅ Rahmat!")
    try:
        await call.message.delete()
    except Exception:
        pass
    await handle_start(call.message.chat.id, call.from_user, call.data.partition(":")[2])


@router.callback_query(F.data == "m:home")
async def cb_home(call: CallbackQuery):
    await call.answer()
    await show_home(call.message.chat.id, call.from_user.first_name or "do'st")


# ---------- maxsus tugmalar ----------
@router.callback_query(F.data.startswith("ci:"))
async def custom_click(call: CallbackQuery):
    it = db.get_custom(int(call.data.split(":")[1]))
    if not it or not it["active"] or not db.flag("custom_items"):
        return await call.answer("Bu tugma hozir faol emas.", show_alert=True)
    await call.answer()
    try:
        if it["photo_id"]:
            await bot.send_photo(call.message.chat.id, it["photo_id"], caption=it["payload"][:1024])
        else:
            await bot.send_message(call.message.chat.id, it["payload"])
    except TelegramBadRequest:
        await bot.send_message(call.message.chat.id, re.sub(r"<[^>]+>", "", it["payload"]), parse_mode=None)


# ---------- konkurslar ----------
async def show_contests(chat_id):
    if not db.flag("contests"):
        return await bot.send_message(chat_id, "🏆 Konkurslar hozircha o'chirilgan.")
    cs = db.list_contests(active_only=True, limit=5)
    if not cs:
        return await bot.send_message(chat_id, "🏆 <b>Hozircha faol konkurs yo'q.</b>\nYangilarini kuzatib boring — tez orada!")
    for c in cs:
        await bot.send_message(chat_id, contest_text(c), reply_markup=contest_kb(c["id"], db.entries_count(c["id"])))


@router.callback_query(F.data == "m:contests")
async def cb_contests(call: CallbackQuery):
    await call.answer()
    await show_contests(call.message.chat.id)


@router.callback_query(F.data.startswith("join:"))
async def join(call: CallbackQuery):
    if not db.flag("contests"):
        return await call.answer("Konkurslar vaqtincha o'chirilgan.", show_alert=True)
    cid = int(call.data.split(":")[1])
    c = db.get_contest(cid)
    if not c or c["status"] != "active" or c["ends_at"] <= db.now():
        return await call.answer("Bu konkurs yakunlangan.", show_alert=True)
    u = call.from_user
    db.upsert_user(u.id, u.username, u.first_name)
    new = db.join_contest(cid, u.id)
    await call.answer("✅ Siz qatnashmoqdasiz! Omad 🍀" if new else "Siz allaqachon qatnashyapsiz ✅", show_alert=True)
    if new and call.message:
        try:
            await call.message.edit_reply_markup(reply_markup=contest_kb(cid, db.entries_count(cid)))
        except Exception:
            pass


# ---------- AI ----------
AI_INTRO = ("🤖 <b>AI yordamchi yoqildi</b>\n━━━━━━━━━━━━━━━\n"
            "O'yin tavsiyasi, maslahat yoki savolingizni yozing.\n"
            "Chiqish: /stop")


async def ai_reply(msg: Message, text: str):
    uid = msg.from_user.id
    if not db.flag("ai"):
        AI_MODE.discard(uid)
        return await msg.answer("🤖 AI yordamchi hozircha o'chirilgan.")
    if not config.AI_ENABLED:
        return await msg.answer(f"🤖 AI hali ulanmagan. Admin .env da {config.AI_API_KEY_NAME} ni sozlashi kerak.")
    if time.time() - LAST_AI.get(uid, 0) < 3:
        return await msg.answer("⏳ Biroz kuting...")
    ok, _ = db.ai_quota(uid, unlimited=is_admin(uid))
    if not ok:
        return await msg.answer("😅 Bugungi AI limitingiz tugadi. Ertaga qayta urinib ko'ring.")
    LAST_AI[uid] = time.time()
    await bot.send_chat_action(msg.chat.id, "typing")
    hist = AI_HIST.setdefault(uid, [])
    hist.append({"role": "user", "content": text[:2000]})
    del hist[:-8]
    while hist and hist[0]["role"] != "user":
        hist.pop(0)
    try:
        answer = await ai.ask(hist)
    except ai.AIError as e:
        hist.pop()
        if e.soft:   # AI band: katalog asosida javob beramiz
            return await send_long(msg.chat.id, esc(ai.local_reply(text)))
        return await msg.answer(f"⚠️ {esc(e)}")
    except Exception:
        log.exception("AI javobida kutilmagan xato")
        hist.pop()
        return await send_long(msg.chat.id, esc(ai.local_reply(text)))
    hist.append({"role": "assistant", "content": answer})
    db.ai_inc(uid)
    await send_long(msg.chat.id, esc(answer))


@router.message(Command("ai"))
async def cmd_ai(msg: Message, command: CommandObject):
    if not db.flag("ai"):
        return await msg.answer("🤖 AI yordamchi hozircha o'chirilgan.")
    if command.args:
        return await ai_reply(msg, command.args)
    AI_MODE.add(msg.from_user.id)
    await msg.answer(AI_INTRO, reply_markup=kb([("🏠 Bosh menyu", "m:stop")]))


@router.message(Command("stop"))
async def cmd_stop(msg: Message):
    AI_MODE.discard(msg.from_user.id)
    AI_HIST.pop(msg.from_user.id, None)
    await msg.answer("✅ AI rejimi o'chirildi.", reply_markup=main_menu())


@router.callback_query(F.data == "m:ai")
async def cb_ai(call: CallbackQuery):
    if not db.flag("ai"):
        return await call.answer("AI yordamchi hozircha o'chirilgan.", show_alert=True)
    AI_MODE.add(call.from_user.id)
    await call.answer()
    await call.message.answer(AI_INTRO, reply_markup=kb([("🏠 Bosh menyu", "m:stop")]))


@router.callback_query(F.data == "m:stop")
async def cb_stop(call: CallbackQuery):
    AI_MODE.discard(call.from_user.id)
    AI_HIST.pop(call.from_user.id, None)
    await call.answer("AI rejimi o'chirildi")
    await show_home(call.message.chat.id, call.from_user.first_name or "do'st")


def in_ai_mode(m: Message):
    return bool(m.text) and not m.text.startswith("/") and m.from_user.id in AI_MODE and m.chat.type == "private"


@router.message(in_ai_mode)
async def ai_chat(msg: Message):
    await ai_reply(msg, msg.text)


# ---------- ruxsatsiz admin tugmalari ----------
@router.callback_query(F.data.startswith("a:"))
async def not_admin(call: CallbackQuery):
    await call.answer("Ruxsat yo'q", show_alert=True)


@router.message(Command("admin"))
async def not_admin_cmd(msg: Message):
    await msg.answer("Bu bo'lim faqat adminlar uchun.")
