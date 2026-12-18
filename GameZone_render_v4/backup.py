"""Bepul hostinglarda fayl tizimi o'chib ketadi, shuning uchun baza nusxasi egasiga yuboriladi.
Tiklash: nusxa faylini botga /restore izohi bilan yuboring."""
import asyncio
import datetime
import os
import shutil
import sqlite3
import tempfile

from aiogram import F, Router
from aiogram.types import FSInputFile, Message

import config
import db
from common import bot, is_owner, log

router = Router()
router.message.filter(lambda m: m.from_user is not None and is_owner(m.from_user.id))


def snapshot(path):
    src, dst = sqlite3.connect(config.DB_PATH), sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.close()


async def backup_loop():
    try:
        hours = float(os.getenv("BACKUP_HOURS", "6") or 0)
    except ValueError:
        hours = 6
    if hours <= 0 or not config.OWNER_ID:
        return
    await asyncio.sleep(120)
    while True:
        try:
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, f"gamezone_{datetime.datetime.now():%Y%m%d_%H%M}.db")
                await asyncio.to_thread(snapshot, p)
                await bot.send_document(config.OWNER_ID, FSInputFile(p), disable_notification=True,
                                        caption="💾 GameZone zaxira nusxasi\nTiklash: shu faylni botga /restore izohi bilan yuboring.")
        except Exception:
            log.exception("Zaxira nusxa yuborilmadi")
        await asyncio.sleep(hours * 3600)


async def apply_restore(document):
    """Yuborilgan .db faylni tekshirib, bazani almashtiradi. True/False qaytaradi."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "in.db")
        await bot.download(document, destination=p)
        try:
            c = sqlite3.connect(p)
            names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            c.close()
            assert {"games", "users", "settings"} <= names
        except Exception:
            return False
        shutil.copyfile(p, config.DB_PATH)
    db.init_db()
    return True


@router.message(F.document, F.caption.startswith("/restore"))
async def restore(msg: Message):
    await msg.answer("✅ Baza tiklandi." if await apply_restore(msg.document) else "❌ Bu GameZone bazasi emas.")


async def send_backup(chat_id):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, f"gamezone_{datetime.datetime.now():%Y%m%d_%H%M}.db")
        await asyncio.to_thread(snapshot, p)
        await bot.send_document(chat_id, FSInputFile(p), caption="💾 GameZone zaxira nusxasi")
