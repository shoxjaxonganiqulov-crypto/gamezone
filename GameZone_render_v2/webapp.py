"""Telegram Mini App serveri (aiohttp): katalog, sevimlilar, konkurslar, AI.
Telegram initData imzosi tekshiriladi. Hech qanday xato foydalanuvchiga ichki ma'lumot ko'rsatmaydi."""
import hashlib
import hmac
import json
import logging
import time
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

import ai
import config
import db
from common import info, missing_subs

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


def card(g, uid):
    cats = [{"name": c["name"], "slug": c["slug"], "icon": c["icon"]}
            for c in db.game_categories(g["id"]) if c.get("active", 1)]
    return {
        "id": g["id"], "title": g["title"], "description": (g.get("description") or "")[:1500],
        "filename": g.get("filename") or "", "mime_type": g.get("mime_type") or "",
        "created_at": g.get("created_at") or "", "poster_url": g.get("poster_url") or "",
        "downloads": g.get("downloads") or 0, "views": g.get("views") or 0,
        "categories": cats, "is_fav": bool(uid and db.is_fav(uid, g["id"])),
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
              "features": {"contests": db.flag("contests"), "ai": db.flag("ai") and config.AI_ENABLED}})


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


# ---------- konkurslar ----------
async def contests(request):
    if not db.flag("contests"):
        return j([])
    uid = uid_of(request)
    return j([{"id": c["id"], "title": c["title"], "description": c["description"], "prize": c["prize"],
               "winners": c["winners"], "ends_at": db.iso(c["ends_at"]), "entries": db.entries_count(c["id"]),
               "joined": bool(uid and db.is_joined(c["id"], uid))} for c in db.list_contests(active_only=True)])


async def join_contest(request):
    u = need_user(request)
    if not db.flag("contests"):
        raise ApiError(403, "Konkurslar vaqtincha o'chirilgan")
    c = db.get_contest(to_int(request.match_info["cid"], 0, 0, 10 ** 9))
    if not c or c["status"] != "active" or c["ends_at"] <= db.now():
        raise ApiError(400, "Konkurs yakunlangan")
    if await missing_subs(u["id"]):
        raise ApiError(403, "Avval kanallarga obuna bo'ling")
    new = db.join_contest(c["id"], u["id"])
    return j({"joined": True, "new": new, "entries": db.entries_count(c["id"])})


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
    staff = u["id"] == config.OWNER_ID or u["id"] in db.list_admins()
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
    r.add_get("/api/config", get_config)
    r.add_get("/api/me", me)
    r.add_get("/api/categories", categories)
    r.add_get("/api/games", games)
    r.add_get(r"/api/games/{gid:\d+}", game)
    r.add_post(r"/api/games/{gid:\d+}/favorite", favorite)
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
