"""Destination model: a conditional logit over every FBS school, fitted on real transfers (2021-24 windows) and checked on the 2025 one.
Writes data/model.json (weights) and data/destination_report.json (how often the real school was in the top 1, 5, 10)."""
import json
import numpy as np
from collections import defaultdict
from scipy.optimize import minimize
from sklearn.ensemble import HistGradientBoostingRegressor
from history import *
import destination as D

teams, tid, R, rid_, rname = load()
coaching = json.loads((ROOT / 'data/coaching.json').read_text(encoding='utf-8'))
ALIAS = {'Hawaii': "Hawai'i", 'San Jose State': 'San José State', 'UMass': 'Massachusetts', 'FIU': 'Florida International', 'Louisiana–Monroe': 'UL Monroe', 'Appalachian State': 'App State', 'Miami (FL)': 'Miami'}
fix = lambda s: ALIAS.get(s.strip('| '), s.strip('| '))
coach = {y: {tid[fix(c['school'])]: (c['coach'], fix(c['from']), c['role']) for c in coaching.get(str(y), []) if fix(c['school']) in tid and not c['interim'] and c['coach'] != 'TBA'} for y in range(2021, 2027)}
HIRES = [(y, t, c[1]) for y, d in coach.items() for t, c in d.items()]
hist = defaultdict(list)
for y in YEARS:
    for i, p in R[y].items(): hist[i].append((y, p['team']))
moves = {y: [(p['team'], R[y + 1][i]['t'], i) for i, p in R[y].items() if i in R[y + 1] and R[y + 1][i]['team'] != p['team']] for y in range(2021, 2026)}


def frow(p, y):
    rec = recruit_of(p, y, rid_, rname, [tid.get(t) for a, t in hist[p['id']] if a <= y])
    return feats(p, R.get(y - 1, {}).get(p['id']), rec, teams, y, sum(1 for a, _ in hist[p['id']] if a <= y)), rec


rows = []
for y, ms in moves.items():
    for frm, t, i in ms:
        p = R[y][i]
        if not p['g'] or not (t or p['t']): continue
        x, rec = frow(p, y); rows.append((y, p, t, x, rec))
Xf = np.array([r[3] for r in rows], float); lev = np.array([program(teams, r[2], r[0]) for r in rows]); Y = np.array([r[0] for r in rows]); G = np.array([r[1]['g'] for r in rows])
gi = np.array([GROUPS.index(g) for g in G])
Xg = np.column_stack([Xf, gi])
mkf = lambda: [HistGradientBoostingRegressor(max_iter=220, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=30, l2_regularization=5, categorical_features=[Xg.shape[1] - 1], random_state=s) for s in range(3)]
fitp = lambda a, b: np.mean([m.fit(Xg[a], lev[a]).predict(Xg[b]) for m in mkf()], 0)
# program-level estimate for every transfer, always made by a model that never saw that player's window
fit = np.zeros(len(rows))
for y in np.unique(Y): fit[Y == y] = fitp(Y != y, Y == y)
print('level estimate: error', round(np.abs(fit - lev).mean(), 1), 'FPI points; always guessing the average', round(np.abs(lev.mean() - lev).mean(), 1))


def build(y):
    ids = [t for t in teams if teams[t]['div'].get(str(y)) == 'fbs' or str(y + 1) in teams[t]['fpi']]
    prev = [(f, t) for yy in (y - 1, y - 2) if yy in moves for f, t, _ in moves[yy]] if y > 2021 else []
    if y == 2021: prev = [(f, t) for f, t, _ in moves[2021]] * 0
    ctx = D.context(teams, R[y], prev, coach[y], y, ids, HIRES)
    if y == 2021: # no earlier window in the data: use the median intake so the feature says nothing
        for c in ctx.values(): c['intake'] = 25
    n = len([1 for yy in (y - 1, y - 2) if yy in moves]) or 1
    if y > 2021:
        for c in ctx.values(): c['intake'] = c['intake'] / n * 1.0
    A, pos, idx = [], [], []
    for k, (yy, p, t, x, rec) in enumerate(rows):
        if yy != y or t not in ids: continue
        alts = [a for a in ids if a != p['t']]
        if t not in alts: continue
        A.append([D.row(p, p['t'], fit[k], rec, teams, a, ctx[a], y, p['ll'], [h for h in hist[p['id']] if h[0] <= y]) for a in alts]); pos.append(alts.index(t)); idx.append(k)
    m = max(len(a) for a in A); nf = len(D.NAMES); out = np.full((len(A), m, nf), np.nan)
    for i, a in enumerate(A): out[i, :len(a)] = a
    return out, np.array(pos), np.array(idx)


B = {y: build(y) for y in range(2021, 2026)}
for y, (a, p, i) in B.items(): print(y, a.shape)


def pack(ys):
    m = max(B[y][0].shape[1] for y in ys); X = np.concatenate([np.pad(B[y][0], ((0, 0), (0, m - B[y][0].shape[1]), (0, 0)), constant_values=np.nan) for y in ys])
    return X, np.concatenate([B[y][1] for y in ys]), np.concatenate([B[y][2] for y in ys])


def learn(X, pos, w, l2=2.0):
    mask = ~np.isnan(X[:, :, 0]); mu = np.nanmean(X, (0, 1)); sd = np.nanstd(X, (0, 1)) + 1e-9
    Z = np.where(mask[:, :, None], (X - mu) / sd, 0); ar = np.arange(len(X))
    def f(b):
        u = Z @ b; u[~mask] = -1e9; u -= u.max(1, keepdims=True); e = np.exp(u); P = e / e.sum(1, keepdims=True)
        g = (Z[ar, pos] - np.einsum('ij,ijk->ik', P, Z))
        return -(w * np.log(P[ar, pos] + 1e-12)).sum() + l2 * (b @ b), -(w[:, None] * g).sum(0) + 2 * l2 * b
    r = minimize(f, np.zeros(X.shape[2]), jac=True, method='L-BFGS-B', options={'maxiter': 300})
    return r.x / sd


def score(X, pos, b, sel=None, base=None):
    if base is None: u = np.where(np.isnan(X[:, :, 0]), -1e9, np.nan_to_num(X) @ b)
    else: u = base
    ar = np.arange(len(X)); e = np.exp(u - u.max(1, keepdims=True)); P = e / e.sum(1, keepdims=True)
    t_ = u[ar, pos][:, None]; rk = (u > t_).sum(1) + 1 + ((u == t_).sum(1) - 1) / 2;  # ties share the middle rank
    s = np.ones(len(X), bool) if sel is None else sel
    return {'n': int(s.sum()), 'top1': round(float((rk[s] <= 1).mean()), 3), 'top5': round(float((rk[s] <= 5).mean()), 3), 'top10': round(float((rk[s] <= 10).mean()), 3), 'top25': round(float((rk[s] <= 25).mean()), 3), 'logloss': round(float(-np.log(P[ar, pos][s] + 1e-12).mean()), 3), 'median_rank': float(np.median(rk[s]))}, P, rk


# a player who matters for this site counts more in the fit than a walk-on changing schools
raw = np.array([p['stats'].get('general.gamesPlayed', 0) for _, p, *_ in rows]); graded = Xf[:, 3]
weight = 0.5 + 0.5 * graded + 0.5 * (raw >= 6)
Xa, pa, ia = pack([2021, 2022, 2023, 2024]); b = learn(Xa, pa, weight[ia]); Xt, pt, it = pack([2025])
notable = (fit[it] >= np.quantile(fit[it], 0.75)) | (graded[it] == 1) & (raw[it] >= 6)
rep = {'model': score(Xt, pt, b)[0], 'model_notable': score(Xt, pt, b, notable)[0]}
j = D.NAMES.index
rep['closest_to_home'] = score(Xt, pt, None, base=np.where(np.isnan(Xt[:, :, 0]), -1e9, Xt[:, :, j('near_home')]))[0]
rep['closest_to_home_notable'] = score(Xt, pt, None, notable, base=np.where(np.isnan(Xt[:, :, 0]), -1e9, Xt[:, :, j('near_home')]))[0]
if '--trees' in __import__('sys').argv:
    from sklearn.ensemble import HistGradientBoostingClassifier
    m = ~np.isnan(Xa[:, :, 0]); yb = np.zeros(m.shape); yb[np.arange(len(pa)), pa] = 1; ww = np.repeat(weight[ia][:, None], m.shape[1], 1)
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=24, min_samples_leaf=200, l2_regularization=10).fit(Xa[m], yb[m], sample_weight=ww[m])
    mt = ~np.isnan(Xt[:, :, 0]); u = np.full(mt.shape, -1e9); u[mt] = clf.decision_function(Xt[mt]); rep['trees'] = score(Xt, pt, None, base=u)[0]; rep['trees_notable'] = score(Xt, pt, None, notable, base=u)[0]
    lin = np.where(mt, np.nan_to_num(Xt) @ b, -1e9); u2 = np.where(mt, (u + lin) / 2, -1e9); rep['both'] = score(Xt, pt, None, base=u2)[0]
rng = np.random.default_rng(0); rep['random'] = score(Xt, pt, None, base=np.where(np.isnan(Xt[:, :, 0]), -1e9, rng.random(Xt.shape[:2])))[0]
for k, v in rep.items(): print(f'{k:26}', v)
# are the percentages honest? of schools given about x%, how many were the real one
_, P, rk = score(Xt, pt, b); hit = np.zeros_like(P); hit[np.arange(len(pt)), pt] = 1; cal = []
for lo, hi in [(0, .01), (.01, .03), (.03, .06), (.06, .1), (.1, .2), (.2, .35), (.35, 1.01)]:
    s = (P >= lo) & (P < hi) & ~np.isnan(Xt[:, :, 0])
    if s.sum(): cal.append({'said': round(float(P[s].mean()), 3), 'happened': round(float(hit[s].mean()), 3), 'n': int(s.sum())})
print('calibration', cal); rep['calibration'] = cal
sd = np.nanstd(Xt, (0, 1))
ids25 = [t for t in teams if teams[t]['div'].get('2025') == 'fbs' or '2026' in teams[t]['fpi']]   # the 2025 window's odds for each player, for fit_rumors.py
(RAW / 'base_2025.json').write_text(json.dumps({rows[k][1]['id']: {'to': rows[k][2], 'p': dict(zip([a for a in ids25 if a != rows[k][1]['t']], [round(float(v), 6) for v in P[n][~np.isnan(Xt[n, :, 0])]]))} for n, k in enumerate(it)}))
for n, w, s in sorted(zip(D.NAMES, b, sd), key=lambda x: -abs(x[1] * x[2])): print(f'   {n:20} weight {w:7.3f}  x spread {w * s:6.2f}')
X, pos, ix = pack([2021, 2022, 2023, 2024, 2025]); final = learn(X, pos, weight[ix])
# program-level estimate for every 2026 player, from a model fitted on all five windows
ms = [m.fit(Xg, lev) for m in mkf()]; ps = [p for p in R[2026].values() if p['g']]; fr = [frow(p, 2026) for p in ps]
fx = np.mean([m.predict(np.array([x + [GROUPS.index(p['g'])] for p, (x, _) in zip(ps, fr)], float)) for m in ms], 0)
(ROOT / 'data/raw/fit_2026.json').write_text(json.dumps({p['id']: round(float(v), 1) for p, v in zip(ps, fx)}, separators=(',', ':')))
(ROOT / 'data/model.json').write_text(json.dumps({'names': D.NAMES, 'w': [round(float(v), 5) for v in final]}, indent=1))
(ROOT / 'data/destination_report.json').write_text(json.dumps(rep, indent=1))
(ROOT / 'data/raw/moves.json').write_text(json.dumps({y: m for y, m in moves.items()}))
# everything the live update needs about each school, so it never has to open the big roster files
ids = [t for t in teams if '2026' in teams[t]['fpi']]
ctx = D.context(teams, R[2026], [(f, t) for yy in (2025, 2024) for f, t, _ in moves[yy]], {}, 2026, ids, HIRES)
for c in ctx.values(): c['intake'] /= 2; c['hires'] = [h for h in c['hires'] if h[0] < 2026]
(ROOT / 'data/context.json').write_text(json.dumps(ctx, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
