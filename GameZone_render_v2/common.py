import html
import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

import config
import db

log = logging.getLogger("gamezone")
bot = Bot(
    token=config.BOT_TOKEN or "0:placeholder",
    default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
)
info = {"username": config.BOT_USERNAME}


def esc(s):
    return html.escape(str(s if s is not None else ""))


def is_owner(uid):
    return uid == config.OWNER_ID


def is_admin(uid):
    return uid == config.OWNER_ID or uid in db.list_admins()


def admin_ids():
    ids = [config.OWNER_ID] + db.list_admins()
    return list(dict.fromkeys(i for i in ids if i))


def kb(*rows):
    """kb([("Matn","callback"),("Havola","https://...")], [...]) -> InlineKeyboardMarkup"""
    out = []
    for r in rows:
        out.append([
            InlineKeyboardButton(text=t, url=d) if d.startswith(("http://", "https://", "tg://"))
            else InlineKeyboardButton(text=t, callback_data=d)
            for t, d in r
        ])
    return InlineKeyboardMarkup(inline_keyboard=out)


def deep_link(payload):
    return f"https://t.me/{info['username']}?start={payload}"


def mention(uid):
    u = db.get_user(uid)
    name = (u or {}).get("first_name") or (u or {}).get("username") or str(uid)
    return f'<a href="tg://user?id={uid}">{esc(name)}</a>'


async def edit(call, text, markup=None):
    """Xabarni tahrirlaydi (rasmli bo'lsa caption'ni)."""
    m = call.message
    try:
        if m.photo or m.video or m.document or m.animation:
            await m.edit_caption(caption=text[:1024], reply_markup=markup)
        else:
            await m.edit_text(text[:4096], reply_markup=markup)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            log.warning("edit xato: %s", e)
    except Exception as e:
        log.warning("edit kutilmagan xato: %r", e)


async def send_long(chat_id, text, **kw):
    text = text or ""
    for i in range(0, max(len(text), 1), 3900):
        await bot.send_message(chat_id, text[i:i + 3900], **kw)


# ---------- majburiy obuna ----------
_OK = (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)


async def is_subscribed(chat_id, uid):
    try:
        m = await bot.get_chat_member(chat_id, uid)
    except Exception as e:
        # Bot kanalda admin bo'lmasa tekshirib bo'lmaydi — foydalanuvchini to'smaymiz
        log.warning("get_chat_member(%s) xato: %s", chat_id, e)
        return True
    if m.status in _OK:
        return True
    if m.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(m, "is_member", False))
    return False


async def missing_subs(uid):
    if not db.flag("forced_sub"):
        return []
    return [ch for ch in db.list_subs(active_only=True) if not await is_subscribed(ch["chat_id"], uid)]


SUB_TEXT = (
    "🔒 <b>Davom etish uchun obuna bo'ling</b>\n━━━━━━━━━━━━━━━\n"
    "Botdan to'liq foydalanish uchun quyidagi kanallarga obuna bo'ling, "
    "so'ng <b>«✅ Tekshirish»</b> tugmasini bosing."
)


def sub_kb(missing, payload=""):
    rows = [[(f"📢 {c['title']}", c["link"])] for c in missing if c.get("link")]
    rows.append([("✅ Tekshirish", f"chk_sub:{payload}" if payload else "chk_sub")])
    return kb(*rows)


# ---------- bosh menyu ----------
def main_menu():
    rows = [[InlineKeyboardButton(text="📚 Katalog", callback_data="k:home")]]   # URL'siz ham ishlaydi
    url = config.MINI_APP_URL
    if db.flag("miniapp") and url.startswith("https://"):
        rows[0].append(InlineKeyboardButton(text="🎮 Mini App", web_app=WebAppInfo(url=url)))
    second = []
    if db.flag("contests"):
        second.append(InlineKeyboardButton(text="🏆 Konkurslar", callback_data="m:contests"))
    if db.flag("ai"):
        second.append(InlineKeyboardButton(text="🤖 AI yordamchi", callback_data="m:ai"))
    if second:
        rows.append(second)
    if db.flag("custom_items"):
        pair = []
        for it in db.list_custom(active_only=True):
            pair.append(InlineKeyboardButton(text=it["label"], url=it["payload"]) if it["kind"] == "url"
                        else InlineKeyboardButton(text=it["label"], callback_data=f"ci:{it['id']}"))
            if len(pair) == 2:
                rows.append(pair)
                pair = []
        if pair:
            rows.append(pair)
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


# ---------- konkurs ko'rinishi ----------
def contest_text(c):
    desc = f"\n{esc(c['description'])}\n" if c.get("description") else ""
    return (
        f"🏆 <b>{esc(c['title'])}</b>\n{desc}\n"
        f"🎁 Sovrin: <b>{esc(c['prize'] or '—')}</b>\n"
        f"👑 G'oliblar soni: <b>{c['winners']}</b>\n"
        f"⏰ Tugaydi: <b>{db.local(c['ends_at'])}</b>"
    )


def contest_kb(cid, n=0):
    return kb([(f"🎁 Qatnashish · {n} kishi", f"join:{cid}")])
