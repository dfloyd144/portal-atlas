"""How much should a rumor move the odds? Fitted on last winter's headlines: for each real transfer, every school named before the
commitment, what kind of mention it was, and where the player really went. Writes data/rumor_weights.json."""
import csv, json, re
import numpy as np
from collections import defaultdict
from scipy.optimize import minimize
from history import *
from reader import Reader
teams = json.loads((ROOT / 'data/teams.json').read_text(encoding='utf-8')); tid = {t['name']: i for i, t in teams.items()}
ps = [{'id': r['athlete_id'], 'name': f"{r['first_name']} {r['last_name']}", 'team': r['team'], 't': tid.get(r['team']), 'g': GROUP.get(r['position'])} for r in csv.DictReader(open(RAW / 'rosters_2025.csv', encoding='utf-8'))]
R = Reader(ps, teams); P = {p['id']: p for p in ps}
old = json.loads((RAW / 'old_rumors.json').read_text(encoding='utf-8')); base = json.loads((RAW / 'base_2025.json').read_text())
# predictions ('lead') were too few to weigh on their own (5), so they count as a link. Opinion pieces are tallied but not used: weighing them
# made no measurable difference to accuracy (error 4.156 with them, 4.159 without)
KINDS = ['link', 'visit']; TALLY = ['idea', 'lead'] + KINDS
# "How LSU's new receiver fits, depth chart" runs after he has picked, and would give the answer away
LATE = re.compile(r'\bhow\b.*\bfits? with\b|depth chart', re.I)
data, tally, found, right, skipped = [], defaultdict(lambda: [0, 0]), 0, 0, 0
for i, hs in old.items():
    if i not in base: continue
    b = base[i]; alts = list(b['p']); to = b['to']
    if to not in alts: continue
    seen = defaultdict(lambda: defaultdict(set)); when = None; heard = []; told = set()
    for at, t, src in hs:
        if when: break
        for r in R.read(t, P[i]['team']):
            if r['p']['id'] != i: continue
            for s, k in r['schools']:
                if k == 'commit':
                    if when is None: when = at; found += 1; right += s == teams[to]['name']
            if when: break
            if LATE.search(t): continue
            for s, k in r['schools']:
                if s in tid: heard.append((at, tid[s], k, src, t)); told.add((tid[s], k))
    if when is None: skipped += 1; continue   # no dated commitment: later stories could leak the answer
    for at, a, k, src, t in standing(heard): seen[a][COUNTS[k]].add((src, t))
    X = np.array([[np.log1p(voices(seen[a].get(k, ()))) if a in seen else 0 for k in KINDS] for a in alts], float); data.append((np.log([max(b['p'][a], 1e-6) for a in alts]), X, alts.index(to)))
    for a, k in told: tally[k][0] += 1; tally[k][1] += a == to
print(len(data), 'players with a dated commitment (', skipped, 'without one left out );', found, 'commitments read from headlines,', right, 'of them the school they really joined')
for k in TALLY: print(f'  named as "{k}": {tally[k][0]} school mentions, {tally[k][1] / max(1, tally[k][0]):.0%} were the real destination')


def nll(w, D, l2=0.5):
    v = 0
    for lp, X, y in D:
        u = w[0] * lp + X @ w[1:]; m = u.max(); v -= u[y] - m - np.log(np.exp(u - m).sum())
    return v + l2 * ((w[0] - 1) ** 2 * 10 + w[1:] @ w[1:])


fit = lambda D: minimize(nll, [1.0, 0.5, 0.5], args=(D,), method='L-BFGS-B').x
def top(D, w):
    r = np.array([((w[0] * lp + X @ w[1:]) > (w[0] * lp + X @ w[1:])[y]).sum() + 1 for lp, X, y in D]); return r
rk0, rk1, ll0, ll1 = [], [], 0, 0
for f in range(5):   # five-fold check: weights never see the players they are judged on
    tr = [d for n, d in enumerate(data) if n % 5 != f]; te = [d for n, d in enumerate(data) if n % 5 == f]; w = fit(tr)
    rk0 += list(top(te, np.array([1, 0, 0]))); rk1 += list(top(te, w)); ll0 += nll(np.array([1, 0, 0.]), te, 0); ll1 += nll(w, te, 0)
rk0, rk1 = np.array(rk0), np.array(rk1); any_ = np.array([bool(d[1].any()) for f in range(5) for n, d in enumerate(data) if n % 5 == f])
f3 = lambda r: {f'top{k}': round(float((r <= k).mean()), 3) for k in (1, 5, 10)}
rep = {'players': len(data), 'with_rumors': int(any_.sum()), 'facts_only': f3(rk0), 'with_rumor_weights': f3(rk1), 'rumored_players_facts_only': f3(rk0[any_]), 'rumored_players_with_weights': f3(rk1[any_]), 'logloss': [round(ll0 / len(data), 3), round(ll1 / len(data), 3)],
       'mentions': {k: {'n': tally[k][0], 'came_true': round(tally[k][1] / max(1, tally[k][0]), 3)} for k in TALLY}, 'commit_headlines': [found, right]}
w = fit(data); print(json.dumps(rep, indent=1)); print('weights', dict(zip(['facts'] + KINDS, w.round(3))))
(ROOT / 'data/rumor_weights.json').write_text(json.dumps({'facts': round(float(w[0]), 4), **{k: round(float(v), 4) for k, v in zip(KINDS, w[1:])}, 'report': rep}, indent=1))
