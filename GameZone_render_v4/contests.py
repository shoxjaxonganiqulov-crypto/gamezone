"""Konkurslar: shartlar (kanal, referal, topshiriq), tasodifiy va vaznli g'olib tanlash, e'lon."""
import asyncio
import random

import config
import db
from common import bot, contest_text, deep_link, esc, is_subscribed, kb, log, mention, missing_subs
from i18n import L


# ---------- sovrin matnini yig'ish (admin tanlagan turga qarab) ----------
PRIZE_TYPES = {"stars": "⭐ Telegram Stars", "gift": "🎁 Telegram Gift", "premium": "💎 Telegram Premium",
               "money": "💵 Pul", "other": "✍️ Boshqa"}


def compose_prize(ptype, text):
    text = (text or "").strip()
    if ptype == "stars":
        return f"⭐ {text} Telegram Stars"
    if ptype == "gift":
        return f"🎁 {text}"
    if ptype == "premium":
        return f"💎 Telegram Premium {text}".strip()
    if ptype == "money":
        return f"💵 {text}"
    return text


# ---------- shartlar ----------
async def cond_ok(cd, uid, created):
    if cd["kind"] == "channel":
        return await is_subscribed(cd["chat_id"], uid), 0
    if cd["kind"] == "refs":
        have = db.refs_count(uid, since=created)
        return have >= cd["value"], have
    return True, 0          # 'link' va 'info' shartlarini tekshirib bo'lmaydi (halollik asosida)


async def evaluate(c, uid):
    status, haves = {}, {}
    for cd in db.list_conditions(c["id"]):
        status[cd["id"]], haves[cd["id"]] = await cond_ok(cd, uid, c["created_at"])
    return status, haves


async def card(c, uid, lang="uz"):
    """Foydalanuvchi uchun konkurs kartasi: shartlar holati va tugmalar."""
    status, haves = await evaluate(c, uid)
    text = contest_text(c, lang, status, haves) + "\n\n" + L(lang, "c_entries", n=db.entries_count(c["id"]))
    rows = []
    for cd in db.list_conditions(c["id"]):
        if cd["kind"] in ("channel", "link") and (cd["link"] or "").startswith("http"):
            label = "📢 " + (cd["title"] or "Kanal") if cd["kind"] == "channel" else "🔗 " + ((cd["text"] or "Link")[:30])
            rows.append([(label[:40], cd["link"])])
    rows.append([(L(lang, "btn_joined"), "noop")] if db.is_joined(c["id"], uid) else [(L(lang, "btn_join_check"), f"join:{c['id']}")])
    return text, kb(*rows)


async def try_join(cid, uid):
    c = db.get_contest(cid)
    if not c or c["status"] != "active" or c["ends_at"] <= db.now():
        return {"ok": False, "reason": "ended"}
    if db.is_joined(cid, uid):
        return {"ok": True, "new": False, "entries": db.entries_count(cid)}
    status, haves = await evaluate(c, uid)
    missing = [cd for cd in db.list_conditions(cid) if not status[cd["id"]]]
    if missing:
        return {"ok": False, "reason": "conditions", "missing": missing, "haves": haves}
    return {"ok": True, "new": db.join_contest(cid, uid), "entries": db.entries_count(cid)}


def missing_text(res, lang="uz"):
    from common import cond_line
    lines = "\n".join("• " + cond_line(cd, lang, res.get("haves", {}).get(cd["id"], 0)) for cd in res["missing"])
    return L(lang, "c_missing", list=lines)


# ---------- kanalga joylash ----------
async def publish_contest(cid):
    c = db.get_contest(cid)
    if not c:
        return False
    markup = kb([(L("uz", "btn_open_bot"), deep_link(f"c_{cid}"))])
    text = contest_text(c, "uz")
    try:
        if c.get("photo_id"):
            m = await bot.send_photo(config.PUBLIC_CHANNEL_ID, c["photo_id"], caption=text[:1024], reply_markup=markup)
        else:
            m = await bot.send_message(config.PUBLIC_CHANNEL_ID, text, reply_markup=markup)
        db.set_contest_msg(cid, m.message_id)
        return True
    except Exception:
        log.exception("Konkursni kanalga joylab bo'lmadi")
        return False


# ---------- g'oliblarni tanlash ----------
def tickets(c, uid):
    """Har bir taklif qilingan do'st uchun ref_bonus ta qo'shimcha imkoniyat (eng ko'pi +10)."""
    n = 1
    if c.get("ref_bonus"):
        n += min(10, c["ref_bonus"] * db.refs_count(uid, since=c["created_at"]))
    return n


def draw(c, eligible, k):
    rnd = random.SystemRandom()
    pool = {u: tickets(c, u) for u in eligible}
    winners = []
    while pool and len(winners) < k:
        users = list(pool)
        w = rnd.choices(users, weights=[pool[u] for u in users], k=1)[0]
        winners.append(w)
        pool.pop(w)
    return winners


async def finish_contest(cid):
    c = db.get_contest(cid)
    if not c or c["status"] == "ended":
        return None
    conds = [cd for cd in db.list_conditions(cid) if cd["kind"] == "channel"]
    eligible = []
    for uid in db.contest_entries(cid):
        ok = not db.is_banned(uid) and not await missing_subs(uid)
        for cd in conds:
            if ok and not await is_subscribed(cd["chat_id"], uid):
                ok = False
        if ok:
            eligible.append(uid)
        await asyncio.sleep(0.03)
    winners = draw(c, eligible, c["winners"])
    db.finish_contest_db(cid, winners)

    prize = esc(c["prize"] or "—")
    if winners:
        lines = "\n".join(f"{['🥇', '🥈', '🥉'][i] if i < 3 else '🏅'} {mention(u)}" for i, u in enumerate(winners))
        text = (f"🏁 <b>Konkurs yakunlandi!</b>\n\n🏆 <b>{esc(c['title'])}</b>\n🎁 Sovrin:\n<b>{prize}</b>\n\n"
                f"👑 <b>G'oliblar:</b>\n{lines}\n\n🎉 Tabriklaymiz!")
    else:
        text = f"🏁 <b>{esc(c['title'])}</b> yakunlandi.\nAfsuski, shartlarga mos qatnashchi bo'lmadi."
    try:
        await bot.send_message(config.PUBLIC_CHANNEL_ID, text)
        if c.get("channel_message_id"):
            await bot.edit_message_reply_markup(chat_id=config.PUBLIC_CHANNEL_ID,
                                                message_id=c["channel_message_id"], reply_markup=None)
    except Exception:
        log.warning("Natijani kanalga joylab bo'lmadi", exc_info=True)
    for uid in winners:
        try:
            await bot.send_message(uid, f"🎉 <b>Tabriklaymiz!</b>\nSiz «{esc(c['title'])}» konkursida g'olib bo'ldingiz!\n"
                                        f"🎁 Sovrin: <b>{prize}</b>\nAdmin siz bilan bog'lanadi.")
        except Exception:
            pass
    return text


async def contest_loop():
    while True:
        try:
            for c in db.due_contests():
                await finish_contest(c["id"])
        except Exception:
            log.exception("contest_loop xato")
        await asyncio.sleep(30)
