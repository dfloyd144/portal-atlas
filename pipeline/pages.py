"""Writes the site's pages: one small HTML file for every address (each player, each school, each section), so that links can be shared,
opened directly and found by search engines. app.js then takes over and draws the full page from data/portal.json.
    SITE_URL   where the site lives, for example https://example.com or https://name.github.io/repo (default: the local preview)"""
import hashlib, html, json, os, shutil, sys, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; SITE = ROOT / 'site'
NAME = 'Portal Atlas'   # the one place the site's name is set
URL = (os.environ.get('SITE_URL') or 'http://localhost:8791').rstrip('/'); URL = URL if '//localhost' in URL else URL.replace('http://', 'https://'); BASE = urllib.parse.urlparse(URL).path.rstrip('/') + '/'
STATUS = {'portal': 'leaving', 'committed': 'committed', 'rumor': 'the subject of transfer talk', 'staying': 'staying', 'draft': 'entering the NFL draft'}
D = json.loads((SITE / 'data/portal.json').read_text(encoding='utf-8')); P = {p['id']: p for p in D['players']}; T = D['teams']
SHELL = (ROOT / 'pipeline/page.html').read_text(encoding='utf-8'); e = lambda s: html.escape(str(s), quote=True)
V = hashlib.sha256((SITE / 'app.js').read_bytes() + (SITE / 'style.css').read_bytes()).hexdigest()[:10]   # a new version gets a new address, so nobody runs old code on new data
pct = lambda q: f'{q:.0%}' if q >= 0.01 else 'under 1%'
urls = []


def page(path, title, desc, body, index=True):
    s = SHELL
    for k, v in {'title': e(title), 'desc': e(desc), 'name': e(NAME), 'base': BASE, 'v': V, 'body': body, 'robots': f'<link rel="canonical" href="{URL}/{path}">' if index else '<meta name="robots" content="noindex">'}.items(): s = s.replace('{{' + k + '}}', v)
    f = SITE / (path + 'index.html' if not path.endswith('.html') else path); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(s, encoding='utf-8', newline='\n')
    if index: urls.append(path)


plink = lambda p: f'<a href="{BASE}player/{p["slug"]}/">{e(p["n"])}</a>, {e(p["pos"])}, {e(p["team"])}'
tlink = lambda t: f'<a href="{BASE}school/{T[t]["slug"]}/">{e(T[t]["n"])}</a>'
ul = lambda items: '<ul>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>'
for d in ('player', 'school', 'schools', 'news', 'my-schools', 'how-it-works'): shutil.rmtree(SITE / d, ignore_errors=True)

out = [p for p in D['players'] if p['st'] in ('portal', 'committed')]
page('', f'{NAME}: college football transfer portal tracker', f'{len(out)} college football players leaving for the transfer portal, how good each one is, and the chance of every school landing them. Updated through the day.',
     '<h1>College football transfer portal</h1>' + ul(plink(p) for p in out[:60]))
for p in D['players']:
    to = T[p['to']]['n'] if p.get('to') in T else p.get('to'); st = f'committed to {to}' if to else STATUS[p['st']]
    odds = [f"{T[x['t']]['n']} {pct(x['p'])}" for x in p.get('dest', [])[:3]]
    page(f"player/{p['slug']}/", f"{p['n']}, {p['team']} {p['pos']}: transfer portal news and odds | {NAME}", f"{p['n']} ({p['pos']}, {p['team']}) is reported {st}." + (f" Likeliest next schools: {', '.join(odds)}." if odds else ''),
         f"<h1>{e(p['n'])}</h1><p>{e(p['pos'])}, {e(p['team'])}. Reported {e(st)}.</p>" + (ul(f"{tlink(x['t'])} {pct(x['p'])}" for x in p['dest'][:10]) if p.get('dest') else ''))
for t, v in T.items():
    go = [p for p in out if p['t'] == t]
    page(f"school/{v['slug']}/", f"{v['full']} transfer portal: who is leaving and who could come | {NAME}", f"{v['n']} football transfer portal tracker: {len(go)} players reported leaving, plus the players most likely to land at {v['n']}.",
         f"<h1>{e(v['n'])}</h1><h2>Leaving</h2>" + (ul(plink(p) for p in go) if go else '<p>No departures reported.</p>') + '<h2>Could come</h2>' + ul(f'{plink(P[i])}: {pct(q)}' for i, q in v['tg'] if i in P))
page('schools/', f'Transfer portal by school | {NAME}', 'Every FBS football program: players leaving, players committed, and expected arrivals.', '<h1>Schools</h1>' + ul(f"{tlink(t)}: {v['out']} leaving" for t, v in sorted(T.items(), key=lambda a: a[1]['n'])))
page('news/', f'Transfer portal news and rumors | {NAME}', 'The latest college football transfer portal headlines, matched to the players and schools they name.', '<h1>News and rumors</h1><p>Loading the latest headlines.</p>')
page('how-it-works/', f'How the ratings and chances work | {NAME}', 'Where the player ratings and landing chances come from, and how well they have held up.', '<h1>How it works</h1><p>Loading.</p>')
page('my-schools/', f'My schools | {NAME}', 'Follow your schools.', '<h1>My schools</h1><p>Loading.</p>', index=False)
page('404.html', f'Not found | {NAME}', 'That page is not here.', f'<h1>That page isn’t here</h1><p><a href="{BASE}">See every player</a></p>', index=False)
(SITE / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(f'<url><loc>{URL}/{u}</loc><lastmod>{D["at"][:10]}</lastmod></url>' for u in urls) + '\n</urlset>\n', encoding='utf-8', newline='\n')
(SITE / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n', encoding='utf-8', newline='\n')
print(len(urls), 'pages at', URL)
