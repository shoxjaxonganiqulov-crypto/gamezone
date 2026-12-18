import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import config

FMT = "%Y-%m-%d %H:%M:%S"


# ---------- vaqt ----------
def now():
    return datetime.now(timezone.utc).strftime(FMT)


def in_hours(h):
    return (datetime.now(timezone.utc) + timedelta(hours=h)).strftime(FMT)


def local(ts):
    try:
        return (datetime.strptime(ts, FMT) + timedelta(hours=config.TZ_OFFSET)).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return ts or "-"


def iso(ts):
    return ts.replace(" ", "T") + "Z" if ts else ""


# ---------- past daraja ----------
@contextmanager
def db():
    c = sqlite3.connect(config.DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def rows(sql, args=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def row(sql, args=()):
    r = rows(sql, args)
    return r[0] if r else None


def run(sql, args=()):
    with db() as c:
        return c.execute(sql, args).lastrowid


def run_count(sql, args=()):
    with db() as c:
        return c.execute(sql, args).rowcount


SCHEMA = """
CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS users(
  user_id INTEGER PRIMARY KEY, username TEXT DEFAULT '', first_name TEXT DEFAULT '',
  joined_at TEXT DEFAULT CURRENT_TIMESTAMP, last_seen TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS games(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, description TEXT, file_id TEXT, filename TEXT,
  mime_type TEXT, source_chat_id INTEGER, source_message_id INTEGER,
  status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
  slug TEXT NOT NULL UNIQUE, image_url TEXT DEFAULT '', sort_order INTEGER DEFAULT 0,
  active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS game_categories(
  game_id INTEGER, category_id INTEGER, PRIMARY KEY(game_id, category_id)
);
CREATE TABLE IF NOT EXISTS favorites(
  user_id INTEGER, game_id INTEGER, PRIMARY KEY(user_id, game_id)
);
CREATE TABLE IF NOT EXISTS sub_channels(
  id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER UNIQUE,
  title TEXT, link TEXT, active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS contests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT DEFAULT '',
  prize TEXT DEFAULT '', winners INTEGER DEFAULT 1, ends_at TEXT,
  status TEXT DEFAULT 'active', channel_message_id INTEGER, winner_ids TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS contest_entries(
  contest_id INTEGER, user_id INTEGER, joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(contest_id, user_id)
);
CREATE TABLE IF NOT EXISTS custom_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, kind TEXT NOT NULL,
  payload TEXT NOT NULL, photo_id TEXT DEFAULT '', active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS ai_usage(
  user_id INTEGER, day TEXT, count INTEGER DEFAULT 0, PRIMARY KEY(user_id, day)
);
"""

SCHEMA2 = """
CREATE TABLE IF NOT EXISTS requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, status TEXT DEFAULT 'new',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS ratings(game_id INTEGER, user_id INTEGER, stars INTEGER, PRIMARY KEY(game_id,user_id));
CREATE TABLE IF NOT EXISTS reports(
  id INTEGER PRIMARY KEY AUTOINCREMENT, game_id INTEGER, user_id INTEGER, day TEXT, status TEXT DEFAULT 'new',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(game_id,user_id,day));
CREATE TABLE IF NOT EXISTS scheduled(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, src_chat INTEGER DEFAULT 0, src_msg INTEGER DEFAULT 0,
  target TEXT DEFAULT '', run_at TEXT, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS contest_conditions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, contest_id INTEGER, kind TEXT, chat_id INTEGER DEFAULT 0,
  title TEXT DEFAULT '', link TEXT DEFAULT '', value INTEGER DEFAULT 0, text TEXT DEFAULT '');
"""

DEFAULT_WELCOME = (
    "🎮 <b>GAMEZONE</b>\n━━━━━━━━━━━━━━━\n"
    "Salom, <b>{name}</b>! 👋\n\n"
    "🔥 Eng yangi o'yinlar\n🏆 Qiziqarli konkurslar\n🤖 AI o'yin maslahatchisi\n\n"
    "Quyidagi tugmalardan birini tanlang 👇"
)

DEFAULTS = {
    "forced_sub": "1", "contests": "1", "ai": "1", "custom_items": "1",
    "auto_poster": "1", "miniapp": "1", "publish_file": "0",
    "requests": "1", "referral": "1", "notify_new": "1", "ratings": "1",
    "ai_daily_limit": "30", "ai_prompt": "", "welcome_text": "", "welcome_photo": "",
}

FEATURES = [
    ("forced_sub", "🔒 Majburiy obuna"),
    ("contests", "🏆 Konkurslar"),
    ("ai", "🤖 AI yordamchi"),
    ("custom_items", "🧩 Maxsus tugmalar"),
    ("auto_poster", "🖼 Avto-poster qidirish"),
    ("miniapp", "📱 Mini App tugmasi"),
    ("publish_file", "📤 Faylni kanalga ham joylash"),
    ("requests", "📝 O'yin so'rash"),
    ("referral", "👥 Referal (do'st taklifi)"),
    ("notify_new", "🔔 Yangi o'yin xabari"),
    ("ratings", "⭐ Reyting va shikoyat"),
]


def _cols(c, t):
    return {r[1] for r in c.execute(f"PRAGMA table_info({t})")}


def _add(c, t, col, ddl):
    if col not in _cols(c, t):
        c.execute(f"ALTER TABLE {t} ADD COLUMN {col} {ddl}")


def init_db():
    with db() as c:
        c.executescript(SCHEMA)
        _add(c, "games", "poster_url", "TEXT DEFAULT ''")
        _add(c, "games", "downloads", "INTEGER DEFAULT 0")
        _add(c, "games", "views", "INTEGER DEFAULT 0")
        _add(c, "categories", "icon", "TEXT DEFAULT '🎮'")
        c.executescript(SCHEMA2)
        _add(c, "users", "lang", "TEXT DEFAULT ''")
        _add(c, "users", "notify", "INTEGER DEFAULT 1")
        _add(c, "users", "banned", "INTEGER DEFAULT 0")
        _add(c, "users", "ref_by", "INTEGER DEFAULT 0")
        _add(c, "contests", "ref_bonus", "INTEGER DEFAULT 0")
        _add(c, "contests", "photo_id", "TEXT DEFAULT ''")
        c.execute("INSERT OR IGNORE INTO categories(name,slug,icon,sort_order) VALUES"
                  "('Android','android','🤖',1),('iOS','ios','🍎',2),('PC','pc','💻',3),('Mods','mods','🧩',4)")
        # eski bazada ikonkasiz qolgan standart kategoriyalar
        for slug, icon in (("android", "🤖"), ("ios", "🍎"), ("pc", "💻"), ("mods", "🧩")):
            c.execute("UPDATE categories SET icon=? WHERE slug=? AND icon='🎮'", (icon, slug))


# ---------- sozlamalar ----------
def get_setting(key):
    r = row("SELECT value FROM settings WHERE key=?", (key,))
    if r is not None and r["value"] is not None:
        return r["value"]
    return DEFAULTS.get(key, "")


def set_setting(key, value):
    run("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)))


def flag(key):
    return get_setting(key) == "1"


def toggle(key):
    set_setting(key, "0" if flag(key) else "1")
    return flag(key)


# ---------- adminlar / foydalanuvchilar ----------
def add_admin(uid):
    run("INSERT OR IGNORE INTO admins(user_id) VALUES(?)", (uid,))


def remove_admin(uid):
    run("DELETE FROM admins WHERE user_id=?", (uid,))


def list_admins():
    return [r["user_id"] for r in rows("SELECT user_id FROM admins")]


def upsert_user(uid, username="", first_name=""):
    run("""INSERT INTO users(user_id,username,first_name,last_seen) VALUES(?,?,?,?)
           ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,
           first_name=excluded.first_name, last_seen=excluded.last_seen""",
        (uid, username or "", first_name or "", now()))


def get_user(uid):
    return row("SELECT * FROM users WHERE user_id=?", (uid,))


def all_user_ids():
    return [r["user_id"] for r in rows("SELECT user_id FROM users WHERE COALESCE(banned,0)=0")]


# ---------- o'yinlar ----------
def add_pending(title, description, file_id, filename, mime, chat_id, message_id):
    return run("""INSERT INTO games(title,description,file_id,filename,mime_type,source_chat_id,source_message_id)
                  VALUES(?,?,?,?,?,?,?)""", (title, description, file_id, filename, mime, chat_id, message_id))


def get_game(gid):
    return row("SELECT * FROM games WHERE id=?", (gid,))


def set_status(gid, status):
    run("UPDATE games SET status=? WHERE id=?", (status, gid))


def set_poster(gid, url):
    run("UPDATE games SET poster_url=? WHERE id=?", (url or "", gid))


def set_description(gid, text):
    run("UPDATE games SET description=? WHERE id=?", (text, gid))


def delete_game(gid):
    run("DELETE FROM game_categories WHERE game_id=?", (gid,))
    run("DELETE FROM favorites WHERE game_id=?", (gid,))
    run("DELETE FROM games WHERE id=?", (gid,))


def list_games(limit=10, status=None):
    if status:
        return rows("SELECT * FROM games WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit))
    return rows("SELECT * FROM games ORDER BY id DESC LIMIT ?", (limit,))


def inc_download(gid):
    run("UPDATE games SET downloads=COALESCE(downloads,0)+1 WHERE id=?", (gid,))


def inc_view(gid):
    run("UPDATE games SET views=COALESCE(views,0)+1 WHERE id=?", (gid,))


def recent_titles(n=15):
    return [r["title"] for r in rows("SELECT title FROM games WHERE status='approved' ORDER BY id DESC LIMIT ?", (n,))]


# ---------- kategoriyalar ----------
def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "cat"


def list_categories(active_only=False):
    sql = "SELECT * FROM categories" + (" WHERE active=1" if active_only else "") + " ORDER BY sort_order,id"
    return rows(sql)


def add_category(name, icon="🎮"):
    if row("SELECT 1 FROM categories WHERE lower(name)=lower(?)", (name,)):
        return None
    base = slugify(name)
    slug, n = base, 2
    while row("SELECT 1 FROM categories WHERE slug=?", (slug,)):
        slug, n = f"{base}-{n}", n + 1
    return run("INSERT INTO categories(name,slug,icon,sort_order) VALUES(?,?,?,"
               "(SELECT COALESCE(MAX(sort_order),0)+1 FROM categories))", (name, slug, icon))


def toggle_category(cid):
    run("UPDATE categories SET active=1-active WHERE id=?", (cid,))


def delete_category(cid):
    run("DELETE FROM game_categories WHERE category_id=?", (cid,))
    run("DELETE FROM categories WHERE id=?", (cid,))


def game_categories(gid):
    return rows("""SELECT c.* FROM categories c JOIN game_categories gc ON gc.category_id=c.id
                   WHERE gc.game_id=? ORDER BY c.sort_order,c.id""", (gid,))


def toggle_game_category(gid, cid):
    if row("SELECT 1 FROM game_categories WHERE game_id=? AND category_id=?", (gid, cid)):
        run("DELETE FROM game_categories WHERE game_id=? AND category_id=?", (gid, cid))
    else:
        run("INSERT OR IGNORE INTO game_categories(game_id,category_id) VALUES(?,?)", (gid, cid))


def auto_categories(filename, mime, title):
    """Fayl turiga qarab kategoriyani taxmin qiladi."""
    name = f"{filename or ''} {title or ''}".lower()
    slugs = []
    if name.strip().endswith(".apk") or ".apk" in name or "android" in (mime or "").lower() or "vnd.android" in (mime or ""):
        slugs.append("android")
    if ".ipa" in name:
        slugs.append("ios")
    if any(x in name for x in (".exe", ".msi", ".iso", ".rar", ".7z")):
        slugs.append("pc")
    if re.search(r"\bmod(ded|s)?\b", name):
        slugs.append("mods")
    return slugs


def set_auto_categories(gid, g):
    if db_has_cats(gid):
        return
    for slug in auto_categories(g.get("filename"), g.get("mime_type"), g.get("title")):
        c = row("SELECT id FROM categories WHERE slug=? AND active=1", (slug,))
        if c:
            run("INSERT OR IGNORE INTO game_categories(game_id,category_id) VALUES(?,?)", (gid, c["id"]))


def db_has_cats(gid):
    return bool(row("SELECT 1 FROM game_categories WHERE game_id=?", (gid,)))


# ---------- majburiy obuna ----------
def list_subs(active_only=False):
    sql = "SELECT * FROM sub_channels" + (" WHERE active=1" if active_only else "") + " ORDER BY id"
    return rows(sql)


def add_sub(chat_id, title, link):
    run("""INSERT INTO sub_channels(chat_id,title,link,active) VALUES(?,?,?,1)
           ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title, link=excluded.link, active=1""",
        (chat_id, title, link))


def toggle_sub(sid):
    run("UPDATE sub_channels SET active=1-active WHERE id=?", (sid,))


def delete_sub(sid):
    run("DELETE FROM sub_channels WHERE id=?", (sid,))


# ---------- konkurslar ----------
def create_contest(title, description, prize, winners, hours):
    return run("INSERT INTO contests(title,description,prize,winners,ends_at) VALUES(?,?,?,?,?)",
               (title, description, prize, winners, in_hours(hours)))


def get_contest(cid):
    return row("SELECT * FROM contests WHERE id=?", (cid,))


def list_contests(active_only=False, limit=15):
    if active_only:
        return rows("SELECT * FROM contests WHERE status='active' AND ends_at>? ORDER BY ends_at LIMIT ?", (now(), limit))
    return rows("SELECT * FROM contests ORDER BY id DESC LIMIT ?", (limit,))


def due_contests():
    return rows("SELECT * FROM contests WHERE status='active' AND ends_at<=?", (now(),))


def join_contest(cid, uid):
    return run_count("INSERT OR IGNORE INTO contest_entries(contest_id,user_id) VALUES(?,?)", (cid, uid)) > 0


def is_joined(cid, uid):
    return bool(row("SELECT 1 FROM contest_entries WHERE contest_id=? AND user_id=?", (cid, uid)))


def entries_count(cid):
    return row("SELECT COUNT(*) n FROM contest_entries WHERE contest_id=?", (cid,))["n"]


def contest_entries(cid):
    return [r["user_id"] for r in rows("SELECT user_id FROM contest_entries WHERE contest_id=?", (cid,))]


def set_contest_status(cid, status):
    run("UPDATE contests SET status=? WHERE id=?", (status, cid))


def set_contest_msg(cid, mid):
    run("UPDATE contests SET channel_message_id=? WHERE id=?", (mid, cid))


def finish_contest_db(cid, winner_ids):
    run("UPDATE contests SET status='ended', winner_ids=? WHERE id=?", (",".join(map(str, winner_ids)), cid))


def delete_contest(cid):
    run("DELETE FROM contest_conditions WHERE contest_id=?", (cid,))
    run("DELETE FROM contest_entries WHERE contest_id=?", (cid,))
    run("DELETE FROM contests WHERE id=?", (cid,))


# ---------- maxsus tugmalar ----------
def list_custom(active_only=False):
    sql = "SELECT * FROM custom_items" + (" WHERE active=1" if active_only else "") + " ORDER BY id"
    return rows(sql)


def add_custom(label, kind, payload, photo_id=""):
    return run("INSERT INTO custom_items(label,kind,payload,photo_id) VALUES(?,?,?,?)", (label, kind, payload, photo_id))


def get_custom(cid):
    return row("SELECT * FROM custom_items WHERE id=?", (cid,))


def toggle_custom(cid):
    run("UPDATE custom_items SET active=1-active WHERE id=?", (cid,))


def delete_custom(cid):
    run("DELETE FROM custom_items WHERE id=?", (cid,))


# ---------- AI limit ----------
def ai_quota(uid, unlimited=False):
    """(ruxsat, ishlatilgan) — limit 0 bo'lsa cheksiz."""
    try:
        limit = int(get_setting("ai_daily_limit") or 0)
    except ValueError:
        limit = 0
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    r = row("SELECT count FROM ai_usage WHERE user_id=? AND day=?", (uid, day))
    used = r["count"] if r else 0
    return (unlimited or limit <= 0 or used < limit), used


def ai_inc(uid):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    run("""INSERT INTO ai_usage(user_id,day,count) VALUES(?,?,1)
           ON CONFLICT(user_id,day) DO UPDATE SET count=count+1""", (uid, day))


# ---------- statistika ----------
def stats():
    n = lambda sql, a=(): (row(sql, a) or {"n": 0})["n"] or 0
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return {
        "users": n("SELECT COUNT(*) n FROM users"),
        "today": n("SELECT COUNT(*) n FROM users WHERE joined_at>=?", (today,)),
        "approved": n("SELECT COUNT(*) n FROM games WHERE status='approved'"),
        "pending": n("SELECT COUNT(*) n FROM games WHERE status='pending'"),
        "rejected": n("SELECT COUNT(*) n FROM games WHERE status='rejected'"),
        "downloads": n("SELECT COALESCE(SUM(downloads),0) n FROM games"),
        "contests": n("SELECT COUNT(*) n FROM contests WHERE status='active'"),
        "entries": n("SELECT COUNT(*) n FROM contest_entries"),
        "subs": n("SELECT COUNT(*) n FROM sub_channels WHERE active=1"),
    }


# ---------- chatdagi katalog (Mini App'siz) ----------
def catalog(slug=None, sort="new", uid=None, q=None, limit=6, offset=0):
    where, args, join = ["g.status='approved'"], [], ""
    if uid:
        join = " JOIN favorites f ON f.game_id=g.id AND f.user_id=?"
        args.append(uid)
    if q:
        where.append("(g.title LIKE ? OR g.description LIKE ?)")
        args += [f"%{q}%", f"%{q}%"]
    if slug:
        where.append("EXISTS(SELECT 1 FROM game_categories gc JOIN categories c ON c.id=gc.category_id "
                     "WHERE gc.game_id=g.id AND c.slug=? AND c.active=1)")
        args.append(slug)
    base = f"FROM games g{join} WHERE " + " AND ".join(where)
    total = row("SELECT COUNT(*) n " + base, args)["n"]
    order = "COALESCE(g.downloads,0) DESC, COALESCE(g.views,0) DESC, g.id DESC" if sort == "pop" else "g.id DESC"
    items = rows(f"SELECT g.* {base} ORDER BY {order} LIMIT ? OFFSET ?", args + [limit, offset])
    return items, total


def category_counts():
    return rows("""SELECT c.slug,c.name,c.icon,
                   (SELECT COUNT(*) FROM game_categories gc JOIN games g ON g.id=gc.game_id
                    WHERE gc.category_id=c.id AND g.status='approved') n
                   FROM categories c WHERE c.active=1 ORDER BY c.sort_order,c.id""")


def is_fav(uid, gid):
    return bool(row("SELECT 1 FROM favorites WHERE user_id=? AND game_id=?", (uid, gid)))


def toggle_fav(uid, gid):
    if is_fav(uid, gid):
        run("DELETE FROM favorites WHERE user_id=? AND game_id=?", (uid, gid))
        return False
    run("INSERT OR IGNORE INTO favorites(user_id,game_id) VALUES(?,?)", (uid, gid))
    return True


# ---------- tahrirlash va foydalanuvchilar statistikasi ----------
def set_text(gid, title, description):
    run("UPDATE games SET title=?, description=? WHERE id=?", (title, description, gid))


def _ago_cut(hours):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime(FMT)


def user_stats():
    n = lambda sql, a=(): (row(sql, a) or {"n": 0})["n"] or 0
    return {
        "total": n("SELECT COUNT(*) n FROM users"),
        "new_24h": n("SELECT COUNT(*) n FROM users WHERE joined_at>=?", (_ago_cut(24),)),
        "new_7d": n("SELECT COUNT(*) n FROM users WHERE joined_at>=?", (_ago_cut(24 * 7),)),
        "active_24h": n("SELECT COUNT(*) n FROM users WHERE last_seen>=?", (_ago_cut(24),)),
        "active_7d": n("SELECT COUNT(*) n FROM users WHERE last_seen>=?", (_ago_cut(24 * 7),)),
        "active_30d": n("SELECT COUNT(*) n FROM users WHERE last_seen>=?", (_ago_cut(24 * 30),)),
        "with_fav": n("SELECT COUNT(DISTINCT user_id) n FROM favorites"),
        "in_contests": n("SELECT COUNT(DISTINCT user_id) n FROM contest_entries"),
    }


def recent_users(limit=8):
    return rows("SELECT * FROM users ORDER BY last_seen DESC LIMIT ?", (limit,))


def all_users():
    return rows("SELECT user_id,username,first_name,joined_at,last_seen FROM users ORDER BY joined_at")


def ago(ts):
    try:
        sec = (datetime.now(timezone.utc) - datetime.strptime(ts, FMT).replace(tzinfo=timezone.utc)).total_seconds()
    except Exception:
        return "-"
    if sec < 90:
        return "hozir"
    if sec < 3600:
        return f"{int(sec // 60)} daq oldin"
    if sec < 86400:
        return f"{int(sec // 3600)} soat oldin"
    return f"{int(sec // 86400)} kun oldin"


# =====================  YANGI: foydalanuvchi maydonlari, referal, ban  =====================
_USER_FIELDS = {"lang", "notify", "banned", "ref_by"}


def user_exists(uid):
    return bool(row("SELECT 1 FROM users WHERE user_id=?", (uid,)))


def set_user_field(uid, field, value):
    assert field in _USER_FIELDS
    run(f"UPDATE users SET {field}=? WHERE user_id=?", (value, uid))


def is_banned(uid):
    r = row("SELECT banned FROM users WHERE user_id=?", (uid,))
    return bool(r and r["banned"])


def notify_user_ids():
    return [r["user_id"] for r in rows("SELECT user_id FROM users WHERE COALESCE(notify,1)=1 AND COALESCE(banned,0)=0")]


def set_ref(uid, ref):
    """Taklif qilgan odamni faqat bir marta va o'zini o'zi emas deb belgilaydi."""
    if not ref or ref == uid or not user_exists(ref):
        return False
    return run_count("UPDATE users SET ref_by=? WHERE user_id=? AND COALESCE(ref_by,0)=0", (ref, uid)) > 0


def refs_count(uid, since=None):
    if since:
        return row("SELECT COUNT(*) n FROM users WHERE ref_by=? AND joined_at>=?", (uid, since))["n"]
    return row("SELECT COUNT(*) n FROM users WHERE ref_by=?", (uid,))["n"]


def find_users(q, limit=8):
    q = (q or "").strip().lstrip("@")
    if q.isdigit():
        return rows("SELECT * FROM users WHERE user_id=?", (int(q),))
    like = f"%{q}%"
    return rows("SELECT * FROM users WHERE username LIKE ? OR first_name LIKE ? ORDER BY last_seen DESC LIMIT ?", (like, like, limit))


def user_card(uid):
    u = get_user(uid)
    if not u:
        return None
    u["favs"] = row("SELECT COUNT(*) n FROM favorites WHERE user_id=?", (uid,))["n"]
    u["contests"] = row("SELECT COUNT(*) n FROM contest_entries WHERE user_id=?", (uid,))["n"]
    u["refs"] = refs_count(uid)
    u["downloads_ai"] = (row("SELECT COALESCE(SUM(count),0) n FROM ai_usage WHERE user_id=?", (uid,)) or {"n": 0})["n"]
    return u


# =====================  YANGI: o'yin so'rovlari  =====================
def add_request(uid, text):
    return run("INSERT INTO requests(user_id,text) VALUES(?,?)", (uid, text))


def requests_today(uid):
    return row("SELECT COUNT(*) n FROM requests WHERE user_id=? AND created_at>=?", (uid, _ago_cut(24)))["n"]


def list_requests(status="new", limit=10):
    return rows("SELECT * FROM requests WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit))


def get_request(rid):
    return row("SELECT * FROM requests WHERE id=?", (rid,))


def set_request_status(rid, status):
    run("UPDATE requests SET status=? WHERE id=?", (status, rid))


# =====================  YANGI: reyting va shikoyat  =====================
def rate(gid, uid, stars):
    run("INSERT OR REPLACE INTO ratings(game_id,user_id,stars) VALUES(?,?,?)", (gid, uid, max(1, min(5, int(stars)))))


def rating_of(gid):
    r = row("SELECT AVG(stars) a, COUNT(*) n FROM ratings WHERE game_id=?", (gid,))
    return (round(r["a"], 1) if r["a"] else 0, r["n"])


def my_rating(gid, uid):
    r = row("SELECT stars FROM ratings WHERE game_id=? AND user_id=?", (gid, uid))
    return r["stars"] if r else 0


def add_report(gid, uid):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return run_count("INSERT OR IGNORE INTO reports(game_id,user_id,day) VALUES(?,?,?)", (gid, uid, day)) > 0


def report_count(gid):
    return row("SELECT COUNT(*) n FROM reports WHERE game_id=? AND status='new'", (gid,))["n"]


def clear_reports(gid):
    run("UPDATE reports SET status='done' WHERE game_id=?", (gid,))


# =====================  YANGI: rejalashtirilgan postlar  =====================
def add_sched(kind, src_chat, src_msg, target, run_at):
    return run("INSERT INTO scheduled(kind,src_chat,src_msg,target,run_at) VALUES(?,?,?,?,?)", (kind, src_chat, src_msg, target, run_at))


def list_sched(limit=15):
    return rows("SELECT * FROM scheduled WHERE status='pending' ORDER BY run_at LIMIT ?", (limit,))


def due_sched():
    return rows("SELECT * FROM scheduled WHERE status='pending' AND run_at<=? ORDER BY run_at", (now(),))


def set_sched_status(sid, status):
    run("UPDATE scheduled SET status=? WHERE id=?", (status, sid))


def get_sched(sid):
    return row("SELECT * FROM scheduled WHERE id=?", (sid,))


# =====================  YANGI: konkurs shartlari  =====================
def add_condition(cid, kind, chat_id=0, title="", link="", value=0, text=""):
    return run("INSERT INTO contest_conditions(contest_id,kind,chat_id,title,link,value,text) VALUES(?,?,?,?,?,?,?)",
               (cid, kind, chat_id, title, link, value, text))


def list_conditions(cid):
    return rows("SELECT * FROM contest_conditions WHERE contest_id=? ORDER BY id", (cid,))


def get_condition(cond_id):
    return row("SELECT * FROM contest_conditions WHERE id=?", (cond_id,))


def delete_condition(cond_id):
    run("DELETE FROM contest_conditions WHERE id=?", (cond_id,))


_CONTEST_FIELDS = {"prize", "photo_id", "ref_bonus", "description", "winners", "title"}


def set_contest_field(cid, field, value):
    assert field in _CONTEST_FIELDS
    run(f"UPDATE contests SET {field}=? WHERE id=?", (value, cid))


# =====================  YANGI: statistika grafigi  =====================
def daily_new(days=14):
    return rows("SELECT date(joined_at, ?) d, COUNT(*) n FROM users WHERE joined_at>=? GROUP BY d ORDER BY d",
                (f"+{config.TZ_OFFSET} hours", _ago_cut(24 * days)))


def top_games(n=5):
    return rows("SELECT id,title,COALESCE(downloads,0) downloads,COALESCE(views,0) views FROM games "
                "WHERE status='approved' ORDER BY downloads DESC, views DESC LIMIT ?", (n,))
