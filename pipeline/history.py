"""Shared training data: one row per player-season, and every transfer between seasons (same ESPN athlete id, new school)."""
import csv, json, math, re, unicodedata
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; RAW = ROOT / 'data' / 'raw'
YEARS = range(2021, 2027)
GROUP = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OL': 'OL', 'OT': 'OL', 'G': 'OL', 'OG': 'OL', 'C': 'OL', 'DL': 'DL', 'DT': 'DL', 'NT': 'DL', 'DE': 'DL', 'EDGE': 'DL',
         'LB': 'LB', 'ILB': 'LB', 'OLB': 'LB', 'DB': 'DB', 'CB': 'DB', 'S': 'DB', 'PK': 'ST', 'K': 'ST', 'P': 'ST', 'LS': 'ST'}
GROUPS = ['QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB', 'ST']
FCS_FPI = -22.0   # ESPN rates only FBS teams; anything below FBS gets a value just under the weakest FBS teams


def nkey(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)).lower()
    s = re.sub(r"[.'’`]", '', s); s = re.sub(r'[^a-z ]', ' ', s)
    return re.sub(r'\s+', ' ', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)).strip()


def miles(a, b):
    if not a or not b: return None
    la, lo, lb, lp = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 3959 * 2 * math.asin(math.sqrt(h))


def fnum(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def load():
    teams = json.loads((ROOT / 'data/teams.json').read_text(encoding='utf-8'))
    tid = {t['name']: i for i, t in teams.items()}
    seasons = {y: json.loads((RAW / f'season_{y}.json').read_text()) for y in YEARS}
    rost = {}
    for y in YEARS:
        war = {r['player_id']: fnum(r['war']) for r in csv.DictReader(open(RAW / f'war_{y}.csv', encoding='utf-8'))}
        rows = {}
        for r in csv.DictReader(open(RAW / f'rosters_{y}.csv', encoding='utf-8')):
            i = r['athlete_id']
            if i in rows: continue
            la, lo = fnum(r['home_latitude']), fnum(r['home_longitude'])
            yr = fnum(r['year'])
            rows[i] = {'id': i, 'name': f"{r['first_name']} {r['last_name']}".strip(), 'team': r['team'], 't': tid.get(r['team']), 'pos': r['position'], 'g': GROUP.get(r['position']),
                       'yr': int(yr) if yr and yr <= 6 else None, 'ht': fnum(r['height']), 'wt': fnum(r['weight']), 'city': r['home_city'], 'st': r['home_state'],
                       'll': (la, lo) if la and lo else None, 'stats': seasons[y]['stats'].get(i, {}), 'war': war.get(i)}
        rost[y] = rows
    rec_id, rec_name = {}, defaultdict(list)
    for f in sorted(RAW.glob('recruits_*.json')):
        for r in json.loads(f.read_text(encoding='utf-8')):
            if r.get('aid'): rec_id[str(r['aid'])] = r
            rec_name[nkey(r['name'])].append(r)
    return teams, tid, rost, rec_id, rec_name


def recruit_of(p, y, rec_id, rec_name, career_teams=()):
    """The player's recruiting file: by athlete id, else by name plus a second fact (home state or the school they signed with)."""
    r = rec_id.get(p['id'])
    if r: return r
    best = None
    for r in rec_name.get(nkey(p['name']), []):
        if not r['cls'] or not (y - 7 <= r['cls'] <= y): continue
        signed = {s[0] for s in r['schools'] if s[1] == 3}
        if (r['st'] and r['st'] == p['st']) or (signed & set(career_teams)):
            if best and best['rid'] != r['rid']: return None
            best = r
    return best


def program(teams, t, y):
    """Program level at the end of season y: two seasons of ESPN FPI, the last one counted double."""
    if t is None or t not in teams: return FCS_FPI
    f = teams[t]['fpi']; a, b = f.get(str(y)), f.get(str(y - 1))
    if a is None and b is None: return FCS_FPI
    if a is None: return b
    if b is None: return a
    return (2 * a + b) / 3


S = lambda p, k: p['stats'].get(k, 0.0) if p else 0.0


def prod(p):
    """One 0+ number for how much a player did in a season, by position. Used for roster need, not for the ranking itself."""
    if not p: return 0.0
    g = p['g']; gp = S(p, 'general.gamesPlayed')
    if g == 'QB': return S(p, 'passing.passingAttempts') / 30
    if g == 'RB': return S(p, 'rushing.rushingAttempts') / 12 + S(p, 'receiving.receptions') / 5
    if g in ('WR', 'TE'): return S(p, 'receiving.receptions') / 4
    if g in ('DL', 'LB', 'DB'): return S(p, 'defensive.totalTackles') / 4 + S(p, 'defensive.sacks') / 2 + S(p, 'defensive.passesDefended') / 2
    return gp / 2


FEATS = ['gp', 'yr', 'grade', 'graded', 'ofpi', 'ofcs', 'war', 'volume', 'eff', 'extra', 'td', 'lastprod', 'lastgp', 'ht', 'wt', 'seasons']


def feats(p, last, rec, teams, y, nseasons):
    g = p['g']; s = lambda k: S(p, k)
    vol = eff = ext = td = 0.0
    if g == 'QB':
        att = s('passing.passingAttempts'); vol = att
        eff = (s('passing.passingYards') + 20 * s('passing.passingTouchdowns') - 45 * s('passing.interceptions') - s('passing.sackYardsLost') + 50 * 6.2) / (att + s('passing.sacks') + 50)
        ext = s('rushing.rushingYards') + s('passing.sackYardsLost'); td = s('passing.passingTouchdowns') + s('rushing.rushingTouchdowns')
    elif g == 'RB':
        car = s('rushing.rushingAttempts'); vol = car
        eff = (s('rushing.rushingYards') + 40 * 4.8) / (car + 40); ext = s('receiving.receivingYards'); td = s('rushing.rushingTouchdowns') + s('receiving.receivingTouchdowns')
    elif g in ('WR', 'TE'):
        rec_ = s('receiving.receptions'); vol = s('receiving.receivingYards')
        eff = (s('receiving.receivingYards') + 15 * 12.5) / (rec_ + 15); ext = rec_; td = s('receiving.receivingTouchdowns')
    elif g in ('DL', 'LB', 'DB'):
        vol = s('defensive.totalTackles'); eff = s('defensive.tacklesForLoss') + s('defensive.sacks'); ext = s('defensive.passesDefended') + 2 * s('defensiveinterceptions.interceptions'); td = s('general.fumblesForced')
    elif g == 'ST':
        vol = s('kicking.fieldGoalAttempts') + s('punting.punts'); eff = (s('kicking.fieldGoalsMade') + 7.5) / (s('kicking.fieldGoalAttempts') + 10); ext = s('punting.grossAvgPuntYards'); td = s('kicking.longFieldGoalMade')
    return [s('general.gamesPlayed'), p['yr'] or 2, (rec or {}).get('grade') or 60, 1 if (rec or {}).get('grade') else 0, program(teams, p['t'], y), 0 if p['t'] else 1, p['war'] or 0.0, vol, eff, ext, td,
            prod(last), S(last, 'general.gamesPlayed'), p['ht'] or 0, p['wt'] or 0, nseasons]


def same(t):
    """A headline boiled down so that copies of one story match, even when a link is tacked on the end."""
    return nkey(re.sub(r'(https?://)?\S+\.\S+/\S*', ' ', t))[:80]


COUNTS = {'visit': 'visit', 'link': 'link', 'lead': 'link'}   # which kinds of story move the odds, and the weight each uses; opinion pieces ('idea') do not


def standing(heard):
    """Reports that still count, from (time, school, kind, outlet, headline). A cancelled visit wipes out what came before it about that school."""
    end = {}
    for at, t, k, *_ in heard:
        if k == 'off': end[t] = max(at, end.get(t, ''))
    return [h for h in heard if h[2] in COUNTS and h[0] > end.get(h[1], '')]


def voices(pairs):
    """Separate reports among (outlet, headline) pairs. One story carried by 14 local TV sites is one report, and so is one outlet writing twice."""
    pairs = list(pairs); return min(len({s for s, _ in pairs}), len({same(t) for _, t in pairs})) if pairs else 0
