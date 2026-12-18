'use strict';
/* Portal Atlas page. Everything shown comes from data/portal.json; outside text is only ever set as text, never as HTML. */
const $ = s => document.querySelector(s);
const SVGNS = 'http://www.w3.org/2000/svg';
function el(tag, attrs = {}, ...kids) {
  const n = ['svg', 'rect', 'path'].includes(tag) ? document.createElementNS(SVGNS, tag) : document.createElement(tag);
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
const href = u => (/^https:\/\//.test(u || '') ? u : null);
const pct = p => (p >= 0.01 ? Math.round(p * 100) + '%' : '<1%');
const fold = s => s.normalize('NFKD').replace(/[\u0300-\u036f'’.]/g, '').toLowerCase();
const plural = (n, w) => `${n.toLocaleString()} ${w}${n === 1 ? '' : 's'}`;
const GROUPS = [['QB', 'QB'], ['RB', 'RB'], ['WR', 'WR'], ['TE', 'TE'], ['OL', 'OL'], ['DL', 'DL / Edge'], ['LB', 'LB'], ['DB', 'DB'], ['ST', 'K / P']];
const groupName = g => GROUPS.find(x => x[0] === g)[1];
const STATUS = { portal: 'In or entering', committed: 'Committed', rumor: 'Rumored', staying: 'Staying', draft: 'NFL draft' };
const YEAR = { 1: 'Freshman', 2: 'Sophomore', 3: 'Junior', 4: 'Senior' };
const SORTS = { rank: 'Score', src: 'Most covered', last: 'Latest news', first: 'Newest entry', land: 'Chance of landing' };
const EMPTY = () => ({ q: '', st: ['portal', 'committed'], g: [], conf: [], yr: [], stars: [], from: '', land: '', min: 0, named: false, watch: false, sort: 'rank' });
let D = null, P = new Map(), tab = 'players', open = null, school = null;
let F = Object.assign(EMPTY(), store.get('filters', {})), feedF = store.get('feed', []), feedQ = '', schoolSort = 'out';
const watch = new Set(store.get('watch', []));

const team = id => D.teams[id];
const teamName = p => (team(p.t) ? team(p.t).n : p.team);
const confOf = p => (team(p.t) ? team(p.t).conf : 'FCS');
function ago(iso) {
  const m = (Date.now() - new Date(iso)) / 6e4;
  if (m < 1) return 'just now';
  if (m < 60) return `${Math.round(m)} min ago`;
  if (m < 1440) return `${Math.round(m / 60)} h ago`;
  if (m < 2880) return 'yesterday';
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}
const day = iso => new Date(iso).toLocaleDateString(undefined, { month: 'long', day: 'numeric' });
function dot(t) {
  const r = el('rect', { width: 9, height: 9 }); r.style.fill = '#' + ((team(t) || {}).c || '7f899c');
  return el('svg', { class: 'dot', viewBox: '0 0 9 9', 'aria-hidden': 'true' }, r);
}
const meter = v => el('svg', { viewBox: '0 0 100 6', preserveAspectRatio: 'none', 'aria-hidden': 'true' }, el('rect', { width: 100, height: 6 }), el('rect', { width: Math.max(1.5, v), height: 6 }));
const starRow = p => (p.stars ? el('span', { class: 'stars', title: `${p.stars}-star recruit (ESPN grade ${p.grade})`, role: 'img', 'aria-label': `${p.stars}-star recruit` }, '★'.repeat(p.stars)) : null);
const points = p => String(Math.min(99, Math.round(p.score)));
const shortName = n => Object.values(D.teams).find(t => t.n === n)?.ab || n;
const landP = (p, t) => (p.odds && p.odds[t]) || 0;

/* Filtering. Chips of one kind add up, different kinds narrow. `skip` leaves one kind out, so its own chips can show what each would give. */
const TESTS = {
  q: p => { const h = fold(`${p.n} ${teamName(p)} ${p.pos} ${p.home || ''}`); return fold(F.q).split(/\s+/).filter(Boolean).every(w => h.includes(w)); },
  st: p => !F.st.length || F.st.includes(p.st),
  g: p => !F.g.length || F.g.includes(p.g),
  conf: p => !F.conf.length || F.conf.includes(confOf(p)),
  yr: p => !F.yr.length || F.yr.includes(p.yr),
  stars: p => !F.stars.length || F.stars.includes(p.stars || 0),
  from: p => !F.from || p.t === F.from,
  land: p => !F.land || landP(p, F.land) > 0,
  min: p => p.score >= F.min,
  named: p => !F.named || Boolean(p.to) || (p.dest || []).some(d => d.news),
  watch: p => !F.watch || watch.has(p.id)
};
const passes = (p, skip) => Object.entries(TESTS).every(([k, f]) => k === skip || f(p));
const SORT = {
  rank: (a, b) => b.score - a.score,
  src: (a, b) => b.src - a.src || b.score - a.score,
  last: (a, b) => b.last.localeCompare(a.last),
  first: (a, b) => b.first.localeCompare(a.first),
  land: (a, b) => landP(b, F.land) - landP(a, F.land)
};
const listed = () => D.players.filter(p => passes(p)).sort(SORT[F.sort] || SORT.rank);
const save = () => store.set('filters', F);
function setF(o) { Object.assign(F, o); if (F.sort === 'land' && !F.land) F.sort = 'rank'; save(); drawList(); drawRail(); }
const toggle = (k, v) => setF({ [k]: F[k].includes(v) ? F[k].filter(x => x !== v) : [...F[k], v] });

function chips(kind, opts) {
  const base = D.players.filter(p => passes(p, kind));
  return el('div', { class: 'chips' }, opts.map(([v, label, test]) => {
    const n = base.filter(test).length;
    return el('button', { class: 'chip' + (n ? '' : ' none'), 'aria-pressed': String(F[kind].includes(v)), 'data-k': kind + v, onclick: () => toggle(kind, v) }, label, el('i', {}, n));
  }));
}
function schoolPick(k, label) {
  const names = Object.entries(D.teams).sort((a, b) => a[1].n.localeCompare(b[1].n));
  return el('select', { 'aria-label': label, 'data-k': k, onchange: e => setF({ [k]: e.target.value, ...(k === 'land' ? { sort: e.target.value ? 'land' : 'rank' } : {}) }) },
    el('option', { value: '' }, 'Any school'), names.map(([id, t]) => el('option', { value: id, selected: F[k] === id }, t.n)));
}
function drawRail() {
  const rail = $('.rail'); if (!rail) return;
  const focus = document.activeElement?.dataset?.k, top = rail.scrollTop, big = ['SEC', 'Big Ten', 'Big 12', 'ACC'];
  const confs = [...new Set(Object.values(D.teams).map(t => t.conf))].sort((a, b) => (big.indexOf(a) + 1 || 9) - (big.indexOf(b) + 1 || 9) || a.localeCompare(b));
  const head = (t, k) => el('h4', {}, t, F[k].length ? el('button', { onclick: () => setF({ [k]: [] }) }, 'Clear') : null);
  const search = el('input', { type: 'search', placeholder: 'Player, school or hometown', value: F.q, 'data-k': 'q', 'aria-label': 'Search players', oninput: e => { F.q = e.target.value; save(); drawList(); } });
  const range = el('input', { type: 'range', min: 0, max: 95, step: 5, value: F.min, 'aria-label': 'Lowest score', 'data-k': 'min', oninput: e => { F.min = Number(e.target.value); e.target.nextSibling.textContent = F.min; save(); drawList(); } });
  const tick = (k, label) => el('label', { class: 'check' }, el('input', { type: 'checkbox', checked: F[k], 'data-k': k, onchange: e => setF({ [k]: e.target.checked }) }), label);
  rail.replaceChildren(search,
    head('Position', 'g'), chips('g', GROUPS.map(([g, l]) => [g, l, p => p.g === g])),
    head('Status', 'st'), chips('st', Object.entries(STATUS).map(([s, l]) => [s, l, p => p.st === s])),
    el('h4', {}, 'Could land at'), schoolPick('land', 'Could land at'),
    el('h4', {}, 'Leaving'), schoolPick('from', 'Leaving'),
    head('Leaving conference', 'conf'), chips('conf', [...confs, 'FCS'].map(c => [c, c, p => confOf(p) === c])),
    head('Class in 2026', 'yr'), chips('yr', [1, 2, 3, 4].map(y => [y, YEAR[y], p => p.yr === y])),
    head('Recruiting stars', 'stars'), chips('stars', [5, 4, 3, 2, 0].map(s => [s, s ? `${s}★` : 'Unrated', p => (p.stars || 0) === s])),
    el('h4', {}, 'Lowest score'), el('div', { class: 'range' }, range, el('output', {}, F.min)),
    tick('named', 'A school has been named in the news'), tick('watch', `My watchlist (${watch.size})`),
    el('div', { class: 'done' }, el('button', { class: 'btn', onclick: () => setF(EMPTY()) }, 'Reset'), el('button', { class: 'btn main', onclick: () => rail.classList.remove('open') }, `Show ${plural(listed().length, 'player')}`)));
  rail.scrollTop = top;
  if (focus) rail.querySelector(`[data-k="${CSS.escape(focus)}"]`)?.focus({ preventScroll: true });
}
function starBtn(p) {
  return el('button', { class: 'star', 'aria-pressed': String(watch.has(p.id)), 'aria-label': `Watch ${p.n}`, onclick: e => {
    e.stopPropagation();
    if (watch.has(p.id)) watch.delete(p.id); else watch.add(p.id);
    store.set('watch', [...watch]); e.currentTarget.setAttribute('aria-pressed', String(watch.has(p.id)));
    drawRail(); if (F.watch) drawList();
  } }, el('svg', { viewBox: '0 0 20 20' }, el('path', { d: 'm10 2.5 2.3 4.8 5.2.7-3.8 3.6.9 5.2L10 14.3l-4.6 2.5.9-5.2L2.5 8l5.2-.7z' })));
}
const destPill = d => el('span', { class: 'd' + (d.news ? ' news' : ''), title: d.news ? 'This school has been named in the news' : null }, dot(d.t), team(d.t).n, el('b', {}, pct(d.p)));
function destCell(p) {
  if (p.to) return el('span', { class: 'd news' }, dot(p.to), team(p.to)?.n || p.to, el('b', {}, 'committed'));
  if (F.land) return el('span', { class: 'd' }, dot(F.land), team(F.land).n, el('b', {}, pct(landP(p, F.land))));
  return el('div', { class: 'dest' }, (p.dest || []).slice(0, 3).map(destPill));
}
function drawList() {
  const box = $('.scroll.players'); if (!box) return;
  const L = listed();
  $('.bar h1').textContent = plural(L.length, 'player');
  $('.bar .sub').textContent = F.land ? `Sorted by the chance of landing at ${team(F.land).n}` : `${D.read.items.toLocaleString()} headlines and posts read`;
  const srt = $('#sort'); srt.value = F.sort; srt.querySelector('[value="land"]').disabled = !F.land;
  if (!L.length) {
    box.replaceChildren(el('div', { class: 'empty' }, 'No players match these filters.', el('br'), el('button', { class: 'btn', onclick: () => setF(EMPTY()) }, 'Reset filters')));
    return;
  }
  const th = (k, label, cls) => el('th', { class: [cls, F.sort === k && 'on'].filter(Boolean).join(' ') || null, 'aria-sort': F.sort === k ? 'descending' : null }, el('button', { onclick: () => setF({ sort: k }) }, label));
  const plain = label => el('th', {}, el('span', {}, label));
  const row = p => el('tr', { class: open === p.id ? 'on' : null, 'data-id': p.id, onclick: () => show(p.id) },
    el('td', { class: 'rk' }, p.rank || '–', p.prank ? el('small', {}, `${groupName(p.g).split(' ')[0]} ${p.prank}`) : null),
    el('td', { class: 'c-name' }, el('button', { class: 'nm' }, p.n), el('div', { class: 'mt' }, el('span', { class: 'pos' }, p.pos), YEAR[p.yr] || null, starRow(p), p.st !== 'portal' ? el('span', { class: 'st ' + p.st }, STATUS[p.st]) : null)),
    el('td', { class: 'c-from' }, el('span', { class: 'sch' }, dot(p.t), teamName(p))),
    el('td', { class: 'c-score' }, el('span', { class: 'score' }, meter(p.score), points(p))),
    el('td', { class: 'c-dest' }, destCell(p)),
    el('td', { class: 'c-cov r num hide-m' }, p.src), el('td', { class: 'c-last hide-m when' }, ago(p.last)), el('td', { class: 'c-star' }, starBtn(p)));
  const y = box.scrollTop;
  box.replaceChildren(el('table', { class: 'pl' },
    el('thead', {}, el('tr', {}, plain('Rank'), plain('Player'), plain('From'), th('rank', 'Score'), plain(F.land ? 'Chance' : 'Likeliest next schools'), th('src', 'Outlets', 'r hide-m'), th('last', 'Last news', 'hide-m'), plain('Watch'))),
    el('tbody', {}, L.map(row))));
  box.scrollTop = y;
}

/* One player */
function stats(p) {
  if (!p.stats?.length) return el('p', { class: 'small' }, p.g === 'OL' ? 'Linemen have no public stats, so this score rests on recruiting grade, program and news coverage.' : 'No FBS stats on file for this player.');
  const labs = []; p.stats.forEach(s => s[3].forEach(([l]) => labs.includes(l) || labs.push(l)));
  return el('div', { class: 'stt' }, el('table', {}, el('thead', {}, el('tr', {}, ['Season', 'G', ...labs].map(x => el('th', {}, x)))),
    el('tbody', {}, p.stats.map(([y, t, g, l]) => el('tr', {}, el('td', { title: t }, `${y} ${shortName(t)}`), el('td', {}, g || '–'), labs.map(x => el('td', {}, (l.find(a => a[0] === x) || [0, '–'])[1].toLocaleString())))))));
}
function oddsRow(p, d, hi) {
  const news = d.news || {};
  return el('div', { class: 'od' },
    el('button', { class: 'n', onclick: () => { school = d.t; go('schools'); } }, el('span', { class: 'sch' }, dot(d.t), team(d.t).n)), el('span', { class: 'p' }, pct(d.p)), meter(d.p / hi * 100),
    el('div', { class: 'w' },
      news.visit ? el('span', { class: 'nw' }, `Visit in the news (${plural(news.visit, 'outlet')})`) : null,
      news.link ? el('span', { class: 'nw' }, `Linked by ${plural(news.link, 'outlet')}`) : null,
      d.why.map(w => el('span', {}, w === 'state_pull' ? `${d.hs} players from ${(p.home || '').split(', ').at(-1) || 'home state'}` : D.labels[w])), d.mi != null ? `${d.mi.toLocaleString()} mi from home` : null));
}
function panel(p) {
  const moved = (p.career || []).reduce((a, [y, t]) => (a.at(-1)?.[1] === t ? a : [...a, [y, t]]), []);
  const q = encodeURIComponent(`"${p.n}" ${teamName(p)} portal`), hi = p.dest?.[0]?.p || 1, where = team(p.to)?.n || p.to;
  const facts = [YEAR[p.yr], p.ht && `${Math.floor(p.ht / 12)}-${p.ht % 12}`, p.wt && `${p.wt} lb`, p.home].filter(Boolean).join(' · ');
  const lead = {
    portal: `Reported leaving by ${plural(p.rep, 'outlet')}, first on ${day(p.first)}.`,
    rumor: 'Outlets have raised a possible transfer. Nothing is confirmed, and much early talk comes to nothing.',
    staying: `Reported staying at ${teamName(p)}.`, draft: 'Reported entering the NFL draft.', committed: `Committed to ${where}, per ${plural(p.rep, 'outlet')}.`
  }[p.st];
  const fact = (v, l) => el('div', { class: 'fact' }, el('b', {}, v), el('span', {}, l));
  const rest = p.dest ? Math.max(0, 1 - p.dest.slice(0, 10).reduce((a, d) => a + d.p, 0)) : 0;
  return el('aside', { class: 'panel', 'aria-label': p.n }, el('button', { class: 'btn close', onclick: () => show(null) }, 'Close'), el('h2', {}, p.n),
    el('div', { class: 'mt' }, el('span', { class: 'pos' }, p.pos), facts),
    el('div', { class: 'mt' }, el('span', { class: 'sch' }, dot(p.t), teamName(p)), el('span', { class: 'st ' + p.st }, STATUS[p.st]), starRow(p)),
    el('p', { class: 'lead' }, lead),
    el('div', { class: 'facts' }, fact(points(p), 'Score out of 100'), fact(p.rank || '–', p.rank ? 'Overall rank' : 'Not ranked overall'), fact(p.prank || '–', `Rank at ${groupName(p.g)}`)),
    p.thin ? el('p', { class: 'small' }, 'Limited data: this score leans on fewer facts than most.') : null,
    p.dest ? [el('h3', {}, 'Likeliest next schools'), el('p', { class: 'small' }, 'Chance of each school, assuming the next stop is an FBS program. Green tags come from news reports. The rest comes from how past transfers moved.'),
      p.dest.slice(0, 10).map(d => oddsRow(p, d, hi)), el('p', { class: 'small' }, `Every other school together: ${pct(rest)}`)] : null,
    el('h3', {}, 'Stats'), stats(p),
    moved.length > 1 ? [el('h3', {}, 'Path so far'), el('p', {}, moved.map(([y, t]) => `${t} (${y})`).join(' → '))] : null,
    el('h3', {}, 'News and rumors'),
    p.news.map(n => el('div', { class: 'nw-i' }, el('a', { href: href(n.u), target: '_blank', rel: 'noopener noreferrer' }, n.t), el('div', {}, `${n.s} · ${ago(n.at)}${n.k === 'bsky' ? ' · Bluesky' : n.k === 'x' ? ' · X' : ''}`))),
    el('div', { class: 'links' }, [['Search X', `https://x.com/search?q=${q}&f=live`], ['Search Bluesky', `https://bsky.app/search?q=${q}`], ['Search news', `https://news.google.com/search?q=${q}`]].map(([l, u]) => el('a', { href: u, target: '_blank', rel: 'noopener noreferrer' }, l))));
}
function show(id) {
  const back = open;
  $('.panel')?.remove(); open = id && P.has(id) ? id : null;
  document.querySelectorAll('tr.on').forEach(r => r.classList.remove('on'));
  if (open) {
    $('main').append(panel(P.get(open))); $('.panel .close').focus({ preventScroll: true });
    document.querySelector(`tr[data-id="${CSS.escape(open)}"]`)?.classList.add('on');
  } else if (back) document.querySelector(`tr[data-id="${CSS.escape(back)}"] .nm`)?.focus({ preventScroll: true });
  history.replaceState(null, '', '#' + tab + (open ? '/' + open : ''));
}

/* Views */
function viewPlayers() {
  $('main').replaceChildren(el('aside', { class: 'rail', 'aria-label': 'Filters' }),
    el('section', { class: 'mid' },
      el('div', { class: 'bar' }, el('button', { class: 'btn filt', onclick: () => $('.rail').classList.add('open') }, 'Filters'), el('h1', {}), el('span', { class: 'sub' }), el('span', { class: 'gap' }),
        el('label', {}, el('span', { class: 'lbl' }, 'Sort'), el('select', { id: 'sort', onchange: e => setF({ sort: e.target.value }) }, Object.entries(SORTS).map(([k, l]) => el('option', { value: k }, l)))),
        el('button', { class: 'btn reset', onclick: () => setF(EMPTY()) }, 'Reset')),
      el('div', { class: 'scroll players' })));
  drawRail(); drawList();
}
const FK = { portal: 'Entering', committed: 'Commitments', rumor: 'Talk', staying: 'Staying', draft: 'NFL draft' };
function feedItem(f) {
  const via = f.k === 'bsky' ? ' on Bluesky' : f.k === 'x' ? ' on X' : '';
  return el('article', { class: 'fi' }, el('time', { datetime: f.at }, ago(f.at)), el('div', {}, el('a', { class: 'h', href: href(f.u), target: '_blank', rel: 'noopener noreferrer' }, f.t),
    el('div', { class: 'x' }, el('span', { class: 'st ' + f.w }, FK[f.w]), f.s + via, f.p.map(i => P.get(i)).filter(Boolean).map(p => el('button', { class: 'plink', onclick: () => show(p.id) }, `${p.n}, ${p.pos}`)), f.to.filter(team).map(t => el('span', { class: 'sch' }, dot(t), team(t).n)))));
}
function viewFeed() {
  const draw = () => {
    const q = fold(feedQ), L = D.feed.filter(f => (!feedF.length || feedF.includes(f.w)) && (!q || fold(`${f.t} ${f.s} ${f.p.map(i => P.get(i)?.n).join(' ')}`).includes(q)));
    $('.feed').replaceChildren(...(L.length ? L.slice(0, 200).map(feedItem) : [el('div', { class: 'empty' }, 'Nothing in the feed matches.')]));
    $('.bar .chips').replaceChildren(...Object.entries(FK).map(([k, l]) => el('button', { class: 'chip', 'aria-pressed': String(feedF.includes(k)), onclick: () => { feedF = feedF.includes(k) ? feedF.filter(x => x !== k) : [...feedF, k]; store.set('feed', feedF); draw(); } }, l, el('i', {}, D.feed.filter(f => f.w === k).length))));
  };
  $('main').replaceChildren(el('section', { class: 'mid' },
    el('div', { class: 'bar' }, el('h1', {}, 'Rumors and news'), el('div', { class: 'chips' }), el('span', { class: 'gap' }), el('input', { type: 'search', placeholder: 'Search the feed', 'aria-label': 'Search the feed', value: feedQ, oninput: e => { feedQ = e.target.value; draw(); } })),
    el('div', { class: 'scroll' }, el('div', { class: 'feed' }))));
  draw();
}
const coach = t => (t.hc ? `${t.hc[0]}${t.hc[1] ? `, from ${t.hc[1]}` : ''}` : '');
function viewSchools() {
  const K = { n: ['School'], out: ['Leaving', t => t.out], in: ['Committed', t => t.in], exp: ['Expected arrivals', t => t.exp] };
  const L = Object.entries(D.teams).sort((a, b) => (schoolSort === 'n' ? 0 : K[schoolSort][1](b[1]) - K[schoolSort][1](a[1])) || a[1].n.localeCompare(b[1].n));
  const y = $('.scroll.schools')?.scrollTop || 0;
  const th = (k, c) => el('th', { class: [c, schoolSort === k && 'on'].filter(Boolean).join(' ') || null }, el('button', { onclick: () => { schoolSort = k; viewSchools(); } }, K[k][0]));
  const row = ([id, t]) => el('tr', { class: school === id ? 'on' : null, onclick: () => { school = id; viewSchools(); } },
    el('td', {}, el('button', { class: 'nm' }, el('span', { class: 'sch' }, dot(id), t.n))), el('td', { class: 'hide-m' }, t.conf), el('td', { class: 'r num' }, t.out), el('td', { class: 'r num' }, t.in), el('td', { class: 'r num' }, t.exp.toFixed(1)), el('td', { class: 'hide-m' }, coach(t)));
  $('main').replaceChildren(el('section', { class: 'mid' }, el('div', { class: 'bar' }, el('h1', {}, 'Schools'), el('span', { class: 'sub' }, 'Expected arrivals adds up every listed player’s chance of landing there.')),
    el('div', { class: 'scroll schools' }, el('table', {}, el('thead', {}, el('tr', {}, th('n'), el('th', { class: 'hide-m' }, el('span', {}, 'Conference')), th('out', 'r'), th('in', 'r'), th('exp', 'r'), el('th', { class: 'hide-m' }, el('span', {}, 'New head coach')))), el('tbody', {}, L.map(row))))));
  $('.scroll.schools').scrollTop = y;
  if (!school || !team(school)) return;
  const t = team(school), out = D.players.filter(p => p.t === school && ['portal', 'committed'].includes(p.st)).sort(SORT.rank), inn = D.players.filter(p => p.to === school);
  const line = (p, right) => el('div', { class: 'od' }, el('button', { class: 'n', onclick: () => { go('players'); show(p.id); } }, p.n, ' ', el('span', { class: 'pos' }, p.pos)), el('span', { class: 'p' }, right), el('div', { class: 'w' }, `${teamName(p)} · score ${points(p)}`));
  const full = () => { F = Object.assign(EMPTY(), { land: school, sort: 'land' }); save(); go('players'); };
  $('main').append(el('aside', { class: 'panel', 'aria-label': t.full }, el('button', { class: 'btn close', onclick: () => { school = null; viewSchools(); } }, 'Close'), el('h2', {}, el('span', { class: 'sch' }, dot(school), t.n)),
    el('p', {}, t.conf + (t.hc ? `. New head coach: ${coach(t)}.` : '')),
    el('h3', {}, 'Likeliest pickups'), el('p', { class: 'small' }, 'Listed players with the best chance of landing here.'), t.tg.map(([i, q]) => P.get(i) && line(P.get(i), pct(q))), el('p', {}, el('button', { class: 'btn', onclick: full }, 'See the full list')),
    inn.length ? [el('h3', {}, 'Committed here'), inn.map(p => line(p, points(p)))] : null,
    el('h3', {}, `Leaving (${out.length})`), out.length ? out.map(p => line(p, points(p))) : el('p', { class: 'small' }, 'No departures reported.')));
}
function viewHow() {
  const r = D.report, m = r.destination.model, c = r.destination.closest_to_home, z = r.destination.random, u = r.rumors, a = r.rating.all, f = x => Math.round(x * 100) + '%';
  const tr = (l, s) => el('tr', {}, el('td', {}, l), ['top1', 'top5', 'top10', 'top25'].map(k => el('td', { class: 'r num' }, f(s[k]))));
  const h = t => el('h2', {}, t), p = t => el('p', {}, t), li = t => el('li', {}, t);
  $('main').replaceChildren(el('div', { class: 'scroll' }, el('article', { class: 'how' }, el('h1', {}, 'How it works'),
    p('Portal Atlas reads public sports news, works out who is leaving, scores each player, and gives every FBS school a chance of landing them. This page covers where the numbers come from and how well they have held up.'),
    h('Who is on the list'), p('Headlines and posts are matched to 2026 college rosters. A player is listed once an established outlet reports a departure, or two separate outlets do. The window runs January 4 to 13, 2027, and the NCAA does not publish the portal, so “In or entering” means reported, not officially confirmed. Every player links to the stories behind the status.'),
    h('Player score'), p(`The score learns from ${a.n_train.toLocaleString()} real transfers after the 2021 to 2024 seasons. Position by position, it looks at stats, games, recruiting grade, class and program, and asks which players went on to bigger programs and bigger roles. The number of outlets covering a player is then mixed in, because last winter it added information the stats missed.`),
    p(`On ${a.n_test.toLocaleString()} transfers from last winter that it had never seen, the score before coverage had a rank correlation of ${a.value.toFixed(2)} with how players turned out (1 is perfect, 0 is no better than chance). Recruiting grade alone managed ${a.grade_only.toFixed(2)}. It is weakest for offensive linemen (${r.rating.by_position.OL.value.toFixed(2)}), who have no public stats. Kickers and punters are ranked only against each other.`),
    h('Where they land'), p('Each school’s chance comes from how past transfers moved: distance from home, program level, who recruited them in high school, how heavily a school uses the portal, and coaching changes. On last winter’s transfers, with no rumors used, this is how often the real school was on the list:'),
    el('table', {}, el('thead', {}, el('tr', {}, ['', 'Top 1', 'Top 5', 'Top 10', 'Top 25'].map((x, i) => el('th', { class: i ? 'r' : null }, x)))), el('tbody', {}, tr('This model', m), tr('Closest school to home', c), tr('Random guess', z))),
    p('So the school at the top is usually not the final choice. With 138 schools to choose from, read these as odds, not predictions.'),
    h('What rumors are worth'), p(`Rumor weights were measured on ${u.players} of last winter’s transfers. Schools a player was reported visiting were the real destination ${f(u.mentions.visit.came_true)} of the time (${u.mentions.visit.n} cases). Schools a player was only linked to came true ${f(u.mentions.link.came_true)} of the time (${u.mentions.link.n} cases). Among the ${u.with_rumors} players with any rumor, using them moved the real school into the top 5 for ${f(u.rumored_players_with_weights.top5)}, up from ${f(u.rumored_players_facts_only.top5)}. That is a small sample, so these weights could shift.`),
    h('Sources'), el('ul', {}, li(`News headlines from ${D.read.feeds} searches and feeds, with one for every FBS school. Only the headline, outlet, time and link are kept.`), li('Bluesky posts, only from verified accounts or ones with a real following.'),
      li(D.read.x ? 'X posts, through its official search service.' : 'X posts are not read yet, because X charges for that access. Each player has a link that searches X.'), li('Rosters and stats from ESPN and the sportsdataverse project (CC BY 4.0). Coaching changes from Wikipedia (CC BY-SA 4.0).')),
    p('Portal Atlas is an independent project, not affiliated with the NCAA, any school or any outlet. If a status looks wrong, trust the linked story.'))));
}
const VIEWS = { players: viewPlayers, feed: viewFeed, schools: viewSchools, how: viewHow };
function go(t) {
  tab = VIEWS[t] ? t : 'players'; open = null; if (tab !== 'schools') school = null;
  document.querySelectorAll('[role="tab"]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
  VIEWS[tab](); history.replaceState(null, '', '#' + tab);
}
function clock() {
  if (!D) return;
  $('#updated').textContent = `Updated ${ago(D.read.collected)}`;
  const start = new Date(D.window.opens + 'T05:00:00Z'), end = new Date(+new Date(D.window.closes + 'T05:00:00Z') + 864e5), w = $('#window');
  const days = Math.ceil((start - Date.now()) / 864e5), left = Math.ceil((end - Date.now()) / 864e5);
  w.textContent = days > 0 ? `Opens in ${plural(days, 'day')}` : left > 0 ? `Open, ${plural(left, 'day')} left` : 'Portal closed';
  w.classList.toggle('open', days <= 0 && left > 0);
}
function take(d) { D = d; P = new Map(d.players.map(p => [p.id, p])); clock(); }
async function load(first) {
  try {
    const r = await fetch('data/portal.json', { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    if (first) { take(d); const [t, id] = location.hash.slice(1).split('/'); go(t || 'players'); if (id) show(id); return; }
    if (d.at === D.at) return;
    const was = new Set(D.players.filter(p => p.st === 'portal').map(p => p.id)); take(d);
    const added = d.players.filter(p => p.st === 'portal' && !was.has(p.id)).length, t = $('#toast');
    if (tab === 'players') { drawRail(); drawList(); } else if (tab === 'feed') viewFeed();
    t.textContent = added ? `${plural(added, 'new player')} in the portal` : 'Updated with the latest news'; t.hidden = false; setTimeout(() => { t.hidden = true; }, 5000);
  } catch (e) {
    if (first) { console.error(e); $('main').replaceChildren(el('p', { class: 'loading' }, 'The player list could not be loaded. Check your connection and reload the page.')); }
  }
}
document.querySelectorAll('[role="tab"]').forEach(b => b.addEventListener('click', () => go(b.dataset.tab)));
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  if ($('.rail.open')) $('.rail').classList.remove('open'); else if (open) show(null); else if (school) { school = null; viewSchools(); }
});
load(true); setInterval(() => load(false), 120000); setInterval(clock, 30000);
