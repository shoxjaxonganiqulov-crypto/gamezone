"""Chat ichidagi katalog: URL / Mini App kerak emas, hamma narsa tugmalarda ishlaydi (3 tilda)."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import db
from common import admin_ids, bot, edit, esc, kb, log, not_cmd, poster_src
from games import clean_desc
from i18n import L, lang_of
from states import Flow
from user import lang_for, send_game

router = Router()
PAGE = 6


def home_view(lang):
    rows = [[(L(lang, "cat_new"), "k:l:new:0"), (L(lang, "cat_pop"), "k:l:pop:0")],
            [(L(lang, "cat_fav"), "k:l:fav:0"), (L(lang, "btn_search"), "k:s")]]
    cur = []
    for c in db.category_counts():
        cur.append((f"{c['icon']} {c['name']} ({c['n']})", f"k:l:c-{c['slug']}:0"))
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    rows.append([(L(lang, "btn_home"), "m:home")])
    return L(lang, "catalog_home"), kb(*rows)


def list_view(scope, page, uid, lang):
    slug, sort, fav = None, "new", None
    title = L(lang, f"title_{scope}") if scope in ("new", "pop", "fav", "all") else L(lang, "title_all")
    if scope == "pop":
        sort = "pop"
    elif scope == "fav":
        fav = uid
    elif scope.startswith("c-"):
        slug = scope[2:]
        cat = next((c for c in db.category_counts() if c["slug"] == slug), None)
        title = f"{cat['icon']} {cat['name']}" if cat else title
    items, total = db.catalog(slug=slug, sort=sort, uid=fav, limit=PAGE, offset=page * PAGE)
    back = [(L(lang, "btn_catalog_back"), "k:home")]
    if not items:
        return f"{title}\n\n{L(lang, 'no_fav' if scope == 'fav' else 'no_games')}", kb(back)
    rows = [[(f"🎮 {g['title'][:42]}", f"k:g:{g['id']}:{scope}:{page}")] for g in items]
    pages = (total + PAGE - 1) // PAGE
    nav = []
    if page > 0:
        nav.append(("◀️", f"k:l:{scope}:{page - 1}"))
    nav.append((f"{page + 1}/{pages}", "k:noop"))
    if (page + 1) * PAGE < total:
        nav.append(("▶️", f"k:l:{scope}:{page + 1}"))
    rows += [nav, back]
    return f"<b>{title}</b> · {L(lang, 'total_n', n=total)}", kb(*rows)


def card_markup(g, uid, scope, page, lang):
    gid = g["id"]
    fav = db.is_fav(uid, gid)
    rows = [[(L(lang, "btn_download"), f"k:dl:{gid}")]]
    if db.flag("ratings"):
        mine = db.my_rating(gid, uid)
        rows.append([(f"{'★' if n <= mine else '☆'}{n}", f"k:rt:{gid}:{n}:{scope}:{page}") for n in range(1, 6)])
    last = [(L(lang, "btn_fav_del" if fav else "btn_fav_add"), f"k:fv:{gid}:{scope}:{page}")]
    if db.flag("ratings"):
        last.append((L(lang, "btn_report"), f"k:rp:{gid}:{scope}:{page}"))
    rows += [last, [(L(lang, "btn_back"), f"k:l:{scope}:{page}")]]
    return kb(*rows)


def card_text(g, lang):
    cats = " · ".join(f"{c['icon']} {esc(c['name'])}" for c in db.game_categories(g["id"]))
    desc = clean_desc(g)
    avg, n = db.rating_of(g["id"])
    rating = (L(lang, "rating_line", avg=avg, n=n) + "\n") if n and db.flag("ratings") else ""
    return (f"🎮 <b>{esc(g['title'])}</b>\n\n" + (f"{esc(desc[:500])}\n\n" if desc else "") + rating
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
    text, markup = home_view(lang_for(msg.from_user))
    await msg.answer(text, reply_markup=markup)


@router.callback_query(F.data.startswith("k:"))
async def cb_catalog(call: CallbackQuery, state: FSMContext):
    p = call.data.split(":")
    act, uid, lang = p[1], call.from_user.id, lang_for(call.from_user)
    if act == "noop":
        return await call.answer()
    if act == "home":
        await state.clear()
        await call.answer()
        return await render(call, *home_view(lang))
    if act == "l":
        await call.answer()
        return await render(call, *list_view(p[2], int(p[3]), uid, lang))
    if act == "s":
        await state.set_state(Flow.search)
        await call.answer()
        return await render(call, L(lang, "search_prompt"), kb([(L(lang, "btn_cancel"), "k:home")]))
    gid = int(p[2])
    g = db.get_game(gid)
    if not g or g["status"] != "approved":
        return await call.answer(L(lang, "game_not_found"), show_alert=True)
    if act == "g":
        db.inc_view(gid)
        g = db.get_game(gid)
        await call.answer()
        return await render(call, card_text(g, lang), card_markup(g, uid, p[3], int(p[4]), lang),
                            poster=poster_src(g.get("poster_url")) or None)
    if act == "fv":
        on = db.toggle_fav(uid, gid)
        await call.answer(L(lang, "fav_added" if on else "fav_removed"))
    elif act == "rt" and db.flag("ratings"):
        db.rate(gid, uid, int(p[3]))
        await call.answer(L(lang, "rated", n=int(p[3])))
        scope, page = p[4], int(p[5])           # k:rt:gid:n:scope:page
        g = db.get_game(gid)
        try:
            await call.message.edit_caption(caption=card_text(g, lang)[:1024], reply_markup=card_markup(g, uid, scope, page, lang))
        except Exception:
            try:
                await call.message.edit_reply_markup(reply_markup=card_markup(g, uid, scope, page, lang))
            except Exception:
                pass
        return
    elif act == "rp" and db.flag("ratings"):
        if not db.add_report(gid, uid):
            return await call.answer(L(lang, "report_dup"), show_alert=True)
        await call.answer(L(lang, "report_ok"), show_alert=True)
        for aid in admin_ids():
            try:
                await bot.send_message(aid, f"⚠️ <b>Shikoyat:</b> «{esc(g['title'])}» ishlamayapti.\nJami shikoyat: <b>{db.report_count(gid)}</b> · 👤 {uid}",
                                       reply_markup=kb([("👁 O'yin", f"a:gv:{gid}")]))
            except Exception:
                pass
        return
    elif act == "dl":
        await call.answer(L(lang, "dl_sending"))
        return await send_game(call.message.chat.id, gid, lang)
    else:
        return await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=card_markup(g, uid, p[3], int(p[4]), lang))
    except Exception:
        pass


@router.message(Flow.search, not_cmd)
async def do_search(msg: Message, state: FSMContext):
    lang = lang_for(msg.from_user)
    q = (msg.text or "").strip()[:60]
    await state.clear()
    if not q:
        return await msg.answer(L(lang, "write_name"))
    items, total = db.catalog(q=q, limit=8)
    if not items:
        return await msg.answer(L(lang, "search_none", q=esc(q)),
                                reply_markup=kb([(L(lang, "btn_search_again"), "k:s")], [(L(lang, "btn_catalog_back"), "k:home")]))
    rows = [[(f"🎮 {g['title'][:42]}", f"k:g:{g['id']}:all:0")] for g in items]
    rows.append([(L(lang, "btn_search_more"), "k:s"), (L(lang, "btn_catalog_back"), "k:home")])
    await msg.answer(L(lang, "search_results", q=esc(q), n=total), reply_markup=kb(*rows))
