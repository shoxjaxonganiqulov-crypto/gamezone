"""O'yin posterini ochiq manbalardan qidiradi: RAWG (kalit bo'lsa) -> Steam -> App Store.
Topilmasa None qaytaradi (bot "Poster topilmadi" deydi)."""
import difflib
import logging
import re

import aiohttp

import config

log = logging.getLogger("gamezone.posters")
UA = {"User-Agent": "GameZoneBot/2.0"}
THRESHOLD = 0.62

NOISE = re.compile(
    r"\b(apk|ipa|obb|mod|modded|hack|hacked|unlocked|repack|download|yuklab|android|ios|v?\d+(?:\.\d+)+)\b"
    r"|[\[\(\{].*?[\]\)\}]",
    re.I,
)


def clean_title(raw):
    t = (raw or "").splitlines()[0] if (raw or "").strip() else ""
    t = NOISE.sub(" ", t)
    t = re.sub(r"[^\w\s:'&\-]", " ", t)      # emoji va belgilarni olib tashlash
    t = re.sub(r"_", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -:")
    return t[:80]


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def similarity(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if min(len(a), len(b)) >= 4 and (a in b or b in a):
        return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()


def variants(title):
    words = title.split()
    out = [title]
    for n in (4, 3):
        if len(words) > n:
            out.append(" ".join(words[:n]))
    return [v for i, v in enumerate(out) if v and v not in out[:i] and len(_norm(v)) >= 3]


async def _json(session, url, params=None):
    try:
        async with session.get(url, params=params, headers=UA, timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status != 200:
                return None
            return await r.json(content_type=None)
    except Exception as e:
        log.warning("poster so'rovi xato %s: %s", url, e)
        return None


async def _rawg(session, name):
    if not config.RAWG_API_KEY:
        return None
    d = await _json(session, "https://api.rawg.io/api/games",
                    {"key": config.RAWG_API_KEY, "search": name, "page_size": 5})
    for it in (d or {}).get("results", []):
        if it.get("background_image") and similarity(name, it.get("name", "")) >= THRESHOLD:
            return it["background_image"]


async def _steam(session, name):
    d = await _json(session, "https://store.steampowered.com/api/storesearch/",
                    {"term": name, "l": "english", "cc": "us"})
    for it in ((d or {}).get("items") or [])[:5]:
        if it.get("id") and similarity(name, it.get("name", "")) >= THRESHOLD:
            return f"https://cdn.akamai.steamstatic.com/steam/apps/{it['id']}/header.jpg"


async def _itunes(session, name):
    d = await _json(session, "https://itunes.apple.com/search",
                    {"term": name, "entity": "software", "limit": 5})
    for it in (d or {}).get("results", []):
        art = it.get("artworkUrl512") or it.get("artworkUrl100")
        if art and similarity(name, it.get("trackName", "")) >= THRESHOLD:
            return art


async def find_poster(raw_title):
    title = clean_title(raw_title)
    if len(_norm(title)) < 3:
        return None
    async with aiohttp.ClientSession() as s:
        for v in variants(title):
            for source in (_rawg, _steam, _itunes):
                url = await source(s, v)
                if url:
                    log.info("poster topildi: %s -> %s", v, url)
                    return url
    return None
