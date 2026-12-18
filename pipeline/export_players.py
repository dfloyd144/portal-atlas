"""data/players.json: every 2026 roster player with rating, program level, recruiting file, career and stat lines. Run after the trainers."""
import json
from collections import defaultdict
from history import *
teams, tid, R, rid_, rname = load()
rat = json.loads((RAW / 'ratings_2026.json').read_text()); fit = json.loads((RAW / 'fit_2026.json').read_text())
hist = defaultdict(list)
for y in YEARS:
    for i, p in R[y].items(): hist[i].append([y, p['team']])
LINES = {'QB': [('passing.completions', 'Comp'), ('passing.passingAttempts', 'Att'), ('passing.passingYards', 'Yds'), ('passing.passingTouchdowns', 'TD'), ('passing.interceptions', 'INT'), ('rushing.rushingYards', 'Rush yds'), ('rushing.rushingTouchdowns', 'Rush TD')],
         'RB': [('rushing.rushingAttempts', 'Car'), ('rushing.rushingYards', 'Yds'), ('rushing.rushingTouchdowns', 'TD'), ('receiving.receptions', 'Rec'), ('receiving.receivingYards', 'Rec yds')],
         'WR': [('receiving.receptions', 'Rec'), ('receiving.receivingYards', 'Yds'), ('receiving.receivingTouchdowns', 'TD')], 'OL': [],
         'DL': [('defensive.totalTackles', 'Tkl'), ('defensive.tacklesForLoss', 'TFL'), ('defensive.sacks', 'Sacks'), ('defensive.passesDefended', 'PD')],
         'ST': [('kicking.fieldGoalsMade', 'FG'), ('kicking.fieldGoalAttempts', 'FGA'), ('kicking.longFieldGoalMade', 'Long'), ('punting.punts', 'Punts'), ('punting.grossAvgPuntYards', 'Punt avg')]}
LINES['TE'] = LINES['WR']; LINES['LB'] = LINES['DL']; LINES['DB'] = LINES['DL'][:1] + LINES['DL'][1:] + [('defensiveinterceptions.interceptions', 'INT')]
num = lambda v: int(v) if float(v).is_integer() else v
out = []
for i, p in R[2026].items():
    if not p['g']: continue
    rec = recruit_of(p, 2026, rid_, rname, [tid.get(t) for _, t in hist[i]]); st = []
    for y in (2026, 2025, 2024, 2023):
        q = R[y].get(i)
        if not q or not q['stats']: continue
        l = [[lab, num(q['stats'].get(k, 0))] for k, lab in LINES[p['g']]]
        if not any(v for _, v in l) and not q['stats'].get('general.gamesPlayed'): continue
        st.append([y, q['team'], int(q['stats'].get('general.gamesPlayed', 0)), l if any(v for _, v in l) else []])
    pos = p['pos'] if p['pos'] not in ('OL', 'DL', 'DB') or not rec or GROUP.get(rec.get('pos')) != p['g'] else rec['pos']
    r = rat.get(i, {})
    o = {'id': i, 'name': p['name'], 'team': p['team'], 't': p['t'], 'g': p['g'], 'pos': {'PK': 'K', 'DB': 'DB'}.get(pos, pos), 'yr': p['yr'], 'st': p['st'], 'raw': r.get('raw'), 'pct': r.get('r'), 'fit': fit.get(i), 'career': hist[i]}
    if p['ht']: o['ht'] = int(p['ht'])
    if p['wt']: o['wt'] = int(p['wt'])
    if p['city'] not in ('', 'NA'): o['city'] = p['city']
    if p['ll']: o['ll'] = [round(p['ll'][0], 2), round(p['ll'][1], 2)]
    if rec: o['grade'] = rec.get('grade'); o['cls'] = rec['cls']; o['sch'] = rec['schools']; o['rk'] = rec['ranks'].get('positionRank')
    if st: o['stats'] = st
    out.append(o)
(ROOT / 'data/players.json').write_text('[\n' + ',\n'.join(json.dumps(o, ensure_ascii=False, separators=(',', ':')) for o in out) + '\n]', encoding='utf-8')
print(len(out), 'players', (ROOT / 'data/players.json').stat().st_size // 1024, 'KB')
