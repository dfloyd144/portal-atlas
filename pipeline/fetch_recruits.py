"""ESPN recruiting files: grade, hometown and every school each recruit had on their list (offers, visits, signing).
    python pipeline/fetch_recruits.py 2020 2021 ...   -> data/raw/recruits_<class>.json (compact)"""
import json, sys
from pathlib import Path
from espn import CORE, get_json, ref_id, pmap
RAW = Path(__file__).resolve().parent.parent / 'data' / 'raw'


def one(rid):
    try: j = get_json(f'{CORE}/recruits/{rid}')
    except Exception: return None
    if not j: return None
    a = j.get('athlete', {})
    town = a.get('hometown') or {}
    schools = []
    for s in j.get('schools', []):
        t = ref_id((s.get('team') or {}).get('$ref'), 'teams')
        if t: schools.append([t, (s.get('status') or {}).get('id', 0), 1 if s.get('visit') else 0])
    ranks = {x['name']: x.get('value') for x in j.get('attributes', []) if x['name'] in ('rank', 'positionRank', 'stateRank', 'overallRank')}
    return {'rid': rid, 'aid': a.get('alternateId'), 'name': a.get('fullName'), 'pos': (a.get('position') or {}).get('abbreviation'),
            'grade': j.get('grade'), 'city': town.get('city'), 'st': town.get('stateAbbreviation'), 'cls': j.get('recruitingClass'),
            'ranks': ranks, 'schools': schools}


for year in sys.argv[1:]:
    out = RAW / f'recruits_{year}.json'
    if out.exists(): continue
    ids, page = [], 1
    while True:
        j = get_json(f'{CORE}/seasons/{year}/recruits?limit=1000&page={page}')
        ids += [ref_id(i['$ref'], 'recruits') for i in j['items']]
        if page >= j['pageCount']: break
        page += 1
    rows = [r for r in pmap(one, ids, 16) if r]
    out.write_text(json.dumps(rows, separators=(',', ':')), encoding='utf-8')
    print(year, len(ids), 'listed', len(rows), 'read', sum(1 for r in rows if r['aid']), 'with an athlete id', flush=True)
