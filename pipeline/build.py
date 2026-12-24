"""Headlines + player file + models -> site/data/portal.json, the one file the page reads. Standard library only; runs in seconds.
    python pipeline/build.py"""
import datetime as dt, json, math, re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist
import destination as D
from history import COUNTS, nkey, same, standing, voices
from reader import Reader, SOFT
ROOT = Path(__file__).resolve().parent.parent; DATA = ROOT / 'data'
J = lambda n: json.loads((DATA / n).read_text(encoding='utf-8'))
NOW = dt.datetime.now(dt.timezone.utc); SEASON = 2026; TWO_DAYS = (NOW - dt.timedelta(hours=48)).strftime('%Y-%m-%dT%H:%MZ')
WINDOW = {'opens': '2027-01-04', 'closes': '2027-01-13'}
# Outlets with named reporters and an editor. One report from any of these is enough; elsewhere (Yahoo mostly reprints others) it takes two
# outlets with two different stories.
TRUST = re.compile(r'^(ESPN|On3|247Sports|CBS Sports|RotoWire|Sports Illustrated|The Athletic|The New York Times|Rivals|FOX Sports|USA Today|AP News|NBC Sports|Bleacher Report|SB Nation|Saturday Down South|The .*(Times|Post|Tribune|News|Journal|Dispatch|Register|Star|Enquirer|Oklahoman|Tennessean|Advocate|Observer|Sentinel|Herald|State|Republican|Gazette|Globe|Inquirer|Coloradoan|Courier).*|.*(Tribune|Gazette|Journal|Herald|Times|Star|News|Democrat|Post|Wire|Register|Republic|Statesman|Chronicle|Dispatch|Courier|Leader|Observer|Sentinel|Free Press|Beacon|Enterprise|Spokesman-Review|Sports Net|Record|Union|Bee|Mercury|Citizen|Standard|Pioneer|Sun|World|Daily Memphian).*|[KW][A-Z]{2,4}(-TV)?( .*)?|.*Athletics.*)$')
# local TV sites also carry a podcast network's shouted headlines ("USC DOWN TWO STARTERS | ..."); those are opinion, not reporting
PODCAST = lambda x: bool(re.match(r'^([KW][A-Z]{2,4}\b|.*\.com$|.*(News|ABC|FOX|NBC|CBS) ?\d+|1[0-3][A-Za-z])', x['s'])) and bool(re.search(r'\b[A-Z]{5,}\b| \| ', x['t']))
JUNK = re.compile(r'^(limapagi|cwibc)|\.(co\.id|ua|pw|xyz|info|biz|club|top|ru|id|cn)\b|[^\x00-\x7f]{2,}|^(NewsBreak|AOL)', re.I)
teams, ctx, model, rum, report = J('teams.json'), J('context.json'), J('model.json'), J('rumor_weights.json'), {'rating': J('rating_report.json'), 'destination': J('destination_report.json')}
ps = J('players.json'); P = {p['id']: p for p in ps}; tid = {t['name']: i for i, t in teams.items()}
items = [x for x in J('items.json') if not JUNK.search(x['s'])]
# one-word names of smaller schools (Drake, Howard, Brown) are surnames far more often than schools, so only longer ones are read
R = Reader(ps, teams, fcs_names=sorted({p['team'] for p in ps if not p['t'] and ' ' in p['team']}), coaches={c['coach'] for l in J('coaching.json').values() for c in l})

# new head coaches for 2027, from the coaching list
ALIAS = {'Hawaii': "Hawai'i", 'San Jose State': 'San José State', 'UMass': 'Massachusetts', 'FIU': 'Florida International', 'Louisiana–Monroe': 'UL Monroe', 'Appalachian State': 'App State', 'Miami (FL)': 'Miami'}
fix = lambda s: ALIAS.get(s.strip('| '), s.strip('| '))
for c in J('coaching.json').get(str(SEASON), []):
    t = tid.get(fix(c['school']))
    if t in ctx and not c['interim'] and c['coach'] != 'TBA': ctx[t]['coach'] = [c['coach'], fix(c['from']), c['role']]; ctx[t]['hires'].append([SEASON, fix(c['from'])])

R.namesakes(x['t'] for x in items); ev = defaultdict(list)
for x in items:
    for r in (R.short(x['t']) if x['s'] == 'RotoWire' else R.read(x['t'], x.get('h'))): ev[r['p']['id']].append((x, r))


count = lambda l: voices((a[0]['s'], a[0]['t']) for a in l)   # separate reports, not reprints

# Newsrooms with their own portal reporters. A wire story or a rewrite can pass a hoax along: in December 2026 Reuters and many papers carried
# a Tennessee quarterback's exit that came from a fake ESPN account. A real exit by a well-known player reaches one of these within the hour.
DIRECT = re.compile(r'^(ESPN|On3|247Sports|CBS Sports|Rivals|The Athletic|CollegeFootballData)\b|^The New York Times')
direct = lambda x: bool(DIRECT.match(x['s'])) or x['k'] in ('x', 'list')
known = lambda i, e: (P[i].get('grade') or 0) >= 80 or count(e) >= 6   # a four- or five-star recruit, or widely covered
# "refutes report that he's transferring", "debunks transfer portal report"
DENY = re.compile(r"\b(refutes?|debunks?|disputes?|denies|shoots? down|shuts? down|false|fake|bogus|inaccurate|untrue|not true)\b.{0,40}\b(reports?|rumou?rs?|transfer\w*|portal|leaving)\b|\b(reports?|rumou?rs?)\b.{0,30}\b(false|fake|bogus|inaccurate|untrue|not true)\b", re.I)
FIX = {c['id']: c for c in J('corrections.json')}; void = set()


def sift(i, e):
    """Drops reports of a departure that were denied or corrected. Later reports still count, so a player who does leave is listed then."""
    leave = lambda a: a[1]['status'] == 'portal'
    told = max((x['at'] for x, r in e if DENY.search(x['t']) and not (r['status'] == 'portal' and r['firm'] and not re.search(r'report|rumou?r', x['t'], re.I))), default=''); fix = FIX.get(i)
    # a denial wipes out earlier second-hand reports; a hand-made correction wipes out every earlier one, and later ones need a direct source
    bad = [a for a in e if leave(a) and (told and a[0]['at'] <= told and not direct(a[0]) or fix and (a[0]['at'] <= fix['since'] or not direct(a[0])))]
    copies = {same(a[0]['t']) for a in bad}; bad += [a for a in e if leave(a) and a not in bad and same(a[0]['t']) in copies and not direct(a[0])]
    void.update((i, a[0]['u']) for a in bad); return [a for a in e if (i, a[0]['u']) not in void]


def verdict(i, e):
    """Status of one player from everything read about them, newest firm report first."""
    e = sorted(e, key=lambda a: a[0]['at']); good = lambda a: (bool(TRUST.match(a[0]['s'])) and not PODCAST(a[0])) or a[0]['k'] in ('x', 'list')
    def enough(l): return any(good(a) for a in l) or count(l) >= 2
    # once one report of a move names the school or position, the others about the same name count too. A passing mention does not vouch for them:
    # a headline that Cam Coleman is entering names no school, and a story about Texas's Cam Coleman playing on does not make it his
    if any(a[1]['sure'] and a[1]['status'] != 'mention' for a in e): e = [(x, {**r, 'sure': not r['clash']}) for x, r in e]
    port = [a for a in e if a[1]['status'] == 'portal' and a[1]['firm'] and a[1]['sure']]
    soft = [a for a in e if a[1]['status'] == 'portal' and not a[1]['firm'] and a[1]['sure']]
    stay = [a for a in e if a[1]['status'] == 'staying' and a[1]['firm'] and a[1]['sure'] and not (a[1]['list'] and ' portal' not in a[0]['t'].lower())]
    draft = [a for a in e if a[1]['status'] == 'draft' and a[1]['firm'] and a[1]['sure']]
    com = [a for a in e if a[1]['status'] == 'committed' and a[1]['sure']]
    if com and port:
        by = defaultdict(list)
        for a in com: by[a[1]['schools'][0][0]].append(a)
        named = lambda a: bool(re.match(r'ESPN|On3|247Sports|CBS Sports|CollegeFootballData', a[0]['s'])) or a[0]['k'] == 'x'
        flip = lambda a: good(a) and bool(re.search(r'\bflip(s|ped|ping)?\b', a[0]['t'], re.I))   # "flips to Texas from Alabama"
        ok = {t: l for t, l in by.items() if any(a[0]['at'] >= port[0][0]['at'] for a in l) and (count(l) >= 2 or any(named(a) or flip(a) for a in l))}
        if ok:   # the school he was first tied to most recently: a player who switches is reported at the old school more often than at the new one
            to = max(ok, key=lambda t: (ok[t][0][0]['at'], count(ok[t]))); return 'committed', ok[to], to
    last = lambda l: l[-1][0]['at'] if l and enough(l) else ''
    best = max((last(port), 'portal', port), (last(stay), 'staying', stay), (last(draft), 'draft', draft), key=lambda a: a[0])
    # a well-known player waits for a direct source, or for two separate reports to stand two days without being knocked down
    seen_ = any(direct(a[0]) and re.search(r'\b(portal|transfer\w*)\b', a[0]['t'], re.I) and not SOFT.search(nkey(a[0]['t'])) for a in e)
    held = best[1] == 'portal' and known(i, e) and not seen_ and not (count(port) >= 2 and port[0][0]['at'] < TWO_DAYS)
    if best[0] and held: return 'rumor', port, None
    if best[0]:
        # a single stray line never beats a pile of reports the other way
        # (unless it says outright that the name came out of the portal)
        out_ = any(re.search(r'\b(withdraw|withdrew|out of (the )?(transfer )?portal|reverses? course)', a[0]['t'], re.I) for a in best[2])
        if best[1] != 'portal' and not out_ and enough(port) and count(best[2]) == 1 and count(port) >= 3: return 'portal', port, None
        if best[1] == 'portal' and enough(stay) and count(stay) > 2 * count(port): return 'staying', stay, None
        if best[1] == 'portal' and enough(stay) and all(a[0]['s'] == 'RotoWire' for a in port): return 'staying', stay, None   # it passes on others' reports, so alone it does not overrule one
        return best[1], best[2], None
    soft = [a for a in e if a[1]['status'] == 'portal' and a[1]['sure']]   # firm reports that fell short of the bar count here too
    if count(soft) >= (2 if any(good(a) for a in soft) else 3): return 'rumor', soft, None
    return None, [], None


# CollegeFootballData's portal list, when there is a key: matched on name and school together
f = DATA / 'cfbd_portal.json'; key = lambda n, t: (nkey(re.sub(r'\b(Jr|Sr|II|III|IV|V)\b\.?', '', n)), nkey(t or ''))
if f.exists():
    byk = {key(p['name'], p['team']): p for p in ps}
    for n, frm, to, when in json.loads(f.read_text(encoding='utf-8'))['rows']:
        p = byk.get(key(n, fix(frm or '')))
        if not p: continue
        to = fix(to) if to else None; x = {'t': f"{p['name']} is in the transfer portal list", 'u': 'https://collegefootballdata.com/', 's': 'CollegeFootballData', 'at': (when or NOW.strftime('%Y-%m-%d')) + 'T12:00Z', 'k': 'list'}
        r = {'p': p, 'status': 'portal', 'firm': True, 'sure': True, 'clash': False, 'list': False, 'schools': []}; ev[p['id']].append((x, r))
        if to and to != p['team']: ev[p['id']].append(({**x, 't': f"{p['name']} is listed as committed to {to}"}, {**r, 'status': 'committed', 'schools': [(to, 'commit')]}))


rows = []
for i, e in ev.items():
    e = sift(i, e)
    if not e: continue
    st, l, to = verdict(i, e)
    if st: rows.append((P[i], st, l, to, sorted(e, key=lambda a: a[0]['at'])))
srcs = {r[0]['id']: count([a for a in r[4] if a[0]['k'] != 'list']) for r in rows}   # being on a list is not coverage
rr = report['rating']
# Rating: where a player's grade from the model puts him among this season's FBS players at the position who got on the field. Linemen are
# compared with everyone on a roster, as few have games on file. News coverage stays out: it measures fame, and how old the story is.
pool = defaultdict(list)
for p in ps:
    if p['t'] and p['g'] and (p['g'] == 'OL' or any(l[0] == SEASON and l[2] for l in p.get('stats') or [])): pool[p['g']].append(p['raw'])
for l in pool.values(): l.sort()
norm = NormalDist(); SURE = rr['by_position']['OL']['value'] / rr['all']['value']   # with no stats, a lineman's grade says less than half as much, so his rating stays that much nearer 50

# What a position is worth: the NFL's 2026 franchise tags, in $ millions (NBC Sports, 27 February 2026). DL averages end and tackle, DB corner and safety.
TAG = {'QB': 43.895, 'RB': 14.293, 'WR': 27.298, 'TE': 15.045, 'OL': 25.773, 'DL': (24.434 + 27.127) / 2, 'LB': 26.865, 'DB': (21.161 + 20.149) / 2, 'ST': 6.649}
WORTH = {g: (v / TAG['QB']) ** 0.1 for g, v in TAG.items()}   # the 0.1 is a choice, not a measurement: position nudges a rating, it does not decide it


def score(p):
    l = pool[p['g']]; s = (bisect_left(l, p['raw']) + bisect_right(l, p['raw'])) / 2 / len(l)
    if p['g'] == 'OL': s = norm.cdf(SURE * norm.inv_cdf(min(max(s, 0.001), 0.999)))
    return 100 * s * WORTH[p['g']]


ids = [t for t in ctx]; W = model['w']; RK = {'link': rum['link'], 'visit': rum['visit']}


def worth_of(named):
    """What the reports about one school are worth. A visit counts for about twice a link, and an opinion piece for nothing."""
    by = defaultdict(set)
    for k, v in named.items(): by[COUNTS[k]] |= v
    return sum(RK[k] * math.log1p(voices(v)) for k, v in by.items())


def odds(p, e, leaving=True):
    """Chance of each FBS school, given that he lands at one: the facts model, then every school named in the news.
    Until someone reports that he is leaving, talk of where he might go is guesswork, so only a visit counts."""
    alts = [t for t in ids if t != p['t']]; rec = {'schools': p.get('sch') or []}
    X = [D.row(p, p['t'], p['fit'] if p['fit'] is not None else -5, rec, teams, t, ctx[t], SEASON, p.get('ll'), [tuple(c) for c in p['career']]) for t in alts]
    base = D.softmax([sum(w * x for w, x in zip(W, r)) for r in X]); lb = [rum['facts'] * math.log(max(b, 1e-6)) for b in base]; heard = []
    for x, r in e:
        for s, k in r['schools']:
            if s in tid and s != p['team'] and (k in ('visit', 'off') or leaving and k in COUNTS): heard.append((x['at'], tid[s], k, x['s'], x['t']))
    def after(when):
        """The chances once every story up to a moment is in."""
        named = defaultdict(lambda: defaultdict(set))
        for at, t, k, src, title in standing([h for h in heard if h[0] <= when]): named[t][k].add((src, title))
        return named, D.softmax([l + worth_of(named[t]) if t in named else l for t, l in zip(alts, lb)])
    named, pr = after('9')
    if not named: heard = []
    # how the chances moved: the same sum replayed at the last story of each day, for four schools (those with a report first, then the likeliest) and the one that has fallen furthest
    days = {at[:10]: at for at in sorted(a[0] for a in heard)}; steps = [('', after('')[1])] + [(at, after(at)[1]) for at in days.values()]
    order = sorted(range(len(alts)), key=lambda i: -pr[i]); told = [i for i in order if alts[i] in named][:4]; top = sorted(told + [i for i in order if i not in told][:4 - len(told)], key=lambda i: -pr[i]); fell = max((i for i in order if i not in top), key=lambda i: max(q[i] for _, q in steps) - pr[i])
    if max(q[fell] for _, q in steps) - pr[fell] >= 0.03: top.append(fell)
    trend = {'t': [alts[i] for i in top], 'd': [[at, [round(q[i], 4) for i in top]] for at, q in steps]} if heard else None
    mean = [sum(c) / len(c) for c in zip(*X)]; out = []
    for t, q, b, r in sorted(zip(alts, pr, base, X), key=lambda a: -a[1])[:12]:
        why = sorted(((w * (v - m), n) for w, v, m, n in zip(W, r, mean, D.NAMES)), reverse=True)
        tags = [n for c, n in why if c > 0.15 and n in D.LABEL]
        if ctx[t]['coach'] and ('coach_from_old' in tags or 'hc_from_old' in tags): tags = [n for n in tags if n not in ('coach_from_old', 'coach_link', 'new_coach')]; tags = ['hc_from_old' if D.row(p, p['t'], 0, rec, teams, t, ctx[t], SEASON, p.get('ll'), [])[D.NAMES.index('hc_from_old')] else 'coach_from_old'] + [n for n in tags if n != 'hc_from_old']
        lvl = D.program(teams, t, SEASON) - (p['fit'] or -5)
        if abs(lvl) < 6: tags.append('level_fit')
        if ctx[t]['st'].get(p['st'], 0) < 3: tags = [n for n in tags if n != 'state_pull']   # one or two is not a pipeline
        d = D.miles(p.get('ll'), teams[t]['ll'])
        out.append({'t': t, 'p': round(q, 4), 'b': round(b, 4), 'why': list(dict.fromkeys(tags))[:4], 'mi': round(d) if d is not None else None, 'hs': ctx[t]['st'].get(p['st'], 0) if p['st'] else 0, **({'news': {k: voices(v) for k, v in named[t].items()}} if t in named else {})})
    return out, dict(zip(alts, pr)), trend


# A player's transfer is the subject here, not his legal or medical history: such headlines keep their link but not their wording
LEGAL = re.compile(r"\b(arrest(s|ed)?|felony|misdemeanor|charge[sd]?|lawsuit|sues?|assault|police|jail|court|dui|accus(es|ed|ations?)|alleged(ly)?|allegations?|indict(ed|ment)?|died|death|dies|cancer|suicide|pregnan\w*)\b", re.I)
# X lets sites link to posts but not republish them in bulk, so a post shows as its author and a link
shown = lambda x: f"Post by {x['s']} on X" if x['k'] == 'x' else f"Story at {x['s']}" if LEGAL.search(x['t']) else x['t']
ORD = {'portal': 0, 'committed': 0, 'rumor': 1, 'staying': 2, 'draft': 3}; out, pull = [], defaultdict(list)
for p, st, l, to, e in rows:
    news = []; seen = set()
    for x, r in sorted(e, key=lambda a: (a[1]['status'] == 'mention', ), reverse=False)[::1]:
        k = nkey(x['t'])[:70]
        if k in seen: continue
        seen.add(k); news.append({'t': shown(x), 'u': x['u'], 's': x['s'], 'at': x['at'], 'k': x['k']})
    news.sort(key=lambda n: n['at'], reverse=True); g = p.get('grade')
    o = {'id': p['id'], 'n': p['name'], 't': p['t'], 'team': p['team'], 'pos': p['pos'], 'g': p['g'], 'yr': p['yr'], 'st': st, 'score': round(score(p), 1), 'src': srcs[p['id']], 'rep': count(l), 'first': l[0][0]['at'], 'last': e[-1][0]['at'],
         'news': news[:10], 'career': [[y, t] for y, t in p['career']]}
    for k in ('ht', 'wt', 'city', 'stats', 'cls', 'rk'):
        if p.get(k): o[k] = p[k]
    o['home'] = ', '.join(x for x in (p.get('city'), p.get('st')) if x and x != 'NA'); o.pop('city', None)
    if g and g >= 60: o['grade'] = g; o['stars'] = 5 if g >= 90 else 4 if g >= 80 else 3 if g >= 70 else 2
    if not p['t'] or not p.get('stats'): o['thin'] = 1
    if to: o['to'] = tid.get(to, to)
    if st == 'rumor' and any(r['firm'] for x, r in l if r['status'] == 'portal'): o['held'] = 1   # reported as fact, but not yet by a newsroom with its own portal reporters
    if st in ('portal', 'rumor'):
        o['dest'], pr, trend = odds(p, e, st == 'portal' or 'held' in o)
        if trend: trend['d'][0][0] = min(o['first'], trend['d'][1][0][:10] + 'T00:00Z'); o['trend'] = trend
        o['odds'] = {t: round(q, 4) for t, q in pr.items() if q >= 0.001}   # every school with at least a 1-in-1,000 chance
        for t, q in pr.items(): pull[t].append((q, p['id']))
    out.append(o)
main = sorted([o for o in out if o['st'] in ('portal', 'committed') and o['g'] != 'ST'], key=lambda o: -o['score'])
for n, o in enumerate(main): o['rank'] = n + 1
for g in {o['g'] for o in out}:
    for n, o in enumerate(sorted([o for o in out if o['g'] == g and o['st'] in ('portal', 'committed')], key=lambda o: -o['score'])): o['prank'] = n + 1
out.sort(key=lambda o: (ORD[o['st']], o.get('rank', 9999), -o['score']))
# web addresses: name and school, with the roster number added only if two players would share one
addr = lambda s: re.sub(r'[^a-z0-9]+', '-', nkey(s.replace('&', ''))).strip('-'); dup = Counter(addr(f"{o['n']} {o['team']}") for o in out)
for o in out: s = addr(f"{o['n']} {o['team']}"); o['slug'] = s if dup[s] == 1 else f"{s}-{o['id']}"
inn, outg = defaultdict(list), defaultdict(list)
for o in out:
    if o['st'] in ('portal', 'committed') and o['t']: outg[o['t']].append(o['id'])
    if o['st'] == 'committed' and o.get('to') in teams: inn[o['to']].append(o['id'])
# this season's roster and production at each school, and how much of it is leaving. Real totals only: ESPN keeps no blocking stats,
# so linemen appear in the head counts but not in the production.
MADE = {'pass': {'QB': 'Yds'}, 'rush': {'QB': 'Rush yds', 'RB': 'Yds'}, 'rec': {'RB': 'Rec yds', 'WR': 'Yds', 'TE': 'Yds'}, 'tkl': dict.fromkeys(('DL', 'LB', 'DB'), 'Tkl'), 'sack': dict.fromkeys(('DL', 'LB', 'DB'), 'Sacks')}
now = {o['id']: o['st'] for o in out}; squad = defaultdict(lambda: defaultdict(lambda: [0, 0])); made = defaultdict(lambda: {k: [0, 0, 0, []] for k in MADE})
for p in ps:
    if not p['t']: continue
    if p['g']: squad[p['t']][p['g']][0] += 1; squad[p['t']][p['g']][1] += p['yr'] == 4
    line = next((dict(l) for y, tm, _, l in p.get('stats') or [] if y == SEASON and tm == p['team']), {}); st = now.get(p['id'])
    for k, by in MADE.items():
        v = line.get(by.get(p['g']), 0)
        if not v: continue
        m = made[p['t']][k]; m[0] += v
        if st in ('portal', 'committed'): m[1] += v; m[3].append((v, p['id']))
        elif st == 'draft' or p['yr'] == 4: m[2] += v
made = {t: {k: [round(a, 1), round(b, 1), round(c, 1), [i for v, i in sorted(l, reverse=True) if v > 0][:3], sum(v > 0 for v, _ in l)] for k, (a, b, c, l) in d.items() if a > 0} for t, d in made.items()}
T = {t: {'n': v['name'], 'slug': addr(v['name']), 'full': v['full'], 'ab': v['abbr'], 'c': v['color'], 'conf': v['conf'].get(str(SEASON), ''), 'out': len(outg[t]), 'in': len(inn[t]), 'exp': round(sum(q for q, _ in pull[t]), 1), 'tg': [[i, round(q, 4)] for q, i in sorted(pull[t], reverse=True)[:12]], 'pos': squad[t], 'made': made.get(t, {}),
         **({'hc': ctx[t]['coach']} if t in ctx and ctx[t]['coach'] else {})} for t, v in teams.items() if t in ctx}
keep = {o['id'] for o in out}; feed = []; seen = set()
for x in sorted(items, key=lambda x: x['at'], reverse=True):
    rs = [r for r in R.read(x['t'], x.get('h')) if r['p']['id'] in keep and (r['p']['id'], x['u']) not in void]; k = nkey(x['t'])[:70]
    if not rs or k in seen: continue
    if LEGAL.search(x['t']): continue
    seen.add(k); kind = next((s for s in ('committed', 'portal', 'staying', 'draft') if any(r['status'] == s and r['firm'] for r in rs)), 'rumor')
    feed.append({'t': shown(x), 'u': x['u'], 's': x['s'], 'at': x['at'], 'k': x['k'], 'w': kind, 'p': [r['p']['id'] for r in rs][:6], 'to': sorted({tid[s] for r in rs for s, _ in r['schools'] if s in tid})[:6]})
    if len(feed) >= 400: break
log = J('collect_log.json')
doc = {'at': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), 'window': WINDOW, 'season': SEASON, 'players': out, 'teams': T, 'feed': feed, 'labels': D.LABEL, 'read': {'items': len(items), 'feeds': log['feeds'], 'failed': len(log['failed']), 'x': log['x'], 'cfbd': log.get('cfbd', 0), 'collected': log['at']},
       'report': {'destination': report['destination'], 'rumors': rum['report'], 'rating': {'all': rr['all'], 'by_position': rr['by_position']}, 'weights': {'worth': {g: round(w, 3) for g, w in WORTH.items()}, 'link': rum['link'], 'visit': rum['visit']}}}
def clean(v):
    """NaN is legal in Python's JSON but not in a browser's."""
    if isinstance(v, float) and not math.isfinite(v): return None
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items()}
    return [clean(x) for x in v] if isinstance(v, (list, tuple)) else v


f = ROOT / 'site/data/portal.json'; f.parent.mkdir(parents=True, exist_ok=True)
text = json.dumps(clean(doc), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
tmp = f.with_suffix('.tmp'); tmp.write_text(text, encoding='utf-8'); tmp.replace(f)   # the old file stays until the new one is whole
print(Counter(o['st'] for o in out), f'{f.stat().st_size // 1024} KB,', len(feed), 'feed items')
if __name__ == '__main__':
    for o in main[:40]: print(f"{o['rank']:3} {o['score']:5.1f} {o['n']:24}{o['pos']:5}{o['team']:18} src {o['src']:3} {o['st']:9}", ', '.join(f"{teams[d['t']]['name']} {d['p']:.0%}{'*' if 'news' in d else ''}" for d in o.get('dest', [])[:4]))
