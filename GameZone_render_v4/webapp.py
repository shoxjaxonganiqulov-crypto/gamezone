"""Telegram Mini App serveri (aiohttp): katalog, sevimlilar, konkurslar, AI.
Telegram initData imzosi tekshiriladi. Hech qanday xato foydalanuvchiga ichki ma'lumot ko'rsatmaydi."""
import hashlib
import hmac
import io
import json
import logging
import time
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

import ai
import config
import contests as cts
import db
from common import bot, info, is_admin, missing_subs, notify_admins
from i18n import L, T

log = logging.getLogger("gamezone.webapp")
HERE = Path(__file__).resolve().parent
STATIC = HERE / "static" if (HERE / "static").is_dir() else HERE   # index.html, app.js, style.css


class ApiError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status, self.detail = status, detail


def j(data, status=200):
    return web.json_response(data, status=status)


# ---------- Telegram initData tekshiruvi ----------
def parse_user(init_data):
    if config.DEV_MODE and init_data == "dev":
        return {"id": 1, "first_name": "Dev", "username": "dev"}
    if not init_data or not config.BOT_TOKEN:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        got = pairs.pop("hash", None)
        if not got:
            return None
        check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", config.BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        auth_date = int(pairs.get("auth_date", "0"))
        if not hmac.compare_digest(calc, got) or time.time() - auth_date > 86400 or auth_date > time.time() + 60:
            return None
        user = json.loads(pairs["user"])
        user["id"] = int(user["id"])
        return user
    except Exception:
        return None


@web.middleware
async def middleware(request, handler):
    try:
        if request.path.startswith("/api/"):
            raw = request.headers.get("X-Init-Data") or request.headers.get("X-Telegram-Init-Data") or ""
            u = parse_user(raw)
            request["user"] = u
            if u:
                db.upsert_user(u["id"], u.get("username", ""), u.get("first_name", ""))
                if db.is_banned(u["id"]) and not is_admin(u["id"]):
                    raise ApiError(403, "Siz bloklangansiz")
        return await handler(request)
    except ApiError as e:
        return j({"detail": e.detail}, e.status)
    except web.HTTPException:
        raise
    except Exception:
        log.exception("API xatosi: %s", request.path)
        return j({"detail": "Server xatosi. Qayta urinib ko'ring."}, 500)


def need_user(request):
    u = request.get("user")
    if not u:
        raise ApiError(401, "Telegram ichida oching")
    return u


def uid_of(request):
    u = request.get("user")
    return u["id"] if u else None


def to_int(value, default, lo, hi):
    try:
        return min(max(int(value), lo), hi)
    except (TypeError, ValueError):
        return default


def poster_public(g):
    """Telegram'ga yuklangan poster (tg:file_id) bizning /poster/ manzilimiz orqali beriladi (token oshkor bo'lmaydi)."""
    u = g.get("poster_url") or ""
    return f"/poster/{g['id']}" if u.startswith("tg:") else u


_POSTERS = {}


async def poster(request):
    g = db.get_game(to_int(request.match_info["gid"], 0, 0, 10 ** 9))
    url = (g or {}).get("poster_url") or ""
    if not url.startswith("tg:"):
        raise web.HTTPNotFound()
    fid = url[3:]
    data = _POSTERS.get(fid)
    if data is None:
        try:
            f = await bot.get_file(fid)
            buf = io.BytesIO()
            await bot.download_file(f.file_path, destination=buf)
            data = buf.getvalue()
        except Exception:
            log.warning("Poster yuklanmadi: %s", fid[:12])
            raise web.HTTPNotFound()
        if len(_POSTERS) >= 60:
            _POSTERS.pop(next(iter(_POSTERS)))
        _POSTERS[fid] = data
    return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


def card(g, uid):
    cats = [{"name": c["name"], "slug": c["slug"], "icon": c["icon"]}
            for c in db.game_categories(g["id"]) if c.get("active", 1)]
    return {
        "id": g["id"], "title": g["title"], "description": (g.get("description") or "")[:1500],
        "filename": g.get("filename") or "", "mime_type": g.get("mime_type") or "",
        "created_at": g.get("created_at") or "", "poster_url": poster_public(g),
        "downloads": g.get("downloads") or 0, "views": g.get("views") or 0,
        "categories": cats, "is_fav": bool(uid and db.is_fav(uid, g["id"])),
        "rating": db.rating_of(g["id"])[0], "rating_count": db.rating_of(g["id"])[1],
        "my_rating": db.my_rating(g["id"], uid) if uid else 0,
    }


# ---------- sahifa va yordamchi ----------
async def index(_request):
    return web.FileResponse(STATIC / "index.html")


async def assets(request):
    name = request.match_info["name"]
    if name not in {"app.js", "style.css"}:
        raise web.HTTPNotFound()
    return web.FileResponse(STATIC / name)


async def health(_request):
    return j({"ok": True, "service": "GameZone"})


async def get_config(_request):
    return j({"bot": info.get("username") or config.BOT_USERNAME,
              "features": {"contests": db.flag("contests"), "ai": db.flag("ai") and config.AI_ENABLED, "ratings": db.flag("ratings")}})


async def me(request):
    u = request.get("user")
    if not u:
        return j({"user": None, "locked": False, "missing": []})
    missing = await missing_subs(u["id"])
    return j({"user": {"id": u["id"], "name": u.get("first_name", ""), "photo": u.get("photo_url", "")},
              "locked": bool(missing), "missing": [{"title": m["title"], "link": m["link"]} for m in missing]})


async def categories(_request):
    return j([{"name": c["name"], "slug": c["slug"], "icon": c["icon"], "image_url": c.get("image_url") or ""}
              for c in db.list_categories(active_only=True)])


# ---------- o'yinlar ----------
async def games(request):
    q = request.query
    uid = uid_of(request)
    fav = q.get("fav") == "1"
    if fav and not uid:
        return j([])
    items, _ = db.catalog(slug=(q.get("category") or "")[:50] or None,
                          sort="pop" if q.get("sort") == "popular" else "new",
                          uid=uid if fav else None, q=(q.get("q") or "").strip()[:60] or None,
                          limit=to_int(q.get("limit"), 60, 1, 100), offset=to_int(q.get("offset"), 0, 0, 100000))
    return j([card(g, uid) for g in items])


async def game(request):
    g = db.get_game(to_int(request.match_info["gid"], 0, 0, 10 ** 9))
    if not g or g["status"] != "approved":
        raise ApiError(404, "O'yin topilmadi")
    db.inc_view(g["id"])
    g["views"] = (g.get("views") or 0) + 1
    return j(card(g, uid_of(request)))


async def favorite(request):
    u = need_user(request)
    g = db.get_game(to_int(request.match_info["gid"], 0, 0, 10 ** 9))
    if not g or g["status"] != "approved":
        raise ApiError(404, "O'yin topilmadi")
    return j({"fav": db.toggle_fav(u["id"], g["id"])})


# ---------- reyting va shikoyat ----------
async def rate_game(request):
    u = need_user(request)
    if not db.flag("ratings"):
        raise ApiError(403, "Reyting o'chirilgan")
    g = db.get_game(to_int(request.match_info["gid"], 0, 0, 10 ** 9))
    if not g or g["status"] != "approved":
        raise ApiError(404, "O'yin topilmadi")
    try:
        stars = to_int((await request.json()).get("stars"), 0, 0, 5)
    except Exception:
        stars = 0
    if stars < 1:
        raise ApiError(400, "Noto'g'ri baho")
    db.rate(g["id"], u["id"], stars)
    avg, n = db.rating_of(g["id"])
    return j({"rating": avg, "rating_count": n, "my_rating": stars})


async def report_game(request):
    u = need_user(request)
    if not db.flag("ratings"):
        raise ApiError(403, "Shikoyat o'chirilgan")
    g = db.get_game(to_int(request.match_info["gid"], 0, 0, 10 ** 9))
    if not g or g["status"] != "approved":
        raise ApiError(404, "O'yin topilmadi")
    new = db.add_report(g["id"], u["id"])
    if new:
        await notify_admins(f"⚠️ <b>Shikoyat (Mini App):</b> «{g['title'][:60]}» ishlamayapti. Jami: {db.report_count(g['id'])}",
                            key=f"report:{g['id']}", every=300)
    return j({"ok": True, "dup": not new})


# ---------- konkurslar ----------
def lang_req(request):
    code = (request.headers.get("X-Lang") or "uz")[:2]
    return code if code in T else "uz"


async def contests(request):
    if not db.flag("contests"):
        return j([])
    uid = uid_of(request)
    out = []
    for c in db.list_contests(active_only=True):
        status, haves = await cts.evaluate(c, uid) if uid else ({}, {})
        conds = [{"id": cd["id"], "kind": cd["kind"], "title": cd["title"], "link": cd["link"], "text": cd["text"],
                  "value": cd["value"], "ok": status.get(cd["id"]) if uid else None, "have": haves.get(cd["id"], 0)}
                 for cd in db.list_conditions(c["id"])]
        out.append({"id": c["id"], "title": c["title"], "description": c["description"], "prize": c["prize"],
                    "winners": c["winners"], "ends_at": db.iso(c["ends_at"]), "entries": db.entries_count(c["id"]),
                    "joined": bool(uid and db.is_joined(c["id"], uid)), "conditions": conds, "ref_bonus": c.get("ref_bonus") or 0})
    return j(out)


async def join_contest(request):
    u = need_user(request)
    lang = lang_req(request)
    if not db.flag("contests"):
        raise ApiError(403, L(lang, "c_off_alert"))
    if await missing_subs(u["id"]):
        raise ApiError(403, L(lang, "sub_alert"))
    res = await cts.try_join(to_int(request.match_info["cid"], 0, 0, 10 ** 9), u["id"])
    if not res["ok"]:
        if res["reason"] == "ended":
            raise ApiError(400, L(lang, "c_ended"))
        import re as _re
        raise ApiError(403, _re.sub(r"<[^>]+>", "", cts.missing_text(res, lang)))
    return j({"joined": True, "new": res["new"], "entries": res["entries"]})


# ---------- AI ----------
async def ai_chat(request):
    u = need_user(request)
    if not (db.flag("ai") and config.AI_ENABLED):
        raise ApiError(403, "AI yordamchi o'chirilgan")
    try:
        body = await request.json()
        msgs = [{"role": m["role"], "content": str(m["content"])[:1500]} for m in body["messages"][-8:]]
    except Exception:
        raise ApiError(400, "Noto'g'ri so'rov")
    if await missing_subs(u["id"]):
        raise ApiError(403, "Avval kanallarga obuna bo'ling")
    staff = is_admin(u["id"])
    if not db.ai_quota(u["id"], unlimited=staff)[0]:
        raise ApiError(429, "Bugungi AI limitingiz tugadi")
    norm = ai.normalize(msgs)
    if not norm:
        raise ApiError(400, "Savol yozing")
    try:
        text = await ai.ask(norm)
    except ai.AIError as e:
        if e.soft:   # AI band: foydalanuvchi xato ko'rmaydi, katalogdan tavsiya oladi
            return j({"reply": ai.local_reply(norm[-1]["content"]), "fallback": True})
        raise ApiError(502, str(e))
    db.ai_inc(u["id"])
    return j({"reply": text})


def create_app():
    app = web.Application(middlewares=[middleware], client_max_size=1024 * 1024)
    r = app.router
    r.add_get("/", index)
    r.add_get("/health", health)
    r.add_get("/{name:app.js|style.css}", assets)
    r.add_get(r"/poster/{gid:\d+}", poster)
    r.add_get("/api/config", get_config)
    r.add_get("/api/me", me)
    r.add_get("/api/categories", categories)
    r.add_get("/api/games", games)
    r.add_get(r"/api/games/{gid:\d+}", game)
    r.add_post(r"/api/games/{gid:\d+}/favorite", favorite)
    r.add_post(r"/api/games/{gid:\d+}/rate", rate_game)
    r.add_post(r"/api/games/{gid:\d+}/report", report_game)
    r.add_get("/api/contests", contests)
    r.add_post(r"/api/contests/{cid:\d+}/join", join_contest)
    r.add_post("/api/ai", ai_chat)
    return app


async def start(host=None, port=None):
    runner = web.AppRunner(create_app(), access_log=log)
    await runner.setup()
    site = web.TCPSite(runner, host or config.HOST, port or config.PORT)
    await site.start()
    log.info("Mini App server: %s:%s", host or config.HOST, port or config.PORT)
    return runner
