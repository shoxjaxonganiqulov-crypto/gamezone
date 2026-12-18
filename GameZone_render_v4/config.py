import os
import re
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "requirements.txt").exists() else HERE.parent   # ildizda ham, bot/ ichida ham ishlaydi
load_dotenv(ROOT / ".env")


def _env(name, default=""):
    """Render'ga kiritilgan qiymatdagi probel va qo'shtirnoqlarni olib tashlaydi."""
    return (os.getenv(name, default) or "").strip().strip("\"'").strip()


def _int(name, default=0):
    try:
        return int(_env(name) or default)
    except (TypeError, ValueError):
        return default


def _ids(*names):
    out = []
    for n in names:
        for part in re.split(r"[,\s;]+", _env(n)):
            try:
                out.append(int(part))
            except ValueError:
                pass
    return list(dict.fromkeys(out))


BOT_TOKEN = _env("BOT_TOKEN")
ADMIN_IDS = _ids("ADMIN_ID", "ADMIN_IDS")   # Render → Environment: ADMIN_ID=123 yoki 123,456
OWNER_ID = _int("OWNER_ID") or (ADMIN_IDS[0] if ADMIN_IDS else 0)
PRIVATE_CHANNEL_ID = _int("PRIVATE_CHANNEL_ID")
PUBLIC_CHANNEL_ID = _int("PUBLIC_CHANNEL_ID")


def _origin(u):
    p = urlparse((u or "").strip())
    return f"https://{p.netloc}" if p.scheme == "https" and p.netloc else ""


def _detect_url():
    """Mini App manzili: qo'lda yozilgan bo'lsa shu, bo'lmasa hosting (Render/Railway/Koyeb/Fly) o'zi beradigan manzil."""
    env = os.getenv
    cands = [env("MINI_APP_URL"), env("RENDER_EXTERNAL_URL"), env("RAILWAY_STATIC_URL"),
             f"https://{env('RAILWAY_PUBLIC_DOMAIN')}" if env("RAILWAY_PUBLIC_DOMAIN") else "",
             f"https://{env('KOYEB_PUBLIC_DOMAIN')}" if env("KOYEB_PUBLIC_DOMAIN") else "",
             f"https://{env('FLY_APP_NAME')}.fly.dev" if env("FLY_APP_NAME") else ""]
    for c in cands:
        if _origin(c):
            return _origin(c)
    return ""


MINI_APP_URL = _detect_url()   # bo'sh bo'lsa: avto-tunnel yoki faqat chatdagi katalog
AUTO_TUNNEL = os.getenv("AUTO_TUNNEL", "1") != "0"
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")

# AI (Gemini yoki Claude). Kalit Render → Environment da: GEMINI_API_KEY (yoki ANTHROPIC_API_KEY)
GEMINI_API_KEY = _env("GEMINI_API_KEY") or _env("GOOGLE_API_KEY") or _env("GEMINI_KEY")
ANTHROPIC_API_KEY = _env("ANTHROPIC_API_KEY")
AI_PROVIDER = _env("AI_PROVIDER").lower()
if AI_PROVIDER not in {"anthropic", "gemini"}:   # ko'rsatilmasa, kaliti borini tanlaydi
    AI_PROVIDER = "anthropic" if (ANTHROPIC_API_KEY and not GEMINI_API_KEY) else "gemini"
AI_API_KEY_NAME = "GEMINI_API_KEY" if AI_PROVIDER == "gemini" else "ANTHROPIC_API_KEY"
AI_KEY = GEMINI_API_KEY if AI_PROVIDER == "gemini" else ANTHROPIC_API_KEY
AI_ENABLED = bool(AI_KEY)
_ai_model = _env("AI_MODEL")
if AI_PROVIDER == "gemini":
    AI_MODEL = _ai_model if _ai_model.startswith("gemini-") else "gemini-2.5-flash"
else:
    AI_MODEL = _ai_model if _ai_model.startswith("claude-") else "claude-sonnet-5-5"

# Poster qidirish (ixtiyoriy, bepul kalit: rawg.io/apidocs)
RAWG_API_KEY = _env("RAWG_API_KEY")

TZ_OFFSET = _int("TZ_OFFSET", 5)  # O'zbekiston: UTC+5
HOST = os.getenv("HOST") or ("0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
PORT = _int("PORT", 8000)  # Render/Railway PORT ni o'zi beradi
DEV_MODE = os.getenv("DEV_MODE", "0") == "1"  # brauzerda sinash uchun

_data = os.getenv("DATA_DIR", "").strip()   # doimiy disk (Fly volume, Docker volume, VPS)
_db = Path(os.getenv("DATABASE_PATH") or (Path(_data) / "gamezone.db" if _data else "gamezone.db"))
DB_PATH = str(_db if _db.is_absolute() else ROOT / _db)
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
HOSTED = bool(os.getenv("PORT"))   # hosting PORT beradi
