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
    if p['st'] == 'committed': check(p.get('to') and p['to'] != p['t'], f'{n}: committed nowhere')
r = [p['rank'] for p in P if 'rank' in p]; check(sorted(r) == list(range(1, len(r) + 1)), 'ranks have gaps')
print('\n'.join(bad[:20]) if bad else f'{len(P)} players and {len(T)} schools pass'); sys.exit(bool(bad))
