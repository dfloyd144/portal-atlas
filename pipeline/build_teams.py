"""data/teams.json: every FBS school with conference, colours, logo, campus town coordinates, FPI by season.
Town coordinates come from the roster files (city + state -> latitude/longitude of players' hometowns)."""
import json, csv, unicodedata
from collections import defaultdict
from pathlib import Path
from espn import CORE, get_json, pmap
ROOT = Path(__file__).resolve().parent.parent; RAW = ROOT / 'data' / 'raw'
YEARS = range(2021, 2027)
norm = lambda s: ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)).lower().replace('.', '').replace("'", '').replace('saint ', 'st ').strip()
towns = {}
for y in YEARS:
    for r in csv.DictReader(open(RAW / f'rosters_{y}.csv', encoding='utf-8')):
        if r['home_latitude'] not in ('', 'NA') and r['home_city']: towns.setdefault((norm(r['home_city']), r['home_state']), (round(float(r['home_latitude']), 3), round(float(r['home_longitude']), 3)))
# Four campuses whose postal town never appears as a hometown (Notre Dame IN, College Park MD, University Park PA, USAF Academy CO)
towns.update({('notre dame', 'IN'): (41.70, -86.24), ('college park', 'MD'): (38.99, -76.94), ('university park', 'PA'): (40.80, -77.86), ('usaf academy', 'CO'): (38.99, -104.86)})
CONF = {'Big Ten Conference': 'Big Ten', 'Atlantic Coast Conference': 'ACC', 'Southeastern Conference': 'SEC', 'Big 12 Conference': 'Big 12', 'American Conference': 'American', 'American Athletic': 'American',
        'Sun Belt Conference': 'Sun Belt', 'Mid-American Conference': 'MAC', 'Mid-American': 'MAC', 'Mountain West Conference': 'Mountain West', 'Conference USA': 'CUSA', 'Pac-12 Conference': 'Pac-12', 'FBS Independents': 'Independent'}
seasons = {y: json.loads((RAW / f'season_{y}.json').read_text()) for y in YEARS}
conf = defaultdict(dict); names = {}
for y in YEARS:
    for g in csv.DictReader(open(RAW / f'sched_{y}.csv', encoding='utf-8')):
        for s in ('home', 'away'):
            conf[g[f'{s}_id']][y] = (g[f'{s}_conference'], g[f'{s}_division']); names[g[f'{s}_id']] = g[f'{s}_team']

# This season's conferences from ESPN's standings (the schedule file is patchy for 2026)
for c in get_json('https://site.api.espn.com/apis/v2/sports/football/college-football/standings?season=2026').get('children', []):
    for grp in [c] + c.get('children', []):
        for e in (grp.get('standings') or {}).get('entries', []):
            conf[e['team']['id']][2026] = (c['name'], 'fbs')


def team(t):
    j = get_json(f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/{t}')['team']
    v = ((get_json(f'{CORE}/seasons/2026/teams/{t}') or {}).get('venue') or {}).get('address') or {}
    return t, j, v


ids = sorted({t for y in YEARS for t in seasons[y]['fpi']}, key=int)
out, missing = {}, []
for t, j, v in pmap(team, ids):
    ll = towns.get((norm(v.get('city')), v.get('state')))
    if not ll: missing.append((t, j['location'], v))
    logos = {tuple(sorted(l.get('rel', []))): l['href'] for l in j.get('logos', [])}
    out[t] = {'name': names.get(t, j['location']), 'full': j['displayName'], 'nick': j.get('name'), 'loc': j['location'], 'abbr': j.get('abbreviation'), 'color': j.get('color'), 'alt': j.get('alternateColor'),
              'city': v.get('city'), 'st': v.get('state'), 'll': ll, 'conf': {y: CONF.get(conf[t][y][0], conf[t][y][0]) for y in YEARS if y in conf[t]}, 'div': {y: conf[t][y][1] for y in YEARS if y in conf[t]},
              'fpi': {y: seasons[y]['fpi'].get(t) for y in YEARS if seasons[y]['fpi'].get(t) is not None}}
(ROOT / 'data' / 'teams.json').write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
print(len(out), 'teams; no coordinates:', missing)
