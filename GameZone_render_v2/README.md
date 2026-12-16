# GameZone: Render uchun tayyor

Hamma fayl **papkasiz**, to'g'ridan-to'g'ri ildizda. GitHub reponing ildiziga shundayligicha yuklang.

## Render sozlamalari
| Maydon | Qiymat |
|---|---|
| Root Directory | **bo'sh** |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python main.py` |
| Health Check Path | `/health` |

**Environment** (Render → Environment) ga kiriting:
`BOT_TOKEN`, `OWNER_ID`, `PRIVATE_CHANNEL_ID`, `PUBLIC_CHANNEL_ID`,
`AI_PROVIDER=gemini`, `GEMINI_API_KEY` (AI uchun, ixtiyoriy), `PYTHON_VERSION=3.12.8`.

Mini App manzilini kiritish shart emas: Render bergan manzilni bot o'zi oladi.

## Mini App (Telegram ichida)
Karusel, kategoriyalar, qidiruv va saralash, sevimlilar, konkurslar (taymer bilan), AI chat,
obuna ekrani, o'yin oynasi (pastga svayp bilan yopiladi). «Botda yuklab olish» tugmasi faylni bot chatiga yuboradi.
Admin panelda (`/admin`) hamma narsa tugmalar bilan boshqariladi.

## Tekshirish
Deploy tugagach Logs'da `Bot ishga tushdi: @...` va `Mini App server: 0.0.0.0:...` chiqishi kerak.
Botga `/start` yuboring, `/admin` — admin panel.

## Muhim
- Botni yopiq va ommaviy kanalda **admin** qiling.
- Bepul Render'da fayl tizimi o'chadi: bot baza nusxasini har 6 soatda egasiga yuboradi.
  Tiklash: faylni botga `/restore` izohi bilan yuboring.
- Bir vaqtda bitta nusxa ishlasin (ikkitasi bo'lsa Telegram "Conflict" xatosi beradi).
