import asyncio
import html
import logging
import os
import time
import traceback

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

import config
import db
from i18n import L

log = logging.getLogger("gamezone")
bot = Bot(
    token=config.BOT_TOKEN or "0:placeholder",
    default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
)
info = {"username": config.BOT_USERNAME}


def esc(s):
    return html.escape(str(s if s is not None else ""))


def is_owner(uid):
    """Render'dagi OWNER_ID / ADMIN_ID egalari (adminlarni qo'sha/olib tashlay oladi)."""
    return uid == config.OWNER_ID or uid in config.ADMIN_IDS


def is_admin(uid):
    return is_owner(uid) or uid in db.list_admins()


def admin_ids():
    ids = [config.OWNER_ID] + list(config.ADMIN_IDS) + db.list_admins()
    return list(dict.fromkeys(i for i in ids if i))


def poster_src(url):
    """tg:<file_id> bo'lsa Telegram file_id, aks holda havola (send_photo uchun)."""
    url = url or ""
    return url[3:] if url.startswith("tg:") else url


# ---------- xatolarni adminlarga yuborish ----------
_NOTIFIED = {}


def short_tb(exc, n=3):
    frames = traceback.extract_tb(exc.__traceback__)[-n:]
    return " ← ".join(f"{os.path.basename(f.filename)}:{f.lineno} {f.name}" for f in reversed(frames)) or "-"


def err_report(title, exc, extra=""):
    return (f"⚠️ <b>{esc(title)}</b>\n<code>{esc(type(exc).__name__)}: {esc(str(exc))[:300]}</code>\n"
            f"📍 <code>{esc(short_tb(exc))}</code>" + (f"\n{extra}" if extra else ""))


async def notify_admins(text, key="general", every=600):
    """Qisqa xabarni barcha adminlarga yuboradi (bir xil xato 10 daqiqada bir marta)."""
    now = time.time()
    if now - _NOTIFIED.get(key, 0) < every:
        return
    _NOTIFIED[key] = now
    for aid in admin_ids():
        try:
            await bot.send_message(aid, text[:3500])
        except Exception:
            pass


class AdminLogHandler(logging.Handler):
    """ERROR darajasidagi har qanday log yozuvi qisqacha adminga yuboriladi."""

    def emit(self, record):
        if getattr(record, "notified", False) or record.name.startswith(("aiogram", "aiohttp")):
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        text = f"⚠️ <b>Xato logi</b>\n<code>{esc(record.getMessage())[:400]}</code>"
        if record.exc_info and record.exc_info[1]:
            exc = record.exc_info[1]
            text = err_report("Xato", exc, f"📝 <code>{esc(record.getMessage())[:200]}</code>")
        loop.create_task(notify_admins(text, key=f"{record.name}:{record.getMessage()[:60]}"))


def not_cmd(m):
    return not (getattr(m, "text", None) or "").startswith("/")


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


def sub_text(lang="uz"):
    return L(lang, "sub_text")


def sub_kb(missing, payload="", lang="uz"):
    rows = [[(f"📢 {c['title']}", c["link"])] for c in missing if c.get("link")]
    rows.append([(L(lang, "btn_check"), f"chk_sub:{payload}" if payload else "chk_sub")])
    return kb(*rows)


# ---------- bosh menyu ----------
def main_menu(admin=False, lang="uz", uid=None):
    rows = [[InlineKeyboardButton(text=L(lang, "btn_catalog"), callback_data="k:home")]]   # URL'siz ham ishlaydi
    url = config.MINI_APP_URL
    if db.flag("miniapp") and url.startswith("https://"):
        rows[0].append(InlineKeyboardButton(text=L(lang, "btn_miniapp"), web_app=WebAppInfo(url=url)))
    second = []
    if db.flag("contests"):
        second.append(InlineKeyboardButton(text=L(lang, "btn_contests"), callback_data="m:contests"))
    if db.flag("ai") and config.AI_ENABLED:
        second.append(InlineKeyboardButton(text=L(lang, "btn_ai"), callback_data="m:ai"))
    if second:
        rows.append(second)
    third = []
    if db.flag("requests"):
        third.append(InlineKeyboardButton(text=L(lang, "btn_request"), callback_data="m:req"))
    if db.flag("referral"):
        third.append(InlineKeyboardButton(text=L(lang, "btn_invite"), callback_data="m:ref"))
    if third:
        rows.append(third)
    fourth = []
    if db.flag("notify_new") and uid:
        on = (db.get_user(uid) or {}).get("notify", 1) != 0
        fourth.append(InlineKeyboardButton(text=L(lang, "btn_notify_on" if on else "btn_notify_off"), callback_data="m:notify"))
    fourth.append(InlineKeyboardButton(text=L(lang, "btn_lang"), callback_data="m:lang"))
    rows.append(fourth)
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
    if admin:
        rows.append([InlineKeyboardButton(text=L(lang, "btn_admin"), callback_data="a:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---------- konkurs ko'rinishi ----------
def cond_line(c, lang="uz", have=0):
    k = c["kind"]
    if k == "channel":
        return L(lang, "cond_channel", title=esc(c["title"] or c["link"]))
    if k == "refs":
        return L(lang, "cond_refs", n=c["value"], have=have)
    if k == "link":
        return L(lang, "cond_link", text=esc(c["text"]))
    return L(lang, "cond_info", text=esc(c["text"]))


def contest_text(c, lang="uz", status=None, haves=None):
    """status: {shart_id: True/False} bo'lsa, har bir shart oldiga ✅/❌ qo'yiladi."""
    desc = f"\n{esc(c['description'])}\n" if c.get("description") else ""
    out = (f"🏆 <b>{esc(c['title'])}</b>\n{desc}\n"
           f"{L(lang, 'c_prize')}:\n<b>{esc(c['prize'] or '—')}</b>\n\n"
           f"{L(lang, 'c_winners')}: <b>{c['winners']}</b>\n"
           f"{L(lang, 'c_ends')}: <b>{db.local(c['ends_at'])}</b>")
    conds = db.list_conditions(c["id"])
    if conds:
        lines = []
        for cd in conds:
            mark = "" if status is None else ("✅ " if status.get(cd["id"]) else "❌ ")
            lines.append(mark + cond_line(cd, lang, (haves or {}).get(cd["id"], 0)))
        out += f"\n\n{L(lang, 'c_conditions')}\n" + "\n".join(lines)
    if c.get("ref_bonus"):
        out += "\n" + L(lang, "c_bonus", n=c["ref_bonus"])
    return out
