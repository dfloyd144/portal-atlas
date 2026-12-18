"""Collects portal headlines and posts from public feeds into data/items.json. Nothing behind a login or paywall is read;
only the headline, the outlet, the time and the link are kept.
    python pipeline/collect.py            every school, last 2 days (what the schedule runs)
    python pipeline/collect.py --days 40  a full sweep
X needs a paid key: if the environment has X_BEARER_TOKEN, recent posts are read through X's official search endpoint."""
import argparse, datetime as dt, email.utils, html, json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from espn import get, get_json, pmap
from history import nkey
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'items.json'
BSKY = 'https://api.bsky.app/xrpc/'
NOW = dt.datetime.now(dt.timezone.utc)
iso = lambda d: d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
log = []


def gnews(q, days, hint=None):
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': f'{q} when:{days}d', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'})
    out = []
    for i in ET.fromstring(get(url)).iter('item'):
        src = i.findtext('source') or ''; t = html.unescape(i.findtext('title') or '')
        if src and t.endswith(' - ' + src): t = t[:-len(src) - 3]
        out.append({'t': t, 'u': i.findtext('link'), 's': src, 'at': iso(email.utils.parsedate_to_datetime(i.findtext('pubDate'))), 'k': 'news', 'h': hint})
    return out


def rss(url, name):
    b = get(url); out = []
    for i in ET.fromstring(b).iter('item'):
        d = i.findtext('pubDate')
        try: at = iso(email.utils.parsedate_to_datetime(d))
        except Exception: continue
        out.append({'t': html.unescape((i.findtext('title') or '').strip()), 'u': (i.findtext('link') or '').strip(), 's': name, 'at': at, 'k': 'news', 'h': None})
    return [x for x in out if re.search(r'portal|transfer|commit|returning|re-sign|stay', x['t'], re.I)]


def bluesky(q, pages=1):   # later pages need a login
    out, cur = [], None
    for _ in range(pages):
        a = {'q': q, 'limit': 100, 'sort': 'latest', 'since': (NOW - dt.timedelta(days=ARGS.days)).strftime('%Y-%m-%dT00:00:00Z')}
        if cur: a['cursor'] = cur
        j = get_json(BSKY + 'app.bsky.feed.searchPosts?' + urllib.parse.urlencode(a)) or {}
        for p in j.get('posts', []):
            txt = ' '.join(p['record'].get('text', '').split())
            if not txt: continue
            out.append({'t': txt[:300], 'u': f"https://bsky.app/profile/{p['author']['handle']}/post/{p['uri'].split('/')[-1]}", 's': p['author'].get('displayName') or p['author']['handle'], 'a': p['author']['handle'], 'at': p['record']['createdAt'][:16] + 'Z', 'k': 'bsky', 'h': None})
        cur = j.get('cursor')
        if not cur: break
    return out


def trusted_authors(handles):
    """Posts count only from people with a real audience or Bluesky's verified mark: names of college students are involved,
    and the open search is full of bots reposting headlines."""
    ok = {}
    hs = sorted(set(handles))
    for i in range(0, len(hs), 25):
        j = get_json(BSKY + 'app.bsky.actor.getProfiles?' + '&'.join('actors=' + urllib.parse.quote(h) for h in hs[i:i + 25])) or {}
        for a in j.get('profiles', []):
            n, f = a.get('followersCount', 0), a.get('followsCount', 0); ver = (a.get('verification') or {}).get('verifiedStatus') == 'valid'
            if ver or n >= 1500: ok[a['handle']] = {'n': n, 'v': ver}
    return ok


def x_posts():
    """X's official recent-search endpoint. Off unless the owner supplies a key (reads are billed by X)."""
    key = os.environ.get('X_BEARER_TOKEN')
    if not key: return []
    q = '("transfer portal" OR "entering the portal" OR "plans to enter") (football OR QB OR WR OR CB OR DL OR OL) is:verified -is:retweet lang:en'
    req = urllib.request.Request('https://api.x.com/2/tweets/search/recent?' + urllib.parse.urlencode({'query': q, 'max_results': 100, 'tweet.fields': 'created_at', 'expansions': 'author_id', 'user.fields': 'username,name'}), headers={'Authorization': 'Bearer ' + key})
    j = json.load(urllib.request.urlopen(req, timeout=30)); who = {u['id']: u for u in j.get('includes', {}).get('users', [])}
    return [{'t': ' '.join(p['text'].split())[:300], 'u': f"https://x.com/{who[p['author_id']]['username']}/status/{p['id']}", 's': who[p['author_id']]['name'], 'a': who[p['author_id']]['username'], 'at': p['created_at'][:16] + 'Z', 'k': 'x', 'h': None} for p in j.get('data', []) if p['author_id'] in who]


def safe(args):
    name, fn = args
    try: r = fn(); log.append((name, len(r), None)); return r
    except Exception as e: log.append((name, 0, str(e)[:120])); return []


def main():
    teams = json.loads((ROOT / 'data/teams.json').read_text(encoding='utf-8')); D = ARGS.days
    jobs = [(f'news: {v["name"]}', lambda v=v: gnews(f'"{v["loc"] if v["loc"] not in ("Miami",) else v["full"]}" football "transfer portal"', D, None)) for v in teams.values()]
    Q = ['"transfer portal" football', '"plans to enter" "transfer portal"', '"enters transfer portal" football', '"entering the transfer portal" football', '"transfer portal" quarterback', '"transfer portal" "landing spots" football', '"transfer portal" prediction football',
         '"transfer portal" visit football', '"transfer portal" football commits', 'transfer football "commits to"', '"transfer portal" football rumors', '"transfer portal" football returning', 'football "withdraws" "transfer portal"', '"re-signs" college football 2027', '"will return" college football 2027',
         'site:on3.com "transfer portal"', 'site:on3.com "plans to enter"', 'site:247sports.com "transfer portal"', 'site:247sports.com "plans to enter"', 'site:espn.com "transfer portal" football', 'site:si.com "transfer portal" football', 'site:cbssports.com "transfer portal" football', 'site:rivals.com transfer portal']
    Q += [f'"transfer portal" football {w}' for w in ('"wide receiver"', '"running back"', '"tight end"', 'linebacker', 'cornerback', 'safety', '"defensive lineman"', '"offensive lineman"', 'edge', 'kicker')]
    jobs += [(f'news: {q}', lambda q=q: gnews(q, D)) for q in Q]
    for n, u in (('On3', 'https://www.on3.com/feed/'), ('ESPN', 'https://www.espn.com/espn/rss/ncf/news'), ('CBS Sports', 'https://www.cbssports.com/rss/headlines/college-football/'), ('Yahoo Sports', 'https://sports.yahoo.com/college-football/rss/'), ('SB Nation', 'https://www.sbnation.com/rss/college-football/index.xml')):
        jobs.append((f'feed: {n}', lambda u=u, n=n: rss(u, n)))
    bs = [(f'bluesky: {q}', lambda q=q: bluesky(q)) for q in ('"transfer portal" football', '"plans to enter" portal', '"entering the transfer portal"', '"in the portal" football', '"portal" "commits to"', '"transfer portal" quarterback', '"transfer portal" visit')]
    got = [x for r in pmap(safe, jobs, 6) for x in r]
    posts = [x for r in pmap(safe, bs, 2) for x in r]
    good = safe(('bluesky: authors', lambda: [trusted_authors([p['a'] for p in posts])])); good = good[0] if good else {}
    got += [p for p in posts if p['a'] in good] + safe(('x: recent search', x_posts))
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else []
    seen, keep = {}, []
    for x in sorted(old + got, key=lambda x: x['at']):
        k = (nkey(x['t'])[:120], x['s'])
        if k in seen or not x['t'] or x['at'] < '2026-11-15': continue
        seen[k] = 1; keep.append(x)
    OUT.write_text('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in keep) + '\n]', encoding='utf-8')
    fails = [l for l in log if l[2]]
    logf = ROOT / 'data/collect_log.json'; ok = len(fails) <= len(log) / 2   # the page's "Updated" time only moves after a sweep that worked
    was = json.loads(logf.read_text())['at'] if logf.exists() else iso(NOW)
    logf.write_text(json.dumps({'at': iso(NOW) if ok else was, 'feeds': len(log), 'failed': [[a, c] for a, _, c in fails], 'read': len(got), 'new': len(keep) - len(old), 'x': bool(os.environ.get('X_BEARER_TOKEN'))}, indent=1))
    print(f'{len(log)} feeds, {len(fails)} failed, {len(got)} items read, {len(keep)} kept ({len(keep) - len(old)} new); {len(good)} trusted Bluesky accounts of {len({p["a"] for p in posts})}')
    for f in fails[:8]: print('  failed', f[0], f[2])
    if not ok: sys.exit('More than half the feeds failed')


ap = argparse.ArgumentParser(); ap.add_argument('--days', type=int, default=2)
if __name__ == '__main__': ARGS = ap.parse_args(); main()
