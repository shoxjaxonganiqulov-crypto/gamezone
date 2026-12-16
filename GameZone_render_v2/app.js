const tg = window.Telegram?.WebApp;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^https?:\/\//i.test(u || '') ? u : '';
const S = {cat: '', sort: 'new', q: '', cfg: {features: {}}, me: null, byId: {}, ai: [], cur: null};

window.ph = () => '<div class="poster ph"><b>🎮</b><small>Poster topilmadi</small></div>';

async function api(path, opt = {}) {
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 20000);
  try {
    const r = await fetch('/api' + path, {
      ...opt, signal: ctl.signal,
      headers: {'Content-Type': 'application/json', 'X-Init-Data': tg?.initData || 'dev', ...(opt.headers || {})},
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Xatolik yuz berdi');
    return d;
  } catch (e) {
    if (e.name === 'AbortError') throw new Error("Internet sekin. Qayta urinib ko'ring.");
    if (e instanceof TypeError) throw new Error("Internetga ulanib bo'lmadi.");
    throw e;
  } finally { clearTimeout(timer); }
}
const haptic = (t = 'light') => { try { tg?.HapticFeedback?.impactOccurred(t); } catch {} };
let toastT;
function toast(m) {
  const el = $('#toast'); el.textContent = m; el.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('show'), 2300);
}
function openLink(url) {
  if (tg && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url); else window.open(url, '_blank');
}

/* ---------- kartalar ---------- */
const posterImg = (g, cls = '') => {
  const u = safeUrl(g.poster_url);
  return u ? `<img class="poster ${cls}" loading="lazy" src="${esc(u)}" alt="${esc(g.title)}" onerror="this.outerHTML=ph()">` : ph();
};
const tags = g => (g.categories || []).map(c => `${esc(c.icon)} ${esc(c.name)}`).join('  ');
const isNew = g => { const t = Date.parse((g.created_at || '').replace(' ', 'T') + 'Z'); return t && Date.now() - t < 3 * 864e5; };
const tile = g => `<article class="tile" data-id="${g.id}" tabindex="0">
  <div class="pw">${posterImg(g)}<button class="fav ${g.is_fav ? 'on' : ''}" data-fav="${g.id}" aria-label="Sevimli">${g.is_fav ? '★' : '☆'}</button>
  ${g.downloads ? `<span class="badge">📥 ${g.downloads}</span>` : ''}${isNew(g) ? '<span class="badge new">Yangi</span>' : ''}</div>
  <h3>${esc(g.title)}</h3><div class="tags">${tags(g) || '&nbsp;'}</div></article>`;
const skeleton = n => Array.from({length: n}, () => '<div><div class="sk"></div></div>').join('');
const remember = list => list.forEach(g => S.byId[g.id] = g);

/* ---------- bosh sahifa ---------- */
function renderHero(list) {
  const wrap = $('#hero-wrap');
  if (!list.length) { wrap.hidden = true; return; }
  wrap.hidden = false;
  $('#hero').innerHTML = list.map(g => `<button class="slide" data-id="${g.id}">${posterImg(g)}
    <div class="in"><h3>${esc(g.title)}</h3><p>${esc(descOf(g))}</p><span class="pill">Ko'rish</span></div></button>`).join('');
  $('#dots').innerHTML = list.map((_, i) => `<i class="${i ? '' : 'on'}"></i>`).join('');
}
function descOf(g) {
  let d = (g.description || '').trim();
  if (d.startsWith(g.title)) d = d.slice(g.title.length).trim();
  return d || (g.categories || []).map(c => c.name).join(', ') || 'GameZone tanlovi';
}

const PAGE = 24;
const fetchGames = off => api('/games?' + new URLSearchParams({q: S.q, category: S.cat, sort: S.sort, limit: PAGE, offset: off}));
async function loadHome() {
  const tok = S.tok = (S.tok || 0) + 1, filtered = !!(S.q || S.cat);
  S.offset = 0;
  $('#hero-wrap').hidden = filtered || $('#hero').children.length === 0;
  $('#rail-wrap').hidden = true; $('#more').hidden = true;
  $('#grid').innerHTML = skeleton(4);
  $('#grid-title').textContent = filtered ? 'Natijalar' : (S.sort === 'popular' ? "Mashhur o'yinlar" : "So'nggi qo'shilganlar");
  try {
    const list = await fetchGames(0);
    if (tok !== S.tok) return;   // eskirgan javob
    remember(list);
    if (!filtered) {
      const [latest, pop] = await Promise.all([api('/games?sort=new&limit=5'), api('/games?sort=popular&limit=8')]);
      if (tok !== S.tok) return;
      remember(latest); remember(pop);
      renderHero(latest.filter(g => g.poster_url).slice(0, 5));
      const hot = pop.filter(g => g.downloads > 0);
      $('#rail-wrap').hidden = hot.length < 2;
      $('#rail').innerHTML = hot.map(tile).join('');
    } else $('#grid-title').textContent = list.length ? `Natijalar: ${list.length}${list.length === PAGE ? '+' : ''} ta` : 'Natijalar';
    $('#grid').innerHTML = list.length ? list.map(tile).join('') : emptyBox(filtered);
    $('#more').hidden = list.length < PAGE;
  } catch (e) {
    if (tok !== S.tok) return;
    $('#grid').innerHTML = `<div class="empty"><b>Yuklab bo'lmadi</b>${esc(e.message)}<br><button class="pill" data-act="reload">Qayta urinish</button></div>`;
  }
}
async function loadMore(btn) {
  btn.disabled = true;
  try {
    S.offset += PAGE;
    const list = await fetchGames(S.offset); remember(list);
    $('#grid').insertAdjacentHTML('beforeend', list.map(tile).join(''));
    $('#more').hidden = list.length < PAGE;
  } catch (e) { S.offset -= PAGE; toast(e.message); }
  btn.disabled = false;
}
const emptyBox = filtered => filtered
  ? `<div class="empty"><b>Hech narsa topilmadi</b>Boshqa nom yozing yoki filtrni tozalang.<br><button class="pill" data-act="clear">Filtrni tozalash</button></div>`
  : `<div class="empty"><b>Hozircha o'yinlar yo'q</b>Tasdiqlangan o'yinlar shu yerda chiqadi. Tez orada qaytib keling.</div>`;

async function loadCats() {
  try {
    const cats = await api('/categories');
    $('#cats').innerHTML = `<button class="cat on" data-slug="">Hammasi</button>` +
      cats.map(c => `<button class="cat" data-slug="${esc(c.slug)}">${esc(c.icon)} ${esc(c.name)}</button>`).join('');
  } catch {}
}

/* ---------- batafsil oynasi ---------- */
function sheetHtml(g) {
  const link = S.cfg.bot ? `https://t.me/${S.cfg.bot}?start=g_${g.id}` : '';
  return `<div class="s-poster"><button class="close" data-close aria-label="Yopish">✕</button>${posterImg(g)}</div>
  <div class="s-body"><h2>${esc(g.title)}</h2>
  <div class="chips">${(g.categories || []).map(c => `<span>${esc(c.icon)} ${esc(c.name)}</span>`).join('')}</div>
  <div class="stats"><span>📥 ${g.downloads || 0} yuklash</span><span>👁 ${g.views || 0} ko'rish</span></div>
  <div class="desc">${esc(descOf(g))}</div>
  <div class="row"><button class="btn" data-dl="${g.id}">📥 Botda yuklab olish</button>
  <button class="btn ghost" data-fav="${g.id}" aria-label="Sevimli">${g.is_fav ? '★' : '☆'}</button>
  <button class="btn ghost" data-share="${esc(link)}" aria-label="Ulashish">↗</button></div></div>`;
}
async function openSheet(id) {
  const g = S.byId[id]; if (!g) return;
  S.cur = g; haptic();
  $('#sheet-body').innerHTML = sheetHtml(g);
  $('#sheet').classList.add('open'); $('#sheet').setAttribute('aria-hidden', 'false');
  try { tg?.BackButton?.show(); } catch {}
  try { const f = await api('/games/' + id); S.byId[id] = f; if (S.cur?.id === id) $('#sheet-body').innerHTML = sheetHtml(f); } catch {}
}
function closeSheet() {
  $('#sheet').classList.remove('open'); $('#sheet').setAttribute('aria-hidden', 'true');
  try { tg?.BackButton?.hide(); } catch {}
}

async function toggleFav(id) {
  if (!S.me?.user) return toast('Sevimlilar uchun Telegram ichida oching');
  try {
    const r = await api(`/games/${id}/favorite`, {method: 'POST'});
    haptic('medium');
    if (S.byId[id]) S.byId[id].is_fav = r.fav;
    $$(`[data-fav="${id}"]`).forEach(b => { b.classList.toggle('on', r.fav); b.textContent = r.fav ? '★' : '☆'; });
    toast(r.fav ? 'Sevimlilarga qo\'shildi' : 'Sevimlilardan olib tashlandi');
    if ($('#v-favs').classList.contains('on')) loadFavs();
  } catch (e) { toast(e.message); }
}

/* ---------- konkurslar ---------- */
async function loadContests() {
  const box = $('#contests'); box.innerHTML = '<div class="sk" style="aspect-ratio:2/1"></div>';
  try {
    const list = await api('/contests');
    box.innerHTML = list.length ? list.map(c => `<article class="contest">
      <h3>${esc(c.title)}</h3>${c.description ? `<p>${esc(c.description)}</p>` : ''}
      <div class="prize">🎁 ${esc(c.prize || 'Sovrin')}</div>
      <div class="meta"><span>👥 ${c.entries} kishi · ${c.winners} g'olib</span><span class="cd" data-end="${esc(c.ends_at)}"></span></div>
      <button class="btn" data-join="${c.id}" ${c.joined ? 'disabled' : ''}>${c.joined ? '✅ Siz qatnashyapsiz' : 'Qatnashish'}</button></article>`).join('')
      : `<div class="empty"><b>Hozircha faol konkurs yo'q</b>Yangi konkurs e'lon qilinsa, shu yerda chiqadi.</div>`;
    tick();
  } catch (e) { box.innerHTML = `<div class="empty"><b>Yuklab bo'lmadi</b>${esc(e.message)}</div>`; }
}
function tick() {
  $$('.cd').forEach(el => {
    const ms = new Date(el.dataset.end) - Date.now();
    if (isNaN(ms)) return;
    if (ms <= 0) { el.textContent = 'Yakunlandi'; return; }
    const s = Math.floor(ms / 1000), d = Math.floor(s / 86400);
    const p = n => String(n).padStart(2, '0');
    el.textContent = `${d ? d + ' kun ' : ''}${p(Math.floor(s % 86400 / 3600))}:${p(Math.floor(s % 3600 / 60))}:${p(s % 60)}`;
  });
}
setInterval(tick, 1000);

/* ---------- sevimlilar ---------- */
async function loadFavs() {
  const box = $('#favs');
  if (!S.me?.user) { box.innerHTML = `<div class="empty"><b>Telegram ichida oching</b>Sevimlilar akkauntingizga bog'lanadi.</div>`; return; }
  box.innerHTML = skeleton(2);
  try {
    const list = await api('/games?fav=1&limit=100'); remember(list);
    box.innerHTML = list.length ? list.map(tile).join('')
      : `<div class="empty"><b>Hali sevimli yo'q</b>O'yin kartasidagi ☆ ni bosib qo'shing.<br><button class="pill" data-v="home">O'yinlarni ko'rish</button></div>`;
  } catch (e) { box.innerHTML = `<div class="empty"><b>Yuklab bo'lmadi</b>${esc(e.message)}</div>`; }
}

/* ---------- AI ---------- */
const SUGG = ['Menga o\'yin tavsiya qil', 'Telefonim zaif, nima o\'ynayman?', 'Do\'stlar bilan o\'ynash uchun o\'yin', 'Kam joy oladigan o\'yinlar'];
function addBubble(text, cls) {
  const el = document.createElement('div'); el.className = 'bub ' + cls; el.textContent = text;
  $('#chat').appendChild(el); el.scrollIntoView({block: 'end', behavior: 'smooth'}); return el;
}
async function sendAI(text) {
  text = (text || $('#ai-in').value).trim(); if (!text) return;
  $('#ai-in').value = ''; $('#sugg').hidden = true;
  addBubble(text, 'me2'); S.ai.push({role: 'user', content: text});
  const t = addBubble('', 'bot typing'); t.innerHTML = '<span></span><span></span><span></span>';
  try {
    const r = await api('/ai', {method: 'POST', body: JSON.stringify({messages: S.ai.slice(-8)})});
    t.className = 'bub bot' + (r.fallback ? ' fb' : ''); t.textContent = r.reply; S.ai.push({role: 'assistant', content: r.reply});
  } catch (e) { t.className = 'bub bot err'; t.textContent = e.message; S.ai.pop(); }
}
function resetAI() { S.ai = []; $('#chat').innerHTML = ''; initAI(); }
function initAI() {
  $('#sugg').hidden = false;
  addBubble('Salom! Men GameZone AI maslahatchisiman. O\'yin tanlash yoki o\'yin sirlari bo\'yicha so\'rang.', 'bot');
  $('#sugg').innerHTML = SUGG.map(s => `<button>${esc(s)}</button>`).join('');
}

/* ---------- navigatsiya ---------- */
function show(v) {
  $$('.view').forEach(x => x.classList.toggle('on', x.id === 'v-' + v));
  $$('.dock button').forEach(b => b.classList.toggle('on', b.dataset.v === v));
  haptic(); window.scrollTo({top: 0});
  if (v === 'contests') loadContests();
  if (v === 'favs') loadFavs();
}

function lockScreen(missing) {
  const el = $('#lock'); el.hidden = false;
  el.innerHTML = `<div class="box"><div class="ic">🔒</div><h2>Avval kanallarga obuna bo'ling</h2>
  <p>Katalogdan foydalanish uchun quyidagi kanallarga obuna bo'lib, so'ng tekshiring.</p>
  ${missing.map(m => `<button class="btn ghost" data-open="${esc(m.link)}">📢 ${esc(m.title)}</button>`).join('')}
  <button class="btn" data-act="recheck">✅ Tekshirish</button></div>`;
}

document.addEventListener('click', e => {
  const t = e.target.closest('button, .tile, [data-close]'); if (!t) return;
  const d = t.dataset;
  if (d.fav) { e.stopPropagation(); return toggleFav(+d.fav); }
  if (d.close !== undefined) return closeSheet();
  if (d.dl) { const l = S.cfg.bot && `https://t.me/${S.cfg.bot}?start=g_${d.dl}`; haptic('medium'); return l ? openLink(l) : toast('Bot nomi topilmadi'); }
  if (d.share) return d.share ? openLink('https://t.me/share/url?url=' + encodeURIComponent(d.share) + '&text=' + encodeURIComponent(S.cur?.title || '')) : null;
  if (d.join) return joinContest(+d.join, t);
  if (d.open) return openLink(d.open);
  if (d.act === 'recheck') return recheck();
  if (d.act === 'reload') return loadHome();
  if (d.act === 'more') return loadMore(t);
  if (d.act === 'newchat') return resetAI();
  if (d.act === 'clear') { S.q = ''; S.cat = ''; $('#q').value = ''; $$('.cat').forEach(c => c.classList.toggle('on', !c.dataset.slug)); return loadHome(); }
  if (d.v) return show(d.v);
  if (d.slug !== undefined && t.classList.contains('cat')) {
    S.cat = d.slug; $$('.cat').forEach(c => c.classList.toggle('on', c === t)); haptic(); return loadHome();
  }
  if (d.sort) { S.sort = d.sort; $$('.seg button').forEach(b => b.classList.toggle('on', b === t)); return loadHome(); }
  if (t.closest('#sugg')) return sendAI(t.textContent);
  if (t.matches('.tile, .slide') && d.id) return openSheet(+d.id);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); if (e.key === 'Enter' && e.target.matches('.tile')) openSheet(+e.target.dataset.id); });

async function joinContest(id, btn) {
  if (!S.me?.user) return toast('Qatnashish uchun Telegram ichida oching');
  btn.disabled = true;
  try { await api(`/contests/${id}/join`, {method: 'POST'}); haptic('heavy'); toast('Siz qatnashmoqdasiz! Omad 🍀'); loadContests(); }
  catch (e) { btn.disabled = false; toast(e.message); }
}
async function recheck() {
  try { S.me = await api('/me'); } catch {}
  if (S.me?.locked) { toast('Hali obuna bo\'lmadingiz'); lockScreen(S.me.missing); } else { $('#lock').hidden = true; boot(); }
}

let qT;
$('#q').addEventListener('input', e => { clearTimeout(qT); qT = setTimeout(() => { S.q = e.target.value.trim(); loadHome(); }, 300); });
$('#ai-send').addEventListener('click', () => sendAI());
$('#ai-in').addEventListener('keydown', e => { if (e.key === 'Enter') sendAI(); });
$('#hero').addEventListener('scroll', () => {
  const i = Math.round($('#hero').scrollLeft / ($('#hero').firstElementChild?.offsetWidth + 12 || 1));
  $$('#dots i').forEach((d, k) => d.classList.toggle('on', k === i));
}, {passive: true});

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

window.addEventListener('unhandledrejection', e => { e.preventDefault(); toast("Xatolik yuz berdi. Qayta urinib ko'ring"); });

let booted = false;
async function boot() {
  if (booted) return; booted = true;
  loadCats(); loadHome(); initAI();
}
async function init() {
  if (tg) {
    tg.ready(); tg.expand();
    try { tg.setHeaderColor('#0b0920'); tg.setBackgroundColor('#0b0920'); tg.BackButton.onClick(closeSheet); } catch {}
  }
  const [cfg, me] = await Promise.all([api('/config').catch(() => ({features: {}})), api('/me').catch(() => ({}))]);
  S.cfg = cfg; S.me = me;
  if (!cfg.features?.contests) $('#tab-contests').hidden = true;
  if (!cfg.features?.ai) $('#tab-ai').hidden = true;
  if (me.user) {
    const m = $('#me'); m.hidden = false;
    m.innerHTML = `<b>${me.user.photo ? `<img src="${esc(safeUrl(me.user.photo))}" alt="">` : esc((me.user.name || '?')[0])}</b>${esc(me.user.name)}`;
  }
  if (me.locked) return lockScreen(me.missing);
  boot();
}
init();
