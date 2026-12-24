"""The gate before publishing: if any of this fails, the last good version of the site stays up."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
d = json.loads((ROOT / 'site/data/portal.json').read_text(encoding='utf-8'), parse_constant=lambda c: sys.exit(f'{c} in portal.json: browsers cannot read it'))
P, T, bad = d['players'], d['teams'], []
def check(ok, msg):
    if not ok: bad.append(msg)
check(len(P) >= 150, f'only {len(P)} players'); check(len(T) >= 130, f'only {len(T)} schools'); check(len({p['id'] for p in P}) == len(P), 'a player is listed twice')
for p in P:
    n = f"{p['n']} ({p['team']})"
    check(p['st'] in ('portal', 'committed', 'rumor', 'staying', 'draft'), f'{n}: status {p["st"]}'); check(0 <= p['score'] <= 100, f'{n}: score {p["score"]}')
    check(p['news'] and all(x['u'].startswith('https://') for x in p['news']), f'{n}: no linked story')
    if p['st'] in ('portal', 'rumor'):
        s = sum(p['odds'].values()); check(0.9 < s < 1.01, f'{n}: chances add to {s:.2f}'); check(p['t'] not in p['odds'], f'{n}: current school in the list'); check([x['p'] for x in p['dest']] == sorted((x['p'] for x in p['dest']), reverse=True), f'{n}: list out of order')
    if p['st'] == 'rumor' and not p.get('held'): check(not any(set(d.get('news', {})) - {'visit'} for d in p.get('dest') or []), f'{n}: chances moved by talk before anyone reported a departure')
    if p.get('trend'):   # the last point of the trend is the chance shown now
        q = p['trend']; check(all(abs(v - p['odds'].get(t, 0)) < 0.002 for t, v in zip(q['t'], q['d'][-1][1])), f'{n}: trend does not end at the current chances'); check([a for a, _ in q['d']] == sorted(a for a, _ in q['d']), f'{n}: trend dates out of order')
    if p['st'] == 'committed': check(p.get('to') and p['to'] != p['t'], f'{n}: committed nowhere')
ids = {p['id']: p for p in P}
for t, v in T.items():
    check(v['pos'] and all(0 <= old <= n for n, old in v['pos'].values()), f"{v['n']}: roster counts are off"); check(v['out'] == sum(p['t'] == t and p['st'] in ('portal', 'committed') for p in P), f"{v['n']}: leaving count is off")
    for k, (n, gone, old, who, _) in v['made'].items(): check(n > 0 and gone + old <= n * 1.05 + 25, f"{v['n']}: more {k} leaving than there was"); check(all(ids[i]['t'] == t and ids[i]['st'] in ('portal', 'committed') for i in who), f"{v['n']}: {k} credited to a player who is not leaving")
# a false report that was corrected stays out: the player is not shown as leaving, and the story is not in his news, unless a direct source reported it since
for c in json.loads((ROOT / 'data/corrections.json').read_text(encoding='utf-8')):
    p = ids.get(c['id'])
    if p and p['st'] in ('portal', 'committed', 'rumor'): check(any(x['at'] > c['since'] for x in p['news']), f"{c['name']}: listed on a corrected report")
    check(not any(c['id'] in f['p'] and f['w'] == 'portal' and f['at'] <= c['since'] for f in d['feed']), f"{c['name']}: a corrected story is in the news feed")
# ratings follow the model's grade alone: at one position a better grade never rates lower, however much coverage either player gets
raw = {p['id']: p['raw'] for p in json.loads((ROOT / 'data/players.json').read_text(encoding='utf-8'))}
for g in {p['g'] for p in P}:
    L = sorted((p for p in P if p['g'] == g), key=lambda p: raw[p['id']]); check(all(a['score'] <= b['score'] for a, b in zip(L, L[1:])), f'{g}: ratings are out of order')
r = [p['rank'] for p in P if 'rank' in p]; check(sorted(r) == list(range(1, len(r) + 1)), 'ranks have gaps')
# every player and school has its own address, and the page behind it exists and is filled in
for kind, L in (('player', P), ('school', list(T.values()))):
    check(len({x['slug'] for x in L}) == len(L), f'two {kind}s share an address')
    for x in L:
        f = ROOT / f"site/{kind}/{x['slug']}/index.html"
        if not (x['slug'] and f.exists()): bad.append(f"{x['n']}: no page"); continue
        s = f.read_text(encoding='utf-8'); check('{{' not in s and '/app.js?v=' in s and '<h1>' in s, f"{x['n']}: page not filled in")
for f in ('index.html', '404.html', 'sitemap.xml', 'schools/index.html', 'news/index.html', 'my-schools/index.html', 'how-it-works/index.html'): check((ROOT / 'site' / f).exists(), f'{f} is missing')
print('\n'.join(bad[:20]) if bad else f'{len(P)} players and {len(T)} schools pass'); sys.exit(bool(bad))
