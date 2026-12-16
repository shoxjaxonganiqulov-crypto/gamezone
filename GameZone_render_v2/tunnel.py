"""URL yo'q bo'lsa: bepul Cloudflare tunnel orqali Mini App uchun HTTPS manzilni avtomatik oladi.
cloudflared bo'lmasa, bir marta o'zi yuklab oladi (Windows/Linux)."""
import asyncio
import logging
import platform
import re
import shutil
import stat

import aiohttp

import config

log = logging.getLogger("gamezone.tunnel")
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
_proc = None


def _asset():
    system, machine = platform.system().lower(), platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if system == "windows":
        return "cloudflared-windows-amd64.exe", "cloudflared.exe"
    if system == "linux":
        return f"cloudflared-linux-{'arm64' if arm else 'amd64'}", "cloudflared"
    return None, None


async def ensure_binary():
    found = shutil.which("cloudflared")
    if found:
        return found
    asset, name = _asset()
    if not asset:
        return None
    path = config.ROOT / name
    if path.exists():
        return str(path)
    log.info("cloudflared yuklanmoqda (bir martalik, ~40 MB)...")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://github.com/cloudflare/cloudflared/releases/latest/download/{asset}",
                             timeout=aiohttp.ClientTimeout(total=300)) as r:
                if r.status != 200:
                    return None
                data = await r.read()
        path.write_bytes(data)
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        return str(path)
    except Exception as e:
        log.warning("cloudflared yuklanmadi: %r", e)
        return None


async def supervise(port, on_url):
    """Tunnelni ishga tushiradi; uzilsa qayta ochadi. Yangi manzil chiqsa on_url() chaqiriladi."""
    global _proc
    binary = await ensure_binary()
    if not binary:
        log.warning("Tunnel ishlamadi. Mini App o'rniga chatdagi 📚 Katalog ishlaydi. "
                    "Mini App uchun: cloudflared o'rnating yoki MINI_APP_URL yozing.")
        return
    while True:
        _proc = await asyncio.create_subprocess_exec(
            binary, "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate",
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        found = False
        while True:
            line = await _proc.stderr.readline()
            if not line:
                break
            m = URL_RE.search(line.decode(errors="ignore"))
            if m and not found:
                found = True
                config.MINI_APP_URL = m.group(0)
                log.info("Mini App manzili: %s", config.MINI_APP_URL)
                await on_url()
        config.MINI_APP_URL = ""
        log.warning("Tunnel uzildi, 5 soniyadan keyin qayta uriniladi")
        await asyncio.sleep(5)


def stop():
    if _proc and _proc.returncode is None:
        try:
            _proc.terminate()
        except Exception:
            pass
