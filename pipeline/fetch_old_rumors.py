"""Last winter's headlines for 1,020 of the best real transfers, to measure what rumors were worth. Run once."""
import csv, json, random, sys, time, html, email.utils, urllib.parse
import xml.etree.ElementTree as ET
from espn import get, pmap
from history import *
teams, tid, R, _, _ = load()
rep = {y: 0 for y in YEARS}
c = []
for i, p in R[2025].items():
    q = R[2026].get(i)
    if q and q['team'] != p['team'] and q['t'] and p['t'] and p['g'] and p['g'] != 'ST': c.append((prod(p) + S(p, 'general.gamesPlayed') / 6, i))
c.sort(reverse=True); ids = [i for _, i in c[:1020]]


def one(i):
    p = R[2025][i]; time.sleep(random.random())
    q = f'"{p["name"]}" transfer after:2025-11-25 before:2026-03-01'
    try: b = get('https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q, 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'}))
    except Exception as e: return i, None
    out = []
    for x in ET.fromstring(b).iter('item'):
        s = x.findtext('source') or ''; t = html.unescape(x.findtext('title') or '')
        if s and t.endswith(' - ' + s): t = t[:-len(s) - 3]
        out.append([email.utils.parsedate_to_datetime(x.findtext('pubDate')).strftime('%Y-%m-%dT%H:%M'), t, s])
    return i, sorted(out)


r = {i: v for i, v in pmap(one, ids, 4) if v}
(RAW / 'old_rumors.json').write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
print(len(ids), 'asked', len(r), 'with headlines', sum(map(len, r.values())), 'headlines')
