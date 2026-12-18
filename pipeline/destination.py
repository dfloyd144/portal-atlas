"""The destination model's inputs: what makes one school likelier than another for one player. Used by the trainer and by
the live update, so both compute every number the same way. Plain Python, no packages."""
import math, re
from history import miles, program

NAMES = ['near_home', 'home_state', 'level_fit', 'level_gap', 'above', 'recruited', 'visited', 'signed_before', 'coach_from_old', 'hc_from_old', 'coach_link', 'been_there', 'new_coach',
         'pipeline', 'state_pull', 'intake', 'strong_x_rating', 'p4_x_rating', 'old_is_fcs_x_level', 'rating_x_intake', 'down_for_role']
LABEL = {'near_home': 'Close to home', 'home_state': 'Home-state school', 'level_fit': 'Program level fits', 'recruited': 'Recruited out of high school',
         'visited': 'Visited in high school', 'signed_before': 'Signed there before', 'coach_from_old': 'New coach comes from their school', 'hc_from_old': 'Their head coach took this job', 'coach_link': 'Coach they have played for', 'been_there': 'Played there before', 'pipeline': 'Takes transfers from their school',
         'state_pull': 'Players from home state', 'intake': 'Heavy portal user', 'new_coach': 'New head coach'}
P4 = {'SEC', 'Big Ten', 'ACC', 'Big 12'}


def is_p4(team, y): return 1 if team['conf'].get(str(y)) in P4 or team['name'] == 'Notre Dame' else 0


def context(teams, roster, prev_moves, coaching, y, ids, hires=()):
    """Per-school facts at the end of season y: home-state make-up, recent portal intake, new coach."""
    ctx = {t: {'st': {}, 'n': 0, 'intake': 0, 'from': {}, 'coach': None, 'hires': []} for t in ids}
    for p in roster.values():
        c = ctx.get(p['t'])
        if c: c['n'] += 1; c['st'][p['st']] = c['st'].get(p['st'], 0) + 1
    for frm, to in prev_moves:
        if to in ctx: ctx[to]['intake'] += 1; ctx[to]['from'][frm] = ctx[to]['from'].get(frm, 0) + 1
    for t, c in coaching.items():
        if t in ctx: ctx[t]['coach'] = c
    for hy, t, frm in hires:   # head coaches hired in the last four windows and the school each came from
        if t in ctx and y - 3 <= hy <= y and frm: ctx[t]['hires'].append((hy, frm))
    return ctx


def row(p, old, fit, rec, teams, t, c, y, home, career=()):
    """p: player (g position group, st home state). old: current school id (None = FCS or below), fit: the program level (FPI points)
    players like this usually sign with, rec: recruiting file, c: the school's context,
    career: [(season, school name)] the player's rosters so far."""
    T = teams[t]; O = teams.get(old); lv = program(teams, t, y)
    dh = miles(home, T['ll'])
    sch = {s[0]: s for s in (rec or {}).get('schools', [])}; s = sch.get(t); q = (fit + 10) / 20
    return [-math.log1p(dh / 50) if dh is not None else -2.4, 1.0 if p['st'] and p['st'] == T['st'] else 0.0,
            -((lv - fit) / 10) ** 2, (lv - fit) / 10, max(0.0, (lv - fit) / 10) ** 1.5, 1.0 if s else 0.0, 1.0 if s and s[2] else 0.0, 1.0 if s and s[1] == 3 else 0.0,
            1.0 if c['coach'] and c['coach'][1] and c['coach'][1] == p['team'] else 0.0, 1.0 if c['coach'] and c['coach'][1] == p['team'] and re.match(r'(interim )?head coach', c['coach'][2]) else 0.0, 1.0 if any(frm == sc and cy <= hy for hy, frm in c['hires'] for cy, sc in career) else 0.0, 1.0 if any(sc == T['name'] for _, sc in career) else 0.0, 1.0 if c['coach'] else 0.0,
            math.log1p(c['from'].get(p['team'], 0)), math.log((c['st'].get(p['st'], 0) + 0.5) / (c['n'] + 10)) if p['st'] else -4.0, math.log1p(c['intake']),
            q * lv / 10, q * is_p4(T, y), (0.0 if O else 1.0) * lv / 10, q * math.log1p(c['intake']), max(0.0, (program(teams, old, y) - lv) / 10) * (1 - q) if O else 0.0]


def softmax(u):
    m = max(u); e = [math.exp(x - m) for x in u]; s = sum(e)
    return [x / s for x in e]
