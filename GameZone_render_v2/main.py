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
import backup
import catalog
import config
import contests
import db
import games
import tunnel
import user
import webapp
from common import SUB_TEXT, admin_ids, bot, esc, info, is_admin, log, missing_subs, sub_kb

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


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
            await event.answer("🔒 Avval kanallarga obuna bo'ling!", show_alert=True)
            try:
                await bot.send_message(u.id, SUB_TEXT, reply_markup=sub_kb(missing))
            except Exception:
                pass
            return
        await event.answer(SUB_TEXT, reply_markup=sub_kb(missing, payload))


async def set_commands():
    base = [
        BotCommand(command="start", description="🏠 Bosh sahifa"),
        BotCommand(command="katalog", description="📚 O'yinlar katalogi"),
        BotCommand(command="ai", description="🤖 AI yordamchi"),
        BotCommand(command="stop", description="⏹ AI rejimidan chiqish"),
        BotCommand(command="help", description="❓ Yordam"),
    ]
    await bot.set_my_commands(base)
    for aid in admin_ids():
        try:
            await bot.set_my_commands(base + [BotCommand(command="admin", description="👑 Admin panel")],
                                      scope=BotCommandScopeChat(chat_id=aid))
        except Exception:
            log.warning("Admin buyruqlarini o'rnatib bo'lmadi: %s", aid)


_LAST_ERR = {}


async def on_error(event: ErrorEvent):
    """Hech qanday xato botni yiqitmaydi: foydalanuvchiga odobli xabar, egasiga (10 daqiqada bir marta) hisobot."""
    log.error("Handler xatosi: %r", event.exception, exc_info=event.exception)
    upd = event.update
    try:
        if upd.callback_query:
            await upd.callback_query.answer("⚠️ Xatolik yuz berdi. Qayta urinib ko'ring.", show_alert=True)
        elif upd.message:
            await upd.message.answer("⚠️ Xatolik yuz berdi. Qayta urinib ko'ring yoki /start bosing.")
    except Exception:
        pass
    key, now = type(event.exception).__name__, time.time()
    if config.OWNER_ID and now - _LAST_ERR.get(key, 0) > 600:
        _LAST_ERR[key] = now
        try:
            await bot.send_message(config.OWNER_ID, f"⚠️ <b>Bot xatosi</b>\n<code>{esc(repr(event.exception))[:500]}</code>")
        except Exception:
            pass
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
    missing = [n for n, v in (("BOT_TOKEN", config.BOT_TOKEN), ("OWNER_ID", config.OWNER_ID),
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
    try:
        await bot.delete_webhook(drop_pending_updates=False)   # eski webhook polling'ga xalaqit bermasin
    except Exception as e:
        log.warning("delete_webhook: %r", e)
    log.info("Bot ishga tushdi: @%s", me.username)

    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(SubMiddleware())
    dp.callback_query.outer_middleware(SubMiddleware())
    dp.errors.register(on_error)
    dp.include_routers(admin.router, games.router, backup.router, catalog.router, user.router)
    await set_commands()
    web_runner = await webapp.start(config.HOST, config.PORT)
    tasks = [asyncio.create_task(contests.contest_loop()), asyncio.create_task(backup.backup_loop()),
             asyncio.create_task(keepalive_loop())]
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
