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
`BOT_TOKEN`, `ADMIN_ID` (sizning Telegram ID'ngiz; bir nechta bo'lsa vergul bilan: `123,456`),
`PRIVATE_CHANNEL_ID`, `PUBLIC_CHANNEL_ID`, `GEMINI_API_KEY` (AI uchun), `PYTHON_VERSION=3.12.8`.
`OWNER_ID` ham ishlaydi (`ADMIN_ID` o'rniga). Qiymatni qo'shtirnoqsiz yozing (yozilsa ham bot o'zi olib tashlaydi).
`AI_PROVIDER` yozish shart emas: kalit qaysi bo'lsa (Gemini yoki Claude) shuni tanlaydi.

Mini App manzilini kiritish shart emas: Render bergan manzilni bot o'zi oladi.

## Mini App (Telegram ichida)
Karusel, kategoriyalar, qidiruv va saralash, sevimlilar, konkurslar (taymer bilan), AI chat,
obuna ekrani, o'yin oynasi (pastga svayp bilan yopiladi). «Botda yuklab olish» tugmasi faylni bot chatiga yuboradi.
Admin panelda (`/admin`) hamma narsa tugmalar bilan boshqariladi.

## Admin imkoniyatlari (`/admin` yoki /start dagi 👑 tugma)
- 👥 **Foydalanuvchilar:** jami, yangi, faol (24 soat/7/30 kun), so'nggi faollar, CSV.
- Yopiq kanalga o'yin tashlanganda: ✏️ matnni tahrirlash (1-qator nom), 🖼 poster biriktirish (rasm yoki havola), 🔎 avto-qidirish, ✨ AI tavsif.
- 🤖 AI: kalit holati (oxirgi 4 belgi), sinash, limit, ko'rsatma.
- Kutilmagan xatolar qisqa log bilan barcha adminlarga yuboriladi (bir xil xato 10 daqiqada bir marta).

## Yangi imkoniyatlar (v4)
**Foydalanuvchi:** 3 til (🇺🇿/🇷🇺/🇬🇧, menyuda 🌐 Til), 📝 o'yin so'rash, 👥 do'st taklif qilish (referal), 🔔 yangi o'yin xabari (yoqish/o'chirish), ⭐ reyting va ⚠️ «Ishlamayapti» tugmasi (botda ham, Mini App'da ham).
**Admin (`/admin`):** hamma narsa tugmalar bilan: 👥 foydalanuvchini topish/bloklash/xabar yuborish, 📝 so'rovlar, 📊 statistika grafigi, ⏰ rejalashtirilgan postlar, 💾 zaxira/tiklash, 🛡 adminlar.

## Konkurs: istalgan sovrin va shartlar
Konkurs yaratishda sovrin turini tanlang: ⭐ Stars, 🎁 Gift, 💎 Premium, 💵 Pul yoki ✍️ Boshqa (bir necha qator: 1-o'rin, 2-o'rin...).
Konkurs sahifasida (`/admin` → 🏆 Konkurslar → konkurs):
- 📋 **Shartlar:** 📢 kanalga obuna (bot tekshiradi), 👥 N ta do'st taklif qilish (bot tekshiradi), 🔗 havola/topshiriq va ℹ️ matnli shart (foydalanuvchi o'zi bajaradi, tekshirib bo'lmaydi).
- 📸 rasm, 🎟 referal bonus (har taklif qilingan do'st uchun qo'shimcha imkoniyat, eng ko'pi +10), ⏰ kanalga keyinroq joylash.
- G'olib tasodifiy tanlanadi; yakunda kanal shartlari qayta tekshiriladi.
- ⚠️ Stars va sovg'alarni bot o'zi yubormaydi: g'olibga xabar boradi, sovrinni admin qo'lda topshiradi.

## Tekshirish
Deploy tugagach Logs'da `Bot ishga tushdi: @...` va `Mini App server: 0.0.0.0:...` chiqishi kerak.
Botga `/start` yuboring, `/admin` — admin panel.

## Muhim
- Botni yopiq va ommaviy kanalda **admin** qiling.
- Bepul Render'da fayl tizimi o'chadi: bot baza nusxasini har 6 soatda egasiga yuboradi.
  Tiklash: faylni botga `/restore` izohi bilan yuboring.
- Bir vaqtda bitta nusxa ishlasin (ikkitasi bo'lsa Telegram "Conflict" xatosi beradi).
