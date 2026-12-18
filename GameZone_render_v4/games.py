"""Yopiq kanaldan kelgan materiallarni ko'rib chiqish va ommaga joylash."""
import asyncio

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import ai
import config
import db
import notify
import posters
from common import admin_ids, bot, deep_link, edit, esc, is_admin, kb, log, not_cmd, poster_src
from states import Flow

router = Router()
router.message.filter(lambda m: m.from_user is not None and is_admin(m.from_user.id))
router.callback_query.filter(lambda c: (c.data or "").startswith("a:") and is_admin(c.from_user.id))


def file_info(msg: Message):
    if msg.document:
        return msg.document.file_id, msg.document.file_name or "file", msg.document.mime_type or "unknown"
    if msg.photo:
        return msg.photo[-1].file_id, "photo.jpg", "image/jpeg"
    if msg.video:
        return msg.video.file_id, msg.video.file_name or "video", msg.video.mime_type or "video/*"
    if msg.audio:
        return msg.audio.file_id, msg.audio.file_name or "audio", msg.audio.mime_type or "audio/*"
    if msg.animation:
        return msg.animation.file_id, msg.animation.file_name or "animation", "animation"
    if msg.voice:
        return msg.voice.file_id, "voice.ogg", "audio/ogg"
    if msg.video_note:
        return msg.video_note.file_id, "video_note", "video/*"
    return None


def clean_desc(g):
    d = (g.get("description") or "").strip()
    t = (g.get("title") or "").strip()
    if d.startswith(t):
        d = d[len(t):].strip()
    return d


def review_text(g):
    poster = "✅ topildi" if g.get("poster_url") else "❌ <b>Poster topilmadi</b>"
    desc = clean_desc(g)
    return (
        f"🆕 <b>Yangi material #{g['id']}</b>\n━━━━━━━━━━━━━━━\n"
        f"🎮 <b>{esc(g['title'])}</b>\n"
        f"📦 {esc(g['filename'])} · <code>{esc(g['mime_type'])}</code>\n"
        f"🖼 Poster: {poster}\n"
        + (f"📝 {esc(desc[:300])}\n" if desc else "")
        + "\n⚠️ Ommaga chiqarishdan oldin fayl manbasi, ruxsat va xavfsizligini tekshiring."
    )


def review_kb(gid):
    rows = [[("✅ Tasdiqlash", f"a:ap:{gid}"), ("❌ Rad etish", f"a:rj:{gid}")],
            [("✏️ Matnni tahrirlash", f"a:et:{gid}"), ("🖼 Poster biriktirish", f"a:ep:{gid}")],
            [("🔎 Poster qidirish", f"a:ps:{gid}")]]
    if db.flag("ai") and config.AI_ENABLED:
        rows[2].append(("✨ AI tavsif", f"a:gen:{gid}"))
    return kb(*rows)


async def send_review(chat_id, gid):
    g = db.get_game(gid)
    if not g:
        return
    if g.get("poster_url"):
        try:
            return await bot.send_photo(chat_id, poster_src(g["poster_url"]), caption=review_text(g), reply_markup=review_kb(gid))
        except Exception:
            log.warning("Poster rasmini yuborib bo'lmadi: %s", g["poster_url"])
            db.set_poster(gid, "")
            g = db.get_game(gid)
    await bot.send_message(chat_id, review_text(g), reply_markup=review_kb(gid))


@router.channel_post(F.chat.id == config.PRIVATE_CHANNEL_ID)
async def on_channel_post(msg: Message):
    info = file_info(msg)
    file_id, filename, mime = info if info else (None, "text-post", "text/plain")
    caption = msg.caption or msg.text or ""
    title = caption.strip().splitlines()[0][:120] if caption.strip() else filename
    gid = db.add_pending(title, caption, file_id, filename, mime, msg.chat.id, msg.message_id)
    if db.flag("auto_poster"):
        url = await posters.find_poster(title)
        if url:
            db.set_poster(gid, url)
    for admin_id in admin_ids():
        try:
            await send_review(admin_id, gid)
            await bot.copy_message(admin_id, msg.chat.id, msg.message_id)
        except Exception:
            log.exception("Adminga xabar yuborilmadi: %s", admin_id)


# ---------- tasdiqlash oqimi ----------
def cat_kb(gid):
    chosen = {c["id"] for c in db.game_categories(gid)}
    rows, cur = [], []
    for c in db.list_categories(active_only=True):
        cur.append((("✅ " if c["id"] in chosen else "▫️ ") + f"{c['icon']} {c['name']}", f"a:gc:{gid}:{c['id']}"))
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    rows.append([("📢 Joylash", f"a:pub:{gid}")])
    rows.append([("⬅️ Orqaga", f"a:rv:{gid}")])
    return kb(*rows)


def cat_text(g):
    return f"🗂 <b>Kategoriyalarni tanlang</b>\n#{g['id']} · {esc(g['title'])}\n\nTanlab bo'lgach «📢 Joylash» ni bosing."


@router.callback_query(F.data.startswith("a:ap:"))
async def approve(call):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    if not g or g["status"] != "pending":
        return await call.answer("Material topilmadi yoki allaqachon ko'rib chiqilgan.", show_alert=True)
    db.set_auto_categories(gid, g)
    await edit(call, cat_text(g), cat_kb(gid))
    await call.answer()


@router.callback_query(F.data.startswith("a:gc:"))
async def toggle_cat(call):
    _, _, gid, cid = call.data.split(":")
    db.toggle_game_category(int(gid), int(cid))
    await edit(call, cat_text(db.get_game(int(gid))), cat_kb(int(gid)))
    await call.answer()


@router.callback_query(F.data.startswith("a:rv:"))
async def back_review(call):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    await edit(call, review_text(g), review_kb(gid))
    await call.answer()


@router.callback_query(F.data.startswith("a:rj:"))
async def reject(call):
    gid = int(call.data.split(":")[2])
    db.set_status(gid, "rejected")
    await edit(call, f"❌ #{gid} rad etildi.")
    await call.answer("Rad etildi")


@router.callback_query(F.data.startswith("a:ps:"))
async def find_again(call):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    await call.answer("🔎 Qidirilmoqda...")
    url = await posters.find_poster(g["title"])
    if not url:
        return await call.message.answer(
            f"😕 <b>Poster topilmadi</b> (#{gid}).\nQo'lda qo'yish: <code>/poster {gid} https://rasm-havolasi.jpg</code>")
    db.set_poster(gid, url)
    try:
        await call.message.delete()
    except Exception:
        pass
    await send_review(call.message.chat.id, gid)


@router.callback_query(F.data.startswith("a:gen:"))
async def gen_desc(call):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    await call.answer("✨ AI tavsif yozmoqda...")
    try:
        text = await ai.describe_game(g["title"], clean_desc(g))
    except ai.AIError as e:
        return await call.message.answer(f"⚠️ {esc(e)}")
    db.set_description(gid, f"{g['title']}\n{text}")
    await edit(call, review_text(db.get_game(gid)), review_kb(gid))


@router.message(Command("poster"))
async def manual_poster(msg: Message, command: CommandObject):
    parts = (command.args or "").split()
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].startswith(("http://", "https://")):
        return await msg.answer("Ishlatish: <code>/poster GAME_ID https://rasm-havolasi.jpg</code>")
    if not db.get_game(int(parts[0])):
        return await msg.answer("O'yin topilmadi.")
    db.set_poster(int(parts[0]), parts[1])
    await msg.answer("✅ Poster saqlandi.")
    await send_review(msg.chat.id, int(parts[0]))


async def publish(gid):
    """Tasdiqlangan o'yinni ommaviy kanalga joylaydi. Xato bo'lsa matn qaytaradi."""
    g = db.get_game(gid)
    cats = db.game_categories(gid)
    desc = clean_desc(g)
    caption = f"🎮 <b>{esc(g['title'])}</b>\n\n"
    if desc:
        caption += f"{esc(desc[:550])}\n\n"
    if cats:
        caption += "🗂 " + " · ".join(f"{c['icon']} {esc(c['name'])}" for c in cats) + "\n"
    caption += "#GameZone"
    markup = kb([("📥 Olish", deep_link(f"g_{gid}"))]) if g.get("file_id") else None
    try:
        sent = False
        if g.get("poster_url"):
            try:
                await bot.send_photo(config.PUBLIC_CHANNEL_ID, poster_src(g["poster_url"]), caption=caption[:1024], reply_markup=markup)
                sent = True
            except Exception:
                log.warning("Poster bilan joylab bo'lmadi, matn yuboriladi")
        if not sent:
            await bot.send_message(config.PUBLIC_CHANNEL_ID, caption[:4096], reply_markup=markup)
        if db.flag("publish_file") and g.get("source_message_id"):
            await bot.copy_message(config.PUBLIC_CHANNEL_ID, g["source_chat_id"], g["source_message_id"])
    except Exception as e:
        log.exception("Joylash xato")
        return str(e)
    db.set_status(gid, "approved")
    return None


@router.callback_query(F.data.startswith("a:pub:"))
async def do_publish(call):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    if not g or g["status"] == "rejected":
        return await call.answer("Material topilmadi.", show_alert=True)
    err = await publish(gid)
    if err:
        return await call.answer("Joylash amalga oshmadi. Bot kanalda admin ekanini tekshiring.", show_alert=True)
    await edit(call, f"✅ <b>#{gid} tasdiqlandi</b> va kanalga joylandi.\nMini App katalogida ko'rinadi.")
    asyncio.create_task(notify.announce_new_game(gid, call.from_user.id))   # so'rovlar va yangilik obunachilari
    await call.answer("Tasdiqlandi ✅")


# ---------- matn va posterni tahrirlash ----------
CANCEL = kb([("❌ Bekor qilish", "a:x")])


@router.callback_query(F.data.startswith("a:et:"))
async def edit_text_start(call, state: FSMContext):
    gid = int(call.data.split(":")[2])
    g = db.get_game(gid)
    if not g:
        return await call.answer("Material topilmadi", show_alert=True)
    await state.set_state(Flow.edit_text)
    await state.update_data(gid=gid)
    await call.answer()
    await call.message.answer(
        f"✏️ <b>#{gid} matnini tahrirlash</b>\n\nYangi matnni yuboring. <b>Birinchi qator — o'yin nomi</b>, qolgani — tavsif.\n\n"
        f"Joriy matn:\n<code>{esc((g['description'] or g['title'])[:700])}</code>", reply_markup=CANCEL)


@router.message(Flow.edit_text, not_cmd)
async def edit_text_save(msg: Message, state: FSMContext):
    gid = (await state.get_data()).get("gid")
    text = (msg.text or msg.caption or "").strip()
    g = db.get_game(gid) if gid else None
    if not g:
        await state.clear()
        return await msg.answer("Material topilmadi.")
    if not text:
        return await msg.answer("Matn yuboring.", reply_markup=CANCEL)
    title = text.splitlines()[0].strip()[:120] or g["title"]
    db.set_text(gid, title, text[:3000])
    await state.clear()
    await msg.answer("✅ Matn yangilandi.")
    await send_review(msg.chat.id, gid)


@router.callback_query(F.data.startswith("a:ep:"))
async def edit_poster_start(call, state: FSMContext):
    gid = int(call.data.split(":")[2])
    if not db.get_game(gid):
        return await call.answer("Material topilmadi", show_alert=True)
    await state.set_state(Flow.edit_poster)
    await state.update_data(gid=gid)
    await call.answer()
    await call.message.answer(
        f"🖼 <b>#{gid} uchun yangi poster</b>\n\nRasmni <b>photo</b> sifatida yuboring yoki rasm havolasini (<code>https://...</code>) yozing.\n"
        "Posterni olib tashlash uchun pastdagi tugmani bosing.", reply_markup=kb([("🗑 Posterni olib tashlash", f"a:er:{gid}")], [("❌ Bekor qilish", "a:x")]))


@router.message(Flow.edit_poster)
async def edit_poster_save(msg: Message, state: FSMContext):
    gid = (await state.get_data()).get("gid")
    text = (msg.text or "").strip()
    if not gid or not db.get_game(gid):
        await state.clear()
        return await msg.answer("Material topilmadi.")
    if msg.photo:
        db.set_poster(gid, "tg:" + msg.photo[-1].file_id)
    elif text.startswith(("http://", "https://")):
        db.set_poster(gid, text)
    elif text == "/remove":
        db.set_poster(gid, "")
    else:
        return await msg.answer("Rasmni <b>photo</b> sifatida yuboring yoki <code>https://</code> havola yozing. /remove — olib tashlash.", reply_markup=CANCEL)
    await state.clear()
    await msg.answer("✅ Poster yangilandi.")
    await send_review(msg.chat.id, gid)


@router.callback_query(F.data.startswith("a:er:"))
async def remove_poster(call, state: FSMContext):
    gid = int(call.data.split(":")[2])
    db.set_poster(gid, "")
    await state.clear()
    await call.answer("Poster olib tashlandi")
    await send_review(call.message.chat.id, gid)
