"""Foydalanuvchi tomonidagi matnlar: o'zbek (uz), rus (ru), ingliz (en)."""
import db

LANGS = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский", "en": "🇬🇧 English"}

T = {
"uz": {
 "welcome": "🎮 <b>GAMEZONE</b>\n━━━━━━━━━━━━━━━\nSalom, <b>{name}</b>! 👋\n\n🔥 Eng yangi o'yinlar\n🏆 Qiziqarli konkurslar\n🤖 AI o'yin maslahatchisi\n\nQuyidagi tugmalardan birini tanlang 👇",
 "btn_catalog": "📚 Katalog", "btn_miniapp": "🎮 Mini App", "btn_contests": "🏆 Konkurslar", "btn_ai": "🤖 AI yordamchi",
 "btn_request": "📝 O'yin so'rash", "btn_invite": "👥 Do'st taklif qilish", "btn_notify_on": "🔔 Yangiliklar: yoqilgan",
 "btn_notify_off": "🔕 Yangiliklar: o'chirilgan", "btn_lang": "🌐 Til", "btn_admin": "👑 Admin panel", "btn_home": "🏠 Bosh menyu",
 "btn_back": "⬅️ Orqaga", "btn_cancel": "❌ Bekor qilish", "btn_get": "📥 Olish",
 "sub_text": "🔒 <b>Davom etish uchun obuna bo'ling</b>\n━━━━━━━━━━━━━━━\nBotdan to'liq foydalanish uchun quyidagi kanallarga obuna bo'ling, so'ng <b>«✅ Tekshirish»</b> tugmasini bosing.",
 "btn_check": "✅ Tekshirish", "sub_alert": "🔒 Avval kanallarga obuna bo'ling!", "sub_not_yet": "❌ Hali hamma kanalga obuna bo'lmadingiz!", "thanks": "✅ Rahmat!",
 "help": "❓ <b>Yordam</b>\n━━━━━━━━━━━━━━━\n/start — bosh sahifa\n/katalog — o'yinlar katalogi\n/ai — AI yordamchi\n/stop — AI rejimidan chiqish\n\n📚 O'yinlar uchun <b>Katalog</b> tugmasini bosing.",
 "lang_pick": "🌐 <b>Tilni tanlang</b>", "lang_set": "✅ Til o'zgartirildi",
 "banned": "🚫 Siz bloklangansiz.", "error": "⚠️ Xatolik yuz berdi. Qayta urinib ko'ring yoki /start bosing.", "error_short": "⚠️ Xatolik yuz berdi. Qayta urinib ko'ring.",
 "admin_only": "Bu bo'lim faqat adminlar uchun.",
 # katalog
 "catalog_home": "📚 <b>Katalog</b>\n━━━━━━━━━━━━━━━\nBo'limni tanlang yoki o'yin nomini qidiring 👇",
 "cat_new": "🆕 So'nggilar", "cat_pop": "🔥 Mashhur", "cat_fav": "⭐ Sevimlilar", "btn_search": "🔍 Qidirish",
 "title_new": "🆕 So'nggi o'yinlar", "title_pop": "🔥 Mashhur o'yinlar", "title_fav": "⭐ Sevimlilar", "title_all": "📚 Hamma o'yinlar",
 "total_n": "{n} ta", "no_games": "Bu bo'limda hozircha o'yin yo'q.", "no_fav": "Hali sevimli yo'q. O'yin kartasidagi ☆ ni bosing.",
 "btn_catalog_back": "⬅️ Katalog", "search_prompt": "🔍 <b>Qidirish</b>\n\nO'yin nomini yozing:",
 "search_none": "😕 «{q}» bo'yicha hech narsa topilmadi.", "search_results": "🔍 «{q}» — {n} ta natija:", "btn_search_again": "🔍 Qayta qidirish", "btn_search_more": "🔍 Yana qidirish",
 "write_name": "Nom yozing.", "game_not_found": "O'yin topilmadi", "game_missing": "😕 Bu material topilmadi yoki hali tasdiqlanmagan.",
 "dl_sending": "📥 Yuborilmoqda...", "dl_fail": "⚠️ Faylni yuborib bo'lmadi. Keyinroq urinib ko'ring.",
 "game_sent": "✅ <b>{title}</b>\n⚠️ Faylni o'rnatishdan oldin manbasi va qurilmangizga mosligini tekshiring.",
 "btn_download": "📥 Yuklab olish", "btn_fav_add": "☆ Sevimliga", "btn_fav_del": "★ Sevimlidan olish", "fav_added": "⭐ Sevimlilarga qo'shildi", "fav_removed": "Sevimlilardan olindi",
 "rating_line": "⭐ {avg} ({n} ta baho)", "rate_prompt": "Baho bering:", "rated": "Rahmat! Bahoyingiz: {n} ⭐", "btn_report": "⚠️ Ishlamayapti",
 "report_ok": "Rahmat! Adminga xabar yuborildi.", "report_dup": "Siz bugun bu o'yin haqida xabar bergansiz.",
 # AI
 "ai_intro": "🤖 <b>AI yordamchi yoqildi</b>\n━━━━━━━━━━━━━━━\nO'yin tavsiyasi, maslahat yoki savolingizni yozing.\nChiqish: /stop",
 "ai_off": "🤖 AI yordamchi hozircha o'chirilgan.", "ai_not_ready": "🤖 AI hali ulanmagan. Admin API kalitini sozlashi kerak.", "ai_wait": "⏳ Biroz kuting...",
 "ai_limit": "😅 Bugungi AI limitingiz tugadi. Ertaga qayta urinib ko'ring.", "ai_fail": "⚠️ AI hozir ishlamayapti. Birozdan keyin urinib ko'ring.",
 "ai_stopped": "✅ AI rejimi o'chirildi.", "btn_exit_ai": "🏠 Bosh menyu",
 # konkurs
 "contests_off": "🏆 Konkurslar hozircha o'chirilgan.", "contests_none": "🏆 <b>Hozircha faol konkurs yo'q.</b>\nYangilarini kuzatib boring — tez orada!",
 "c_prize": "🎁 Sovrin", "c_winners": "👑 G'oliblar soni", "c_ends": "⏰ Tugaydi", "c_conditions": "📋 <b>Shartlar:</b>", "c_bonus": "🎟 Har bir taklif qilingan do'st uchun +{n} imkoniyat (eng ko'pi +10)",
 "cond_channel": "📢 Kanalga obuna bo'ling: {title}", "cond_refs": "👥 {n} ta do'st taklif qiling ({have}/{n})", "cond_link": "🔗 {text}", "cond_info": "ℹ️ {text}",
 "btn_join_check": "✅ Tekshirish va qatnashish", "btn_joined": "✅ Siz qatnashyapsiz", "c_ended": "Bu konkurs yakunlangan.", "c_off_alert": "Konkurslar vaqtincha o'chirilgan.",
 "c_joined_ok": "✅ Siz qatnashmoqdasiz! Omad 🍀", "c_already": "Siz allaqachon qatnashyapsiz ✅", "c_missing": "❌ Shartlar bajarilmadi:\n{list}", "c_entries": "👥 Qatnashchilar: {n}",
 "btn_open_bot": "🎁 Qatnashish",
 # so'rov / referal / yangilik
 "req_prompt": "📝 <b>O'yin so'rash</b>\n\nQaysi o'yin kerak? Nomini yozing (platforma bilan, masalan: <i>Minecraft Android</i>):",
 "req_saved": "✅ So'rovingiz adminga yuborildi. O'yin qo'shilganda sizga xabar beraman!", "req_limit": "Bugun juda ko'p so'rov yubordingiz. Ertaga urinib ko'ring.", "req_off": "So'rovlar hozircha o'chirilgan.",
 "req_done": "✅ Siz so'ragan «{text}» so'rovi bajarildi!", "req_rejected": "😕 «{text}» so'rovi hozircha bajarilmadi.", "req_added": "🎉 Siz so'ragan o'yin qo'shildi: <b>{title}</b>",
 "ref_text": "👥 <b>Do'st taklif qilish</b>\n━━━━━━━━━━━━━━━\nSizning havolangiz:\n<code>{link}</code>\n\nTaklif qilgan do'stlaringiz: <b>{n}</b>\nHavolani do'stlaringizga yuboring — ular botga kirib obuna bo'lsa, hisobingizga qo'shiladi. Konkurslarda qo'shimcha imkoniyat beradi!",
 "btn_share": "📤 Ulashish", "ref_joined": "🎉 {name} sizning havolangiz orqali qo'shildi!", "feature_off": "Bu funksiya hozircha o'chirilgan.",
 "notify_on": "🔔 Yangi o'yinlar haqida xabar olasiz", "notify_off": "🔕 Yangi o'yin xabarlari o'chirildi",
 "new_game": "🆕 <b>Yangi o'yin qo'shildi!</b>\n\n🎮 <b>{title}</b>",
},
"ru": {
 "welcome": "🎮 <b>GAMEZONE</b>\n━━━━━━━━━━━━━━━\nПривет, <b>{name}</b>! 👋\n\n🔥 Новейшие игры\n🏆 Интересные конкурсы\n🤖 AI-советник по играм\n\nВыберите кнопку ниже 👇",
 "btn_catalog": "📚 Каталог", "btn_miniapp": "🎮 Mini App", "btn_contests": "🏆 Конкурсы", "btn_ai": "🤖 AI-помощник",
 "btn_request": "📝 Заказать игру", "btn_invite": "👥 Пригласить друга", "btn_notify_on": "🔔 Новости: включены",
 "btn_notify_off": "🔕 Новости: выключены", "btn_lang": "🌐 Язык", "btn_admin": "👑 Админ-панель", "btn_home": "🏠 Главное меню",
 "btn_back": "⬅️ Назад", "btn_cancel": "❌ Отмена", "btn_get": "📥 Получить",
 "sub_text": "🔒 <b>Подпишитесь, чтобы продолжить</b>\n━━━━━━━━━━━━━━━\nЧтобы пользоваться ботом, подпишитесь на каналы ниже и нажмите <b>«✅ Проверить»</b>.",
 "btn_check": "✅ Проверить", "sub_alert": "🔒 Сначала подпишитесь на каналы!", "sub_not_yet": "❌ Вы ещё не подписались на все каналы!", "thanks": "✅ Спасибо!",
 "help": "❓ <b>Помощь</b>\n━━━━━━━━━━━━━━━\n/start — главная\n/katalog — каталог игр\n/ai — AI-помощник\n/stop — выйти из режима AI\n\n📚 Нажмите кнопку <b>Каталог</b>, чтобы найти игры.",
 "lang_pick": "🌐 <b>Выберите язык</b>", "lang_set": "✅ Язык изменён",
 "banned": "🚫 Вы заблокированы.", "error": "⚠️ Произошла ошибка. Попробуйте ещё раз или нажмите /start.", "error_short": "⚠️ Произошла ошибка. Попробуйте ещё раз.",
 "admin_only": "Этот раздел только для админов.",
 "catalog_home": "📚 <b>Каталог</b>\n━━━━━━━━━━━━━━━\nВыберите раздел или найдите игру по названию 👇",
 "cat_new": "🆕 Новые", "cat_pop": "🔥 Популярные", "cat_fav": "⭐ Избранное", "btn_search": "🔍 Поиск",
 "title_new": "🆕 Новые игры", "title_pop": "🔥 Популярные игры", "title_fav": "⭐ Избранное", "title_all": "📚 Все игры",
 "total_n": "{n} шт.", "no_games": "В этом разделе пока нет игр.", "no_fav": "Избранного пока нет. Нажмите ☆ на карточке игры.",
 "btn_catalog_back": "⬅️ Каталог", "search_prompt": "🔍 <b>Поиск</b>\n\nВведите название игры:",
 "search_none": "😕 По запросу «{q}» ничего не найдено.", "search_results": "🔍 «{q}» — найдено: {n}", "btn_search_again": "🔍 Искать снова", "btn_search_more": "🔍 Искать ещё",
 "write_name": "Введите название.", "game_not_found": "Игра не найдена", "game_missing": "😕 Материал не найден или ещё не одобрен.",
 "dl_sending": "📥 Отправляю...", "dl_fail": "⚠️ Не удалось отправить файл. Попробуйте позже.",
 "game_sent": "✅ <b>{title}</b>\n⚠️ Перед установкой проверьте источник файла и совместимость с вашим устройством.",
 "btn_download": "📥 Скачать", "btn_fav_add": "☆ В избранное", "btn_fav_del": "★ Убрать из избранного", "fav_added": "⭐ Добавлено в избранное", "fav_removed": "Убрано из избранного",
 "rating_line": "⭐ {avg} (оценок: {n})", "rate_prompt": "Оцените:", "rated": "Спасибо! Ваша оценка: {n} ⭐", "btn_report": "⚠️ Не работает",
 "report_ok": "Спасибо! Админ уведомлён.", "report_dup": "Вы уже сообщали об этой игре сегодня.",
 "ai_intro": "🤖 <b>AI-помощник включён</b>\n━━━━━━━━━━━━━━━\nНапишите вопрос: совет по игре, подборка или помощь.\nВыход: /stop",
 "ai_off": "🤖 AI-помощник пока выключен.", "ai_not_ready": "🤖 AI ещё не подключён. Админу нужно настроить API-ключ.", "ai_wait": "⏳ Подождите немного...",
 "ai_limit": "😅 Дневной лимит AI исчерпан. Попробуйте завтра.", "ai_fail": "⚠️ AI сейчас недоступен. Попробуйте чуть позже.",
 "ai_stopped": "✅ Режим AI выключен.", "btn_exit_ai": "🏠 Главное меню",
 "contests_off": "🏆 Конкурсы пока отключены.", "contests_none": "🏆 <b>Сейчас нет активных конкурсов.</b>\nСледите за новостями — скоро будут!",
 "c_prize": "🎁 Приз", "c_winners": "👑 Количество победителей", "c_ends": "⏰ Завершится", "c_conditions": "📋 <b>Условия:</b>", "c_bonus": "🎟 За каждого приглашённого друга +{n} шанс (максимум +10)",
 "cond_channel": "📢 Подпишитесь на канал: {title}", "cond_refs": "👥 Пригласите друзей: {n} ({have}/{n})", "cond_link": "🔗 {text}", "cond_info": "ℹ️ {text}",
 "btn_join_check": "✅ Проверить и участвовать", "btn_joined": "✅ Вы участвуете", "c_ended": "Этот конкурс завершён.", "c_off_alert": "Конкурсы временно отключены.",
 "c_joined_ok": "✅ Вы участвуете! Удачи 🍀", "c_already": "Вы уже участвуете ✅", "c_missing": "❌ Условия не выполнены:\n{list}", "c_entries": "👥 Участников: {n}",
 "btn_open_bot": "🎁 Участвовать",
 "req_prompt": "📝 <b>Заказ игры</b>\n\nКакая игра нужна? Напишите название (с платформой, например: <i>Minecraft Android</i>):",
 "req_saved": "✅ Запрос отправлен админу. Сообщу, когда игра появится!", "req_limit": "Сегодня слишком много запросов. Попробуйте завтра.", "req_off": "Запросы пока отключены.",
 "req_done": "✅ Ваш запрос «{text}» выполнен!", "req_rejected": "😕 Запрос «{text}» пока не выполнен.", "req_added": "🎉 Игра, которую вы просили, добавлена: <b>{title}</b>",
 "ref_text": "👥 <b>Пригласить друга</b>\n━━━━━━━━━━━━━━━\nВаша ссылка:\n<code>{link}</code>\n\nПриглашено друзей: <b>{n}</b>\nОтправьте ссылку друзьям — когда они зайдут в бота и подпишутся, это засчитается вам. В конкурсах даёт дополнительные шансы!",
 "btn_share": "📤 Поделиться", "ref_joined": "🎉 {name} присоединился по вашей ссылке!", "feature_off": "Эта функция пока отключена.",
 "notify_on": "🔔 Вы будете получать уведомления о новых играх", "notify_off": "🔕 Уведомления о новых играх отключены",
 "new_game": "🆕 <b>Добавлена новая игра!</b>\n\n🎮 <b>{title}</b>",
},
"en": {
 "welcome": "🎮 <b>GAMEZONE</b>\n━━━━━━━━━━━━━━━\nHi, <b>{name}</b>! 👋\n\n🔥 The latest games\n🏆 Fun contests\n🤖 AI game advisor\n\nPick a button below 👇",
 "btn_catalog": "📚 Catalog", "btn_miniapp": "🎮 Mini App", "btn_contests": "🏆 Contests", "btn_ai": "🤖 AI assistant",
 "btn_request": "📝 Request a game", "btn_invite": "👥 Invite a friend", "btn_notify_on": "🔔 News: on",
 "btn_notify_off": "🔕 News: off", "btn_lang": "🌐 Language", "btn_admin": "👑 Admin panel", "btn_home": "🏠 Main menu",
 "btn_back": "⬅️ Back", "btn_cancel": "❌ Cancel", "btn_get": "📥 Get",
 "sub_text": "🔒 <b>Subscribe to continue</b>\n━━━━━━━━━━━━━━━\nTo use the bot, subscribe to the channels below, then press <b>«✅ Check»</b>.",
 "btn_check": "✅ Check", "sub_alert": "🔒 Subscribe to the channels first!", "sub_not_yet": "❌ You haven't subscribed to all channels yet!", "thanks": "✅ Thanks!",
 "help": "❓ <b>Help</b>\n━━━━━━━━━━━━━━━\n/start — home\n/katalog — game catalog\n/ai — AI assistant\n/stop — leave AI mode\n\n📚 Tap <b>Catalog</b> to find games.",
 "lang_pick": "🌐 <b>Choose a language</b>", "lang_set": "✅ Language changed",
 "banned": "🚫 You are blocked.", "error": "⚠️ Something went wrong. Try again or press /start.", "error_short": "⚠️ Something went wrong. Try again.",
 "admin_only": "This section is for admins only.",
 "catalog_home": "📚 <b>Catalog</b>\n━━━━━━━━━━━━━━━\nPick a section or search by game name 👇",
 "cat_new": "🆕 Latest", "cat_pop": "🔥 Popular", "cat_fav": "⭐ Favorites", "btn_search": "🔍 Search",
 "title_new": "🆕 Latest games", "title_pop": "🔥 Popular games", "title_fav": "⭐ Favorites", "title_all": "📚 All games",
 "total_n": "{n}", "no_games": "No games in this section yet.", "no_fav": "No favorites yet. Tap ☆ on a game card.",
 "btn_catalog_back": "⬅️ Catalog", "search_prompt": "🔍 <b>Search</b>\n\nType the game name:",
 "search_none": "😕 Nothing found for “{q}”.", "search_results": "🔍 “{q}” — {n} results:", "btn_search_again": "🔍 Search again", "btn_search_more": "🔍 Search more",
 "write_name": "Type a name.", "game_not_found": "Game not found", "game_missing": "😕 This item was not found or is not approved yet.",
 "dl_sending": "📥 Sending...", "dl_fail": "⚠️ Couldn't send the file. Try again later.",
 "game_sent": "✅ <b>{title}</b>\n⚠️ Before installing, check the file's source and your device compatibility.",
 "btn_download": "📥 Download", "btn_fav_add": "☆ Add to favorites", "btn_fav_del": "★ Remove from favorites", "fav_added": "⭐ Added to favorites", "fav_removed": "Removed from favorites",
 "rating_line": "⭐ {avg} ({n} ratings)", "rate_prompt": "Rate it:", "rated": "Thanks! Your rating: {n} ⭐", "btn_report": "⚠️ Not working",
 "report_ok": "Thanks! The admin was notified.", "report_dup": "You already reported this game today.",
 "ai_intro": "🤖 <b>AI assistant is on</b>\n━━━━━━━━━━━━━━━\nAsk for game tips, recommendations or help.\nExit: /stop",
 "ai_off": "🤖 The AI assistant is turned off for now.", "ai_not_ready": "🤖 AI isn't connected yet. The admin must set the API key.", "ai_wait": "⏳ Please wait a moment...",
 "ai_limit": "😅 Your daily AI limit is used up. Try again tomorrow.", "ai_fail": "⚠️ AI is unavailable right now. Try again shortly.",
 "ai_stopped": "✅ AI mode is off.", "btn_exit_ai": "🏠 Main menu",
 "contests_off": "🏆 Contests are turned off for now.", "contests_none": "🏆 <b>No active contests right now.</b>\nStay tuned — new ones are coming!",
 "c_prize": "🎁 Prize", "c_winners": "👑 Winners", "c_ends": "⏰ Ends", "c_conditions": "📋 <b>Conditions:</b>", "c_bonus": "🎟 +{n} chance for each invited friend (max +10)",
 "cond_channel": "📢 Subscribe to the channel: {title}", "cond_refs": "👥 Invite {n} friends ({have}/{n})", "cond_link": "🔗 {text}", "cond_info": "ℹ️ {text}",
 "btn_join_check": "✅ Check and join", "btn_joined": "✅ You are in", "c_ended": "This contest has ended.", "c_off_alert": "Contests are temporarily off.",
 "c_joined_ok": "✅ You're in! Good luck 🍀", "c_already": "You're already in ✅", "c_missing": "❌ Conditions not met:\n{list}", "c_entries": "👥 Participants: {n}",
 "btn_open_bot": "🎁 Join",
 "req_prompt": "📝 <b>Request a game</b>\n\nWhich game do you need? Write its name with the platform (e.g. <i>Minecraft Android</i>):",
 "req_saved": "✅ Your request was sent to the admin. I'll tell you when it's added!", "req_limit": "Too many requests today. Try again tomorrow.", "req_off": "Requests are turned off for now.",
 "req_done": "✅ Your request “{text}” is done!", "req_rejected": "😕 Your request “{text}” couldn't be fulfilled for now.", "req_added": "🎉 The game you requested was added: <b>{title}</b>",
 "ref_text": "👥 <b>Invite a friend</b>\n━━━━━━━━━━━━━━━\nYour link:\n<code>{link}</code>\n\nFriends invited: <b>{n}</b>\nSend the link to friends — when they open the bot and subscribe, it counts for you. Gives extra chances in contests!",
 "btn_share": "📤 Share", "ref_joined": "🎉 {name} joined via your link!", "feature_off": "This feature is turned off for now.",
 "notify_on": "🔔 You will get new-game notifications", "notify_off": "🔕 New-game notifications are off",
 "new_game": "🆕 <b>A new game was added!</b>\n\n🎮 <b>{title}</b>",
},
}

_CACHE = {}


def L(lang, key, **kw):
    s = (T.get(lang) or T["uz"]).get(key) or T["uz"].get(key) or key
    return s.format(**kw) if kw else s


def lang_of(uid, code=None):
    """Foydalanuvchi tili: tanlagani, bo'lmasa Telegram tili (ru/en), bo'lmasa o'zbekcha."""
    if uid in _CACHE:
        return _CACHE[uid]
    saved = ((db.get_user(uid) or {}).get("lang") or "") if uid else ""
    lang = saved if saved in T else ("ru" if (code or "").startswith(("ru", "be", "kk", "ky", "tg")) else "en" if (code or "").startswith("en") else "uz")
    if saved in T:
        _CACHE[uid] = lang
    return lang


def set_lang(uid, lang):
    if lang in T:
        db.set_user_field(uid, "lang", lang)
        _CACHE[uid] = lang
