"""Oddiy foydalanuvchilar uchun: /start, menyu, konkurs, AI, so'rov, referal, til, yangiliklar."""
import re
import time
from urllib.parse import quote

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import ai
import config
import contests
import db
from common import (admin_ids, bot, deep_link, edit, esc, is_admin, kb, log, main_menu, mention, missing_subs, not_cmd,
                    send_long)
from i18n import LANGS, L, lang_of, set_lang
from states import Flow

router = Router()

AI_MODE = set()
AI_HIST = {}
LAST_AI = {}


def lang_for(user):
    return lang_of(user.id, getattr(user, "language_code", None))


def menu_for(uid, lang):
    return main_menu(is_admin(uid), lang, uid)


# ---------- bosh sahifa ----------
def welcome_text(name, lang):
    t = db.get_setting("welcome_text") or L(lang, "welcome")
    return t.replace("{name}", esc(name))


async def show_home(chat_id, name, lang=None):
    lang = lang or lang_of(chat_id)
    text, photo, markup = welcome_text(name, lang), db.get_setting("welcome_photo"), menu_for(chat_id, lang)
    try:
        if photo:
            await bot.send_photo(chat_id, photo, caption=text[:1024], reply_markup=markup)
        else:
            await bot.send_message(chat_id, text, reply_markup=markup)
    except TelegramBadRequest:
        await bot.send_message(chat_id, re.sub(r"<[^>]+>", "", text), reply_markup=markup, parse_mode=None)


async def send_game(chat_id, gid, lang=None):
    lang = lang or lang_of(chat_id)
    g = db.get_game(gid)
    if not g or g["status"] != "approved" or not g.get("source_message_id"):
        return await bot.send_message(chat_id, L(lang, "game_missing"))
    try:
        await bot.copy_message(chat_id, g["source_chat_id"], g["source_message_id"])
    except Exception:
        log.exception("Faylni yuborib bo'lmadi")
        return await bot.send_message(chat_id, L(lang, "dl_fail"))
    db.inc_download(gid)
    await bot.send_message(chat_id, L(lang, "game_sent", title=esc(g["title"])))


async def handle_start(chat_id, user, payload=""):
    lang = lang_for(user)
    is_new = not db.user_exists(user.id)
    db.upsert_user(user.id, user.username, user.first_name)
    if payload.startswith("r_") and payload[2:].isdigit() and is_new and db.flag("referral"):
        ref = int(payload[2:])
        if db.set_ref(user.id, ref):
            try:
                await bot.send_message(ref, L(lang_of(ref), "ref_joined", name=mention(user.id)))
            except Exception:
                pass
    if payload.startswith("g_") and payload[2:].isdigit():
        return await send_game(chat_id, int(payload[2:]), lang)
    if payload.startswith("c_") and payload[2:].isdigit():
        return await show_contest(chat_id, user.id, int(payload[2:]), lang)
    await show_home(chat_id, user.first_name or "do'st", lang)


@router.message(Command("start"))
async def cmd_start(msg: Message, command: CommandObject, state: FSMContext):
    AI_MODE.discard(msg.from_user.id)
    await state.clear()
    await handle_start(msg.chat.id, msg.from_user, (command.args or "").strip())


@router.message(Command("help"))
async def cmd_help(msg: Message):
    lang = lang_for(msg.from_user)
    await msg.answer(L(lang, "help"), reply_markup=menu_for(msg.from_user.id, lang))


@router.callback_query(F.data.startswith("chk_sub"))
async def chk_sub(call: CallbackQuery):
    lang = lang_for(call.from_user)
    if await missing_subs(call.from_user.id):
        return await call.answer(L(lang, "sub_not_yet"), show_alert=True)
    await call.answer(L(lang, "thanks"))
    try:
        await call.message.delete()
    except Exception:
        pass
    await handle_start(call.message.chat.id, call.from_user, call.data.partition(":")[2])


@router.callback_query(F.data == "noop")
async def noop(call: CallbackQuery):
    await call.answer()


@router.callback_query(F.data == "m:home")
async def cb_home(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.answer()
    await show_home(call.message.chat.id, call.from_user.first_name or "do'st", lang_for(call.from_user))


# ---------- til ----------
@router.callback_query(F.data == "m:lang")
async def cb_lang(call: CallbackQuery):
    await call.answer()
    rows = [[(name, f"lg:{code}")] for code, name in LANGS.items()]
    await bot.send_message(call.message.chat.id, L(lang_for(call.from_user), "lang_pick"), reply_markup=kb(*rows))


@router.callback_query(F.data.startswith("lg:"))
async def cb_set_lang(call: CallbackQuery):
    set_lang(call.from_user.id, call.data.split(":")[1])
    lang = lang_of(call.from_user.id)
    await call.answer(L(lang, "lang_set"))
    try:
        await call.message.delete()
    except Exception:
        pass
    await show_home(call.message.chat.id, call.from_user.first_name or "do'st", lang)


# ---------- yangiliklar ----------
@router.callback_query(F.data == "m:notify")
async def cb_notify(call: CallbackQuery):
    uid, lang = call.from_user.id, lang_for(call.from_user)
    on = (db.get_user(uid) or {}).get("notify", 1) != 0
    db.set_user_field(uid, "notify", 0 if on else 1)
    await call.answer(L(lang, "notify_off" if on else "notify_on"), show_alert=True)
    try:
        await call.message.edit_reply_markup(reply_markup=menu_for(uid, lang))
    except Exception:
        pass


# ---------- do'st taklif qilish ----------
@router.callback_query(F.data == "m:ref")
async def cb_ref(call: CallbackQuery):
    lang = lang_for(call.from_user)
    if not db.flag("referral"):
        return await call.answer(L(lang, "feature_off"), show_alert=True)
    await call.answer()
    link = deep_link(f"r_{call.from_user.id}")
    share = f"https://t.me/share/url?url={quote(link)}&text={quote('🎮 GameZone')}"
    await bot.send_message(call.message.chat.id, L(lang, "ref_text", link=link, n=db.refs_count(call.from_user.id)),
                           reply_markup=kb([(L(lang, "btn_share"), share)], [(L(lang, "btn_home"), "m:home")]))


# ---------- o'yin so'rash ----------
@router.callback_query(F.data == "m:req")
async def cb_req(call: CallbackQuery, state: FSMContext):
    lang = lang_for(call.from_user)
    if not db.flag("requests"):
        return await call.answer(L(lang, "req_off"), show_alert=True)
    await state.set_state(Flow.req_text)
    await call.answer()
    await bot.send_message(call.message.chat.id, L(lang, "req_prompt"), reply_markup=kb([(L(lang, "btn_cancel"), "m:home")]))


@router.message(Flow.req_text, not_cmd)
async def req_save(msg: Message, state: FSMContext):
    lang, u = lang_for(msg.from_user), msg.from_user
    text = (msg.text or "").strip()[:200]
    if not text:
        return await msg.answer(L(lang, "write_name"))
    await state.clear()
    if db.requests_today(u.id) >= 5:
        return await msg.answer(L(lang, "req_limit"))
    rid = db.add_request(u.id, text)
    await msg.answer(L(lang, "req_saved"), reply_markup=menu_for(u.id, lang))
    for aid in admin_ids():
        try:
            await bot.send_message(aid, f"📝 <b>Yangi so'rov #{rid}</b>\n👤 {mention(u.id)}" + (f" @{esc(u.username)}" if u.username else "")
                                   + f"\n«{esc(text)}»", reply_markup=kb([("✅ Bajarildi", f"a:rq:ok:{rid}"), ("❌ Rad etish", f"a:rq:no:{rid}")]))
        except Exception:
            pass


# ---------- maxsus tugmalar ----------
@router.callback_query(F.data.startswith("ci:"))
async def custom_click(call: CallbackQuery):
    it = db.get_custom(int(call.data.split(":")[1]))
    if not it or not it["active"] or not db.flag("custom_items"):
        return await call.answer(L(lang_for(call.from_user), "feature_off"), show_alert=True)
    await call.answer()
    try:
        if it["photo_id"]:
            await bot.send_photo(call.message.chat.id, it["photo_id"], caption=it["payload"][:1024])
        else:
            await bot.send_message(call.message.chat.id, it["payload"])
    except TelegramBadRequest:
        await bot.send_message(call.message.chat.id, re.sub(r"<[^>]+>", "", it["payload"]), parse_mode=None)


# ---------- konkurslar ----------
async def show_contest(chat_id, uid, cid, lang):
    if not db.flag("contests"):
        return await bot.send_message(chat_id, L(lang, "contests_off"))
    c = db.get_contest(cid)
    if not c or c["status"] != "active" or c["ends_at"] <= db.now():
        return await bot.send_message(chat_id, L(lang, "c_ended"))
    text, markup = await contests.card(c, uid, lang)
    if c.get("photo_id"):
        try:
            return await bot.send_photo(chat_id, c["photo_id"], caption=text[:1024], reply_markup=markup)
        except Exception:
            pass
    await bot.send_message(chat_id, text, reply_markup=markup)


async def show_contests(chat_id, uid, lang):
    if not db.flag("contests"):
        return await bot.send_message(chat_id, L(lang, "contests_off"))
    cs = db.list_contests(active_only=True, limit=5)
    if not cs:
        return await bot.send_message(chat_id, L(lang, "contests_none"))
    for c in cs:
        await show_contest(chat_id, uid, c["id"], lang)


@router.callback_query(F.data == "m:contests")
async def cb_contests(call: CallbackQuery):
    await call.answer()
    await show_contests(call.message.chat.id, call.from_user.id, lang_for(call.from_user))


@router.callback_query(F.data.startswith("join:"))
async def join(call: CallbackQuery):
    u, lang = call.from_user, lang_for(call.from_user)
    if not db.flag("contests"):
        return await call.answer(L(lang, "c_off_alert"), show_alert=True)
    cid = int(call.data.split(":")[1])
    db.upsert_user(u.id, u.username, u.first_name)
    res = await contests.try_join(cid, u.id)
    if not res["ok"] and res["reason"] == "ended":
        return await call.answer(L(lang, "c_ended"), show_alert=True)
    if not res["ok"]:
        await call.answer(re.sub(r"<[^>]+>", "", contests.missing_text(res, lang))[:195], show_alert=True)
    else:
        await call.answer(L(lang, "c_joined_ok" if res["new"] else "c_already"), show_alert=True)
    c = db.get_contest(cid)
    if c and call.message:
        text, markup = await contests.card(c, u.id, lang)
        await edit(call, text, markup)


# ---------- AI ----------
async def ai_reply(msg: Message, text: str):
    uid, lang = msg.from_user.id, lang_for(msg.from_user)
    if not db.flag("ai"):
        AI_MODE.discard(uid)
        return await msg.answer(L(lang, "ai_off"))
    if not config.AI_ENABLED:
        return await msg.answer(L(lang, "ai_not_ready"))
    if time.time() - LAST_AI.get(uid, 0) < 3:
        return await msg.answer(L(lang, "ai_wait"))
    ok, _ = db.ai_quota(uid, unlimited=is_admin(uid))
    if not ok:
        return await msg.answer(L(lang, "ai_limit"))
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
        return await msg.answer(L(lang, "ai_fail"))
    except Exception:
        log.exception("AI javobida kutilmagan xato")
        hist.pop()
        return await send_long(msg.chat.id, esc(ai.local_reply(text)))
    hist.append({"role": "assistant", "content": answer})
    db.ai_inc(uid)
    await send_long(msg.chat.id, esc(answer))


@router.message(Command("ai"))
async def cmd_ai(msg: Message, command: CommandObject):
    lang = lang_for(msg.from_user)
    if not db.flag("ai"):
        return await msg.answer(L(lang, "ai_off"))
    if command.args:
        return await ai_reply(msg, command.args)
    AI_MODE.add(msg.from_user.id)
    await msg.answer(L(lang, "ai_intro"), reply_markup=kb([(L(lang, "btn_exit_ai"), "m:stop")]))


@router.message(Command("stop"))
async def cmd_stop(msg: Message):
    lang = lang_for(msg.from_user)
    AI_MODE.discard(msg.from_user.id)
    AI_HIST.pop(msg.from_user.id, None)
    await msg.answer(L(lang, "ai_stopped"), reply_markup=menu_for(msg.from_user.id, lang))


@router.callback_query(F.data == "m:ai")
async def cb_ai(call: CallbackQuery):
    lang = lang_for(call.from_user)
    if not db.flag("ai"):
        return await call.answer(L(lang, "ai_off"), show_alert=True)
    AI_MODE.add(call.from_user.id)
    await call.answer()
    await call.message.answer(L(lang, "ai_intro"), reply_markup=kb([(L(lang, "btn_exit_ai"), "m:stop")]))


@router.callback_query(F.data == "m:stop")
async def cb_stop(call: CallbackQuery):
    AI_MODE.discard(call.from_user.id)
    AI_HIST.pop(call.from_user.id, None)
    await call.answer(L(lang_for(call.from_user), "ai_stopped"))
    await show_home(call.message.chat.id, call.from_user.first_name or "do'st", lang_for(call.from_user))


def in_ai_mode(m: Message):
    return bool(m.text) and not m.text.startswith("/") and m.from_user.id in AI_MODE and m.chat.type == "private"


@router.message(in_ai_mode)
async def ai_chat(msg: Message):
    await ai_reply(msg, msg.text)


# ---------- ruxsatsiz admin tugmalari ----------
@router.callback_query(F.data.startswith("a:"))
async def not_admin(call: CallbackQuery):
    await call.answer("🚫", show_alert=True)


@router.message(Command("admin"))
async def not_admin_cmd(msg: Message):
    await msg.answer(L(lang_for(msg.from_user), "admin_only"))
