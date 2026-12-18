"""Collects portal headlines and posts from public feeds into data/items.json. Nothing behind a login or paywall is read;
only the headline, the outlet, the time and the link are kept.
    python pipeline/collect.py            every school, last 2 days (what the schedule runs)
    python pipeline/collect.py --days 40  a full sweep
Two sources need a key in the environment and are skipped without one: X_BEARER_TOKEN (paid, see x_posts) and CFBD_API_KEY (free)."""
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
        try:
            if m := re.match(r'\w+, (\d+ \w+ \d+ \d+:\d+):\d+ ([AP]M) P(S|D)T', d): at = iso(dt.datetime.strptime(f'{m[1]} {m[2]}', '%d %b %Y %I:%M %p').replace(tzinfo=dt.timezone(dt.timedelta(hours=-8 if m[3] == 'S' else -7))))   # RotoWire
            else: at = iso(email.utils.parsedate_to_datetime(d))
        except Exception: continue
        out.append({'t': html.unescape((i.findtext('title') or '').strip()), 'u': (i.findtext('link') or '').strip(), 's': name, 'at': at, 'k': 'news', 'h': None})
    return [x for x in out if re.search(r'portal|transfer|commit|returning|re-sign|stay', x['t'], re.I)]


def espn_news():
    j = get_json('https://site.api.espn.com/apis/site/v2/sports/football/college-football/news?limit=100')
    return [{'t': a['headline'].strip(), 'u': a['links']['web']['href'], 's': 'ESPN', 'at': a['published'][:16] + 'Z', 'k': 'news', 'h': None} for a in j['articles']
            if a.get('links', {}).get('web', {}).get('href', '').startswith('https://') and re.search(r'portal|transfer|commit|returning|re-sign|stay', a['headline'], re.I)]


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


def call(url, key):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}), timeout=30))


def x_posts():
    """Portal posts from the reporters in data/x_accounts.json, through X's official search. Off unless a key is supplied.
    X bills per post read ($0.005 when this was written) and per account looked up ($0.01, done once each), so each post is asked for
    only once and reading stops for the day at `daily_posts`."""
    key = os.environ.get('X_BEARER_TOKEN')
    if not key: return []
    cfg = json.loads((ROOT / 'data/x_accounts.json').read_text(encoding='utf-8')); f = ROOT / 'data/x_state.json'
    st = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'since': '', 'day': '', 'read': 0, 'who': {}}
    today = NOW.strftime('%Y-%m-%d')
    if st['day'] != today: st['day'], st['read'] = today, 0
    new = [h for h in cfg['handles'] if h.lower() not in st['who']]
    if new:
        found = {u['username'].lower(): [u['id'], u['username'], u['name']] for u in call('https://api.x.com/2/users/by?usernames=' + ','.join(new), key).get('data', [])}
        for h in new: st['who'][h.lower()] = found.get(h.lower())
        if lost := [h for h in new if h.lower() not in found]: print('  X does not know these accounts:', ', '.join(lost))
    who = {v[0]: v for v in st['who'].values() if v}; hs = [st['who'][h.lower()][1] for h in cfg['handles'] if st['who'].get(h.lower())]
    tail = ' (portal OR transfer OR transferring OR committed OR commits OR "re-signed" OR returning) -is:retweet -is:reply'
    qs, cur = [], []
    for h in hs:   # X allows 512 characters a query
        if len('(' + ' OR '.join(f'from:{x}' for x in cur + [h]) + ')' + tail) > 500: qs.append(cur); cur = []
        cur.append(h)
    if cur: qs.append(cur)
    start = max(st['since'], (NOW - dt.timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')); out = []
    for q in qs:
        left = cfg['daily_posts'] - st['read']
        if left < 10: print('  X: daily limit reached'); break
        j = call('https://api.x.com/2/tweets/search/recent?' + urllib.parse.urlencode({'query': '(' + ' OR '.join(f'from:{x}' for x in q) + ')' + tail, 'start_time': start, 'max_results': min(100, left), 'tweet.fields': 'created_at,author_id'}), key)
        st['read'] += len(j.get('data', []))
        for t in j.get('data', []):
            if t['author_id'] in who: out.append({'t': ' '.join(t['text'].split())[:300], 'u': f"https://x.com/{who[t['author_id']][1]}/status/{t['id']}", 's': who[t['author_id']][2], 'a': who[t['author_id']][1], 'at': t['created_at'][:16] + 'Z', 'k': 'x', 'h': None})
    else: st['since'] = NOW.strftime('%Y-%m-%dT%H:%M:%SZ')   # only after every query went through
    f.write_text(json.dumps(st), encoding='utf-8'); return out


def cfbd_portal():
    """CollegeFootballData's list of portal entries, at most every three hours (its free quota is monthly). Off unless a key is supplied.
    Its terms allow showing this on a site but not republishing the list, so the file stays out of the repository."""
    key = os.environ.get('CFBD_API_KEY'); f = ROOT / 'data/cfbd_portal.json'
    if not key: return []
    old = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'at': '', 'rows': []}
    if old['at'] > (NOW - dt.timedelta(hours=2, minutes=50)).strftime('%Y-%m-%dT%H:%M:%SZ'): return old['rows']
    rows = [[f"{r.get('firstName') or ''} {r.get('lastName') or ''}".strip(), r.get('origin'), r.get('destination'), (r.get('transferDate') or '')[:10]] for r in call('https://api.collegefootballdata.com/player/portal?year=2027', key)]
    f.write_text(json.dumps({'at': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), 'rows': rows}, ensure_ascii=False), encoding='utf-8'); return rows


def safe(args):
    name, fn = args
    try: r = fn(); log.append((name, len(r), None)); return r
    except Exception as e: log.append((name, 0, str(e)[:120])); return []


def main():
    teams = json.loads((ROOT / 'data/teams.json').read_text(encoding='utf-8')); f = ROOT / 'data/collect_log.json'
    gap = (NOW - dt.datetime.fromisoformat(json.loads(f.read_text())['at'].replace('Z', '+00:00'))).days if f.exists() else 0
    D = ARGS.days = max(ARGS.days, min(gap + 2, 35))   # after a pause, read back far enough to cover it
    jobs = [(f'news: {v["name"]}', lambda v=v: gnews(f'"{v["loc"] if v["loc"] not in ("Miami",) else v["full"]}" football "transfer portal"', D, None)) for v in teams.values()]
    Q = ['"transfer portal" football', '"plans to enter" "transfer portal"', '"enters transfer portal" football', '"entering the transfer portal" football', '"transfer portal" quarterback', '"transfer portal" "landing spots" football', '"transfer portal" prediction football',
         '"transfer portal" visit football', '"transfer portal" football commits', 'transfer football "commits to"', '"transfer portal" football rumors', '"transfer portal" football returning', 'football "withdraws" "transfer portal"', '"re-signs" college football 2027', '"will return" college football 2027',
         'site:on3.com "transfer portal"', 'site:on3.com "plans to enter"', 'site:247sports.com "transfer portal"', 'site:247sports.com "plans to enter"', 'site:espn.com "transfer portal" football', 'site:si.com "transfer portal" football', 'site:cbssports.com "transfer portal" football', 'site:rivals.com transfer portal',
         'site:rotowire.com "News:" "transfer portal"', 'site:rotowire.com "News:" "enter portal"', 'site:rotowire.com "News:" "entering portal"', 'site:rotowire.com cfootball portal', 'site:rotowire.com cfootball "re-signing"']
    Q += [f'"transfer portal" football {w}' for w in ('"wide receiver"', '"running back"', '"tight end"', 'linebacker', 'cornerback', 'safety', '"defensive lineman"', '"offensive lineman"', 'edge', 'kicker')]
    jobs += [(f'news: {q}', lambda q=q: gnews(q, D)) for q in Q]
    for n, u in (('On3', 'https://www.on3.com/feed/'), ('CBS Sports', 'https://www.cbssports.com/rss/headlines/college-football/'), ('Yahoo Sports', 'https://sports.yahoo.com/college-football/rss/'), ('SB Nation', 'https://www.sbnation.com/rss/college-football/index.xml'), ('RotoWire', 'https://www.rotowire.com/rss/news.php?sport=CFB'), ('Saturday Down South', 'https://www.saturdaydownsouth.com/feed/'), ('The Athletic', 'https://www.nytimes.com/athletic/rss/college-football/')):
        jobs.append((f'feed: {n}', lambda u=u, n=n: rss(u, n)))
    jobs.append(('feed: ESPN', espn_news))
    bs = [(f'bluesky: {q}', lambda q=q: bluesky(q)) for q in ('"transfer portal" football', '"plans to enter" portal', '"entering the transfer portal"', '"in the portal" football', '"portal" "commits to"', '"transfer portal" quarterback', '"transfer portal" visit')]
    got = [x for r in pmap(safe, jobs, 6) for x in r]
    posts = [x for r in pmap(safe, bs, 2) for x in r]
    good = safe(('bluesky: authors', lambda: [trusted_authors([p['a'] for p in posts])])); good = good[0] if good else {}
    got += [p for p in posts if p['a'] in good] + safe(('x: recent search', x_posts))
    listed = safe(('CollegeFootballData: portal', cfbd_portal)); worked = lambda name, env: bool(os.environ.get(env)) and not any(l[0].startswith(name) and l[2] for l in log)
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
    logf.write_text(json.dumps({'at': iso(NOW) if ok else was, 'feeds': len(log), 'failed': [[a, c] for a, _, c in fails], 'read': len(got), 'new': len(keep) - len(old), 'x': worked('x:', 'X_BEARER_TOKEN'), 'cfbd': len(listed) if worked('CollegeFootballData', 'CFBD_API_KEY') else 0}, indent=1))
    print(f'{len(log)} feeds, {len(fails)} failed, {len(got)} items read, {len(keep)} kept ({len(keep) - len(old)} new); {len(good)} trusted Bluesky accounts of {len({p["a"] for p in posts})}')
    for f in fails[:8]: print('  failed', f[0], f[2])
    if not ok: sys.exit('More than half the feeds failed')


ap = argparse.ArgumentParser(); ap.add_argument('--days', type=int, default=2)
if __name__ == '__main__': ARGS = ap.parse_args(); main()
