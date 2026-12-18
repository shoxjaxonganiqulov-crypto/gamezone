import asyncio
import logging
import os
import re
import time

from aiogram import BaseMiddleware, Dispatcher
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (BotCommand, BotCommandScopeChat, CallbackQuery, ErrorEvent, MenuButtonWebApp,
                           Message, WebAppInfo)

import admin
import admin_extra
import backup
import catalog
import config
import contests
import db
import games
import notify
import tunnel
import user
import webapp
from i18n import L, lang_of
from common import (AdminLogHandler, admin_ids, bot, err_report, esc, info, is_admin, log, missing_subs,
                    notify_admins, short_tb, sub_kb, sub_text)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


class BanMiddleware(BaseMiddleware):
    """Bloklangan foydalanuvchilarni to'xtatadi (adminlarni emas)."""

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        if u and not u.is_bot and not is_admin(u.id) and db.is_banned(u.id):
            text = L(lang_of(u.id, u.language_code), "banned")
            try:
                if isinstance(event, CallbackQuery):
                    await event.answer(text, show_alert=True)
                elif isinstance(event, Message) and event.chat.type == "private":
                    await event.answer(text)
            except Exception:
                pass
            return
        return await handler(event, data)


class SubMiddleware(BaseMiddleware):
    """Majburiy obuna: obuna bo'lmagan oddiy foydalanuvchini to'xtatadi."""

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        if not u or u.is_bot or is_admin(u.id):
            return await handler(event, data)
        payload = ""
        if isinstance(event, Message):
            if event.chat.type != "private":
                return await handler(event, data)
            if event.text and event.text.startswith("/start"):
                parts = event.text.split(maxsplit=1)
                if len(parts) > 1 and re.fullmatch(r"[\w-]{1,40}", parts[1].strip()):
                    payload = parts[1].strip()
        elif (event.data or "").startswith("chk_sub"):
            return await handler(event, data)

        missing = await missing_subs(u.id)
        if not missing:
            return await handler(event, data)

        db.upsert_user(u.id, u.username, u.first_name)
        if isinstance(event, CallbackQuery):
            lang = lang_of(u.id, u.language_code)
            await event.answer(L(lang, "sub_alert"), show_alert=True)
            try:
                await bot.send_message(u.id, sub_text(lang), reply_markup=sub_kb(missing, lang=lang))
            except Exception:
                pass
            return
        lang = lang_of(u.id, u.language_code)
        await event.answer(sub_text(lang), reply_markup=sub_kb(missing, payload, lang))


COMMANDS = {
    "uz": ["🏠 Bosh sahifa", "📚 O'yinlar katalogi", "🤖 AI yordamchi", "⏹ AI rejimidan chiqish", "❓ Yordam"],
    "ru": ["🏠 Главная", "📚 Каталог игр", "🤖 AI-помощник", "⏹ Выйти из AI", "❓ Помощь"],
    "en": ["🏠 Home", "📚 Game catalog", "🤖 AI assistant", "⏹ Leave AI mode", "❓ Help"],
}


def commands_for(lang):
    names = ["start", "katalog", "ai", "stop", "help"]
    return [BotCommand(command=n, description=d) for n, d in zip(names, COMMANDS[lang])]


async def set_commands():
    await bot.set_my_commands(commands_for("uz"))
    for lang in ("ru", "en"):
        try:
            await bot.set_my_commands(commands_for(lang), language_code=lang)
        except Exception:
            log.warning("Buyruqlar (%s) o'rnatilmadi", lang)
    for aid in admin_ids():
        try:
            await bot.set_my_commands(commands_for("uz") + [BotCommand(command="admin", description="👑 Admin panel")],
                                      scope=BotCommandScopeChat(chat_id=aid))
        except Exception:
            log.warning("Admin buyruqlarini o'rnatib bo'lmadi: %s", aid)


_SEEN = {}


class ActivityMiddleware(BaseMiddleware):
    """Foydalanuvchining so'nggi faolligini (last_seen) yozib boradi (5 daqiqada bir marta)."""

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        chat = event.chat if isinstance(event, Message) else getattr(getattr(event, "message", None), "chat", None)
        if u and not u.is_bot and chat is not None and chat.type == "private":
            now = time.time()
            if now - _SEEN.get(u.id, 0) > 300:
                _SEEN[u.id] = now
                try:
                    db.upsert_user(u.id, u.username, u.first_name)
                except Exception:
                    log.warning("last_seen yozilmadi", exc_info=True)
        return await handler(event, data)


async def on_error(event: ErrorEvent):
    """Hech qanday xato botni yiqitmaydi: foydalanuvchiga odobli xabar, adminlarga qisqa hisobot."""
    log.error("Handler xatosi: %r", event.exception, exc_info=event.exception, extra={"notified": True})
    upd = event.update
    who = ""
    try:
        if upd.callback_query:
            who = f"👤 {upd.callback_query.from_user.id} · tugma <code>{esc((upd.callback_query.data or '')[:40])}</code>"
            await upd.callback_query.answer(L(lang_of(upd.callback_query.from_user.id), "error_short"), show_alert=True)
        elif upd.message:
            uid = upd.message.from_user.id if upd.message.from_user else 0
            who = f"👤 {uid or '?'} · <code>{esc((upd.message.text or '')[:40])}</code>"
            await upd.message.answer(L(lang_of(uid), "error"))
    except Exception:
        pass
    await notify_admins(err_report("Bot xatosi", event.exception, who),
                        key=f"{type(event.exception).__name__}:{short_tb(event.exception, 1)}")
    return True


async def apply_menu_button():
    """Chatning pastki «Menyu» tugmasini Mini App'ga bog'laydi (URL bo'lsa)."""
    url = config.MINI_APP_URL
    if db.flag("miniapp") and url.startswith("https://"):
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Katalog", web_app=WebAppInfo(url=url)))
        except Exception as e:
            log.warning("menu button: %r", e)


async def keepalive_loop():
    """Render bepul tarifida servis uxlab qolmasligi uchun o'z manziliga har 8 daqiqada so'rov yuboradi."""
    import aiohttp
    if os.getenv("KEEPALIVE", "1") == "0" or not (config.HOSTED and config.MINI_APP_URL):
        return
    await asyncio.sleep(60)
    while True:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as ses:
                async with ses.get(config.MINI_APP_URL + "/health") as r:
                    await r.read()
        except Exception as e:
            log.warning("keepalive: %r", e)
        await asyncio.sleep(480)


async def run_bot(web=False):
    missing = [n for n, v in (("BOT_TOKEN", config.BOT_TOKEN), ("OWNER_ID yoki ADMIN_ID", config.OWNER_ID),
                              ("PRIVATE_CHANNEL_ID", config.PRIVATE_CHANNEL_ID),
                              ("PUBLIC_CHANNEL_ID", config.PUBLIC_CHANNEL_ID)) if not v]
    if missing:
        raise RuntimeError("Sozlamalarda (.env yoki hosting Environment) to'ldirilmagan: " + ", ".join(missing))
    db.init_db()
    me = None
    for attempt in range(1, 31):   # Telegram vaqtincha ulanmasa, qulamasdan qayta urinadi
        try:
            me = await bot.get_me()
            break
        except TelegramUnauthorizedError:
            raise RuntimeError("BOT_TOKEN noto'g'ri. @BotFather dan tokenni qayta oling.")
        except Exception as e:
            log.warning("get_me urinish %s/30: %r", attempt, e)
            await asyncio.sleep(min(5 * attempt, 30))
    if me is None:
        raise RuntimeError("Telegram'ga ulanib bo'lmadi.")
    info["username"] = me.username
    logging.getLogger().addHandler(AdminLogHandler(level=logging.ERROR))   # ERROR loglar adminlarga ham boradi
    try:
        await bot.delete_webhook(drop_pending_updates=False)   # eski webhook polling'ga xalaqit bermasin
    except Exception as e:
        log.warning("delete_webhook: %r", e)
    log.info("Bot ishga tushdi: @%s", me.username)

    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(BanMiddleware())
    dp.callback_query.outer_middleware(BanMiddleware())
    dp.message.outer_middleware(ActivityMiddleware())
    dp.callback_query.outer_middleware(ActivityMiddleware())
    dp.message.outer_middleware(SubMiddleware())
    dp.callback_query.outer_middleware(SubMiddleware())
    dp.errors.register(on_error)
    dp.include_routers(admin.router, admin_extra.router, games.router, backup.router, catalog.router, user.router)
    await set_commands()
    web_runner = await webapp.start(config.HOST, config.PORT)
    tasks = [asyncio.create_task(contests.contest_loop()), asyncio.create_task(backup.backup_loop()),
             asyncio.create_task(keepalive_loop()),
             asyncio.create_task(notify.scheduler_loop())]
    if config.MINI_APP_URL:
        log.info("Mini App manzili: %s", config.MINI_APP_URL)
        await apply_menu_button()
    elif web and config.AUTO_TUNNEL:
        log.info("Mini App uchun bepul tunnel ochilmoqda...")
        tasks.append(asyncio.create_task(tunnel.supervise(config.PORT, apply_menu_button)))
    else:
        log.info("Mini App manzili yo'q: chatdagi 📚 Katalog ishlaydi.")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), handle_signals=not web)
    finally:
        for t in tasks:
            t.cancel()
        tunnel.stop()
        await web_runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(run_bot())
