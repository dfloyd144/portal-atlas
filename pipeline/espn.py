"""Small helpers for ESPN's public JSON endpoints (no key). Standard library only."""
import json, re, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

CORE = 'https://sports.core.api.espn.com/v2/sports/football/leagues/college-football'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; portal-atlas/1.0)'}


def get(url, tries=5, timeout=25):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 400): return None
            if i == tries - 1: raise
        except Exception:
            if i == tries - 1: raise
        time.sleep(2 ** (i + 1))


def get_json(url, **kw):
    b = get(url, **kw)
    return json.loads(b) if b else None


def ref_id(ref, kind):
    m = re.search(kind + r'/(\d+)', ref or '')
    return m.group(1) if m else None


def pmap(fn, items, workers=12):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))
