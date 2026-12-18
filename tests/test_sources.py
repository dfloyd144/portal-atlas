"""The two sources that need a key, run against made-up replies: what is asked for, what it would cost, and that the daily limit holds."""
import argparse, json, os, sys, tempfile, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
import collect as C
C.ARGS = argparse.Namespace(days=2); real = C.ROOT; tmp = Path(tempfile.mkdtemp()); (tmp / 'data').mkdir(); C.ROOT = tmp
(tmp / 'data/x_accounts.json').write_text((real / 'data/x_accounts.json').read_text(encoding='utf-8'), encoding='utf-8')
cfg = json.loads((tmp / 'data/x_accounts.json').read_text(encoding='utf-8')); calls, n, serve = [], [0], [60]
def fake(url, key):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query); calls.append((url.split('?')[0], q))
    if '/users/by' in url: return {'data': [{'id': str(i), 'username': h, 'name': h.upper()} for i, h in enumerate(q['usernames'][0].split(',')) if h != 'max_olson']}
    if '/player/portal' in url: return [{'firstName': 'A', 'lastName': 'B', 'origin': 'Akron', 'destination': None, 'transferDate': '2027-01-04T00:00:00.000Z'}]
    k = min(serve[0], int(q['max_results'][0])); n[0] += k
    return {'data': [{'id': str(n[0] + i), 'text': 'Kansas State QB Avery Johnson plans to enter the transfer portal', 'author_id': '0', 'created_at': '2026-12-18T12:00:00.000Z'} for i in range(k)]} if k else {}
C.call = fake; ok = []
os.environ.pop('X_BEARER_TOKEN', None); os.environ.pop('CFBD_API_KEY', None)
ok.append(('no key, no calls', C.x_posts() == [] and C.cfbd_portal() == [] and not calls))
os.environ['X_BEARER_TOKEN'] = os.environ['CFBD_API_KEY'] = 'test'
a = C.x_posts(); s = [q for u, q in calls if 'search' in u]
ok.append(('posts come back with links', a[0]['u'].startswith('https://x.com/Hayesfawcett3/status/') and a[0]['k'] == 'x'))
ok.append(('queries fit 512 characters and skip unknown accounts', all(len(q['query'][0]) <= 512 for q in s) and not any('max_olson' in q['query'][0] for q in s)))
for _ in range(10): C.x_posts()
ok.append((f"daily limit holds ({n[0]} read of {cfg['daily_posts']})", n[0] <= cfg['daily_posts']))
ok.append(('accounts are looked up once', sum('/users/by' in u for u, _ in calls) == 1))
st = json.loads((tmp / 'data/x_state.json').read_text()); st.update(read=0, since='2099-01-01T00:00:00Z'); (tmp / 'data/x_state.json').write_text(json.dumps(st)); calls.clear(); serve[0] = 0; C.x_posts()
ok.append(('only asks for posts since the last read', [q for u, q in calls if 'search' in u][0]['start_time'][0] == '2099-01-01T00:00:00Z'))
calls.clear(); r = [C.cfbd_portal() for _ in range(5)]
ok.append(('portal list asked for once in three hours', len(calls) == 1 and r[4] == [['A B', 'Akron', None, '2027-01-04']]))
for name, good in ok: print('ok  ' if good else 'FAIL', name)
sys.exit(not all(g for _, g in ok))
