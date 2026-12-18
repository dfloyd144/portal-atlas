"""Player rating. Learns, position by position, what real transfers were worth to the next coaching staff:
half the level of the program that signed them, half how much they went on to play there. Trained on the 2021-24
windows, checked on the 2025 one, then refitted on all five and applied to every 2026 player."""
import json
import numpy as np
from collections import defaultdict
from scipy.stats import spearmanr, rankdata
from sklearn.ensemble import HistGradientBoostingRegressor, ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from history import *

teams, tid, R, rid_, rname = load()
pct = lambda v: (rankdata(v) - 0.5) / len(v)
# next season's playing role, as a percentile among every FBS player at the position; scaled by level below
role = {}
for y in YEARS:
    for g in GROUPS:
        ps = [p for p in R[y].values() if p['g'] == g and p['t'] and p['stats']]
        v = pct([prod(p) + 0.02 * S(p, 'general.gamesPlayed') for p in ps])
        for p, x in zip(ps, v): role[y, p['id']] = x
hist = defaultdict(list)
for y in YEARS:
    for i, p in R[y].items(): hist[i].append((y, p['team']))


def row(p, y):
    last = R.get(y - 1, {}).get(p['id']); n = sum(1 for a, _ in hist[p['id']] if a <= y)
    rec = recruit_of(p, y, rid_, rname, [tid.get(t) for a, t in hist[p['id']] if a <= y])
    return feats(p, last, rec, teams, y, n), rec


X, Y1, Y2, G, W, ID = [], [], [], [], [], []
for y in range(2021, 2026):
    for i, p in R[y].items():
        q = R[y + 1].get(i)
        if not q or q['team'] == p['team'] or not p['g'] or not (p['t'] or q['t']): continue
        x, rec = row(p, y)
        X.append(x); Y1.append(program(teams, q['t'], y)); G.append(p['g']); W.append(y); ID.append(i)
        Y2.append(role.get((y + 1, i), 0.0) if q['t'] else 0.0)
X, Y1, Y2, G, W = np.array(X, float), np.array(Y1), np.array(Y2), np.array(G), np.array(W)
z = lambda v: (v - v.mean()) / v.std()
# value = the level that signed them and the role they earned there (a starter's role at a weak program counts for less)
level = (Y1 - FCS_FPI) / (30 - FCS_FPI)
target = 0.5 * level.clip(0, 1) + 0.5 * Y2 * (0.4 + 0.6 * level.clip(0, 1))
target[G == 'OL'] = level.clip(0, 1)[G == 'OL']   # no public stats say how much a lineman played, so only the level that signed them counts
mk = lambda: [HistGradientBoostingRegressor(max_iter=160, learning_rate=0.05, max_leaf_nodes=12, min_samples_leaf=25, l2_regularization=5, random_state=s) for s in range(3)] + [ExtraTreesRegressor(400, min_samples_leaf=5, max_features=0.5, n_jobs=-1, random_state=1)]
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
# linemen have no stats to learn from: a plain ridge on recruiting grade and current program level
OLCOL = [2, 4]
fit = lambda Xa, ya, g: make_pipeline(StandardScaler(), RidgeCV(np.logspace(-1, 4, 20))).fit(Xa[:, OLCOL], ya) if g == 'OL' else [m.fit(Xa, ya) for m in mk()]
pred = lambda ms, Xa: (np.mean([m.predict(Xa) for m in ms[:3]], 0) + ms[3].predict(Xa)) / 2 if isinstance(ms, list) else ms.predict(Xa[:, OLCOL])
print(len(X), 'transfers,', {int(y): int((W == y).sum()) for y in np.unique(W)}, 'recruiting file found for', round(X[:, 3].mean(), 2))
test = W == 2025; report = {}; allp = np.zeros(test.sum())
for g in GROUPS:
    a, b = (G == g) & ~test, (G == g) & test
    if a.sum() < 60: continue
    p = pred(fit(X[a], target[a], g), X[b]); allp[np.where(b[test])[0]] = p
    r = lambda u, v: round(float(spearmanr(u, v)[0]), 2)
    report[g] = {'n_train': int(a.sum()), 'n_test': int(b.sum()), 'value': r(p, target[b]), 'level': r(p, Y1[b]), 'role': r(p, Y2[b]), 'grade_only': r(X[b][:, 2], target[b]), 'origin_only': r(X[b][:, 4], target[b]), 'stats_only': r(X[b][:, 7], target[b])}
    print(g, report[g])
ok = allp > 0
tot = {'value': round(float(spearmanr(allp[ok], target[test][ok])[0]), 2), 'grade_only': round(float(spearmanr(X[test][ok][:, 2], target[test][ok])[0]), 2), 'n_test': int(ok.sum()), 'n_train': int((~test).sum())}
print('all', tot)
(ROOT / 'data/raw/rating_test.json').write_text(json.dumps([[i, g, float(p), float(t)] for i, g, p, t in zip(np.array(ID)[test], G[test], allp, target[test])]))
# apply to everyone on a 2026 roster
players = {}
for g in GROUPS:
    m = fit(X[G == g], target[G == g], g); ps = [p for p in R[2026].values() if p['g'] == g]
    rows_ = [row(p, 2026) for p in ps]; v = pred(m, np.array([r[0] for r in rows_], float))
    # 0-100: where the player would sit among the five windows of real transfers at the position
    ref = np.sort(pred(m, X[G == g])); score = np.searchsorted(ref, v) / len(ref) * 100
    for p, (x, rec), s, raw in zip(ps, rows_, score, v): players[p['id']] = (p, rec, float(s), float(raw), x)
out = {i: {'r': round(s, 1), 'raw': round(raw, 4), 'rid': rec['rid'] if rec else None} for i, (p, rec, s, raw, x) in players.items()}
(ROOT / 'data/raw/ratings_2026.json').write_text(json.dumps(out, separators=(',', ':')))
pool = [float(v) for v in np.quantile(np.concatenate([[raw for i, (p, rec, s, raw, x) in players.items() if p['g'] != 'ST' and p['t'] and x[0] >= 1]]), np.linspace(0, 1, 101))]
(ROOT / 'data/rating_report.json').write_text(json.dumps({'by_position': report, 'all': tot, 'pool': [round(v, 4) for v in pool], 'raw_mean': round(float(np.mean([v[3] for v in players.values()])), 4), 'raw_sd': round(float(np.std([v[3] for v in players.values()])), 4)}, indent=1))
for n in ['Sam Leavitt', 'DJ Lagway', 'Drake Lindsey', 'Tavien St. Clair', 'Jackson Cantwell', 'Braylan Shelby', 'Isaac Smith', 'Avery Johnson', 'Will Hammond', 'Landen Clark', 'Kane Archer', 'Blake Baker', 'Andrew Marsh', 'Xavier Robinson', 'Malachi Hosley', 'Martel Hight', 'John Walker', 'Joshua Bates', 'Cristiano Rosa']:
    for i, (p, rec, s, raw, x) in players.items():
        if nkey(p['name']) == nkey(n): print(f"{p['name']:22}{p['team']:20}{p['pos']:4} rating {s:5.1f} raw {raw:.3f} yr {p['yr']} grade {(rec or {}).get('grade')} gp {x[0]:.0f}")
