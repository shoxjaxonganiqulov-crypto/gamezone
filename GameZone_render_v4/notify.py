"""Xabar tarqatish: hamma foydalanuvchiga, yangi o'yin xabari, so'rovlarni avtomatik yopish, rejalashtirilgan postlar."""
import asyncio
import difflib
import re

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

import config
import db
from common import bot, deep_link, esc, kb, log, poster_src
from i18n import L, lang_of


async def _copy(uid, cid, mid):
    try:
        await bot.copy_message(uid, cid, mid)
        return True
    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        try:
            await bot.copy_message(uid, cid, mid)
            return True
        except Exception:
            return False
    except TelegramForbiddenError:
        db.set_user_field(uid, "notify", 0)     # bot bloklangan
        return False
    except Exception:
        return False


async def broadcast(report_to, cid, mid):
    ok = fail = 0
    for uid in db.all_user_ids():
        if await _copy(uid, cid, mid):
            ok += 1
        else:
            fail += 1
        await asyncio.sleep(0.05)
    if report_to:
        try:
            await bot.send_message(report_to, f"📣 <b>Yuborish tugadi</b>\n✅ Yetkazildi: <b>{ok}</b>\n❌ Yetmadi: <b>{fail}</b>")
        except Exception:
            pass
    return ok, fail


def _norm(s):
    return re.sub(r"[^a-z0-9а-яё]+", " ", (s or "").lower()).strip()


def matches(req_text, title):
    a, b = _norm(req_text), _norm(title)
    if not a or not b:
        return False
    if min(len(a), len(b)) >= 4 and (a in b or b in a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.72


async def announce_new_game(gid, report_to=None):
    """Yangi o'yin joylanganda: mos so'rovlarni yopadi va xabarni yoqilgan foydalanuvchilarga yuboradi."""
    g = db.get_game(gid)
    if not g:
        return
    asker_ids = set()
    for r in db.list_requests("new", 200):
        if matches(r["text"], g["title"]):
            db.set_request_status(r["id"], "done")
            asker_ids.add(r["user_id"])
            try:
                lang = lang_of(r["user_id"])
                await bot.send_message(r["user_id"], L(lang, "req_added", title=esc(g["title"])),
                                       reply_markup=kb([(L(lang, "btn_get"), deep_link(f"g_{gid}"))]))
            except Exception:
                pass
    if not db.flag("notify_new"):
        return
    sent = 0
    for uid in db.notify_user_ids():
        if uid in asker_ids:
            continue
        lang = lang_of(uid)
        text = L(lang, "new_game", title=esc(g["title"]))
        markup = kb([(L(lang, "btn_get"), deep_link(f"g_{gid}"))])
        try:
            if g.get("poster_url"):
                try:
                    await bot.send_photo(uid, poster_src(g["poster_url"]), caption=text[:1024], reply_markup=markup)
                except TelegramForbiddenError:
                    raise
                except Exception:
                    await bot.send_message(uid, text, reply_markup=markup)
            else:
                await bot.send_message(uid, text, reply_markup=markup)
            sent += 1
        except TelegramForbiddenError:
            db.set_user_field(uid, "notify", 0)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
        except Exception:
            pass
        await asyncio.sleep(0.05)
    if report_to:
        try:
            await bot.send_message(report_to, f"🔔 «{esc(g['title'])}» haqida xabar {sent} ta foydalanuvchiga yuborildi.")
        except Exception:
            pass


async def run_scheduled():
    """Vaqti kelgan rejalashtirilgan postlarni yuboradi."""
    from contests import publish_contest
    for s in db.due_sched():
        db.set_sched_status(s["id"], "done")
        try:
            if s["kind"] == "broadcast":
                asyncio.create_task(broadcast(config.OWNER_ID, s["src_chat"], s["src_msg"]))
            elif s["kind"] == "channel":
                await bot.copy_message(config.PUBLIC_CHANNEL_ID, s["src_chat"], s["src_msg"])
            elif s["kind"] == "contest":
                await publish_contest(s["src_msg"])
        except Exception:
            log.exception("Rejalashtirilgan post yuborilmadi: %s", s["id"])
            db.set_sched_status(s["id"], "failed")


async def scheduler_loop():
    while True:
        try:
            await run_scheduled()
        except Exception:
            log.exception("scheduler_loop xato")
        await asyncio.sleep(20)


def parse_when(text, now_local):
    """'18:30', '25.12 18:30' yoki '25.12.2026 18:30' (mahalliy vaqt) -> datetime yoki None."""
    from datetime import datetime, timedelta
    t = (text or "").strip()
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m %H:%M", "%H:%M"):
        try:
            d = datetime.strptime(t, fmt)
        except ValueError:
            continue
        if fmt == "%H:%M":
            d = now_local.replace(hour=d.hour, minute=d.minute, second=0, microsecond=0)
            if d <= now_local:
                d += timedelta(days=1)
        elif fmt == "%d.%m %H:%M":
            d = d.replace(year=now_local.year)
            if d <= now_local:
                d = d.replace(year=now_local.year + 1)
        return d
    return None
