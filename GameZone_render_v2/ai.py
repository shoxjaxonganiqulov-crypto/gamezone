"""Gemini yoki Claude API ulanishi. Xatoga chidamli: qayta urinish, zaxira modellar va
AI butunlay ishlamasa ham foydalanuvchiga katalog asosida javob beradigan oflayn rejim."""
import asyncio
import logging
import re

import aiohttp

import config
import db

log = logging.getLogger("gamezone.ai")
API = "https://api.anthropic.com/v1/messages"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models"
FALLBACK_MODELS = ("claude-sonnet-5-5", "claude-haiku-5-5")
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}
STATE = {"last_error": ""}   # admin panelda ko'rsatiladi

DEFAULT_PROMPT = (
    "Sen GameZone botining do'stona o'yin maslahatchisisan. Foydalanuvchi qaysi tilda yozsa, shu tilda "
    "(asosan o'zbekcha) javob ber. O'yin tavsiyalari, o'yin ichidagi maslahatlar, qurilmaga moslik va sozlamalar "
    "haqida yordam ber. Javobing qisqa va aniq bo'lsin (1200 belgidan oshmasin), Markdown belgilarini "
    "(*, #, `) ishlatma, oddiy matn va ozgina emoji ishlat. Virus, akkauntni o'g'irlash yoki zararli "
    "dasturlarga yordam berma. Bilmasang, bilmayman deb ayt."
)


class AIError(Exception):
    """soft=True: vaqtinchalik nosozlik (foydalanuvchiga oflayn javob beriladi)."""

    def __init__(self, msg, soft=False):
        super().__init__(msg)
        self.soft = soft


def system_prompt():
    base = (db.get_setting("ai_prompt") or DEFAULT_PROMPT)[:3000]
    titles = db.recent_titles(15)
    if titles:
        base += "\n\nGameZone katalogidagi so'nggi o'yinlar: " + "; ".join(t[:60] for t in titles)
    return base


def normalize(messages):
    """API talabi: birinchi va oxirgi xabar 'user', rollar navbatma-navbat, bo'sh xabar yo'q."""
    out = []
    for m in messages or []:
        role, text = m.get("role"), str(m.get("content") or "").strip()
        if role not in ("user", "assistant") or not text:
            continue
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n" + text
        else:
            out.append({"role": role, "content": text})
    out = out[-12:]
    while out and out[0]["role"] != "user":
        out.pop(0)
    while out and out[-1]["role"] != "user":
        out.pop()
    for m in out:
        m["content"] = m["content"][:4000]
    return out


def models():
    if config.AI_PROVIDER == "gemini":
        return [config.AI_MODEL]
    seen = []
    for m in (config.AI_MODEL,) + FALLBACK_MODELS:
        if m and m not in seen:
            seen.append(m)
    return seen


def plain(t):
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t or "")
    t = re.sub(r"^#+\s*", "", t, flags=re.M)
    return t.replace("`", "").strip()


async def _post(session, model, payload):
    if config.AI_PROVIDER == "gemini":
        url = f"{GEMINI_API}/{model}:generateContent"
        params = None
        headers = {"x-goog-api-key": config.GEMINI_API_KEY, "content-type": "application/json"}
    else:
        url = API
        params = None
        headers = {"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
    async with session.post(url, params=params, json=payload, headers=headers,
                            timeout=aiohttp.ClientTimeout(total=45)) as r:
        try:
            data = await r.json(content_type=None)
        except Exception:
            data = {}
        return r.status, (data if isinstance(data, dict) else {}), r.headers.get("retry-after")


async def ask(messages, system=None, max_tokens=700):
    if not config.AI_ENABLED:
        raise AIError(f"AI hali ulanmagan (.env da {config.AI_API_KEY_NAME} ni sozlash kerak).")
    msgs = normalize(messages)
    if not msgs:
        raise AIError("Savol yozing.")
    try:
        return await _ask(msgs, system, max_tokens)
    except AIError:
        raise
    except Exception as e:   # kutilmagan holat ham foydalanuvchiga ko'rinmaydi
        STATE["last_error"] = f"kutilmagan: {e!r}"
        log.exception("AI kutilmagan xato")
        raise AIError("AI hozir band. Birozdan keyin urinib ko'ring.", soft=True)


async def _ask(msgs, system, max_tokens):
    last = ""
    async with aiohttp.ClientSession() as s:
        for model in models():
            if config.AI_PROVIDER == "gemini":
                payload = {
                    "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                                  "parts": [{"text": m["content"]}]} for m in msgs],
                    "systemInstruction": {"parts": [{"text": system or system_prompt()}]},
                    "generationConfig": {"maxOutputTokens": max_tokens},
                }
                if "2.5" in model and "flash" in model:
                    payload["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 0}
            else:
                payload = {"model": model, "max_tokens": max_tokens,
                           "system": system or system_prompt(), "messages": msgs}
            for attempt in range(3):
                try:
                    status, data, retry_after = await _post(s, model, payload)
                except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                    last = f"{model}: tarmoq {e!r}"
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                err = data.get("error") or {}
                if status == 200:
                    if config.AI_PROVIDER == "gemini":
                        candidates = data.get("candidates") or []
                        content = candidates[0].get("content", {}) if candidates else {}
                        text = plain("".join(part.get("text", "") for part in content.get("parts", [])))
                    else:
                        text = plain("".join(b.get("text", "") for b in data.get("content", [])
                                               if b.get("type") == "text"))
                    if text:
                        STATE["last_error"] = ""
                        return text
                    last = f"{model}: bo'sh javob"
                    break
                last = f"{model}: {status} {err.get('type', '')} {str(err.get('message', ''))[:120]}"
                if status in (401, 403):
                    STATE["last_error"] = last
                    log.error("AI API kaliti xato: %s", last)
                    raise AIError("AI kaliti noto'g'ri yoki ruxsat yo'q. Admin sozlashi kerak.")
                if status == 404 or err.get("type") == "not_found_error" or (status == 400 and "model" in str(err.get("message", "")).lower()):
                    break   # keyingi modelga o'tamiz
                if status in RETRY_STATUS:
                    try:
                        delay = float(retry_after)
                    except (TypeError, ValueError):
                        delay = 1.5 * 2 ** attempt
                    await asyncio.sleep(min(delay, 8))
                    continue
                break
    STATE["last_error"] = last
    log.warning("AI javob bermadi: %s", last)
    raise AIError("AI hozir band. Birozdan keyin urinib ko'ring.", soft=True)


def local_reply(text):
    """AI ishlamaganda: katalogdan so'zlarga mos yoki mashhur o'yinlarni tavsiya qiladi."""
    words = list(dict.fromkeys(re.findall(r"[\w']{3,}", (text or "").lower())))[:6]
    found, seen = [], set()
    for w in words:
        for g in db.catalog(q=w, limit=3)[0]:
            if g["id"] not in seen:
                seen.add(g["id"])
                found.append(g)
    head = "🤖 AI hozir band, lekin katalogdan sizga mos o'yinlar:"
    if not found:
        found = db.catalog(sort="pop", limit=5)[0]
        head = "🤖 AI hozir band. Katalogdagi mashhur o'yinlar:"
    if not found:
        return "🤖 AI hozir band. Birozdan keyin qayta urinib ko'ring."
    return head + "\n\n" + "\n".join(f"🎮 {g['title'][:60]}" for g in found[:5]) + "\n\n📚 To'liq ro'yxat: /katalog"


async def describe_game(title, raw_text=""):
    prompt = (
        f"O'yin nomi: {title}\nAsl matn: {raw_text[:600]}\n\n"
        "Shu o'yin uchun Telegram kanalga mos, jozibali, 2-3 gapli o'zbekcha tavsif yoz. "
        "Faqat tavsif matnining o'zini yoz, 450 belgidan oshmasin. Aniq bilmagan faktlarni o'ylab topma."
    )
    return await ask([{"role": "user", "content": prompt}],
                     system="Sen o'yin kanallari uchun qisqa, aniq va halol tavsiflar yozuvchi kopirayterisan.",
                     max_tokens=400)
