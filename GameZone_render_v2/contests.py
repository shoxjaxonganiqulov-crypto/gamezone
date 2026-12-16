import asyncio
import random

import config
import db
from common import bot, contest_kb, contest_text, esc, log, mention, missing_subs


async def publish_contest(cid):
    """Konkursni ommaviy kanalga 'Qatnashish' tugmasi bilan joylaydi."""
    c = db.get_contest(cid)
    if not c:
        return False
    try:
        m = await bot.send_message(config.PUBLIC_CHANNEL_ID, contest_text(c), reply_markup=contest_kb(cid, db.entries_count(cid)))
        db.set_contest_msg(cid, m.message_id)
        return True
    except Exception:
        log.exception("Konkursni kanalga joylab bo'lmadi")
        return False


async def finish_contest(cid):
    """G'oliblarni tasodifiy tanlaydi (hali obunada turganlar orasidan), e'lon qiladi."""
    c = db.get_contest(cid)
    if not c or c["status"] == "ended":
        return None
    eligible = []
    for uid in db.contest_entries(cid):
        if not await missing_subs(uid):
            eligible.append(uid)
        await asyncio.sleep(0.03)
    winners = random.SystemRandom().sample(eligible, min(c["winners"], len(eligible)))
    db.finish_contest_db(cid, winners)

    if winners:
        lines = "\n".join(f"{['🥇', '🥈', '🥉'][i] if i < 3 else '🏅'} {mention(u)}" for i, u in enumerate(winners))
        text = (f"🏁 <b>Konkurs yakunlandi!</b>\n\n🏆 <b>{esc(c['title'])}</b>\n"
                f"🎁 Sovrin: <b>{esc(c['prize'] or '—')}</b>\n\n👑 <b>G'oliblar:</b>\n{lines}\n\n🎉 Tabriklaymiz!")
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
                                        f"🎁 Sovrin: <b>{esc(c['prize'] or '—')}</b>\nAdmin siz bilan bog'lanadi.")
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
