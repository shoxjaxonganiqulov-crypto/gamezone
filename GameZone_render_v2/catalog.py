"""Chat ichidagi katalog: URL / Mini App kerak emas, hamma narsa tugmalarda ishlaydi."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import db
from common import bot, edit, esc, kb, log
from games import clean_desc
from states import Flow
from user import send_game

router = Router()
PAGE = 6
TITLES = {"new": "🆕 So'nggi o'yinlar", "pop": "🔥 Mashhur o'yinlar", "fav": "⭐ Sevimlilar", "all": "📚 Hamma o'yinlar"}


def home_view():
    rows = [[("🆕 So'nggilar", "k:l:new:0"), ("🔥 Mashhur", "k:l:pop:0")],
            [("⭐ Sevimlilar", "k:l:fav:0"), ("🔍 Qidirish", "k:s")]]
    cur = []
    for c in db.category_counts():
        cur.append((f"{c['icon']} {c['name']} ({c['n']})", f"k:l:c-{c['slug']}:0"))
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    rows.append([("🏠 Bosh menyu", "m:home")])
    return "📚 <b>Katalog</b>\n━━━━━━━━━━━━━━━\nBo'limni tanlang yoki o'yin nomini qidiring 👇", kb(*rows)


def list_view(scope, page, uid):
    slug, sort, fav, title = None, "new", None, TITLES.get(scope, "📚 O'yinlar")
    if scope == "pop":
        sort = "pop"
    elif scope == "fav":
        fav = uid
    elif scope.startswith("c-"):
        slug = scope[2:]
        cat = next((c for c in db.category_counts() if c["slug"] == slug), None)
        title = f"{cat['icon']} {cat['name']}" if cat else "📚 O'yinlar"
    items, total = db.catalog(slug=slug, sort=sort, uid=fav, limit=PAGE, offset=page * PAGE)
    back = [("⬅️ Katalog", "k:home")]
    if not items:
        hint = "Hali sevimli yo'q. O'yin kartasidagi ☆ ni bosing." if scope == "fav" else "Bu bo'limda hozircha o'yin yo'q."
        return f"{title}\n\n{hint}", kb(back)
    rows = [[(f"🎮 {g['title'][:42]}", f"k:g:{g['id']}:{scope}:{page}")] for g in items]
    pages = (total + PAGE - 1) // PAGE
    nav = []
    if page > 0:
        nav.append(("◀️", f"k:l:{scope}:{page - 1}"))
    nav.append((f"{page + 1}/{pages}", "k:noop"))
    if (page + 1) * PAGE < total:
        nav.append(("▶️", f"k:l:{scope}:{page + 1}"))
    rows += [nav, back]
    return f"<b>{title}</b> · {total} ta", kb(*rows)


def card_markup(g, uid, scope, page):
    fav = db.is_fav(uid, g["id"])
    return kb([("📥 Yuklab olish", f"k:dl:{g['id']}")],
              [("★ Sevimlidan olish" if fav else "☆ Sevimliga", f"k:fv:{g['id']}:{scope}:{page}"),
               ("⬅️ Orqaga", f"k:l:{scope}:{page}")])


def card_text(g):
    cats = " · ".join(f"{c['icon']} {esc(c['name'])}" for c in db.game_categories(g["id"]))
    desc = clean_desc(g)
    return (f"🎮 <b>{esc(g['title'])}</b>\n\n" + (f"{esc(desc[:500])}\n\n" if desc else "")
            + (f"🗂 {cats}\n" if cats else "") + f"👁 {g['views'] or 0}  ·  📥 {g['downloads'] or 0}")


async def render(call, text, markup, poster=None):
    m = call.message
    if poster or m.photo:
        try:
            await m.delete()
        except Exception:
            pass
        if poster:
            try:
                return await bot.send_photo(m.chat.id, poster, caption=text[:1024], reply_markup=markup)
            except Exception:
                log.warning("Poster yuborilmadi: %s", poster)
        return await bot.send_message(m.chat.id, text, reply_markup=markup)
    await edit(call, text, markup)


@router.message(Command("katalog"))
async def cmd_catalog(msg: Message, state: FSMContext):
    await state.clear()
    text, markup = home_view()
    await msg.answer(text, reply_markup=markup)


@router.callback_query(F.data.startswith("k:"))
async def cb_catalog(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    act, uid = p[1], call.from_user.id
    if act == "noop":
        return await call.answer()
    if act == "home":
        await state.clear()
        await call.answer()
        return await render(call, *home_view())
    if act == "l":
        await call.answer()
        return await render(call, *list_view(p[2], int(p[3]), uid))
    if act == "s":
        await state.set_state(Flow.search)
        await call.answer()
        return await render(call, "🔍 <b>Qidirish</b>\n\nO'yin nomini yozing:", kb([("❌ Bekor", "k:home")]))
    gid = int(p[2])
    g = db.get_game(gid)
    if not g or g["status"] != "approved":
        return await call.answer("O'yin topilmadi", show_alert=True)
    if act == "g":
        db.inc_view(gid)
        g = db.get_game(gid)
        await call.answer()
        return await render(call, card_text(g), card_markup(g, uid, p[3], int(p[4])), poster=g.get("poster_url") or None)
    if act == "fv":
        on = db.toggle_fav(uid, gid)
        await call.answer("⭐ Sevimlilarga qo'shildi" if on else "Sevimlilardan olindi")
        try:
            await call.message.edit_reply_markup(reply_markup=card_markup(g, uid, p[3], int(p[4])))
        except Exception:
            pass
        return
    if act == "dl":
        await call.answer("📥 Yuborilmoqda...")
        return await send_game(call.message.chat.id, gid)


def not_cmd(m: Message):
    return not (m.text or "").startswith("/")


@router.message(Flow.search, not_cmd)
async def do_search(msg: Message, state: FSMContext):
    q = (msg.text or "").strip()[:60]
    await state.clear()
    if not q:
        return await msg.answer("Nom yozing.")
    items, total = db.catalog(q=q, limit=8)
    if not items:
        return await msg.answer(f"😕 «{esc(q)}» bo'yicha hech narsa topilmadi.", reply_markup=kb([("🔍 Qayta qidirish", "k:s")], [("⬅️ Katalog", "k:home")]))
    rows = [[(f"🎮 {g['title'][:42]}", f"k:g:{g['id']}:all:0")] for g in items]
    rows.append([("🔍 Yana qidirish", "k:s"), ("⬅️ Katalog", "k:home")])
    await msg.answer(f"🔍 «{esc(q)}» — {total} ta natija:", reply_markup=kb(*rows))
