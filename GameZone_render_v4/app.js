const tg = window.Telegram?.WebApp;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^(https?:\/\/|\/poster\/)/i.test(u || '') ? u : '';
const S = {cat: '', sort: 'new', q: '', cfg: {features: {}}, me: null, byId: {}, ai: [], cur: null, offset: 0, tok: 0};

/* ---------- 3 til ---------- */
const I = {
uz: {search_ph:"O'yin nomini yozing", s_new:'Yangi', s_pop:'Mashhur', hot:"Hozir ko'p yuklanyapti", latest:"So'nggi qo'shilganlar", popular_t:"Mashhur o'yinlar", results:'Natijalar', more:"Yana ko'rsatish",
 h_contests:'Konkurslar', h_favs:'Sevimlilar', h_ai:'AI maslahatchi', new_chat:'Yangi suhbat', ai_ph:'Savolingizni yozing', t_games:"O'yinlar", t_contests:'Konkurs', t_favs:'Sevimli', t_ai:'AI',
 all:'Hammasi', poster_missing:'Poster topilmadi', view:"Ko'rish", empty_t:"Hozircha o'yinlar yo'q", empty_p:"Tasdiqlangan o'yinlar shu yerda chiqadi. Tez orada qaytib keling.", nf_t:'Hech narsa topilmadi', nf_p:"Boshqa nom yozing yoki filtrni tozalang.", clear:'Filtrni tozalash', failed:"Yuklab bo'lmadi", retry:"Qayta urinish",
 dl:'📥 Botda yuklab olish', share:'Ulashish', downloads:'yuklash', views:"ko'rish", rate:'Baho bering', report:'⚠️ Ishlamayapti', report_ok:'Rahmat! Adminga xabar yuborildi', report_dup:'Bugun allaqachon xabar bergansiz', rated:'Rahmat! Baho saqlandi',
 fav_in:"Sevimlilarga qo'shildi", fav_out:"Sevimlilardan olib tashlandi", need_tg:'Telegram ichida oching', fav_none_t:"Hali sevimli yo'q", fav_none_p:"O'yin kartasidagi ☆ ni bosib qo'shing.", see_games:"O'yinlarni ko'rish",
 c_none_t:"Hozircha faol konkurs yo'q", c_none_p:"Yangi konkurs e'lon qilinsa, shu yerda chiqadi.", prize:'Sovrin', people:'kishi', winners:"g'olib", join:'Qatnashish', joined:'✅ Siz qatnashyapsiz', joined_ok:'Siz qatnashmoqdasiz! Omad 🍀', ended:'Yakunlandi', days:'kun',
 conds:'Shartlar', c_channel:'Kanalga obuna bo\'ling:', c_refs:"{n} ta do'st taklif qiling ({have}/{n})", open:'Ochish', bonus:"Har bir taklif qilingan do'st uchun +{n} imkoniyat",
 hello:"Salom! Men GameZone AI maslahatchisiman. O'yin tanlash yoki o'yin sirlari bo'yicha so'rang.", s1:"Menga o'yin tavsiya qil", s2:"Telefonim zaif, nima o'ynayman?", s3:"Do'stlar bilan o'ynash uchun o'yin", s4:"Kam joy oladigan o'yinlar",
 lock_h:"Avval kanallarga obuna bo'ling", lock_p:"Katalogdan foydalanish uchun quyidagi kanallarga obuna bo'lib, so'ng tekshiring.", check:'✅ Tekshirish', not_yet:"Hali obuna bo'lmadingiz", err:"Xatolik yuz berdi. Qayta urinib ko'ring", slow:"Internet sekin. Qayta urinib ko'ring.", offline:"Internetga ulanib bo'lmadi.", nobot:'Bot nomi topilmadi', newb:'Yangi', need_join:"Qatnashish uchun Telegram ichida oching"},
ru: {search_ph:'Введите название игры', s_new:'Новые', s_pop:'Популярные', hot:'Сейчас часто скачивают', latest:'Недавно добавленные', popular_t:'Популярные игры', results:'Результаты', more:'Показать ещё',
 h_contests:'Конкурсы', h_favs:'Избранное', h_ai:'AI-советник', new_chat:'Новый чат', ai_ph:'Напишите вопрос', t_games:'Игры', t_contests:'Конкурс', t_favs:'Избранное', t_ai:'AI',
 all:'Все', poster_missing:'Постер не найден', view:'Смотреть', empty_t:'Пока нет игр', empty_p:'Одобренные игры появятся здесь. Загляните позже.', nf_t:'Ничего не найдено', nf_p:'Введите другое название или сбросьте фильтр.', clear:'Сбросить фильтр', failed:'Не удалось загрузить', retry:'Повторить',
 dl:'📥 Скачать в боте', share:'Поделиться', downloads:'загрузок', views:'просмотров', rate:'Оцените', report:'⚠️ Не работает', report_ok:'Спасибо! Админ уведомлён', report_dup:'Вы уже сообщали сегодня', rated:'Спасибо! Оценка сохранена',
 fav_in:'Добавлено в избранное', fav_out:'Убрано из избранного', need_tg:'Откройте внутри Telegram', fav_none_t:'Избранного пока нет', fav_none_p:'Нажмите ☆ на карточке игры.', see_games:'К играм',
 c_none_t:'Нет активных конкурсов', c_none_p:'Новые конкурсы появятся здесь.', prize:'Приз', people:'чел.', winners:'победителей', join:'Участвовать', joined:'✅ Вы участвуете', joined_ok:'Вы участвуете! Удачи 🍀', ended:'Завершён', days:'дн.',
 conds:'Условия', c_channel:'Подпишитесь на канал:', c_refs:'Пригласите друзей: {n} ({have}/{n})', open:'Открыть', bonus:'За каждого приглашённого друга +{n} шанс',
 hello:'Привет! Я AI-советник GameZone. Спросите, во что поиграть или как пройти игру.', s1:'Посоветуй игру', s2:'Телефон слабый, во что играть?', s3:'Игра для друзей', s4:'Лёгкие игры',
 lock_h:'Сначала подпишитесь на каналы', lock_p:'Чтобы пользоваться каталогом, подпишитесь на каналы ниже и нажмите «Проверить».', check:'✅ Проверить', not_yet:'Вы ещё не подписались', err:'Произошла ошибка. Попробуйте ещё раз', slow:'Медленный интернет. Попробуйте ещё раз.', offline:'Нет подключения к интернету.', nobot:'Имя бота не найдено', newb:'Новое', need_join:'Откройте внутри Telegram, чтобы участвовать'},
en: {search_ph:'Type a game name', s_new:'New', s_pop:'Popular', hot:'Trending downloads', latest:'Recently added', popular_t:'Popular games', results:'Results', more:'Show more',
 h_contests:'Contests', h_favs:'Favorites', h_ai:'AI advisor', new_chat:'New chat', ai_ph:'Type your question', t_games:'Games', t_contests:'Contest', t_favs:'Favorites', t_ai:'AI',
 all:'All', poster_missing:'Poster not found', view:'View', empty_t:'No games yet', empty_p:'Approved games will appear here. Check back soon.', nf_t:'Nothing found', nf_p:'Try another name or clear the filter.', clear:'Clear filter', failed:"Couldn't load", retry:'Retry',
 dl:'📥 Download in bot', share:'Share', downloads:'downloads', views:'views', rate:'Rate it', report:'⚠️ Not working', report_ok:'Thanks! The admin was notified', report_dup:"You've already reported today", rated:'Thanks! Rating saved',
 fav_in:'Added to favorites', fav_out:'Removed from favorites', need_tg:'Open inside Telegram', fav_none_t:'No favorites yet', fav_none_p:'Tap ☆ on a game card.', see_games:'Browse games',
 c_none_t:'No active contests', c_none_p:'New contests will show up here.', prize:'Prize', people:'joined', winners:'winners', join:'Join', joined:"✅ You're in", joined_ok:"You're in! Good luck 🍀", ended:'Ended', days:'d',
 conds:'Conditions', c_channel:'Subscribe to the channel:', c_refs:'Invite {n} friends ({have}/{n})', open:'Open', bonus:'+{n} chance per invited friend',
 hello:"Hi! I'm the GameZone AI advisor. Ask what to play or how to beat a game.", s1:'Recommend a game', s2:'My phone is weak, what to play?', s3:'A game to play with friends', s4:'Lightweight games',
 lock_h:'Subscribe to the channels first', lock_p:'To use the catalog, subscribe to the channels below, then check.', check:'✅ Check', not_yet:"You haven't subscribed yet", err:'Something went wrong. Try again', slow:'Slow connection. Try again.', offline:'No internet connection.', nobot:'Bot name not found', newb:'New', need_join:'Open inside Telegram to join'},
};
const detect = () => { const c = (tg?.initDataUnsafe?.user?.language_code || navigator.language || '').slice(0, 2); return c === 'ru' ? 'ru' : c === 'en' ? 'en' : 'uz'; };
let lang = (() => { try { return localStorage.getItem('gz_lang'); } catch { return null; } })();
if (!I[lang]) lang = detect();
const t = (k, v = {}) => (I[lang][k] ?? I.uz[k] ?? k).replace(/\{(\w+)\}/g, (_, n) => v[n] ?? '');
function applyI18n() {
  document.documentElement.lang = lang;
  $$('[data-i18n]').forEach(e => e.textContent = t(e.dataset.i18n));
  $$('[data-i18n-ph]').forEach(e => e.placeholder = t(e.dataset.i18nPh));
  $('#langbtn').textContent = '🌐 ' + lang.toUpperCase();
}
function nextLang() {
  lang = {uz: 'ru', ru: 'en', en: 'uz'}[lang];
  try { localStorage.setItem('gz_lang', lang); } catch {}
  applyI18n(); resetAI(); loadCats(); loadHome();
  const v = $$('.view').find(x => x.classList.contains('on'))?.id;
  if (v === 'v-contests') loadContests(); if (v === 'v-favs') loadFavs();
}

window.ph = () => `<div class="poster ph"><b>🎮</b><small>${esc(t('poster_missing'))}</small></div>`;

async function api(path, opt = {}) {
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 20000);
  try {
    const r = await fetch('/api' + path, {...opt, signal: ctl.signal,
      headers: {'Content-Type': 'application/json', 'X-Init-Data': tg?.initData || 'dev', 'X-Lang': lang, ...(opt.headers || {})}});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : t('err'));
    return d;
  } catch (e) {
    if (e.name === 'AbortError') throw new Error(t('slow'));
    if (e instanceof TypeError) throw new Error(t('offline'));
    throw e;
  } finally { clearTimeout(timer); }
}
const haptic = (x = 'light') => { try { tg?.HapticFeedback?.impactOccurred(x); } catch {} };
let toastT;
function toast(m) { const el = $('#toast'); el.textContent = m; el.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('show'), 2300); }
function openLink(url) { if (tg && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url); else window.open(url, '_blank'); }

/* ---------- kartalar ---------- */
const posterImg = (g, cls = '') => { const u = safeUrl(g.poster_url); return u ? `<img class="poster ${cls}" loading="lazy" src="${esc(u)}" alt="${esc(g.title)}" onerror="this.outerHTML=ph()">` : ph(); };
const tags = g => (g.categories || []).map(c => `${esc(c.icon)} ${esc(c.name)}`).join('  ');
const isNew = g => { const x = Date.parse((g.created_at || '').replace(' ', 'T') + 'Z'); return x && Date.now() - x < 3 * 864e5; };
const tile = g => `<article class="tile" data-id="${g.id}" tabindex="0">
  <div class="pw">${posterImg(g)}<button class="fav ${g.is_fav ? 'on' : ''}" data-fav="${g.id}" aria-label="★">${g.is_fav ? '★' : '☆'}</button>
  ${g.downloads ? `<span class="badge">📥 ${g.downloads}</span>` : ''}${isNew(g) ? `<span class="badge new">${esc(t('newb'))}</span>` : ''}</div>
  <h3>${esc(g.title)}</h3><div class="tags">${tags(g) || '&nbsp;'}</div></article>`;
const skeleton = n => Array.from({length: n}, () => '<div><div class="sk"></div></div>').join('');
const remember = list => list.forEach(g => S.byId[g.id] = g);
const descOf = g => { let d = (g.description || '').trim(); if (d.startsWith(g.title)) d = d.slice(g.title.length).trim(); return d || (g.categories || []).map(c => c.name).join(', ') || 'GameZone'; };

function renderHero(list) {
  const wrap = $('#hero-wrap');
  if (!list.length) { wrap.hidden = true; return; }
  wrap.hidden = false;
  $('#hero').innerHTML = list.map(g => `<button class="slide" data-id="${g.id}">${posterImg(g)}<div class="in"><h3>${esc(g.title)}</h3><p>${esc(descOf(g))}</p><span class="pill">${esc(t('view'))}</span></div></button>`).join('');
  $('#dots').innerHTML = list.map((_, i) => `<i class="${i ? '' : 'on'}"></i>`).join('');
}

/* ---------- bosh sahifa ---------- */
const PAGE = 24;
const fetchGames = off => api('/games?' + new URLSearchParams({q: S.q, category: S.cat, sort: S.sort, limit: PAGE, offset: off}));
const emptyBox = f => f
  ? `<div class="empty"><b>${esc(t('nf_t'))}</b>${esc(t('nf_p'))}<br><button class="pill" data-act="clear">${esc(t('clear'))}</button></div>`
  : `<div class="empty"><b>${esc(t('empty_t'))}</b>${esc(t('empty_p'))}</div>`;
async function loadHome() {
  const tok = ++S.tok, filtered = !!(S.q || S.cat);
  S.offset = 0;
  $('#hero-wrap').hidden = filtered || $('#hero').children.length === 0;
  $('#rail-wrap').hidden = true; $('#more').hidden = true;
  $('#grid').innerHTML = skeleton(4);
  $('#grid-title').textContent = filtered ? t('results') : (S.sort === 'popular' ? t('popular_t') : t('latest'));
  try {
    const list = await fetchGames(0);
    if (tok !== S.tok) return;
    remember(list);
    if (!filtered) {
      const [latest, pop] = await Promise.all([api('/games?sort=new&limit=5'), api('/games?sort=popular&limit=8')]);
      if (tok !== S.tok) return;
      remember(latest); remember(pop);
      renderHero(latest.filter(g => g.poster_url).slice(0, 5));
      const hot = pop.filter(g => g.downloads > 0);
      $('#rail-wrap').hidden = hot.length < 2;
      $('#rail').innerHTML = hot.map(tile).join('');
    }
    $('#grid').innerHTML = list.length ? list.map(tile).join('') : emptyBox(filtered);
    $('#more').hidden = list.length < PAGE;
  } catch (e) {
    if (tok !== S.tok) return;
    $('#grid').innerHTML = `<div class="empty"><b>${esc(t('failed'))}</b>${esc(e.message)}<br><button class="pill" data-act="reload">${esc(t('retry'))}</button></div>`;
  }
}
async function loadMore(btn) {
  btn.disabled = true;
  try { S.offset += PAGE; const list = await fetchGames(S.offset); remember(list); $('#grid').insertAdjacentHTML('beforeend', list.map(tile).join('')); $('#more').hidden = list.length < PAGE; }
  catch (e) { S.offset -= PAGE; toast(e.message); }
  btn.disabled = false;
}
async function loadCats() {
  try { const cats = await api('/categories');
    $('#cats').innerHTML = `<button class="cat ${S.cat ? '' : 'on'}" data-slug="">${esc(t('all'))}</button>` + cats.map(c => `<button class="cat ${S.cat === c.slug ? 'on' : ''}" data-slug="${esc(c.slug)}">${esc(c.icon)} ${esc(c.name)}</button>`).join('');
  } catch {}
}

/* ---------- o'yin oynasi ---------- */
const starsHtml = g => {
  if (!S.cfg.features?.ratings) return '';
  const my = g.my_rating || 0;
  return `<div class="stars">${[1, 2, 3, 4, 5].map(n => `<button class="${n <= my ? 'on' : ''}" data-rate="${n}" aria-label="${n}">${n <= my ? '★' : '☆'}</button>`).join('')}<span>${g.rating_count ? `⭐ ${g.rating} (${g.rating_count})` : esc(t('rate'))}</span></div>`;
};
function sheetHtml(g) {
  const link = S.cfg.bot ? `https://t.me/${S.cfg.bot}?start=g_${g.id}` : '';
  return `<div class="s-poster"><button class="close" data-close aria-label="✕">✕</button>${posterImg(g)}</div>
  <div class="s-body"><h2>${esc(g.title)}</h2>
  <div class="chips">${(g.categories || []).map(c => `<span>${esc(c.icon)} ${esc(c.name)}</span>`).join('')}</div>
  <div class="stats"><span>📥 ${g.downloads || 0} ${esc(t('downloads'))}</span><span>👁 ${g.views || 0} ${esc(t('views'))}</span></div>
  <div class="desc">${esc(descOf(g))}</div>${starsHtml(g)}
  <div class="row"><button class="btn" data-dl="${g.id}">${esc(t('dl'))}</button>
  <button class="btn ghost" data-fav="${g.id}" aria-label="★">${g.is_fav ? '★' : '☆'}</button>
  <button class="btn ghost" data-share="${esc(link)}" aria-label="${esc(t('share'))}">↗</button></div>
  ${S.cfg.features?.ratings ? `<div class="row" style="margin-top:10px"><button class="btn ghost wide" data-report="${g.id}">${esc(t('report'))}</button></div>` : ''}</div>`;
}
async function openSheet(id) {
  const g = S.byId[id]; if (!g) return;
  S.cur = g; haptic();
  $('#sheet-body').innerHTML = sheetHtml(g);
  $('#sheet').classList.add('open'); $('#sheet').setAttribute('aria-hidden', 'false');
  try { tg?.BackButton?.show(); } catch {}
  try { const f = await api('/games/' + id); S.byId[id] = f; if (S.cur?.id === id) { S.cur = f; $('#sheet-body').innerHTML = sheetHtml(f); } } catch {}
}
function closeSheet() { $('#sheet').classList.remove('open'); $('#sheet').setAttribute('aria-hidden', 'true'); try { tg?.BackButton?.hide(); } catch {} }

async function toggleFav(id) {
  if (!S.me?.user) return toast(t('need_tg'));
  try {
    const r = await api(`/games/${id}/favorite`, {method: 'POST'});
    haptic('medium'); if (S.byId[id]) S.byId[id].is_fav = r.fav;
    $$(`[data-fav="${id}"]`).forEach(b => { b.classList.toggle('on', r.fav); b.textContent = r.fav ? '★' : '☆'; });
    toast(r.fav ? t('fav_in') : t('fav_out'));
    if ($('#v-favs').classList.contains('on')) loadFavs();
  } catch (e) { toast(e.message); }
}
async function rateGame(n) {
  if (!S.me?.user) return toast(t('need_tg'));
  try {
    const r = await api(`/games/${S.cur.id}/rate`, {method: 'POST', body: JSON.stringify({stars: n})});
    Object.assign(S.cur, r); S.byId[S.cur.id] = S.cur; $('.stars').outerHTML = starsHtml(S.cur); haptic('medium'); toast(t('rated'));
  } catch (e) { toast(e.message); }
}
async function reportGame(id) {
  if (!S.me?.user) return toast(t('need_tg'));
  try { const r = await api(`/games/${id}/report`, {method: 'POST'}); toast(r.dup ? t('report_dup') : t('report_ok')); } catch (e) { toast(e.message); }
}

/* ---------- konkurslar ---------- */
const condHtml = c => {
  const mark = c.ok === null || c.ok === undefined ? '' : (c.ok ? '✅ ' : '❌ ');
  const open = c.link ? `<button class="lnk" data-open="${esc(c.link)}">${esc(t('open'))}</button>` : '';
  if (c.kind === 'channel') return `<li>${mark}📢 ${esc(t('c_channel'))} <b>${esc(c.title)}</b>${open}</li>`;
  if (c.kind === 'refs') return `<li>${mark}👥 ${esc(t('c_refs', {n: c.value, have: c.have}))}</li>`;
  if (c.kind === 'link') return `<li>🔗 ${esc(c.text)}${open}</li>`;
  return `<li>ℹ️ ${esc(c.text)}</li>`;
};
async function loadContests() {
  const box = $('#contests'); box.innerHTML = '<div class="sk" style="aspect-ratio:2/1"></div>';
  try {
    const list = await api('/contests');
    box.innerHTML = list.length ? list.map(c => `<article class="contest">
      <h3>${esc(c.title)}</h3>${c.description ? `<p>${esc(c.description)}</p>` : ''}
      <div class="prize">🎁 ${esc(c.prize || t('prize'))}</div>
      ${c.conditions.length ? `<ul class="conds">${c.conditions.map(condHtml).join('')}</ul>` : ''}
      ${c.ref_bonus ? `<div class="bonus">🎟 ${esc(t('bonus', {n: c.ref_bonus}))}</div>` : ''}
      <div class="meta"><span>👥 ${c.entries} ${esc(t('people'))} · ${c.winners} ${esc(t('winners'))}</span><span class="cd" data-end="${esc(c.ends_at)}"></span></div>
      <button class="btn" data-join="${c.id}" ${c.joined ? 'disabled' : ''}>${esc(c.joined ? t('joined') : t('join'))}</button></article>`).join('')
      : `<div class="empty"><b>${esc(t('c_none_t'))}</b>${esc(t('c_none_p'))}</div>`;
    tick();
  } catch (e) { box.innerHTML = `<div class="empty"><b>${esc(t('failed'))}</b>${esc(e.message)}</div>`; }
}
function tick() {
  $$('.cd').forEach(el => {
    const ms = new Date(el.dataset.end) - Date.now(); if (isNaN(ms)) return;
    if (ms <= 0) { el.textContent = t('ended'); return; }
    const s = Math.floor(ms / 1000), d = Math.floor(s / 86400), p = n => String(n).padStart(2, '0');
    el.textContent = `${d ? d + ' ' + t('days') + ' ' : ''}${p(Math.floor(s % 86400 / 3600))}:${p(Math.floor(s % 3600 / 60))}:${p(s % 60)}`;
  });
}
setInterval(tick, 1000);
async function joinContest(id, btn) {
  if (!S.me?.user) return toast(t('need_join'));
  btn.disabled = true;
  try { await api(`/contests/${id}/join`, {method: 'POST'}); haptic('heavy'); toast(t('joined_ok')); }
  catch (e) { toast(e.message); }
  loadContests();
}

/* ---------- sevimlilar ---------- */
async function loadFavs() {
  const box = $('#favs');
  if (!S.me?.user) { box.innerHTML = `<div class="empty"><b>${esc(t('need_tg'))}</b></div>`; return; }
  box.innerHTML = skeleton(2);
  try { const list = await api('/games?fav=1&limit=100'); remember(list);
    box.innerHTML = list.length ? list.map(tile).join('') : `<div class="empty"><b>${esc(t('fav_none_t'))}</b>${esc(t('fav_none_p'))}<br><button class="pill" data-v="home">${esc(t('see_games'))}</button></div>`;
  } catch (e) { box.innerHTML = `<div class="empty"><b>${esc(t('failed'))}</b>${esc(e.message)}</div>`; }
}

/* ---------- AI ---------- */
function addBubble(text, cls) { const el = document.createElement('div'); el.className = 'bub ' + cls; el.textContent = text; $('#chat').appendChild(el); el.scrollIntoView({block: 'end', behavior: 'smooth'}); return el; }
async function sendAI(text) {
  text = (text || $('#ai-in').value).trim(); if (!text) return;
  $('#ai-in').value = ''; $('#sugg').hidden = true;
  addBubble(text, 'me2'); S.ai.push({role: 'user', content: text});
  const el = addBubble('', 'bot typing'); el.innerHTML = '<span></span><span></span><span></span>';
  try { const r = await api('/ai', {method: 'POST', body: JSON.stringify({messages: S.ai.slice(-8)})});
    el.className = 'bub bot' + (r.fallback ? ' fb' : ''); el.textContent = r.reply; S.ai.push({role: 'assistant', content: r.reply});
  } catch (e) { el.className = 'bub bot err'; el.textContent = e.message; S.ai.pop(); }
}
function resetAI() { S.ai = []; $('#chat').innerHTML = ''; initAI(); }
function initAI() { $('#sugg').hidden = false; addBubble(t('hello'), 'bot'); $('#sugg').innerHTML = ['s1', 's2', 's3', 's4'].map(k => `<button>${esc(t(k))}</button>`).join(''); }

/* ---------- navigatsiya ---------- */
function show(v) {
  $$('.view').forEach(x => x.classList.toggle('on', x.id === 'v-' + v));
  $$('.dock button').forEach(b => b.classList.toggle('on', b.dataset.v === v));
  haptic(); window.scrollTo({top: 0});
  if (v === 'contests') loadContests(); if (v === 'favs') loadFavs();
}
function lockScreen(missing) {
  const el = $('#lock'); el.hidden = false;
  el.innerHTML = `<div class="box"><div class="ic">🔒</div><h2>${esc(t('lock_h'))}</h2><p>${esc(t('lock_p'))}</p>
  ${missing.map(m => `<button class="btn ghost" data-open="${esc(m.link)}">📢 ${esc(m.title)}</button>`).join('')}
  <button class="btn" data-act="recheck">${esc(t('check'))}</button></div>`;
}
document.addEventListener('click', e => {
  const el = e.target.closest('button, .tile, [data-close]'); if (!el) return;
  const d = el.dataset;
  if (el.id === 'langbtn') return nextLang();
  if (d.fav) { e.stopPropagation(); return toggleFav(+d.fav); }
  if (d.close !== undefined) return closeSheet();
  if (d.dl) { const l = S.cfg.bot && `https://t.me/${S.cfg.bot}?start=g_${d.dl}`; haptic('medium'); return l ? openLink(l) : toast(t('nobot')); }
  if (d.share) return d.share ? openLink('https://t.me/share/url?url=' + encodeURIComponent(d.share) + '&text=' + encodeURIComponent(S.cur?.title || '')) : null;
  if (d.rate) return rateGame(+d.rate);
  if (d.report) return reportGame(+d.report);
  if (d.join) return joinContest(+d.join, el);
  if (d.open) return openLink(d.open);
  if (d.act === 'recheck') return recheck();
  if (d.act === 'reload') return loadHome();
  if (d.act === 'more') return loadMore(el);
  if (d.act === 'newchat') return resetAI();
  if (d.act === 'clear') { S.q = ''; S.cat = ''; $('#q').value = ''; loadCats(); return loadHome(); }
  if (d.v) return show(d.v);
  if (d.slug !== undefined && el.classList.contains('cat')) { S.cat = d.slug; $$('.cat').forEach(c => c.classList.toggle('on', c === el)); haptic(); return loadHome(); }
  if (d.sort) { S.sort = d.sort; $$('.seg button').forEach(b => b.classList.toggle('on', b === el)); return loadHome(); }
  if (el.closest('#sugg')) return sendAI(el.textContent);
  if (el.matches('.tile, .slide') && d.id) return openSheet(+d.id);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); if (e.key === 'Enter' && e.target.matches('.tile')) openSheet(+e.target.dataset.id); });
async function recheck() {
  try { S.me = await api('/me'); } catch {}
  if (S.me?.locked) { toast(t('not_yet')); lockScreen(S.me.missing); } else { $('#lock').hidden = true; boot(); }
}
let qT;
$('#q').addEventListener('input', e => { clearTimeout(qT); qT = setTimeout(() => { S.q = e.target.value.trim(); loadHome(); }, 300); });
$('#ai-send').addEventListener('click', () => sendAI());
$('#ai-in').addEventListener('keydown', e => { if (e.key === 'Enter') sendAI(); });
$('#hero').addEventListener('scroll', () => { const h = $('#hero'), i = Math.round(h.scrollLeft / (h.firstElementChild?.offsetWidth + 12 || 1)); $$('#dots i').forEach((x, k) => x.classList.toggle('on', k === i)); }, {passive: true});

/* pastga svayp bilan yopish */
(() => {
  const panel = $('#sheet .panel'); let y0 = null, dy = 0;
  panel.addEventListener('touchstart', e => { if (panel.scrollTop <= 0) { y0 = e.touches[0].clientY; dy = 0; panel.style.transition = 'none'; } }, {passive: true});
  panel.addEventListener('touchmove', e => { if (y0 === null) return; dy = Math.max(0, e.touches[0].clientY - y0); panel.style.transform = `translateY(${dy}px)`; }, {passive: true});
  panel.addEventListener('touchend', () => { if (y0 === null) return; panel.style.transition = ''; panel.style.transform = ''; if (dy > 110) closeSheet(); y0 = null; });
})();
/* karusel avto-aylanishi */
let heroTouch = 0;
$('#hero').addEventListener('touchstart', () => heroTouch = Date.now(), {passive: true});
setInterval(() => {
  const h = $('#hero');
  if (!h.children.length || Date.now() - heroTouch < 9000 || !$('#v-home').classList.contains('on') || $('#sheet').classList.contains('open')) return;
  const w = h.firstElementChild.offsetWidth + 12, i = Math.round(h.scrollLeft / w);
  h.scrollTo({left: ((i + 1) % h.children.length) * w, behavior: 'smooth'});
}, 5000);
window.addEventListener('unhandledrejection', e => { e.preventDefault(); toast(t('err')); });

let booted = false;
function boot() { if (booted) return; booted = true; loadCats(); loadHome(); initAI(); }
async function init() {
  applyI18n();
  if (tg) { tg.ready(); tg.expand(); try { tg.setHeaderColor('#0b0920'); tg.setBackgroundColor('#0b0920'); tg.BackButton.onClick(closeSheet); } catch {} }
  const [cfg, me] = await Promise.all([api('/config').catch(() => ({features: {}})), api('/me').catch(() => ({}))]);
  S.cfg = cfg; S.me = me;
  if (!cfg.features?.contests) $('#tab-contests').hidden = true;
  if (!cfg.features?.ai) $('#tab-ai').hidden = true;
  if (me.user) { const m = $('#me'); m.hidden = false; m.innerHTML = `<b>${me.user.photo ? `<img src="${esc(safeUrl(me.user.photo))}" alt="">` : esc((me.user.name || '?')[0])}</b>`; }
  if (me.locked) return lockScreen(me.missing);
  boot();
}
init();
