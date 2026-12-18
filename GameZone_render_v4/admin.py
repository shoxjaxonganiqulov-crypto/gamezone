"""Admin panel: funksiyalar, majburiy obuna, konkurslar, maxsus tugmalar, kategoriyalar,
o'yinlar, xabar yuborish, dizayn va AI sozlamalari."""
import asyncio
import csv
import io

from aiogram import F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

import ai
import config
import db
from common import bot, contest_text, edit, esc, is_admin, is_owner, kb, log, mention
import notify
from contests import PRIZE_TYPES, compose_prize, finish_contest, publish_contest
from games import send_review
from states import Flow
from user import show_home

router = Router()
router.message.filter(lambda m: m.from_user is not None and is_admin(m.from_user.id))
router.callback_query.filter(lambda c: (c.data or "").startswith("a:") and is_admin(c.from_user.id))

CANCEL = kb([("❌ Bekor qilish", "a:x")])
BACK = lambda to: [("⬅️ Orqaga", to)]
ON = lambda b: "✅" if b else "⛔"


def not_cmd(m: Message):
    return not (m.text or "").startswith("/")


async def go(target, view):
    text, markup = view
    if isinstance(target, CallbackQuery):
        await edit(target, text, markup)
    else:
        await target.answer(text, reply_markup=markup)


# =====================  KO'RINISHLAR  =====================
def v_home():
    s = db.stats()
    text = (
        "👑 <b>ADMIN PANEL</b>\n━━━━━━━━━━━━━━━\n"
        f"👥 Foydalanuvchilar: <b>{s['users']}</b> (bugun +{s['today']})\n"
        f"🎮 O'yinlar: <b>{s['approved']}</b> · ⏳ kutilmoqda: <b>{s['pending']}</b>\n"
        f"📥 Yuklashlar: <b>{s['downloads']}</b>\n"
        f"🏆 Faol konkurs: <b>{s['contests']}</b> · qatnashuvlar: <b>{s['entries']}</b>\n"
        f"📢 Majburiy kanallar: <b>{s['subs']}</b>"
    )
    return text, kb(
        [("⚙️ Funksiyalar", "a:feat"), ("📢 Majburiy obuna", "a:subs")],
        [("🏆 Konkurslar", "a:ct"), ("🎮 O'yinlar", "a:gm")],
        [("🗂 Kategoriyalar", "a:cg"), ("🧩 Maxsus tugmalar", "a:cu")],
        [("🤖 AI sozlamalari", "a:ai"), ("🎨 Dizayn", "a:ds")],
        [("👥 Foydalanuvchilar", "a:us"), ("📣 Xabar yuborish", "a:bc")],
        [("📝 So'rovlar", "a:rq"), ("⏰ Rejalashtirilgan", "a:sc")],
        [("📊 Statistika", "a:st"), ("💾 Zaxira", "a:bk")],
        [("🛡 Adminlar", "a:adm"), ("🔄 Yangilash", "a:home")],
    )


def v_feat():
    rows = [[(f"{ON(db.flag(k))} {label}", f"a:ft:{k}")] for k, label in db.FEATURES]
    rows.append(BACK("a:home"))
    return ("⚙️ <b>Funksiyalar</b>\n━━━━━━━━━━━━━━━\nHar birini bosib yoqish ✅ yoki o'chirish ⛔ mumkin. "
            "O'chirilgan funksiya foydalanuvchilarga ko'rinmaydi.", kb(*rows))


def v_subs():
    subs = db.list_subs()
    lines = "\n".join(f"{ON(s['active'])} {esc(s['title'])}" for s in subs) or "Hozircha kanal yo'q."
    rows = [[(f"{ON(s['active'])} {s['title'][:22]}", f"a:sb:t:{s['id']}"), ("🗑", f"a:sb:d:{s['id']}")] for s in subs]
    rows.append([("➕ Kanal qo'shish", "a:sb:new")])
    state = "yoqilgan" if db.flag("forced_sub") else "o'chirilgan"
    rows.append([(f"{ON(db.flag('forced_sub'))} Majburiy obuna: {state}", "a:ft:forced_sub:subs")])
    rows.append(BACK("a:home"))
    return (f"📢 <b>Majburiy obuna</b>\n━━━━━━━━━━━━━━━\n{lines}\n\n"
            "Foydalanuvchi /start bosganda (va konkursda qatnashayotganda) shu kanallarga obuna bo'lishi shart. "
            "Bot kanallarda <b>admin</b> bo'lishi kerak.", kb(*rows))


def v_contests():
    cs = db.list_contests()
    icon = {"active": "🟢", "off": "⏸", "ended": "🏁"}
    rows = [[(f"{icon.get(c['status'], '•')} {c['title'][:30]}", f"a:ct:v:{c['id']}")] for c in cs]
    rows.append([("➕ Yangi konkurs", "a:ct:new")])
    rows.append([(f"{ON(db.flag('contests'))} Konkurslar bo'limi", "a:ft:contests:ct")])
    rows.append(BACK("a:home"))
    return "🏆 <b>Konkurslar</b>\n━━━━━━━━━━━━━━━\n" + ("Konkursni tanlang:" if cs else "Hali konkurs yo'q."), kb(*rows)


def v_contest(cid, note=""):
    c = db.get_contest(cid)
    if not c:
        return v_contests()
    st = {"active": "🟢 Faol", "off": "⏸ To'xtatilgan", "ended": "🏁 Yakunlangan"}[c["status"]]
    text = f"{note}{contest_head(c)}\n\n📊 Holat: <b>{st}</b>\n👥 Qatnashchilar: <b>{db.entries_count(cid)}</b>"
    if c["winner_ids"]:
        text += "\n\n👑 G'oliblar: " + ", ".join(mention(int(u)) for u in c["winner_ids"].split(",") if u)
    rows = []
    if c["status"] != "ended":
        rows.append([("🏁 Hozir yakunlash", f"a:ct:end:{cid}"), ("📢 Kanalga joylash", f"a:ct:pub:{cid}")])
        rows.append([("▶️ Yoqish" if c["status"] == "off" else "⏸ To'xtatish", f"a:ct:tg:{cid}")])
    if c["status"] != "ended":
        rows.append([(f"📋 Shartlar ({len(db.list_conditions(cid))})", f"a:cd:{cid}"), ("🎁 Sovrin", f"a:pe:{cid}")])
        rows.append([("📸 Rasm", f"a:cp:{cid}"), (f"🎟 Referal bonus ({c['ref_bonus'] or 0})", f"a:cb:{cid}")])
        rows.append([("⏰ Keyinroq joylash", f"a:cs:{cid}")])
    rows.append([("🗑 O'chirish", f"a:ct:del:{cid}")])
    rows.append(BACK("a:ct"))
    return text, kb(*rows)


def prize_kb():
    rows = [[(label, f"a:pz:t:{k}")] for k, label in PRIZE_TYPES.items()]
    rows.append([("❌ Bekor qilish", "a:x")])
    return kb(*rows)


def contest_head(c):
    return contest_text(c)


def v_custom():
    items = db.list_custom()
    rows = [[(f"{ON(i['active'])} {i['label'][:22]}", f"a:cu:t:{i['id']}"), ("🗑", f"a:cu:d:{i['id']}")] for i in items]
    rows.append([("➕ Yangi tugma", "a:cu:new")])
    rows.append([(f"{ON(db.flag('custom_items'))} Maxsus tugmalar", "a:ft:custom_items:cu")])
    rows.append(BACK("a:home"))
    return ("🧩 <b>Maxsus tugmalar</b>\n━━━━━━━━━━━━━━━\nBosh menyuga o'zingiz xohlagan tugma qo'shing: "
            "havola (🔗) yoki bosilganda chiqadigan matn/rasm (💬).", kb(*rows))


def v_cats():
    cats = db.list_categories()
    rows = [[(f"{ON(c['active'])} {c['icon']} {c['name']}", f"a:cg:t:{c['id']}"), ("🗑", f"a:cg:d:{c['id']}")] for c in cats]
    rows.append([("➕ Yangi kategoriya", "a:cg:new")])
    rows.append(BACK("a:home"))
    return "🗂 <b>Kategoriyalar</b>\n━━━━━━━━━━━━━━━\nMini App'dagi bo'limlar. ⛔ — yashirin.", kb(*rows)


def v_games():
    gs = db.list_games(10)
    st = {"approved": "✅", "pending": "⏳", "rejected": "❌"}
    rows = [[(f"{st.get(g['status'], '•')} #{g['id']} {g['title'][:26]}", f"a:gv:{g['id']}")] for g in gs]
    rows.append(BACK("a:home"))
    return "🎮 <b>O'yinlar</b> (so'nggi 10 ta)\n━━━━━━━━━━━━━━━\n✅ tasdiqlangan · ⏳ kutilmoqda · ❌ rad etilgan", kb(*rows)


def v_game(gid):
    g = db.get_game(gid)
    if not g:
        return v_games()
    cats = ", ".join(c["name"] for c in db.game_categories(gid)) or "—"
    text = (f"🎮 <b>#{gid} {esc(g['title'])}</b>\nHolat: <b>{g['status']}</b>\n🖼 Poster: {'bor' if g['poster_url'] else 'topilmadi'}\n"
            f"🗂 {esc(cats)}\n👁 {g['views'] or 0} · 📥 {g['downloads'] or 0}\n⚠️ Shikoyatlar: <b>{db.report_count(gid)}</b>")
    rows = [[("🔁 Ko'rib chiqish", f"a:gr:{gid}"), ("🗑 O'chirish", f"a:gd:{gid}")]]
    if db.report_count(gid):
        rows.append([("✅ Shikoyatlar hal qilindi", f"a:gx:{gid}")])
    return text, kb(*rows, BACK("a:gm"))


def v_design():
    banner = "✅ bor" if db.get_setting("welcome_photo") else "yo'q"
    return (f"🎨 <b>Bot dizayni</b>\n━━━━━━━━━━━━━━━\nBanner rasmi: {banner}\n"
            "Salomlashuv matnida <code>{name}</code> — foydalanuvchi ismi, HTML: &lt;b&gt;, &lt;i&gt;.",
            kb([("✏️ Salomlashuv matni", "a:ds:txt"), ("🖼 Banner rasmi", "a:ds:img")],
               [("👁 Ko'rish", "a:ds:pv"), ("♻️ Standart matn", "a:ds:rst")],
               [("🗑 Bannerni olib tashlash", "a:ds:rm")], BACK("a:home")))


def v_ai():
    key = (f"✅ ulangan (<code>…{esc(config.AI_KEY[-4:])}</code>)" if config.AI_ENABLED
           else f"❌ Render → Environment → <code>{config.AI_API_KEY_NAME}</code> kiritilmagan")
    limit = db.get_setting("ai_daily_limit")
    custom = "o'zgartirilgan" if db.get_setting("ai_prompt") else "standart"
    text = (f"🤖 <b>AI sozlamalari</b>\n━━━━━━━━━━━━━━━\nProvayder: <b>{config.AI_PROVIDER}</b>\nAPI kalit: {key}\nModel: <code>{esc(config.AI_MODEL)}</code>\n"
            f"Kunlik limit (har foydalanuvchiga): <b>{limit if limit != '0' else 'cheksiz'}</b>\nTizim ko'rsatmasi: <b>{custom}</b>"
            + (f"\n⚠️ Oxirgi xato: <code>{esc(ai.STATE['last_error'])[:200]}</code>" if ai.STATE["last_error"] else ""))
    return text, kb(
        [(f"{ON(db.flag('ai'))} AI yordamchi", "a:ft:ai:ai")],
        [("🔢 Limit", "a:ai:limit"), ("📝 Ko'rsatma", "a:ai:prompt")],
        [("♻️ Standart ko'rsatma", "a:ai:reset"), ("🧪 Sinash", "a:ai:test")],
        BACK("a:home"))


def v_admins():
    lines = [f"👑 <code>{config.OWNER_ID}</code> (egasi)"]
    lines += [f"🔑 <code>{i}</code> (Render ADMIN_ID)" for i in config.ADMIN_IDS if i != config.OWNER_ID]
    extra = [i for i in db.list_admins() if i != config.OWNER_ID and i not in config.ADMIN_IDS]
    lines += [f"🛡 <code>{i}</code>" for i in extra]
    rows = [[("➕ Admin qo'shish", "a:ad:new")]] + [[(f"🗑 {i}", f"a:ad:d:{i}")] for i in extra] + [BACK("a:home")]
    return ("👥 <b>Adminlar</b>\n━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n\n"
            "Doimiy adminlar: Render → Environment → <code>ADMIN_ID</code>.\nQo'shish/olib tashlash faqat egasi uchun.", kb(*rows))


def v_users():
    s = db.user_stats()
    lines = []
    for i, u in enumerate(db.recent_users(8), 1):
        name = esc(u["first_name"] or "Noma'lum")
        tag = f" @{esc(u['username'])}" if u["username"] else ""
        lines.append(f"{i}. {name}{tag} — {db.ago(u['last_seen'])}")
    text = ("👥 <b>Foydalanuvchilar</b>\n━━━━━━━━━━━━━━━\n"
            f"Jami: <b>{s['total']}</b>\n"
            f"🆕 Yangi: 24 soatda <b>{s['new_24h']}</b> · 7 kunda <b>{s['new_7d']}</b>\n"
            f"🟢 Faol: 24 soat <b>{s['active_24h']}</b> · 7 kun <b>{s['active_7d']}</b> · 30 kun <b>{s['active_30d']}</b>\n"
            f"⭐ Sevimli qo'shganlar: <b>{s['with_fav']}</b>\n🏆 Konkursda qatnashganlar: <b>{s['in_contests']}</b>\n\n"
            "🕒 <b>So'nggi faollar:</b>\n" + ("\n".join(lines) or "Hozircha yo'q"))
    return text, kb([("🔎 Topish / Bloklash", "a:uf"), ("📄 CSV", "a:us:csv")], [("🔄 Yangilash", "a:us")], BACK("a:home"))


VIEWS = {"feat": v_feat, "subs": v_subs, "ai": v_ai, "ct": v_contests, "cu": v_custom, "ds": v_design}


# =====================  BUYRUQLAR  =====================
@router.message(Command("admin"))
async def cmd_admin(msg: Message, state: FSMContext):
    await state.clear()
    await go(msg, v_home())


@router.message(Command("cancel"))
async def cmd_cancel(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Bekor qilindi.")
    await go(msg, v_home())


@router.message(Command("admins"))
async def cmd_admins(msg: Message):
    await go(msg, v_admins())


@router.message(Command("addadmin"))
async def cmd_addadmin(msg: Message, command: CommandObject):
    if not is_owner(msg.from_user.id):
        return await msg.answer("Bu buyruq faqat bot egasi uchun.")
    a = (command.args or "").strip()
    if not a.isdigit():
        return await msg.answer("Ishlatish: <code>/addadmin USER_ID</code>")
    db.add_admin(int(a))
    await msg.answer("✅ Admin qo'shildi.")


@router.message(Command("deladmin"))
async def cmd_deladmin(msg: Message, command: CommandObject):
    if not is_owner(msg.from_user.id):
        return await msg.answer("Bu buyruq faqat bot egasi uchun.")
    a = (command.args or "").strip()
    if not a.isdigit():
        return await msg.answer("Ishlatish: <code>/deladmin USER_ID</code>")
    db.remove_admin(int(a))
    await msg.answer("✅ Admin olib tashlandi.")


# =====================  NAVIGATSIYA  =====================
@router.callback_query(F.data == "a:home")
async def cb_home(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await go(call, v_home())
    await call.answer()


@router.callback_query(F.data == "a:x")
async def cb_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await go(call, v_home())
    await call.answer("Bekor qilindi")


@router.callback_query(F.data.in_({"a:feat", "a:subs", "a:ct", "a:cu", "a:cg", "a:gm", "a:ds", "a:ai", "a:adm", "a:us"}))
async def cb_sections(call: CallbackQuery, state: FSMContext):
    await state.clear()
    views = {"a:feat": v_feat, "a:subs": v_subs, "a:ct": v_contests, "a:cu": v_custom, "a:cg": v_cats,
             "a:gm": v_games, "a:ds": v_design, "a:ai": v_ai, "a:adm": v_admins, "a:us": v_users}
    await go(call, views[call.data]())
    await call.answer()


@router.callback_query(F.data.startswith("a:ft:"))
async def cb_toggle_feature(call: CallbackQuery):
    p = call.data.split(":")
    if p[2] not in dict(db.FEATURES):
        return await call.answer()
    on = db.toggle(p[2])
    await go(call, VIEWS.get(p[3] if len(p) > 3 else "feat", v_feat)())
    await call.answer("✅ Yoqildi" if on else "⛔ O'chirildi")


# =====================  MAJBURIY OBUNA  =====================
@router.callback_query(F.data.startswith("a:sb:"))
async def cb_subs(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if p[2] == "new":
        await state.set_state(Flow.sub_add)
        await edit(call, "➕ <b>Majburiy obuna kanali</b>\n\n1) Botni kanalga <b>admin</b> qiling\n"
                         "2) Kanaldan istalgan postni shu yerga <b>forward</b> qiling\n"
                         "yoki <code>@kanal_username</code> / <code>-100...</code> ID yuboring.", CANCEL)
        return await call.answer()
    sid = int(p[3])
    db.toggle_sub(sid) if p[2] == "t" else db.delete_sub(sid)
    await go(call, v_subs())
    await call.answer()


@router.message(Flow.sub_add, not_cmd)
async def sub_add(msg: Message, state: FSMContext):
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
        return await msg.answer("❌ Kanal topilmadi. Botni kanalga qo'shib, postni forward qiling yoki @username yuboring.", reply_markup=CANCEL)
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
    if not link:
        return await msg.answer("❌ Havola olinmadi. Botni kanalda admin qiling va qayta urinib ko'ring.", reply_markup=CANCEL)
    db.add_sub(chat.id, chat.title or chat.username or str(chat.id), link)
    await state.clear()
    warn = "" if is_adm else "\n\n⚠️ Bot bu kanalda <b>admin emas</b> — obunani tekshira olmaydi!"
    await msg.answer(f"✅ Qo'shildi: <b>{esc(chat.title)}</b>{warn}")
    await go(msg, v_subs())


# =====================  KONKURSLAR  =====================
@router.callback_query(F.data.startswith("a:ct:"))
async def cb_contest(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    act = p[2]
    if act == "new":
        await state.set_state(Flow.ct_title)
        await edit(call, "🏆 <b>Yangi konkurs</b>\n\n1/5 · Konkurs nomini yozing:", CANCEL)
        return await call.answer()
    cid = int(p[3])
    c = db.get_contest(cid)
    if not c:
        await go(call, v_contests())
        return await call.answer()
    note, alert, answered = "", False, False
    if act == "tg" and c["status"] != "ended":
        db.set_contest_status(cid, "off" if c["status"] == "active" else "active")
    elif act == "del":
        db.delete_contest(cid)
        await go(call, v_contests())
        return await call.answer("🗑 O'chirildi")
    elif act == "pub":
        ok = await publish_contest(cid)
        note, alert = ("📢 Kanalga joylandi" if ok else "❌ Joylab bo'lmadi: bot kanalda admin ekanini tekshiring"), not ok
    elif act == "end":
        await call.answer("🏁 G'oliblar tanlanmoqda...")
        answered = True
        text = await finish_contest(cid)
        if text:
            await call.message.answer(text)
    await go(call, v_contest(cid))
    if not answered:
        await call.answer(note or None, show_alert=alert)


@router.message(Flow.ct_title, not_cmd)
async def ct_title(msg: Message, state: FSMContext):
    await state.update_data(title=(msg.text or "").strip()[:120])
    await state.set_state(Flow.ct_desc)
    await msg.answer("2/5 · Qisqa tavsif yozing (yoki <code>-</code> yuboring):", reply_markup=CANCEL)


@router.message(Flow.ct_desc, not_cmd)
async def ct_desc(msg: Message, state: FSMContext):
    t = (msg.text or "").strip()
    await state.update_data(desc="" if t == "-" else t[:500])
    await state.set_state(Flow.ct_prize)
    await msg.answer("3/5 · <b>Sovrin turini tanlang:</b>", reply_markup=prize_kb())


@router.message(Flow.ct_prize, not_cmd)
async def ct_prize(msg: Message, state: FSMContext):
    d = await state.get_data()
    if not d.get("ptype"):
        return await msg.answer("Avval sovrin turini tugma bilan tanlang.", reply_markup=prize_kb())
    await state.update_data(prize=compose_prize(d["ptype"], msg.text or "")[:400])
    await state.set_state(Flow.ct_winners)
    await msg.answer("4/5 · Nechta g'olib bo'ladi? (son yozing)", reply_markup=CANCEL)


@router.message(Flow.ct_winners, not_cmd)
async def ct_winners(msg: Message, state: FSMContext):
    t = (msg.text or "").strip()
    if not t.isdigit() or not 1 <= int(t) <= 50:
        return await msg.answer("1 dan 50 gacha son yozing.", reply_markup=CANCEL)
    await state.update_data(winners=int(t))
    await state.set_state(Flow.ct_hours)
    await msg.answer("5/5 · Necha soatdan keyin tugasin? (masalan: <code>24</code> yoki <code>72</code>)", reply_markup=CANCEL)


@router.message(Flow.ct_hours, not_cmd)
async def ct_hours(msg: Message, state: FSMContext):
    try:
        h = float((msg.text or "").replace(",", "."))
        assert 0.05 <= h <= 24 * 90
    except Exception:
        return await msg.answer("Soatni son bilan yozing (masalan 24).", reply_markup=CANCEL)
    d = await state.get_data()
    await state.clear()
    cid = db.create_contest(d["title"], d["desc"], d["prize"], d["winners"], h)
    await go(msg, v_contest(cid, "✅ <b>Konkurs yaratildi!</b> Kanalga joylash uchun «📢» tugmasini bosing.\n\n"))


# =====================  MAXSUS TUGMALAR  =====================
@router.callback_query(F.data.startswith("a:cu:"))
async def cb_custom(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if p[2] == "new":
        await state.set_state(Flow.cu_label)
        await edit(call, "🧩 <b>Yangi tugma</b>\n\nTugma nomini yozing (emoji bilan, masalan: <code>📖 Qo'llanma</code>):", CANCEL)
        return await call.answer()
    if p[2] == "skip":
        d = await state.get_data()
        if d.get("label") and d.get("payload"):
            db.add_custom(d["label"], "text", d["payload"], "")
        await state.clear()
        await go(call, v_custom())
        return await call.answer("✅ Tugma qo'shildi")
    if p[2] == "k":
        await state.update_data(kind=p[3])
        await state.set_state(Flow.cu_payload)
        ask = ("🔗 Havolani yuboring (<code>https://...</code>):" if p[3] == "url"
               else "💬 Tugma bosilganda chiqadigan matnni yozing (HTML mumkin):")
        await edit(call, ask, CANCEL)
        return await call.answer()
    cid = int(p[3])
    db.toggle_custom(cid) if p[2] == "t" else db.delete_custom(cid)
    await go(call, v_custom())
    await call.answer()


@router.message(Flow.cu_label, not_cmd)
async def cu_label(msg: Message, state: FSMContext):
    await state.update_data(label=(msg.text or "").strip()[:40])
    await state.set_state(Flow.cu_kind)
    await msg.answer("Tugma turini tanlang:", reply_markup=kb(
        [("🔗 Havola", "a:cu:k:url"), ("💬 Matn / rasm", "a:cu:k:text")], [("❌ Bekor qilish", "a:x")]))


@router.message(Flow.cu_payload, not_cmd)
async def cu_payload(msg: Message, state: FSMContext):
    d = await state.get_data()
    if d.get("kind") == "url":
        t = (msg.text or "").strip()
        if not t.startswith(("http://", "https://")):
            return await msg.answer("Havola <code>https://</code> bilan boshlanishi kerak.", reply_markup=CANCEL)
        db.add_custom(d["label"], "url", t)
        await state.clear()
        await msg.answer("✅ Tugma qo'shildi.")
        return await go(msg, v_custom())
    await state.update_data(payload=msg.html_text or "")
    await state.set_state(Flow.cu_photo)
    await msg.answer("🖼 Xohlasangiz rasm yuboring, kerak bo'lmasa pastdagi tugmani bosing.",
                     reply_markup=kb([("⏭ Rasmsiz davom etish", "a:cu:skip")], [("❌ Bekor qilish", "a:x")]))


@router.message(Flow.cu_photo)
async def cu_photo(msg: Message, state: FSMContext):
    pid = ""
    if msg.photo:
        pid = msg.photo[-1].file_id
    elif (msg.text or "").strip() != "/skip":
        return await msg.answer("Rasm yuboring yoki <code>/skip</code> yozing.", reply_markup=CANCEL)
    d = await state.get_data()
    db.add_custom(d["label"], "text", d["payload"], pid)
    await state.clear()
    await msg.answer("✅ Tugma qo'shildi.")
    await go(msg, v_custom())


# =====================  KATEGORIYALAR  =====================
@router.callback_query(F.data.startswith("a:cg:"))
async def cb_cats(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    if p[2] == "new":
        await state.set_state(Flow.cg_name)
        await edit(call, "🗂 <b>Yangi kategoriya</b>\n\nNomini yozing. Boshiga emoji qo'ysangiz, ikonka bo'ladi:\n<code>🎯 Shooter</code>", CANCEL)
        return await call.answer()
    cid = int(p[3])
    db.toggle_category(cid) if p[2] == "t" else db.delete_category(cid)
    await go(call, v_cats())
    await call.answer()


@router.message(Flow.cg_name, not_cmd)
async def cg_name(msg: Message, state: FSMContext):
    t = (msg.text or "").strip()
    parts = t.split(maxsplit=1)
    icon, name = ("🎮", t)
    if len(parts) == 2 and not any(ch.isalnum() for ch in parts[0]):
        icon, name = parts
    if not name or len(name) > 30:
        return await msg.answer("Nom 1–30 belgi bo'lsin.", reply_markup=CANCEL)
    if db.add_category(name, icon) is None:
        return await msg.answer("Bunday kategoriya allaqachon bor.", reply_markup=CANCEL)
    await state.clear()
    await msg.answer("✅ Kategoriya qo'shildi.")
    await go(msg, v_cats())


# =====================  O'YINLAR  =====================
@router.callback_query(F.data.startswith("a:gv:"))
async def cb_game(call: CallbackQuery):
    await go(call, v_game(int(call.data.split(":")[2])))
    await call.answer()


@router.callback_query(F.data.startswith("a:gr:"))
async def cb_game_review(call: CallbackQuery):
    await call.answer()
    await send_review(call.message.chat.id, int(call.data.split(":")[2]))


@router.callback_query(F.data.startswith("a:gd:"))
async def cb_game_delete(call: CallbackQuery):
    db.delete_game(int(call.data.split(":")[2]))
    await go(call, v_games())
    await call.answer("🗑 O'chirildi")


# =====================  XABAR YUBORISH  =====================
@router.callback_query(F.data == "a:bc")
async def cb_bc(call: CallbackQuery, state: FSMContext):
    await state.set_state(Flow.bc)
    await edit(call, f"📣 <b>Xabar yuborish</b>\n\nBarcha <b>{len(db.all_user_ids())}</b> foydalanuvchiga yuboriladigan xabarni yuboring "
                     "(matn, rasm, video — istalgani).", CANCEL)
    await call.answer()


@router.message(Flow.bc, not_cmd)
async def bc_msg(msg: Message, state: FSMContext):
    await state.update_data(mid=msg.message_id, cid=msg.chat.id)
    await msg.answer(f"👆 Shu xabar <b>{len(db.all_user_ids())}</b> ta foydalanuvchiga yuboriladi. Tasdiqlaysizmi?",
                     reply_markup=kb([("🚀 Yuborish", "a:bc:go"), ("❌ Bekor", "a:x")]), reply_to_message_id=msg.message_id)


async def broadcast(admin_id, cid, mid):
    ok = fail = 0
    for uid in db.all_user_ids():
        try:
            await bot.copy_message(uid, cid, mid)
            ok += 1
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
            try:
                await bot.copy_message(uid, cid, mid)
                ok += 1
            except Exception:
                fail += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await bot.send_message(admin_id, f"📣 <b>Yuborish tugadi</b>\n✅ Yetkazildi: <b>{ok}</b>\n❌ Yetmadi: <b>{fail}</b>")


@router.callback_query(F.data == "a:bc:go")
async def bc_go(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    await state.clear()
    if not d.get("mid"):
        return await call.answer("Xabar topilmadi", show_alert=True)
    await edit(call, "🚀 Yuborish boshlandi... Tugagach xabar beraman.")
    asyncio.create_task(notify.broadcast(call.from_user.id, d["cid"], d["mid"]))
    await call.answer()


# =====================  DIZAYN  =====================
@router.callback_query(F.data.startswith("a:ds:"))
async def cb_design(call: CallbackQuery, state: FSMContext):
    act = call.data.split(":")[2]
    if act == "txt":
        await state.set_state(Flow.txt)
        await edit(call, "✏️ Yangi salomlashuv matnini yuboring.\n<code>{name}</code> — foydalanuvchi ismi. Qalin/kursiv formatlash saqlanadi.", CANCEL)
        return await call.answer()
    if act == "img":
        await state.set_state(Flow.banner)
        await edit(call, "🖼 Banner uchun rasm yuboring (/start da chiqadi).", CANCEL)
        return await call.answer()
    if act == "pv":
        await call.answer()
        return await show_home(call.message.chat.id, call.from_user.first_name or "do'st")
    if act == "rm":
        db.set_setting("welcome_photo", "")
    if act == "rst":
        db.set_setting("welcome_text", "")
    await go(call, v_design())
    await call.answer("Saqlandi ✅")


@router.message(Flow.txt, not_cmd)
async def set_welcome(msg: Message, state: FSMContext):
    if not msg.text:
        return await msg.answer("Matn yuboring.", reply_markup=CANCEL)
    db.set_setting("welcome_text", msg.html_text)
    await state.clear()
    await msg.answer("✅ Salomlashuv matni saqlandi.")
    await go(msg, v_design())


@router.message(Flow.banner)
async def set_banner(msg: Message, state: FSMContext):
    if not msg.photo:
        return await msg.answer("Rasm (photo) yuboring.", reply_markup=CANCEL)
    db.set_setting("welcome_photo", msg.photo[-1].file_id)
    await state.clear()
    await msg.answer("✅ Banner saqlandi.")
    await go(msg, v_design())


# =====================  AI SOZLAMALARI  =====================
@router.callback_query(F.data.startswith("a:ai:"))
async def cb_ai(call: CallbackQuery, state: FSMContext):
    act = call.data.split(":")[2]
    if act == "limit":
        await state.set_state(Flow.ai_limit)
        await edit(call, "🔢 Har foydalanuvchi uchun kunlik AI savollar sonini yozing (<code>0</code> = cheksiz):", CANCEL)
        return await call.answer()
    if act == "prompt":
        await state.set_state(Flow.ai_prompt)
        await edit(call, "📝 AI uchun yangi tizim ko'rsatmasini yozing (uning xarakteri, qoidalari, tili...):", CANCEL)
        return await call.answer()
    if act == "reset":
        db.set_setting("ai_prompt", "")
        await go(call, v_ai())
        return await call.answer("Standart holatga qaytdi")
    if act == "test":
        await call.answer("🧪 Sinab ko'ryapman...")
        try:
            r = await ai.ask([{"role": "user", "content": "Salom! Qisqa tanishtir."}], max_tokens=150)
            await call.message.answer(f"✅ AI ishlayapti:\n\n{esc(r)}")
        except ai.AIError as e:
            await call.message.answer(f"❌ {esc(e)}")


@router.message(Flow.ai_limit, not_cmd)
async def ai_limit(msg: Message, state: FSMContext):
    t = (msg.text or "").strip()
    if not t.isdigit():
        return await msg.answer("Butun son yozing.", reply_markup=CANCEL)
    db.set_setting("ai_daily_limit", int(t))
    await state.clear()
    await go(msg, v_ai())


@router.message(Flow.ai_prompt, not_cmd)
async def ai_prompt(msg: Message, state: FSMContext):
    if not msg.text:
        return await msg.answer("Matn yuboring.", reply_markup=CANCEL)
    db.set_setting("ai_prompt", msg.text[:3000])
    await state.clear()
    await msg.answer("✅ Ko'rsatma saqlandi.")
    await go(msg, v_ai())


# =====================  FOYDALANUVCHILAR (CSV)  =====================
@router.callback_query(F.data == "a:us:csv")
async def cb_users_csv(call: CallbackQuery):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["user_id", "username", "first_name", "joined_at", "last_seen"])
    for u in db.all_users():
        w.writerow([u["user_id"], u["username"], u["first_name"], u["joined_at"], u["last_seen"]])
    await call.answer()
    await bot.send_document(call.message.chat.id, BufferedInputFile(buf.getvalue().encode("utf-8-sig"), filename="users.csv"),
                            caption=f"👥 Jami: {len(db.all_users())} ta foydalanuvchi")
