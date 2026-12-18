"""Admin panelning qo'shimcha bo'limlari: foydalanuvchini topish/bloklash, so'rovlar, statistika, zaxira,
rejalashtirilgan postlar, adminlar, konkurs sozlamalari (sovrin, shartlar, rasm, referal, kechiktirib joylash)."""
from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import backup
import config
import db
from admin import BACK, CANCEL, ON, go, prize_kb, v_admins, v_contest, v_contests, v_users
from common import bot, edit, esc, is_admin, is_owner, kb, log, mention, not_cmd
from contests import PRIZE_TYPES, compose_prize
from i18n import L, lang_of
from notify import parse_when
from states import Flow

router = Router()
router.message.filter(lambda m: m.from_user is not None and is_admin(m.from_user.id))
router.callback_query.filter(lambda c: (c.data or "").startswith("a:") and is_admin(c.from_user.id))


def ask(call_or_msg, text, markup=CANCEL):
    return go(call_or_msg, (text, markup))


# =====================  FOYDALANUVCHINI TOPISH / BLOKLASH / XABAR  =====================
def v_user(uid):
    u = db.user_card(uid)
    if not u:
        return "Foydalanuvchi topilmadi.", kb(BACK("a:us"))
    name = esc(u["first_name"] or "Noma'lum") + (f" @{esc(u['username'])}" if u["username"] else "")
    text = (f"👤 <b>{name}</b>\n🆔 <code>{uid}</code>\n🌐 Til: {u.get('lang') or '—'}\n"
            f"📅 Qo'shilgan: {db.local(u['joined_at'])}\n🕒 Oxirgi faollik: {db.ago(u['last_seen'])}\n"
            f"⭐ Sevimli: {u['favs']} · 🏆 Konkurs: {u['contests']} · 👥 Taklif: {u['refs']}\n"
            f"🔔 Yangilik: {'yoqilgan' if u.get('notify', 1) else 'o`chirilgan'}\n"
            f"Holat: <b>{'🚫 bloklangan' if u.get('banned') else '✅ faol'}</b>").replace("o`chirilgan", "o'chirilgan")
    ban = ("✅ Blokdan chiqarish" if u.get("banned") else "🚫 Bloklash", f"a:ub:{uid}")
    return text, kb([ban, ("💬 Xabar yuborish", f"a:um:{uid}")], BACK("a:us"))


@router.callback_query(F.data == "a:uf")
async def uf(call: CallbackQuery, state: FSMContext):
    await state.set_state(Flow.user_find)
    await ask(call, "🔎 <b>Foydalanuvchini topish</b>\n\nID, @username yoki ismini yozing:")
    await call.answer()


@router.message(Flow.user_find, not_cmd)
async def uf_do(msg: Message, state: FSMContext):
    found = db.find_users(msg.text or "")
    if not found:
        return await msg.answer("😕 Topilmadi. Boshqa ID/ism yozing.", reply_markup=CANCEL)
    await state.clear()
    if len(found) == 1:
        return await go(msg, v_user(found[0]["user_id"]))
    rows = [[(f"{(u['first_name'] or '?')[:20]} {('@' + u['username']) if u['username'] else ''}".strip(), f"a:uv:{u['user_id']}")] for u in found]
    await msg.answer(f"Topildi: {len(found)} ta", reply_markup=kb(*rows, BACK("a:us")))


@router.callback_query(F.data.startswith("a:uv:"))
async def uv(call: CallbackQuery):
    await go(call, v_user(int(call.data.split(":")[2])))
    await call.answer()


@router.callback_query(F.data.startswith("a:ub:"))
async def ub(call: CallbackQuery):
    uid = int(call.data.split(":")[2])
    if is_admin(uid):
        return await call.answer("Adminni bloklab bo'lmaydi", show_alert=True)
    db.set_user_field(uid, "banned", 0 if db.is_banned(uid) else 1)
    await go(call, v_user(uid))
    await call.answer("🚫 Bloklandi" if db.is_banned(uid) else "✅ Blokdan chiqarildi")


@router.callback_query(F.data.startswith("a:um:"))
async def um(call: CallbackQuery, state: FSMContext):
    await state.set_state(Flow.dm)
    await state.update_data(uid=int(call.data.split(":")[2]))
    await ask(call, "💬 Foydalanuvchiga yuboriladigan xabarni yuboring (matn, rasm, video — istalgani):")
    await call.answer()


@router.message(Flow.dm, not_cmd)
async def dm_send(msg: Message, state: FSMContext):
    uid = (await state.get_data()).get("uid")
    await state.clear()
    try:
        await bot.copy_message(uid, msg.chat.id, msg.message_id)
        await msg.answer("✅ Yuborildi.")
    except Exception:
        await msg.answer("❌ Yuborib bo'lmadi (foydalanuvchi botni bloklagan bo'lishi mumkin).")
    await go(msg, v_user(uid))


# =====================  O'YIN SO'ROVLARI  =====================
def v_requests():
    rs = db.list_requests("new", 10)
    rows = [[(f"#{r['id']} {r['text'][:30]}", f"a:rq:v:{r['id']}")] for r in rs] + [BACK("a:home")]
    return f"📝 <b>O'yin so'rovlari</b>\n━━━━━━━━━━━━━━━\nYangi: <b>{len(rs)}</b>" + ("" if rs else "\nHozircha so'rov yo'q."), kb(*rows)


def v_request(rid):
    r = db.get_request(rid)
    if not r:
        return v_requests()
    return (f"📝 <b>So'rov #{rid}</b>\n👤 {mention(r['user_id'])}\n«{esc(r['text'])}»\nHolat: <b>{r['status']}</b>",
            kb([("✅ Bajarildi", f"a:rq:ok:{rid}"), ("❌ Rad etish", f"a:rq:no:{rid}")], BACK("a:rq")))


@router.callback_query(F.data.startswith("a:rq"))
async def rq(call: CallbackQuery):
    p = call.data.split(":")
    if len(p) == 2:
        await go(call, v_requests())
        return await call.answer()
    rid = int(p[3])
    r = db.get_request(rid)
    if p[2] == "v":
        await go(call, v_request(rid))
        return await call.answer()
    if r and r["status"] == "new":
        done = p[2] == "ok"
        db.set_request_status(rid, "done" if done else "rejected")
        try:
            await bot.send_message(r["user_id"], L(lang_of(r["user_id"]), "req_done" if done else "req_rejected", text=esc(r["text"])))
        except Exception:
            pass
    await go(call, v_requests())
    await call.answer("Saqlandi ✅")


# =====================  STATISTIKA (grafik)  =====================
def v_stats():
    days = db.daily_new(14)
    top = max([d["n"] for d in days] or [1])
    chart = "\n".join(f"<code>{d['d'][5:]}</code> {'█' * max(1, round(d['n'] / top * 10))} {d['n']}" for d in days) or "Ma'lumot yo'q"
    s, u = db.stats(), db.user_stats()
    games = "\n".join(f"{i}. {esc(g['title'][:28])} — 📥 {g['downloads']} · 👁 {g['views']}" for i, g in enumerate(db.top_games(5), 1)) or "—"
    text = (f"📊 <b>Statistika</b>\n━━━━━━━━━━━━━━━\n👥 Foydalanuvchilar: <b>{u['total']}</b> · faol (7 kun): <b>{u['active_7d']}</b>\n"
            f"🎮 O'yinlar: <b>{s['approved']}</b> · 📥 yuklashlar: <b>{s['downloads']}</b>\n\n"
            f"🆕 <b>Kunlik yangi foydalanuvchilar (14 kun):</b>\n{chart}\n\n🔥 <b>Eng ko'p yuklanganlar:</b>\n{games}")
    return text, kb([("🔄 Yangilash", "a:st")], BACK("a:home"))


@router.callback_query(F.data == "a:st")
async def st(call: CallbackQuery):
    await go(call, v_stats())
    await call.answer()


# =====================  ZAXIRA (tugmalar bilan)  =====================
def v_backup():
    return ("💾 <b>Zaxira</b>\n━━━━━━━━━━━━━━━\nBazaning nusxasi har 6 soatda avtomatik yuboriladi.\n"
            "Faqat bot egasi nusxa olishi va tiklashi mumkin.", kb([("💾 Hozir nusxa olish", "a:bk:now")], [("♻️ Bazani tiklash", "a:bk:rs")], BACK("a:home")))


@router.callback_query(F.data.startswith("a:bk"))
async def bk(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if len(p) == 2:
        await go(call, v_backup())
        return await call.answer()
    if not is_owner(call.from_user.id):
        return await call.answer("Faqat bot egasi uchun", show_alert=True)
    if p[2] == "now":
        await call.answer("💾 Tayyorlanmoqda...")
        return await backup.send_backup(call.message.chat.id)
    await state.set_state(Flow.restore)
    await ask(call, "♻️ <b>Bazani tiklash</b>\n\nOldin olingan <b>.db</b> nusxa faylini yuboring.\n⚠️ Hozirgi baza almashtiriladi!")
    await call.answer()


@router.message(Flow.restore)
async def restore_file(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id):
        return await state.clear()
    if not msg.document:
        return await msg.answer("Faylni (document) yuboring.", reply_markup=CANCEL)
    ok = await backup.apply_restore(msg.document)
    await state.clear()
    await msg.answer("✅ Baza tiklandi." if ok else "❌ Bu GameZone bazasi emas.")


# =====================  ADMINLAR (tugmalar bilan)  =====================
@router.callback_query(F.data.startswith("a:ad:"))
async def ad(call: CallbackQuery, state: FSMContext):
    if not is_owner(call.from_user.id):
        return await call.answer("Faqat bot egasi uchun", show_alert=True)
    p = call.data.split(":")
    if p[2] == "new":
        await state.set_state(Flow.admin_add)
        await ask(call, "➕ <b>Admin qo'shish</b>\n\nYangi adminning xabarini shu yerga <b>forward</b> qiling yoki Telegram ID raqamini yozing.")
        return await call.answer()
    db.remove_admin(int(p[3]))
    await go(call, v_admins())
    await call.answer("Olib tashlandi")


@router.message(Flow.admin_add)
async def ad_add(msg: Message, state: FSMContext):
    uid = None
    fo = msg.forward_origin
    if fo is not None and getattr(fo, "type", "") == "user":
        uid = fo.sender_user.id
    elif (msg.text or "").strip().isdigit():
        uid = int(msg.text.strip())
    if not uid:
        return await msg.answer("Xabarni forward qiling (profil yopiq bo'lsa ID yozing).", reply_markup=CANCEL)
    db.add_admin(uid)
    await state.clear()
    await msg.answer("✅ Admin qo'shildi.")
    await go(msg, v_admins())


# =====================  REJALASHTIRILGAN POSTLAR  =====================
def v_sched():
    items = db.list_sched()
    kinds = {"broadcast": "👥 foydalanuvchilarga", "channel": "📢 kanalga", "contest": "🏆 konkurs"}
    rows = [[(f"🗑 {db.local(s['run_at'])} · {kinds.get(s['kind'], s['kind'])}", f"a:sc:d:{s['id']}")] for s in items]
    rows += [[("➕ Yangi post", "a:sc:new")], BACK("a:home")]
    return ("⏰ <b>Rejalashtirilgan</b>\n━━━━━━━━━━━━━━━\n" + (f"Kutilmoqda: <b>{len(items)}</b> (🗑 — bekor qilish)" if items else "Hozircha yo'q."), kb(*rows))


def when_kb():
    return kb([("🕐 +1 soat", "a:sc:q:1"), ("🕓 +3 soat", "a:sc:q:3")], [("🌅 Ertaga 09:00", "a:sc:q:tm"), ("✍️ Vaqtni yozaman", "a:sc:q:w")], [("❌ Bekor qilish", "a:x")])


def local_now():
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=config.TZ_OFFSET)


def to_utc_str(local_dt):
    return (local_dt - timedelta(hours=config.TZ_OFFSET)).strftime(db.FMT)


@router.callback_query(F.data.startswith("a:sc"))
async def sc(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if len(p) == 2:
        await go(call, v_sched())
        return await call.answer()
    act = p[2]
    if act == "new":
        await state.set_state(Flow.sc_msg)
        await ask(call, "⏰ <b>Yangi rejalashtirilgan post</b>\n\nYuboriladigan xabarni yuboring (matn, rasm, video — istalgani):")
    elif act == "d":
        db.set_sched_status(int(p[3]), "cancelled")
        await go(call, v_sched())
    elif act == "k":
        await state.update_data(kind=p[3])
        await go(call, ("⏰ Qachon yuborilsin?", when_kb()))
    elif act == "q":
        opt, now_l = p[3], local_now()
        if opt == "w":
            await state.set_state(Flow.sc_time)
            await ask(call, "✍️ Vaqtni yozing (mahalliy vaqt):\n<code>18:30</code> yoki <code>25.12 18:30</code> yoki <code>25.12.2026 18:30</code>")
            return await call.answer()
        when = (now_l + timedelta(hours=int(opt))) if opt in ("1", "3") else (now_l + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        await finish_sched(call, state, when)
        return
    await call.answer()


@router.message(Flow.sc_msg, not_cmd)
async def sc_msg(msg: Message, state: FSMContext):
    await state.update_data(src_chat=msg.chat.id, src_msg=msg.message_id)
    await msg.answer("Qayerga yuborilsin?", reply_markup=kb([("👥 Foydalanuvchilarga", "a:sc:k:broadcast"), ("📢 Ommaviy kanalga", "a:sc:k:channel")], [("❌ Bekor qilish", "a:x")]))


@router.message(Flow.sc_time, not_cmd)
async def sc_time(msg: Message, state: FSMContext):
    when = parse_when(msg.text or "", local_now())
    if not when:
        return await msg.answer("Vaqt formati noto'g'ri. Masalan: <code>18:30</code> yoki <code>25.12 18:30</code>", reply_markup=CANCEL)
    await finish_sched(msg, state, when)


async def finish_sched(target, state, when):
    d = await state.get_data()
    await state.clear()
    kind = d.get("kind", "broadcast")
    sid = db.add_sched(kind, d.get("src_chat", 0), d.get("src_msg", 0), "users" if kind == "broadcast" else "public", to_utc_str(when))
    text = f"✅ Rejalashtirildi: <b>{when.strftime('%d.%m.%Y %H:%M')}</b>"
    if isinstance(target, CallbackQuery):
        await target.answer("✅")
        await target.message.answer(text)
    else:
        await target.answer(text)
    await go(target, v_sched())


# =====================  KONKURS: SOVRIN, SHARTLAR, RASM, REFERAL, KECHIKTIRISH  =====================
PRIZE_ASK = {"stars": "⭐ Stars miqdorini yozing (masalan: <code>500</code>)", "gift": "🎁 Sovg'a nomini yozing (masalan: <code>Telegram Gift 🧸</code>)",
             "premium": "💎 Muddatni yozing (masalan: <code>3 oy</code>)", "money": "💵 Miqdorni yozing (masalan: <code>100$</code>)",
             "other": "✍️ Sovrinni yozing. Bir necha qator bo'lishi mumkin (masalan: 1-o'rin: ..., 2-o'rin: ...)"}


@router.callback_query(F.data.startswith("a:pz:t:"))
async def pz_type(call: CallbackQuery, state: FSMContext):
    ptype = call.data.split(":")[3]
    d = await state.get_data()
    await state.update_data(ptype=ptype)
    await state.set_state(Flow.ct_pz if d.get("edit_cid") else Flow.ct_prize)
    await ask(call, PRIZE_ASK.get(ptype, PRIZE_ASK["other"]))
    await call.answer()


@router.callback_query(F.data.startswith("a:pe:"))
async def pe(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.update_data(edit_cid=int(call.data.split(":")[2]))
    await ask(call, "🎁 <b>Sovrin turini tanlang:</b>", prize_kb())
    await call.answer()


@router.message(Flow.ct_pz, not_cmd)
async def pz_save(msg: Message, state: FSMContext):
    d = await state.get_data()
    await state.clear()
    db.set_contest_field(d["edit_cid"], "prize", compose_prize(d.get("ptype", "other"), msg.text or "")[:400])
    await msg.answer("✅ Sovrin yangilandi.")
    await go(msg, v_contest(d["edit_cid"]))


# ---- shartlar ----
def v_conds(cid):
    conds = db.list_conditions(cid)
    kinds = {"channel": "📢", "refs": "👥", "link": "🔗", "info": "ℹ️"}
    lines = "\n".join(f"{kinds.get(c['kind'], '•')} {esc(c['title'] or c['text'] or ("Do'stlar: " + str(c['value'])))}" for c in conds) or "Hozircha shart yo'q."
    rows = [[(f"🗑 {kinds.get(c['kind'], '•')} {(c['title'] or c['text'] or str(c['value']))[:24]}", f"a:cd:x:{c['id']}:{cid}")] for c in conds]
    rows += [[("📢 Kanalga obuna", f"a:cd:c:{cid}"), ("👥 Do'st taklifi", f"a:cd:r:{cid}")],
             [("🔗 Havola/topshiriq", f"a:cd:l:{cid}"), ("ℹ️ Matnli shart", f"a:cd:i:{cid}")], BACK(f"a:ct:v:{cid}")]
    return ("📋 <b>Konkurs shartlari</b>\n━━━━━━━━━━━━━━━\n" + lines + "\n\n📢 va 👥 shartlar bot tomonidan tekshiriladi. 🔗 va ℹ️ — foydalanuvchi o'zi bajaradi (tekshirib bo'lmaydi).", kb(*rows))


async def resolve_channel(msg):
    """Forward qilingan post yoki @username/ID bo'yicha kanalni topadi: (chat, link, bot_admin) yoki None."""
    try:
        fo = msg.forward_origin
        if fo is not None and getattr(fo, "type", "") == "channel":
            chat = await bot.get_chat(fo.chat.id)
        else:
            t = (msg.text or "").strip()
            if t.startswith("https://t.me/"):
                t = "@" + t.rsplit("/", 1)[-1]
            chat = await bot.get_chat(int(t) if t.lstrip("-").isdigit() else t)
    except Exception:
        return None
    me = await bot.get_me()
    try:
        m = await bot.get_chat_member(chat.id, me.id)
        is_adm = m.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
    except Exception:
        is_adm = False
    link = f"https://t.me/{chat.username}" if chat.username else (chat.invite_link or "")
    if not link and is_adm:
        try:
            link = (await bot.create_chat_invite_link(chat.id)).invite_link
        except Exception:
            link = ""
    return chat, link, is_adm


@router.callback_query(F.data.startswith("a:cd:"))
async def cd(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if p[2].isdigit():
        await state.clear()
        await go(call, v_conds(int(p[2])))
        return await call.answer()
    act, cid = p[2], int(p[4] if act_is_x(p) else p[3])
    if act == "x":
        db.delete_condition(int(p[3]))
        await go(call, v_conds(cid))
        return await call.answer("🗑")
    if act == "p":       # mavjud majburiy obuna kanalidan tanlash
        ch = next((s for s in db.list_subs() if s["id"] == int(p[4])), None)
        if ch:
            db.add_condition(cid, "channel", ch["chat_id"], ch["title"], ch["link"])
        await go(call, v_conds(cid))
        return await call.answer("✅")
    await state.update_data(cid=cid)
    if act == "c":
        subs = db.list_subs()
        rows = [[(f"📢 {s['title'][:30]}", f"a:cd:p:{cid}:{s['id']}")] for s in subs] + [BACK(f"a:cd:{cid}")]
        await state.set_state(Flow.cd_channel)
        await go(call, ("📢 <b>Kanalga obuna sharti</b>\n\nMavjud kanallardan tanlang yoki yangi kanal postini <b>forward</b> qiling / @username yuboring.\n"
                        "Bot kanalda <b>admin</b> bo'lishi kerak.", kb(*rows)))
    elif act == "r":
        await state.set_state(Flow.cd_refs)
        await ask(call, "👥 Nechta do'st taklif qilish kerak? (son yozing, masalan <code>3</code>)")
    elif act == "l":
        await state.set_state(Flow.cd_link)
        await ask(call, "🔗 Birinchi qatorga topshiriq matnini, ikkinchi qatorga havolani yozing:\n<code>Instagram'da obuna bo'ling\nhttps://instagram.com/...</code>")
    elif act == "i":
        await state.set_state(Flow.cd_info)
        await ask(call, "ℹ️ Shart matnini yozing (masalan: <i>Faqat 18+ yoshdagilar</i>):")
    await call.answer()


def act_is_x(p):
    return p[2] == "x"


@router.message(Flow.cd_channel, not_cmd)
async def cd_channel(msg: Message, state: FSMContext):
    cid = (await state.get_data())["cid"]
    res = await resolve_channel(msg)
    if not res:
        return await msg.answer("❌ Kanal topilmadi. Postni forward qiling yoki @username yuboring.", reply_markup=CANCEL)
    chat, link, is_adm = res
    if not link:
        return await msg.answer("❌ Havola olinmadi. Botni kanalda admin qiling.", reply_markup=CANCEL)
    db.add_condition(cid, "channel", chat.id, chat.title or chat.username or str(chat.id), link)
    await state.clear()
    await msg.answer("✅ Shart qo'shildi." + ("" if is_adm else "\n⚠️ Bot kanalda admin emas — obunani tekshira olmaydi!"))
    await go(msg, v_conds(cid))


@router.message(Flow.cd_refs, not_cmd)
async def cd_refs(msg: Message, state: FSMContext):
    t = (msg.text or "").strip()
    if not t.isdigit() or not 1 <= int(t) <= 100:
        return await msg.answer("1 dan 100 gacha son yozing.", reply_markup=CANCEL)
    cid = (await state.get_data())["cid"]
    db.add_condition(cid, "refs", value=int(t))
    await state.clear()
    await go(msg, v_conds(cid))


@router.message(Flow.cd_link, not_cmd)
async def cd_link(msg: Message, state: FSMContext):
    lines = [x.strip() for x in (msg.text or "").splitlines() if x.strip()]
    link = next((x for x in lines if x.startswith(("http://", "https://"))), "")
    text = next((x for x in lines if x != link), "")
    if not text or not link:
        return await msg.answer("Matn va havolani ikki qatorda yozing.", reply_markup=CANCEL)
    cid = (await state.get_data())["cid"]
    db.add_condition(cid, "link", title="", link=link, text=text[:150])
    await state.clear()
    await go(msg, v_conds(cid))


@router.message(Flow.cd_info, not_cmd)
async def cd_info(msg: Message, state: FSMContext):
    cid = (await state.get_data())["cid"]
    db.add_condition(cid, "info", text=(msg.text or "").strip()[:200])
    await state.clear()
    await go(msg, v_conds(cid))


# ---- rasm, referal bonus, kechiktirib joylash ----
@router.callback_query(F.data.startswith("a:cp:"))
async def cp(call: CallbackQuery, state: FSMContext):
    cid = int(call.data.split(":")[2])
    await state.set_state(Flow.ct_photo)
    await state.update_data(cid=cid)
    await ask(call, "📸 Konkurs uchun rasm (photo) yuboring.", kb([("🗑 Rasmni olib tashlash", f"a:cr:{cid}")], [("❌ Bekor qilish", "a:x")]))
    await call.answer()


@router.callback_query(F.data.startswith("a:cr:"))
async def cr(call: CallbackQuery, state: FSMContext):
    cid = int(call.data.split(":")[2])
    db.set_contest_field(cid, "photo_id", "")
    await state.clear()
    await go(call, v_contest(cid))
    await call.answer("Olib tashlandi")


@router.message(Flow.ct_photo)
async def cp_save(msg: Message, state: FSMContext):
    cid = (await state.get_data()).get("cid")
    if not msg.photo:
        return await msg.answer("Rasmni <b>photo</b> sifatida yuboring.", reply_markup=CANCEL)
    db.set_contest_field(cid, "photo_id", msg.photo[-1].file_id)
    await state.clear()
    await go(msg, v_contest(cid, "✅ Rasm biriktirildi.\n\n"))


@router.callback_query(F.data.startswith("a:cb:"))
async def cb_bonus(call: CallbackQuery):
    p = call.data.split(":")
    cid = int(p[2])
    if p[3:4] == ["set"]:
        db.set_contest_field(cid, "ref_bonus", int(p[4]))
        await go(call, v_contest(cid))
        return await call.answer("✅")
    await go(call, ("🎟 <b>Referal bonus</b>\n\nHar bir taklif qilingan do'st uchun nechta qo'shimcha imkoniyat berilsin? "
                    "(eng ko'pi +10). 0 — o'chirilgan.", kb([(str(n), f"a:cb:{cid}:set:{n}") for n in (0, 1, 2, 3, 5)], BACK(f"a:ct:v:{cid}"))))
    await call.answer()


@router.callback_query(F.data.startswith("a:cs:"))
async def cs(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.update_data(kind="contest", src_chat=0, src_msg=int(call.data.split(":")[2]))
    await go(call, ("⏰ Konkurs kanalga qachon joylansin?", when_kb()))
    await call.answer()


@router.callback_query(F.data.startswith("a:gx:"))
async def gx(call: CallbackQuery):
    db.clear_reports(int(call.data.split(":")[2]))
    await call.answer("✅ Hal qilindi")
    from admin import v_game
    await go(call, v_game(int(call.data.split(":")[2])))
