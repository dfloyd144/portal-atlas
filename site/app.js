'use strict';
/* Everything shown comes from data/portal.json; outside text is only ever set as text, never as HTML.
   Every view and every filter is an address, so links, new tabs, refresh and the browser's back button all work. */
const $ = s => document.querySelector(s);
const meta = n => document.querySelector(`meta[name="${n}"]`).content;
const BASE = meta('base'), NAME = meta('application-name');
function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) n.append(c.nodeType ? c : document.createTextNode(c));
  return n;
}
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem('pa.' + k)) ?? d; } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem('pa.' + k, JSON.stringify(v)); } catch { /* private window */ } }
};
const safe = u => (/^https:\/\//.test(u || '') ? u : null);
const pct = p => (p >= 0.01 ? Math.round(p * 100) + '%' : '<1%');
const fold = s => s.normalize('NFKD').replace(/[\u0300-\u036f'’.]/g, '').toLowerCase();
const slug = s => fold(s).replace(/[^a-z0-9]+/g, '-');
const plural = (n, w) => `${n.toLocaleString()} ${w}${n === 1 ? '' : 's'}`;
const sr = t => el('span', { class: 'sr' }, t);

const POS = { QB: ['QB', 'quarterbacks'], RB: ['RB', 'running backs'], WR: ['WR', 'receivers'], TE: ['TE', 'tight ends'], OL: ['OL', 'offensive linemen'], DL: ['DL', 'defensive linemen'], LB: ['LB', 'linebackers'], DB: ['DB', 'defensive backs'], ST: ['K/P', 'kickers and punters'] };
const SHOW = { leaving: ['Leaving', ['portal', 'committed']], committed: ['Committed', ['committed']], rumored: ['Rumored', ['rumor']], staying: ['Staying', ['staying']], draft: ['NFL draft', ['draft']] };
const TAG = { committed: 'Committed', rumor: 'Rumored', staying: 'Staying', draft: 'NFL draft' };
const YEAR = { 1: 'Freshman', 2: 'Sophomore', 3: 'Junior', 4: 'Senior' };
const SORTS = { rating: 'Highest rated', chance: 'Best chance', covered: 'Most reported', latest: 'Latest news', newest: 'Newest to leave' };
let D = null, P = new Map(), BYSLUG = new Map(), SCHOOL = new Map(), F = null, more = false, size = 100;
const saved = new Set(store.get('watch', []));
let mine = store.get('mine', []);

const team = id => D.teams[id];
const teamName = p => (team(p.t) ? team(p.t).n : p.team);
const confOf = p => (team(p.t) ? team(p.t).conf : 'Below FBS');
const landP = (p, t) => (p.odds && p.odds[t]) || 0;
const rating = p => Math.min(99, Math.round(p.score));
const leaving = p => p.st === 'portal' || p.st === 'committed';
const playerUrl = p => `${BASE}player/${p.slug}/`;
const schoolUrl = t => `${BASE}school/${team(t).slug}/`;
const byRating = (a, b) => b.score - a.score;
function ago(iso) {
  const m = (Date.now() - new Date(iso)) / 6e4;
  if (m < 1) return 'just now';
  if (m < 60) return `${Math.round(m)} min ago`;
  if (m < 1440) return `${Math.round(m / 60)} hr ago`;
  if (m < 2880) return 'yesterday';
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}
const day = iso => new Date(iso).toLocaleDateString(undefined, { month: 'long', day: 'numeric' });

/* School colours do the decorating: a block with the school's letters, like a TV score box */
function paint(n, t) {
  const c = (team(t) || {}).c || '6b6b6b', [r, g, b] = [0, 2, 4].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  n.style.setProperty('--c', '#' + c); n.style.setProperty('--i', 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.32 ? '#111' : '#fff');
  return n;
}
const initials = s => s.split(/[\s-]+/).map(w => w[0]).join('').slice(0, 4).toUpperCase();
const bug = (t, name = '') => paint(el('span', { class: 'bug', 'aria-hidden': 'true' }, team(t) ? team(t).ab : initials(name || '–')), t);
const named = (t, name) => paint(el('span', { class: 'bug' }, team(t)?.n || name), t);   // the same block with the whole name in it
const stars = p => (p.stars ? el('span', { title: `${p.stars}-star recruit out of high school (ESPN)` }, `${p.stars}★ recruit`) : null);
const status = p => (TAG[p.st] ? el('span', { class: 'tag' }, TAG[p.st]) : null);

/* ---------- Addresses ---------- */
const home = f => {
  const q = new URLSearchParams(), put = (k, v) => v && q.set(k, v);
  if (f.show !== 'leaving') put('show', f.show);
  put('pos', f.pos.join(',').toLowerCase()); put('from', f.from && team(f.from).slug); put('to', f.to && team(f.to).slug); put('conf', f.conf.map(slug).join(',')); put('class', f.year.map(y => YEAR[y].toLowerCase()).join(','));
  put('stars', f.stars.join(',')); if (f.min) put('rating', f.min); if (f.linked) put('linked', 1); if (f.saved) put('saved', 1); if (f.sort && f.sort !== (f.to ? 'chance' : 'rating')) put('sort', f.sort); put('q', f.q.trim());
  return BASE + (q.size ? '?' + q.toString().replace(/%2C/g, ',') : '');
};
const schoolId = s => SCHOOL.get(s) || '';
function readFilters() {
  const q = new URLSearchParams(location.search), list = k => (q.get(k) || '').split(',').filter(Boolean), confs = confNames();
  const f = { show: SHOW[q.get('show')] ? q.get('show') : 'leaving', pos: list('pos').map(x => x.toUpperCase()).filter(x => POS[x]), from: schoolId(q.get('from')), to: schoolId(q.get('to')), conf: confs.filter(c => list('conf').includes(slug(c))),
    year: [1, 2, 3, 4].filter(y => list('class').includes(YEAR[y].toLowerCase())), stars: list('stars').map(Number).filter(n => n >= 0 && n <= 5), min: Math.min(95, Number(q.get('rating')) || 0), linked: q.has('linked'), saved: q.has('saved'), q: (q.get('q') || '').slice(0, 80) };
  f.sort = SORTS[q.get('sort')] ? q.get('sort') : f.to ? 'chance' : 'rating'; if (f.sort === 'chance' && !f.to) f.sort = 'rating';
  return f;
}
const confNames = () => { const big = ['SEC', 'Big Ten', 'Big 12', 'ACC']; return [...new Set(Object.values(D.teams).map(t => t.conf))].sort((a, b) => (big.indexOf(a) + 1 || 9) - (big.indexOf(b) + 1 || 9) || a.localeCompare(b)).concat('Below FBS'); };

const uid = () => Math.random().toString(36).slice(2);
let here = history.state?.k ? history.state : { k: uid(), n: 0 }, spots = {};
try { spots = JSON.parse(sessionStorage.getItem('pa.spots')) || {}; } catch { /* private window */ }
history.scrollRestoration = 'manual'; history.replaceState(here, '');
addEventListener('scroll', () => { spots[here.k] = scrollY; }, { passive: true });
addEventListener('pagehide', () => { try { sessionStorage.setItem('pa.spots', JSON.stringify(spots)); } catch { /* private window */ } });
addEventListener('popstate', e => { if (!D) return; here = e.state?.k ? e.state : { k: uid(), n: 0 }; if (!e.state?.k) history.replaceState(here, ''); more = false; draw(); scrollTo(0, spots[here.k] || 0); });
function visit(to, { replace = false, keep = false } = {}) {
  if (new URL(to, location).href === location.href) replace = true;
  here = { k: replace ? here.k : uid(), n: here.n + (replace ? 0 : 1) };
  history[replace ? 'replaceState' : 'pushState'](here, '', to); draw();
  if (!keep) { scrollTo(0, 0); $('#main').focus({ preventScroll: true }); }
}
document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (!D || !a || a.target || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.origin !== location.origin || !a.pathname.startsWith(BASE) || a.hash) return;
  e.preventDefault(); visit(a.href, { keep: 'keep' in a.dataset });
});
function draw() {
  const [a, b] = decodeURIComponent(location.pathname).slice(BASE.length).replace(/index\.html$/, '').split('/').filter(Boolean);
  const v = { '': viewHome, player: () => viewPlayer(BYSLUG.get(b)), school: () => viewSchool(schoolId(b)), schools: viewSchools, news: viewNews, 'my-schools': viewMine, 'how-it-works': viewHow }[a || ''] || lost;
  document.documentElement.classList.toggle('home', !a);
  paintBar(); v();
  const cur = { '': 'home', player: 'home', school: 'schools', schools: 'schools', news: 'news', 'my-schools': 'mine' }[a || ''];
  document.querySelectorAll('[data-nav]').forEach(n => (n.dataset.nav === cur ? n.setAttribute('aria-current', 'page') : n.removeAttribute('aria-current')));
}
const title = t => { document.title = t ? `${t} | ${NAME}` : `${NAME}: college football transfer portal tracker`; };
const page = (...kids) => $('#main').replaceChildren(...kids.flat());
function paintBar() { const t = mine.find(team); document.documentElement.style.setProperty('--mine', t ? '#' + team(t).c : 'var(--flag)'); }
const back = (label = 'All players', to = BASE) => el('a', { class: 'back', href: to, onclick: e => { if (here.n > 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); e.stopPropagation(); history.back(); } } }, '← ', here.n > 0 ? 'Back' : label);
function lost() {
  title('Not found');
  page(el('div', { class: 'wrap prose' }, back(), el('h1', {}, 'That page isn’t here'), el('p', {}, 'The player may have come off the list, which happens when reports change.'), el('p', {}, el('a', { href: BASE }, 'See every player'))));
}
function toast(t) { const n = $('#toast'); n.textContent = t; n.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => { n.hidden = true; }, 4000); }

/* ---------- Following and saving ---------- */
function saveBtn(p, words) {
  const label = () => (words ? (saved.has(p.id) ? '★ Saved' : '☆ Save') : saved.has(p.id) ? '★' : '☆');
  return el('button', { class: words ? 'btn' : 'save', 'aria-pressed': String(saved.has(p.id)), 'aria-label': words ? null : `Save ${p.n}`, title: 'Save to My schools', onclick: e => {
    if (saved.has(p.id)) saved.delete(p.id); else saved.add(p.id);
    store.set('watch', [...saved]); e.currentTarget.setAttribute('aria-pressed', String(saved.has(p.id))); e.currentTarget.textContent = label();
  } }, label());
}
function follow(t) { mine = mine.includes(t) ? mine.filter(x => x !== t) : [...mine, t]; store.set('mine', mine); draw(); }
const followBtn = t => el('button', { class: 'btn', 'aria-pressed': String(mine.includes(t)), onclick: () => follow(t) }, mine.includes(t) ? '★ Following' : '☆ Follow');
function schoolSelect(label, value, any, onpick, k) {
  const names = Object.entries(D.teams).sort((a, b) => a[1].n.localeCompare(b[1].n));
  return el('select', { 'aria-label': label, 'data-k': k, class: value ? 'on' : null, onchange: e => onpick(e.target.value) }, el('option', { value: '' }, any), names.map(([id, t]) => el('option', { value: id, selected: value === id }, t.n)));
}
const picker = label => schoolSelect('Choose a school to follow', '', label, v => v && !mine.includes(v) && follow(v), 'pick');
/* who a school could get: well-rated players first, by the chance of landing there */
const targets = (t, floor) => D.players.filter(p => p.st === 'portal' && p.score >= floor && landP(p, t) >= 0.01).sort((a, b) => landP(b, t) - landP(a, t));
function board(t) {
  const x = team(t), top = targets(t, 75).slice(0, 4), news = D.feed.find(f => touches(f, t));
  return paint(el('section', { class: 'board' }, el('h2', {}, el('a', { href: schoolUrl(t) }, x.n)),
    el('p', { class: 'count' }, el('b', {}, x.out), ' leaving', el('b', {}, x.in), ' committed'),
    el('div', { class: 'in' }, el('p', { class: 'label' }, 'Best chances at players rated 75 or higher'),
      top.length ? el('ul', {}, top.map(p => el('li', {}, el('a', { href: playerUrl(p) }, p.n), ` ${p.pos}`, el('b', {}, pct(landP(p, t)))))) : el('p', {}, 'None above 1% right now.'),
      news ? el('p', { class: 'latest' }, el('a', { href: safe(news.u), target: '_blank', rel: 'noopener noreferrer' }, news.t), ` ${news.s}, ${ago(news.at)}`) : null)), t);
}

/* ---------- Player list ---------- */
const TESTS = {
  q: p => { const h = fold(`${p.n} ${teamName(p)} ${p.pos} ${p.home || ''}`); return fold(F.q).split(/\s+/).filter(Boolean).every(w => h.includes(w)); },
  show: p => SHOW[F.show][1].includes(p.st),
  pos: p => !F.pos.length || F.pos.includes(p.g),
  from: p => !F.from || p.t === F.from,
  to: p => !F.to || p.to === F.to || landP(p, F.to) > 0,
  conf: p => !F.conf.length || F.conf.includes(confOf(p)),
  year: p => !F.year.length || F.year.includes(p.yr),
  stars: p => !F.stars.length || F.stars.includes(p.stars || 0),
  min: p => p.score >= F.min,
  linked: p => !F.linked || Boolean(p.to) || (p.dest || []).some(d => d.news),
  saved: p => !F.saved || saved.has(p.id)
};
const passes = (p, skip) => Object.entries(TESTS).every(([k, f]) => k === skip || f(p));
const SORT = { rating: byRating, covered: (a, b) => b.src - a.src || byRating(a, b), latest: (a, b) => b.last.localeCompare(a.last), newest: (a, b) => b.first.localeCompare(a.first), chance: (a, b) => landP(b, F.to) - landP(a, F.to) };
const flip = (list, v) => (list.includes(v) ? list.filter(x => x !== v) : [...list, v]);
const setF = o => visit(home({ ...F, ...o }), { keep: true });
/* one choice: a link to the same list with that choice added or removed */
function opt(o, on, label, n, name) {
  return el('a', { class: 'opt' + (n === 0 && !on ? ' none' : ''), href: home({ ...F, ...o }), 'data-keep': '', 'data-k': label, 'aria-current': on ? 'true' : null, title: name || null }, label, n == null ? null : el('i', {}, n));
}
function drawFilters() {
  const focus = document.activeElement?.dataset?.k, pool = skip => D.players.filter(p => passes(p, skip)), count = (k, f) => pool(k).filter(f).length;
  const strip = $('#pos')?.scrollLeft || 0, extra = F.conf.length + F.year.length + F.stars.length + Number(F.min > 0) + Number(F.linked) + Number(F.saved) + Number(F.pos.includes('ST'));
  const set = (label, ...kids) => el('div', { class: 'set' }, el('h3', {}, label), el('div', { class: 'opts' }, kids));
  $('#show').replaceChildren(...Object.entries(SHOW).map(([k, [l, st]]) => opt({ show: k }, F.show === k, l, count('show', p => st.includes(p.st)))));
  $('#pos').replaceChildren(opt({ pos: [] }, !F.pos.length, 'All'), ...Object.entries(POS).filter(([g]) => g !== 'ST').map(([g, [l, name]]) => opt({ pos: flip(F.pos, g) }, F.pos.includes(g), l, count('pos', p => p.g === g), name)));
  $('#picks').replaceChildren(
    el('label', {}, 'Leaving from', schoolSelect('Leaving from this school', F.from, 'Any school', v => setF({ from: v }), 'from')),
    el('label', {}, 'Could land at', schoolSelect('Could land at this school', F.to, 'Any school', v => setF({ to: v, sort: v ? 'chance' : 'rating' }), 'to')),
    el('label', {}, 'Sort by', el('select', { 'data-k': 'sort', 'aria-label': 'Sort by', onchange: e => setF({ sort: e.target.value }) }, Object.entries(SORTS).filter(([k]) => k !== 'chance' || F.to).map(([k, l]) => el('option', { value: k, selected: F.sort === k }, l)))),
    el('button', { class: 'btn', 'data-k': 'more', 'aria-expanded': String(more), 'aria-controls': 'more', onclick: () => { more = !more; drawFilters(); } }, more ? 'Fewer filters ▴' : `More filters${extra ? ` (${extra})` : ''} ▾`));
  $('#more').hidden = !more;
  if (more) $('#more').replaceChildren(
    set('Conference they’re leaving', confNames().map(c => opt({ conf: flip(F.conf, c) }, F.conf.includes(c), c, count('conf', p => confOf(p) === c)))),
    set('Class', [1, 2, 3, 4].map(y => opt({ year: flip(F.year, y) }, F.year.includes(y), YEAR[y], count('year', p => p.yr === y)))),
    set('High school recruiting stars', [5, 4, 3, 2, 0].map(s => opt({ stars: flip(F.stars, s) }, F.stars.includes(s), s ? `${s}★` : 'Unrated', count('stars', p => (p.stars || 0) === s)))),
    set('Rating', [0, 50, 75, 90].map(m => opt({ min: m }, F.min === m, m ? `${m} or higher` : 'Any'))),
    set('Other', opt({ linked: !F.linked }, F.linked, 'Reported interest from a school', count('linked', p => p.to || (p.dest || []).some(d => d.news))), opt({ saved: !F.saved }, F.saved, 'Saved players', count('saved', p => saved.has(p.id))), opt({ pos: flip(F.pos, 'ST') }, F.pos.includes('ST'), 'Kickers and punters', count('pos', p => p.g === 'ST'))));
  $('#pos').scrollLeft = strip; const s = $('#q'); if (document.activeElement !== s) s.value = F.q;
  if (focus && focus !== 'q') document.querySelector(`.filters [data-k="${CSS.escape(focus)}"]`)?.focus({ preventScroll: true });
}
const chance = (t, p, cls = '') => el('span', { class: 'ch ' + cls, title: team(t)?.n || t }, cls.includes('full') ? named(t, t) : [bug(t), sr(team(t)?.n || t)], p ? el('b', {}, p) : null);
function chances(p) {
  if (p.to) return [el('span', { class: 'lead' }, 'Committed to'), chance(p.to, '', 'full')];
  if (!p.dest) return el('span', { class: 'lead' }, p.st === 'staying' ? `Staying at ${teamName(p)}` : 'Entering the NFL draft');
  const could = el('span', { class: 'lab' }, 'Could land at');
  if (F?.to) return [could, chance(F.to, pct(landP(p, F.to)), p.dest.some(d => d.t === F.to && d.news) ? 'full hot' : 'full')];
  const own = mine.filter(t => team(t) && t !== p.t && !p.dest.slice(0, 3).some(d => d.t === t)).slice(0, 1);
  return [could, p.dest.slice(0, 3).map(d => chance(d.t, pct(d.p), (d.news ? 'hot ' : '') + (mine.includes(d.t) ? 'own' : ''))), own.map(t => chance(t, pct(landP(p, t)), 'own'))];
}
const facts = (...kids) => el('span', { class: 'facts' }, kids.flat().filter(Boolean).map((k, i) => [i ? el('span', { class: 'sep', 'aria-hidden': 'true' }, '/') : null, k]));
function row(p) {
  return el('li', { class: 'row' },
    el('span', { class: 'rk' }, p.rank ? [el('b', {}, sr('Ranked '), p.rank), el('small', {}, `${POS[p.g][0]} #${p.prank}`)] : p.prank ? el('small', {}, `${POS[p.g][0]} #${p.prank}`) : null),
    el('div', { class: 'who' }, el('a', { class: 'nm', href: playerUrl(p) }, p.n), facts(p.pos, YEAR[p.yr], stars(p), status(p))),
    el('a', { class: 'from', href: p.t && team(p.t) ? schoolUrl(p.t) : null }, el('span', { class: 'lab' }, leaving(p) ? 'From' : 'Now at'), named(p.t, teamName(p))),
    el('span', { class: 'rate' }, el('b', {}, rating(p)), el('small', {}, 'rating')),
    el('div', { class: p.to ? 'land set' : 'land' }, chances(p)),
    saveBtn(p));
}
function drawList() {
  const L = D.players.filter(p => passes(p)).sort(SORT[F.sort]), words = F.pos.length === 1 ? POS[F.pos[0]][1] : 'players', used = home(F) !== BASE;
  const end = { leaving: 'leaving', committed: 'committed', rumored: 'in transfer talk', staying: 'staying', draft: 'headed to the NFL draft' }[F.show];
  $('#count').replaceChildren(el('h1', {}, `${L.length.toLocaleString()} ${L.length === 1 ? words.replace(/s$/, '') : words} ${end}${F.from ? ` ${F.show === 'staying' ? 'at' : 'from'} ${team(F.from).n}` : ''}`), used ? el('a', { href: BASE, 'data-keep': '' }, 'Clear filters') : '');
  $('#key').replaceChildren(...[el('b', {}, 'Rating:'), ' out of 100. ', el('b', {}, '%:'), ` chance of landing at ${F.to ? team(F.to).n : 'that school'}. `, el('span', { class: 'hotkey' }, 'Yellow:'), ' backed by a report. ', mine.length && !F.to ? [el('b', {}, 'Boxed:'), ' a school you follow. '] : '', el('a', { href: BASE + 'how-it-works/' }, 'More')].flat());
  $('#head').replaceChildren(...['Rank', 'Player', F.show === 'leaving' || F.show === 'committed' ? 'From' : 'Now at', 'Rating', F.to ? `Chance at ${team(F.to).n}` : 'Most likely to land at', ''].map(t => el('span', {}, t)));
  $('#list').replaceChildren(...(L.length ? L.slice(0, size).map(row) : [el('li', { class: 'empty' }, 'No players match these filters. ', el('a', { href: BASE, 'data-keep': '' }, 'Clear filters'))]));
  $('#rest').replaceChildren(...(L.length > size ? [el('button', { class: 'btn', onclick: () => { size += 200; drawList(); } }, `Show more (${(L.length - size).toLocaleString()} left)`)] : []));
}
let typing = 0;
function viewHome() {
  F = readFilters();
  if (!$('#list')) {
    size = Math.max(100, here.size || 0);
    page(el('div', { class: 'wrap front' }, el('div', { class: 'lead-col' }, el('div', { id: 'mine' }),
      el('section', { class: 'filters', 'aria-label': 'Filters' }, el('input', { id: 'q', type: 'search', 'data-k': 'q', placeholder: 'Search a player, school or hometown', 'aria-label': 'Search players', oninput: e => { const q = e.target.value; clearTimeout(typing); typing = setTimeout(() => visit(home({ ...F, q }), { replace: true, keep: true }), 180); } }),
        el('div', { id: 'show', class: 'opts tabs' }), el('div', { id: 'pos', class: 'opts strip', role: 'group', 'aria-label': 'Position' }), el('div', { id: 'picks' }), el('div', { id: 'more', hidden: true })),
      el('div', { id: 'count' }), el('p', { id: 'key' }), el('div', { id: 'head', 'aria-hidden': 'true' }), el('ol', { id: 'list' }), el('div', { id: 'rest' })),
    el('aside', { class: 'side' }, el('section', { id: 'side' }))));
  }
  const on = mine.filter(team);
  $('#mine').replaceChildren(on.length ? el('div', { class: 'boards' }, on.slice(0, 3).map(board)) : store.get('nopick', false) ? '' : el('div', { class: 'pick' }, el('p', {}, el('b', {}, 'Whose fan are you?'), ' Pick a school to see who’s leaving and who could be on the way.'), picker('Choose your school'), el('button', { class: 'quiet', onclick: () => { store.set('nopick', true); draw(); } }, 'Not now')));
  const busy = Object.entries(D.teams).sort((a, b) => b[1].out - a[1].out).slice(0, 8);
  $('#side').replaceChildren(el('h2', {}, 'Latest'), el('ul', { class: 'mini' }, D.feed.slice(0, 9).map(f => el('li', {}, el('a', { href: safe(f.u), target: '_blank', rel: 'noopener noreferrer' }, f.t), el('small', {}, `${f.s}, ${ago(f.at)}`)))), el('p', {}, el('a', { href: BASE + 'news/' }, 'All news and rumors')),
    el('h2', {}, 'Losing the most'), el('ol', { class: 'busy' }, busy.map(([id, t]) => el('li', {}, el('a', { href: schoolUrl(id) }, bug(id), t.n), el('b', {}, t.out)))), el('p', {}, el('a', { href: BASE + 'schools/' }, 'All schools')));
  drawFilters(); drawList(); title(home(F) === BASE ? '' : $('#count h1').textContent.replace(/^[\d,]+ /, '').replace(/^./, c => c.toUpperCase()) + (F.to ? `, chances at ${team(F.to).n}` : ''));
}

/* ---------- One player ---------- */
function stats(p) {
  if (!p.stats?.length) return el('p', {}, p.g === 'OL' ? 'Offensive linemen have no public stats, so this rating rests on recruiting grade and program.' : 'No FBS stats on file.');
  const labs = []; p.stats.forEach(s => s[3].forEach(([l]) => labs.includes(l) || labs.push(l)));
  return el('div', { class: 'tbl' }, el('table', {}, el('thead', {}, el('tr', {}, ['Season', 'School', 'Games', ...labs].map(x => el('th', { scope: 'col' }, x)))),
    el('tbody', {}, p.stats.map(([y, t, g, l]) => el('tr', {}, el('td', {}, y), el('td', {}, t), el('td', {}, g || '–'), labs.map(x => el('td', {}, (l.find(a => a[0] === x) || [0, '–'])[1].toLocaleString())))))));
}
function reasons(p, d) {
  const n = d.news || {}, r = d.why.map(w => (w === 'state_pull' ? `${d.hs} players from ${(p.home || '').split(', ').at(-1) || 'home state'} on the roster` : D.labels[w]));
  if (d.mi != null) r.push(`${d.mi.toLocaleString()} miles from home`);
  return [n.visit ? el('mark', {}, 'Visit reported') : null, n.lead ? el('mark', {}, 'Predicted or favored') : null, n.link ? el('mark', {}, 'Reported interest') : null, r.map((x, i) => (i ? x[0].toLowerCase() + x.slice(1) : x)).join(', ')];
}
function oddsRow(p, d, hi, i) {
  const bar = paint(el('span', { class: 'bar', 'aria-hidden': 'true' }, el('i', {})), d.t); bar.firstChild.style.width = Math.max(1, d.p / hi * 100) + '%';
  return el('li', { class: mine.includes(d.t) ? 'own' : null }, el('span', { class: 'n' }, i), el('a', { href: schoolUrl(d.t) }, bug(d.t), team(d.t).n), el('b', {}, pct(d.p)), bar, d.why ? el('p', {}, reasons(p, d)) : null);
}
const story = n => el('li', {}, el('a', { href: safe(n.u), target: '_blank', rel: 'noopener noreferrer' }, n.t), el('small', {}, `${n.s}${n.k === 'bsky' ? ' on Bluesky' : n.k === 'x' ? ' on X' : ''}, ${ago(n.at)}`));
function share() {
  const d = { title: document.title, url: location.href };
  if (navigator.share) navigator.share(d).catch(() => {}); else navigator.clipboard.writeText(d.url).then(() => toast('Link copied'), () => toast('Copy the link from the address bar'));
}
function viewPlayer(p) {
  if (!p) return lost();
  F = null; title(`${p.n}, ${teamName(p)} ${p.pos}`);
  const moved = (p.career || []).reduce((a, [y, t]) => (a.at(-1)?.[1] === t ? a : [...a, [y, t]]), []), q = encodeURIComponent(`"${p.n}" ${teamName(p)} portal`), where = team(p.to)?.n || p.to;
  const lead = { portal: `Reported leaving by ${plural(p.rep, 'outlet')}, first on ${day(p.first)}.${p.rep === 1 ? ' No second outlet has reported it yet.' : ''}`, rumor: p.held ? 'Some outlets report a departure, but no outlet with its own portal reporters has confirmed it.' : 'Outlets have raised a possible transfer. Nothing is confirmed, and much early talk comes to nothing.', staying: `Reported staying at ${teamName(p)}.`, draft: 'Reported entering the NFL draft.', committed: `Committed to ${where}, per ${plural(p.rep, 'outlet')}.` }[p.st];
  const all = D.players.filter(x => leaving(x) && x.g !== 'ST').length, at = D.players.filter(x => leaving(x) && x.g === p.g).length, num = (v, what, note) => el('div', {}, el('b', {}, v), el('span', {}, what), el('small', {}, note));
  const top = (p.dest || []).slice(0, 10), rest = Math.max(0, 1 - top.reduce((a, d) => a + d.p, 0)), own = p.dest ? mine.filter(t => team(t) && t !== p.t && !top.some(d => d.t === t)).sort((a, b) => landP(p, b) - landP(p, a)) : [];
  page(paint(el('div', { class: 'hero' }, el('div', { class: 'wrap' }, back(), el('p', { class: 'kick' }, p.t && team(p.t) ? el('a', { href: schoolUrl(p.t) }, teamName(p)) : teamName(p), ` ${p.pos}`), el('h1', {}, p.n),
    el('p', { class: 'bio' }, [YEAR[p.yr], p.ht && `${Math.floor(p.ht / 12)}′${p.ht % 12}″`, p.wt && `${p.wt} lb`, p.home, p.stars && `${p.stars}★ recruit`].filter(Boolean).join(', ')))), p.t),
  el('div', { class: 'wrap' }, el('div', { class: 'act' }, el('p', {}, status(p), ' ', lead), saveBtn(p, true), el('button', { class: 'btn', onclick: share }, 'Share')),
    el('div', { class: 'nums' }, num(rating(p), 'Rating', 'Out of 100'), p.rank ? num('#' + p.rank, 'Overall', `Of ${all.toLocaleString()} players leaving, kickers and punters aside`) : null, p.prank ? num('#' + p.prank, POS[p.g][0], `Of ${at.toLocaleString()} ${POS[p.g][1]} leaving`) : null),
    p.thin ? el('p', { class: 'note' }, 'This rating leans on fewer facts than most.') : null,
    el('div', { class: 'two' }, el('div', {},
      p.dest ? [el('h2', {}, 'Where they could land'), el('p', { class: 'note' }, el('a', { href: BASE + 'how-it-works/' }, 'How the chances work')),
        el('ol', { class: 'odds' }, own.map(t => oddsRow(p, { t, p: landP(p, t) }, top[0].p, '★')), top.map((d, i) => oddsRow(p, d, top[0].p, i + 1))), el('p', { class: 'note' }, `All other schools together: ${pct(rest)}`), trend(p)] : null,
      el('h2', {}, 'Stats'), stats(p), moved.length > 1 ? [el('h2', {}, 'Career path'), el('p', {}, moved.map(([y, t]) => `${t} (${y})`).join(', then '))] : null),
    el('div', {}, el('h2', {}, 'News'), el('ul', { class: 'mini' }, p.news.map(story)), el('p', { class: 'find' }, 'Search for more on ', [['X', `https://x.com/search?q=${q}&f=live`], ['Bluesky', `https://bsky.app/search?q=${q}`], ['Google News', `https://news.google.com/search?q=${q}`]].map(([l, u], i) => [i ? ', ' : '', el('a', { href: u, target: '_blank', rel: 'noopener noreferrer' }, l)]))))));
}

/* How the chances moved. They change only when a report counts for or against a school, so the lines are steps. Many school colours look alike, so each line also has its own dashes and a label at its end. */
const DASH = ['', '9 4', '2 4', '12 4 2 4', '5 3'];
function trend(p) {
  if (!p.trend) return null;
  const svg = (tag, a, ...kids) => { const n = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const [k, v] of Object.entries(a)) n.setAttribute(k, v); n.append(...kids); return n; };
  // start a week before the first report that he is leaving, so one early story does not squeeze the rest into a corner
  const from = new Date(+new Date(p.first) - 7 * 864e5).toISOString(), old = p.trend.d.filter(r => r[0] < from), d = old.length ? [[from, old.at(-1)[1]], ...p.trend.d.slice(old.length)] : p.trend.d;
  const t = p.trend.t, W = innerWidth <= 820 ? Math.max(280, innerWidth - 32) : 640, H = 250, L = 38, R = W - 58, T = 12, B = H - 28, ms = d.map(r => +new Date(r[0])), end = Math.max(+new Date(D.at), ms.at(-1) + 36e5);
  const peak = Math.max(...d.flatMap(r => r[1])), step = [0.01, 0.02, 0.05, 0.1, 0.2, 0.25].find(s => peak / s <= 5) || 0.25, max = Math.max(step, Math.ceil(peak / step - 1e-6) * step), x = m => L + (R - L) * (m - ms[0]) / (end - ms[0]), y = v => B - (B - T) * v / max, sd = m => new Date(m).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'trend', role: 'img', 'aria-label': `Chances over time: ${t.map((k, i) => `${team(k).n} ${pct(d[0][1][i])} to ${pct(d.at(-1)[1][i])}`).join(', ')}` });
  for (let v = 0; v <= max + 1e-9; v += step) s.append(svg('line', { x1: L, x2: R, y1: y(v), y2: y(v), class: v ? 'grid' : 'axis' }), svg('text', { x: L - 6, y: y(v) + 4, 'text-anchor': 'end' }, Math.round(v * 100) + '%'));
  const n = Math.max(1, Math.min(W < 500 ? 2 : 4, Math.floor((end - ms[0]) / 864e5))); for (let i = 0; i <= n; i++) s.append(svg('text', { x: x(ms[0] + (end - ms[0]) * i / n), y: H - 8, 'text-anchor': i ? (i === n ? 'end' : 'middle') : 'start' }, sd(ms[0] + (end - ms[0]) * i / n)));
  const ends = t.map((k, i) => ({ k, y: y(d.at(-1)[1][i]) })).sort((a, b) => a.y - b.y); ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 15); }); const over = ends.at(-1).y - B; if (over > 0) { ends.at(-1).y = B; for (let i = ends.length - 2; i >= 0; i--) ends[i].y = Math.min(ends[i].y, ends[i + 1].y - 15); }
  t.map((k, i) => i).reverse().forEach(i => s.append(paint(svg('path', { class: 'ln', 'stroke-dasharray': DASH[i], d: d.map((r, j) => (j ? `H${x(ms[j])}V${y(r[1][i])}` : `M${x(ms[0])} ${y(r[1][i])}`)).join('') + `H${R}` }), t[i])));
  ends.forEach(e => s.append(svg('text', { x: R + 6, y: e.y + 4, class: 'end' }, team(e.k).ab)));
  const cross = svg('line', { y1: T, y2: B, class: 'cross', visibility: 'hidden' }), say = el('p', { class: 'said', 'aria-live': 'off' }); s.append(cross);
  const show = m => { const j = Math.max(0, ms.findLastIndex(v => v <= m)); say.replaceChildren(el('b', {}, m == null ? 'Now' : sd(m)), ...t.map((k, i) => el('span', {}, paint(svg('svg', { viewBox: '0 0 26 8', class: 'keyline', 'aria-hidden': 'true' }, svg('path', { class: 'ln', 'stroke-dasharray': DASH[i], d: 'M0 4H26' })), k), ` ${team(k).n} `, el('b', {}, pct((m == null ? d.at(-1) : d[j])[1][i]))))); };
  s.addEventListener('pointermove', e => { const b = s.getBoundingClientRect(), px = Math.min(R, Math.max(L, (e.clientX - b.left) * W / b.width)); cross.setAttribute('x1', px); cross.setAttribute('x2', px); cross.setAttribute('visibility', 'visible'); show(ms[0] + (end - ms[0]) * (px - L) / (R - L)); });
  s.addEventListener('pointerleave', () => { cross.setAttribute('visibility', 'hidden'); show(null); }); show(null);
  return [el('h2', {}, 'How the chances have moved'), say, s,    el('details', {}, el('summary', {}, 'Show as a table'), el('div', { class: 'tbl' }, el('table', {}, el('thead', {}, el('tr', {}, ['Date', ...t.map(k => team(k).n)].map(c => el('th', { scope: 'col' }, c)))), el('tbody', {}, d.map((r, j) => el('tr', {}, el('td', {}, j ? sd(ms[j]) : 'Start'), r[1].map(v => el('td', {}, pct(v)))))))))];
}

/* ---------- Schools ---------- */
const touches = (f, t) => f.to.includes(t) || f.p.some(i => P.get(i)?.t === t);
const coach = t => (t.hc ? `${t.hc[0]}${t.hc[1] ? `, from ${t.hc[1]}` : ''}` : '');
/* this season in a few words, for the lists on a school's page */
const LINE = { QB: [['Yds', 'passing yards'], ['TD', 'TD']], RB: [['Yds', 'rushing yards'], ['TD', 'TD']], WR: [['Rec', 'catches'], ['Yds', 'yards']], TE: [['Rec', 'catches'], ['Yds', 'yards']], DL: [['Tkl', 'tackles'], ['Sacks', 'sacks']], LB: [['Tkl', 'tackles'], ['Sacks', 'sacks']], DB: [['Tkl', 'tackles'], ['INT', 'INT']] };
function season(p) {
  const s = (p.stats || []).find(x => x[0] === D.season && x[1] === p.team); if (!s) return '';
  const v = Object.fromEntries(s[3]), one = { tackles: 'tackle', sacks: 'sack', catches: 'catch' };
  return (LINE[p.g] || []).filter(([k]) => v[k]).map(([k, l]) => `${v[k].toLocaleString()} ${v[k] === 1 ? one[l] || l : l}`).join(', ') || (s[2] ? plural(s[2], 'game') : '');
}
const short = (p, right, what) => el('li', {}, el('a', { href: playerUrl(p) }, p.n), el('span', { class: 'sub' }, `${p.pos}${what === 'from' ? `, ${teamName(p)}, rated ${rating(p)}` : [YEAR[p.yr], season(p)].filter(Boolean).map(x => `, ${x}`).join('')}`), el('b', {}, right));
const MADE = { pass: 'Passing yards', rush: 'Rushing yards', rec: 'Receiving yards', tkl: 'Tackles', sack: 'Sacks' };
/* how much of this season's production is leaving, and whose it was */
function production(t) {
  const m = Object.entries(MADE).filter(([k]) => team(t).made[k]);
  return m.length ? [el('h2', {}, 'Production leaving'), el('ul', { class: 'odds made' }, m.map(([k, l]) => {
    const [all, gone, old, who, count] = team(t).made[k], share = v => Math.min(1, Math.max(0, v / all)), bar = paint(el('span', { class: 'bar', 'aria-hidden': 'true' }, el('i', {}), el('i', { class: 'old' })), t);
    bar.children[0].style.width = share(gone) * 100 + '%'; bar.children[1].style.width = share(old) * 100 + '%';
    return el('li', {}, el('span', { class: 'what' }, l), el('b', {}, Math.round(share(gone) * 100) + '%'), bar,
      el('p', {}, who.length ? [who.map((i, n) => [n ? ', ' : '', el('a', { href: playerUrl(P.get(i)) }, P.get(i).n)]), `${count > who.length ? ` and ${count - who.length} more` : ''}: ${gone.toLocaleString()} of ${all.toLocaleString()}`] : `None of ${all.toLocaleString()}`, share(old) >= 0.005 ? `. Seniors and draft entrants: ${Math.round(share(old) * 100)}%` : ''));
  })), el('p', { class: 'note' }, `Share of ${D.season} totals by players reported leaving for the portal, in the school’s color. Gray is seniors and draft entrants, though some seniors may have another year. Rushing counts quarterbacks and running backs.`)] : null;
}
/* each position: who was here, who is going, who is coming */
function positions(t) {
  const x = team(t), n = (g, f) => D.players.filter(p => p.g === g && f(p)).length, th = (l, c) => el('th', { scope: 'col', class: c }, l);
  return [el('h2', {}, 'Position by position'), el('div', { class: 'tbl' }, el('table', { class: 'spots' }, el('thead', {}, el('tr', {}, th('Position'), th('Roster'), th('Seniors'), th('Leaving'), th('Committed'), th('Likeliest arrival', 'wide'))),
    el('tbody', {}, Object.keys(POS).filter(g => g !== 'ST').map(g => {
      const [all, old] = x.pos[g] || [0, 0], out = n(g, p => p.t === t && leaving(p)), inn = n(g, p => p.to === t), best = targets(t, 50).find(p => p.g === g);
      return el('tr', {}, el('th', { scope: 'row' }, el('a', { href: `${schoolUrl(t)}?pos=${g.toLowerCase()}`, 'data-keep': '', onclick: () => setTimeout(() => $('#come')?.scrollIntoView()) }, POS[g][1][0].toUpperCase() + POS[g][1].slice(1))), el('td', {}, all), el('td', {}, old), el('td', { class: out ? 'big' : 'nil' }, out), el('td', { class: inn ? 'big' : 'nil' }, inn),
        el('td', { class: 'wide' }, best ? [el('a', { href: playerUrl(best) }, best.n), ` ${pct(landP(best, t))}`] : '–'));
    })))), el('p', { class: 'note' }, `Roster and seniors are from the ${D.season} season, walk-ons included.`, el('span', { class: 'wide' }, ' Likeliest arrival is the best chance among players rated 50 or higher.'))];
}
function viewSchool(t) {
  if (!t) return lost();
  const x = team(t), of = st => D.players.filter(p => p.t === t && st.includes(p.st)).sort(byRating), out = of(['portal', 'committed']), stay = of(['staying']), talk = of(['rumor']), draft = of(['draft']), inn = D.players.filter(p => p.to === t).sort(byRating), at = (new URLSearchParams(location.search).get('pos') || '').toUpperCase(), g = POS[at] && at !== 'ST' ? at : '', want = targets(t, g ? 50 : 75).filter(p => !g || p.g === g).slice(0, 12);
  // the news feed holds only the latest stories nationwide, so add those about this school's own players
  const urls = new Set(), news = [...D.feed.filter(f => touches(f, t)), ...D.players.filter(p => p.t === t || p.to === t).flatMap(p => p.news)].sort((a, b) => b.at.localeCompare(a.at)).filter(n => { const k = fold(n.t).slice(0, 70); return !urls.has(k) && urls.add(k); }).slice(0, 12);
  const peers = Object.values(D.teams).filter(y => y.conf === x.conf), avg = k => (peers.length > 1 && peers.some(y => y[k]) ? `${x.conf} average: ${(peers.reduce((a, y) => a + y[k], 0) / peers.length).toFixed(1)}` : null);
  const by = Object.entries(POS).map(([g, [l]]) => [l, out.filter(p => p.g === g).length]).filter(a => a[1]).sort((a, b) => b[1] - a[1]), num = (v, what, note) => el('div', {}, el('b', {}, v), el('span', {}, what), note ? el('small', {}, note) : null);
  const list = (h, L, fn, none) => (L.length || none ? [el('h2', {}, h), L.length ? el('ul', { class: 'short' }, L.map(fn)) : el('p', { class: 'note' }, none)] : null);
  F = null; title(`${x.full} transfer portal`);
  page(paint(el('div', { class: 'hero' }, el('div', { class: 'wrap' }, back('All schools', BASE + 'schools/'), el('p', { class: 'kick' }, x.conf), el('h1', {}, x.n), x.hc ? el('p', { class: 'bio' }, `New head coach: ${coach(x)}`) : null)), t),
    el('div', { class: 'wrap' }, el('div', { class: 'act' }, el('p', {}, by.length ? `Losing ${by.map(([l, n]) => `${n} ${l}`).join(', ')}.` : 'No departures reported.'), followBtn(t), el('button', { class: 'btn', onclick: share }, 'Share')),
      el('div', { class: 'nums' }, num(x.out, 'Leaving', avg('out')), num(x.in, 'Committed here', avg('in')), num(stay.length, 'Said they’re staying'), num(Math.round(x.exp), 'Expected arrivals', 'Our estimate')),
      el('div', { class: 'two' }, el('div', {}, positions(t), list('Committed here', inn, p => short(p, rating(p), 'from')),
        el('h2', { id: 'come' }, 'Who could come'), el('div', { class: 'opts strip' }, ['', ...Object.keys(POS).filter(k => k !== 'ST')].map(k => el('a', { class: 'opt', href: schoolUrl(t) + (k ? `?pos=${k.toLowerCase()}` : ''), 'data-keep': '', 'aria-current': k === g ? 'true' : null }, k ? POS[k][0] : 'All'))),
        want.length ? el('ul', { class: 'short' }, want.map(p => short(p, pct(landP(p, t)), 'from'))) : el('p', { class: 'note' }, `No ${g ? POS[g][1] : 'one'} rated ${g ? 50 : 75} or higher ${g ? 'have' : 'has'} even a 1% chance right now.`),
        el('p', { class: 'note' }, want.length ? `Players rated ${g ? 50 : 75} or higher, by their chance of landing at ${x.n}. ` : null, el('a', { href: home({ ...EMPTY(), to: t, pos: g ? [g] : [], sort: 'chance' }) }, `See ${g ? 'all ' + POS[g][1] : 'every player'}`))),
      el('div', {}, production(t), list('Leaving', out, p => short(p, rating(p)), 'No departures reported.'), out.length ? el('p', { class: 'note' }, 'The number is the player’s rating.') : null, list('Rumored to be leaving', talk, p => short(p, rating(p))), list('Staying', stay, p => short(p, rating(p))), list('Entering the NFL draft', draft, p => short(p, rating(p))))),
      news.length ? [el('h2', {}, `${x.n} news`), el('ul', { class: 'mini cols' }, news.map(story))] : null));
}
const EMPTY = () => ({ show: 'leaving', pos: [], from: '', to: '', conf: [], year: [], stars: [], min: 0, linked: false, saved: false, q: '', sort: 'rating' });
function viewSchools() {
  F = null; title('Transfer portal by school');
  const q = new URLSearchParams(location.search), confs = confNames().slice(0, -1), conf = confs.find(c => slug(c) === q.get('conf')), sort = ['arrivals', 'committed', 'name'].includes(q.get('sort')) ? q.get('sort') : 'leaving';
  const to = (c, s) => { const n = new URLSearchParams(); if (c) n.set('conf', slug(c)); if (s !== 'leaving') n.set('sort', s); return BASE + 'schools/' + (n.size ? '?' + n : ''); }, key = { leaving: t => t.out, committed: t => t.in, arrivals: t => t.exp, name: () => 0 }[sort];
  const L = Object.entries(D.teams).filter(([, t]) => !conf || t.conf === conf).sort((a, b) => key(b[1]) - key(a[1]) || a[1].n.localeCompare(b[1].n));
  const th = (s, l, c) => el('th', { scope: 'col', class: c, 'aria-sort': sort === s ? (s === 'name' ? 'ascending' : 'descending') : null }, el('a', { href: to(conf, s), 'data-keep': '' }, l));
  page(el('div', { class: 'wrap' }, el('h1', {}, 'Schools'), el('div', { class: 'opts strip' }, el('a', { class: 'opt', href: to('', sort), 'data-keep': '', 'aria-current': conf ? null : 'true' }, 'All'), confs.map(c => el('a', { class: 'opt', href: to(c, sort), 'data-keep': '', 'aria-current': c === conf ? 'true' : null }, c))),
    el('div', { class: 'tbl' }, el('table', { class: 'schools' }, el('thead', {}, el('tr', {}, th('name', 'School'), th('leaving', 'Leaving'), th('committed', 'Committed'), th('arrivals', 'Expected arrivals'), el('th', { scope: 'col', class: 'wide' }, 'New head coach'))),
      el('tbody', {}, L.map(([id, t]) => el('tr', {}, el('td', {}, el('a', { href: schoolUrl(id) }, bug(id), t.n), mine.includes(id) ? ' ★' : null), el('td', {}, t.out), el('td', {}, t.in), el('td', {}, t.exp.toFixed(1)), el('td', { class: 'wide' }, coach(t)))))))));
}
function viewMine() {
  F = null; title('My schools'); const on = mine.filter(team), keep = [...saved].map(i => P.get(i)).filter(Boolean).sort(byRating);
  page(el('div', { class: 'wrap' }, el('h1', {}, 'My schools'), el('div', { class: 'pick' }, el('p', {}, on.length ? 'Follow as many as you like. They’re kept in this browser only.' : 'Pick a school to see who’s leaving and who could be on the way. Your choice is kept in this browser only.'), picker(on.length ? 'Add another school' : 'Choose your school')),
    on.length ? el('div', { class: 'boards big' }, on.map(t => el('div', {}, board(t), el('button', { class: 'quiet', onclick: () => follow(t) }, `Stop following ${team(t).n}`)))) : null,
    el('h2', {}, 'Saved players'), keep.length ? el('ol', { id: 'saved', class: 'rows' }, keep.map(row)) : el('p', { class: 'note' }, 'Tap the star beside any player to keep them here.')));
}

/* ---------- News ---------- */
const KIND = { all: 'Everything', entering: 'Leaving', committed: 'Commitments', rumor: 'Rumors', staying: 'Staying', draft: 'NFL draft' };
function viewNews() {
  F = null; title('News and rumors');
  const q = new URLSearchParams(location.search), type = q.get('type') === 'mine' || KIND[q.get('type')] ? q.get('type') : 'all', own = mine.filter(team), to = t => BASE + 'news/' + (t === 'all' ? '' : '?type=' + t);
  const is = (f, k) => k === 'all' || (k === 'mine' ? own.some(t => touches(f, t)) : f.w === (k === 'entering' ? 'portal' : k)), L = D.feed.filter(f => is(f, type)).slice(0, 150);
  page(el('div', { class: 'wrap' }, el('h1', {}, 'News and rumors'), el('div', { class: 'opts strip' }, Object.entries({ all: KIND.all, ...(own.length ? { mine: 'My schools' } : {}), ...KIND }).map(([k, l]) => el('a', { class: 'opt', href: to(k), 'data-keep': '', 'aria-current': k === type ? 'true' : null }, l, k === 'all' ? null : el('i', {}, D.feed.filter(f => is(f, k)).length)))),
    el('ul', { class: 'feed' }, L.length ? L.map(f => el('li', {}, el('time', { datetime: f.at }, ago(f.at)), el('div', {}, el('a', { class: 'h', href: safe(f.u), target: '_blank', rel: 'noopener noreferrer' }, f.t), el('p', {}, f.s + (f.k === 'bsky' ? ' on Bluesky' : f.k === 'x' ? ' on X' : ''))),
      el('div', { class: 'who' }, f.p.map(i => P.get(i)).filter(Boolean).slice(0, 4).map(p => el('a', { href: playerUrl(p) }, bug(p.t, p.team), p.n))))) : el('li', { class: 'empty' }, 'Nothing here yet.'))));
}

/* ---------- How it works ---------- */
function viewHow() {
  F = null; title('How it works');
  const r = D.report, m = r.destination.model, c = r.destination.closest_to_home, z = r.destination.random, u = r.rumors, a = r.rating.all, f = x => Math.round(x * 100) + '%';
  const tr = (l, s) => el('tr', {}, el('td', {}, l), ['top1', 'top5', 'top10', 'top25'].map(k => el('td', {}, f(s[k])))), h = t => el('h2', {}, t), p = (...t) => el('p', {}, t), li = t => el('li', {}, t), b = t => el('b', {}, t);
  page(el('div', { class: 'wrap prose' }, back(), el('h1', {}, 'How it works'),
    p(`${NAME} reads public sports news, works out who is leaving, rates each player, and gives every FBS school a chance of landing them.`),
    h('What the numbers mean'), el('ul', {}, el('li', {}, b('Rating'), ' runs from 0 to 100 and compares a player with every FBS player at the same position who got on the field this season, backups included. It is then weighted by how much the position matters, so a great kicker rates below a great quarterback. Offensive linemen are compared with every lineman on a roster, and their ratings are kept nearer 50 because they have no public stats to judge. News coverage does not count.'), el('li', {}, b('Rank'), ' puts the players who are leaving in order of rating, overall and at their position.'), el('li', {}, b('%'), ' beside a school is the chance that the player lands there, if the next stop is an FBS program.'), el('li', {}, b('Expected arrivals'), ' adds up every listed player’s chance of landing at a school.')),
    h('Who is on the list'), p('Headlines and posts are matched to 2026 college rosters. A player is listed once an established outlet reports a departure, or two separate outlets do. Copies of one story count once. A well-known player also needs a report from ESPN, On3, 247Sports, Rivals, CBS Sports or The Athletic, or two separate reports that stand for two days, because hoaxes tend to target stars. Until then the player is shown as rumored. When a report is denied or proves false, it stops counting. The window runs January 4 to 13, 2027, and the NCAA does not publish the portal, so “leaving” means reported, not officially confirmed. Every player links to the stories behind the status.'),
    h('How the rating is worked out'), p(`The rating learns from ${a.n_train.toLocaleString()} real transfers after the 2021 to 2024 seasons. Position by position, it looks at stats, games, recruiting grade, class and program, and asks which players went on to bigger programs and bigger roles. It estimates how much a player would be worth to the next program, not only how well this season went, so a top recruit can rate high after a poor year.`),
    p(`On ${a.n_test.toLocaleString()} transfers from last winter that it had never seen, the rating had a rank correlation of ${a.value.toFixed(2)} with how players turned out (1 is perfect, 0 is no better than chance). Recruiting grade alone managed ${a.grade_only.toFixed(2)}. It is weakest for offensive linemen (${r.rating.by_position.OL.value.toFixed(2)}), who have no public stats. Kickers and punters get a position rank but no overall rank.`),
    h('How position counts'), p(`The weights come from the NFL’s 2026 franchise tags, which track what teams pay the best players at each position. Quarterbacks can reach 100. The highest possible rating is ${Object.entries(r.weights.worth).filter(([g]) => g !== 'QB').sort((a, b) => b[1] - a[1]).map(([g, w]) => `${Math.round(100 * w)} for ${POS[g][1]}`).join(', ')}. We chose to keep the effect small.`),
    h('How the chances are worked out'), p('Each school’s chance comes from how past transfers moved: distance from home, program level, who recruited them in high school, how heavily a school uses the portal, and coaching changes. On last winter’s transfers, with no news used, this is how often the real school was on the list:'),
    el('div', { class: 'tbl' }, el('table', {}, el('thead', {}, el('tr', {}, ['', 'Top 1', 'Top 5', 'Top 10', 'Top 25'].map(x => el('th', { scope: 'col' }, x)))), el('tbody', {}, tr('This site', m), tr('Closest school to home', c), tr('Random guess', z)))),
    p('So the school at the top is usually not the final choice. With 138 schools to choose from, read these as odds, not predictions.'),
    h('How news changes the chances'), p('What a story says matters more than how many there are. Each headline about a player and a school is sorted into one of these:'),
    el('ul', {}, el('li', {}, b('A visit'), ` that is planned, under way or done counts the most. Last winter, ${f(u.mentions.visit.came_true)} of the schools players were reported visiting were where they ended up (${u.mentions.visit.n} cases).`),
      el('li', {}, b('Reported interest or a prediction'), `, such as contact, an offer, or being named the favorite, counts about half as much (${u.mentions.link.n + u.mentions.lead.n} cases last winter, a small sample).`),
      el('li', {}, b('Opinion'), ', such as “top landing spots”, “perfect fit” or “why they should pursue him”, does not count. Using it made the chances no more accurate.'),
      el('li', {}, b('A canceled visit'), ' or a school ruled out erases the earlier reports about that school.')),
    p('Until someone reports that a player is leaving, only a visit counts. Copies of one story count once, and each extra report adds less than the one before. Schools with a counted report are marked in yellow. The chart on a player’s page replays the same math on the reports that were out at the time, and appears once there is a report that counts.'),
    p(`We checked this on ${u.players} of last winter’s transfers, ${u.with_rumors} of whom had a report that counted. For those ${u.with_rumors}, the school at the top was the right one ${f(u.rumored_players_with_weights.top1)} of the time, against ${f(u.rumored_players_facts_only.top1)} without news. For everyone else, the chances rest only on how past transfers moved.`),
    h('Sources'), el('ul', {}, li(`News headlines from ${D.read.feeds} searches and feeds, with one for every FBS school. Only the headline, outlet, time and link are kept.`), li('Bluesky posts, only from verified accounts or ones with a real following.'),
      li(D.read.x ? 'X posts from national portal reporters, through its official search service.' : 'X posts are not read yet, because X charges for that access. Each player has a link that searches X.'), D.read.cfbd ? li('Portal entries from CollegeFootballData.com.') : null, li('Rosters and stats from ESPN and the sportsdataverse project (CC BY 4.0). Coaching changes from Wikipedia (CC BY-SA 4.0).'))));
}

/* ---------- Loading and refreshing ---------- */
function clock() {
  if (!D) return;
  $('#updated').textContent = `Updated ${ago(D.read.collected)}`;
  const start = new Date(D.window.opens + 'T05:00:00Z'), end = new Date(+new Date(D.window.closes + 'T05:00:00Z') + 864e5), days = Math.ceil((start - Date.now()) / 864e5), left = Math.ceil((end - Date.now()) / 864e5);
  $('#window').textContent = days > 0 ? `Portal opens in ${plural(days, 'day')}` : left > 0 ? `Portal open, ${plural(left, 'day')} left` : 'Portal closed';
}
function take(d) { D = d; P = new Map(d.players.map(p => [p.id, p])); BYSLUG = new Map(d.players.map(p => [p.slug, p])); SCHOOL = new Map(Object.entries(d.teams).map(([i, t]) => [t.slug, i])); clock(); }
function oldLink() {   // addresses from the first version: #players/4870857
  const [t, id] = location.hash.slice(1).split('/'), to = P.get(id) ? playerUrl(P.get(id)) : { feed: BASE + 'news/', schools: BASE + 'schools/', how: BASE + 'how-it-works/', players: BASE }[t];
  if (to && location.pathname === BASE) history.replaceState(here, '', to);
}
async function load(first) {
  try {
    const r = await fetch(BASE + 'data/portal.json', { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    if (first) { take(d); oldLink(); draw(); scrollTo(0, spots[here.k] || 0); return; }
    if (d.at === D.at) return;
    const was = new Set(D.players.filter(leaving).map(p => p.id)), y = scrollY, typingNow = ['INPUT', 'SELECT'].includes(document.activeElement?.tagName); take(d);
    if (!typingNow) { draw(); scrollTo(0, y); }
    const added = d.players.filter(p => leaving(p) && !was.has(p.id)).length; toast(added ? `${plural(added, 'new player')} on the list` : 'Updated with the latest news');
  } catch (e) {
    if (first) { console.error(e); $('#main').prepend(el('p', { class: 'wrap note' }, 'The full page could not be loaded. Check your connection and reload.')); }
  }
}
load(true); setInterval(() => load(false), 120000); setInterval(clock, 30000);
