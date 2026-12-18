"""Season-level ESPN data: every player's season stats, team power index.
    python pipeline/fetch_seasons.py 2021 ... 2026"""
import json, sys
from pathlib import Path
from espn import CORE, get_json, ref_id
RAW = Path(__file__).resolve().parent.parent / 'data' / 'raw'
BY = 'https://site.web.api.espn.com/apis/common/v3/sports/football/college-football/statistics/byathlete'


CATS = ['', 'offense:passing', 'offense:rushing', 'offense:receiving', 'defense', 'specialTeams:kicking', 'specialTeams:punting']


def stats(year):
    """ESPN fills in only the category asked for (everything else comes back as '-'), so each one is read in turn."""
    out = {}
    for cat in CATS:
        page = 1
        while True:
            j = get_json(f'{BY}?season={year}&seasontype=2&limit=1000&isqualified=false&page={page}' + (f'&category={cat}' if cat else ''), timeout=60)
            if not j or 'athletes' not in j: raise SystemExit(f'{year} {cat}: no data')
            names = {c['name']: c['names'] for c in j['categories']}
            for a in j['athletes']:
                row = out.setdefault(a['athlete']['id'], {})
                for c in a['categories']:
                    for n, v in zip(names.get(c['name'], []), c['totals']):
                        if v not in ('-', '0', '0.0', '', None):
                            try: row[f"{c['name']}.{n}"] = float(str(v).replace(',', ''))
                            except ValueError: pass
            if page >= j['pagination']['pages']: break
            page += 1
    return out


def fpi(year):
    j = get_json(f'{CORE}/seasons/{year}/powerindex?limit=300')
    return {ref_id(i['team']['$ref'], 'teams'): next((p['value'] for p in i['predictives'] if p['name'] == 'fpi'), None) for i in (j or {}).get('items', [])}


for year in map(int, sys.argv[1:]):
    f = RAW / f'season_{year}.json'
    if f.exists(): continue
    s, p = stats(year), fpi(year)
    f.write_text(json.dumps({'stats': s, 'fpi': p}, separators=(',', ':')))
    print(year, len(s), 'players', len(p), 'teams', flush=True)
