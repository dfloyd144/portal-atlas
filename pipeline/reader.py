"""Turns headlines and posts into facts: which player, what status, which schools. Rules only; nothing is guessed from a
last name alone, and a name shared by two players counts only when the text also gives the school or the position."""
import re
from collections import defaultdict
from history import nkey

NICK = {'Alabama': ['bama', 'crimson tide'], 'Ohio State': ['buckeyes', 'osu buckeyes'], 'Tennessee': ['vols', 'volunteers'], 'Florida State': ['fsu', 'noles', 'seminoles'], 'Nebraska': ['huskers', 'cornhuskers'], 'Oklahoma': ['sooners'],
        'LSU': ['louisiana state', 'louisiana state university'], 'Texas': ['longhorns'], 'Texas A&M': ['aggies', 'texas am'], 'Ole Miss': ['rebels', 'mississippi rebels'], 'Mississippi State': ['miss state'], 'USC': ['usc trojans', 'southern california', 'southern cal'], 'UCF': ['central florida'], 'Pittsburgh': ['pitt'],
        'Miami': ['hurricanes', 'canes', 'miami hurricanes', 'miami fl'], 'Miami (OH)': ['miami ohio', 'miami oh', 'redhawks'], 'NC State': ['wolfpack', 'n c state', 'north carolina state'], 'North Carolina': ['unc', 'tar heels'], 'Penn State': ['nittany lions', 'psu'],
        'West Virginia': ['wvu', 'mountaineers'], 'Washington State': ['wsu', 'wazzu'], 'Massachusetts': ['umass', 'minutemen'], 'Connecticut': ['uconn'], 'Florida International': ['fiu'], 'Florida Atlantic': ['fau'], 'South Florida': ['usf'], 'Middle Tennessee': ['mtsu'],
        'UL Monroe': ['ulm', 'louisiana monroe'], 'App State': ['appalachian state'], "Hawai'i": ['hawaii', 'rainbow warriors'], 'San José State': ['san jose state', 'sjsu'], 'Virginia Tech': ['hokies'], 'South Carolina': ['gamecocks'], 'Minnesota': ['gophers'],
        'Wisconsin': ['badgers'], 'Iowa': ['hawkeyes'], 'Michigan State': ['spartans', 'msu spartans'], 'Michigan': ['wolverines'], 'Notre Dame': ['fighting irish', 'irish'], 'Purdue': ['boilermakers'], 'Indiana': ['hoosiers'], 'Illinois': ['illini', 'fighting illini'],
        'Maryland': ['terps', 'terrapins'], 'Oregon State': ['beavers'], 'Colorado': ['buffs', 'buffaloes'], 'Utah': ['utes'], 'Baylor': [], 'TCU': ['horned frogs'], 'Texas Tech': ['red raiders'], 'Oklahoma State': ['okstate', 'oklahoma st'], 'Iowa State': ['isu cyclones'],
        'Kansas': ['jayhawks'], 'Arkansas': ['razorbacks', 'hogs'], 'Georgia Tech': ['yellow jackets'], 'Boston College': [], 'Virginia': ['uva'], 'Louisville': [], 'UCLA': [], 'New Mexico': ['unm', 'lobos'], 'Southern Miss': ['southern mississippi'], 'Northern Illinois': ['niu'],
        'Western Kentucky': ['wku'], 'East Carolina': ['ecu'], 'Coastal Carolina': ['chanticleers'], 'James Madison': ['jmu'], 'Old Dominion': ['odu'], 'North Dakota State': ['ndsu'], 'Sacramento State': ['sac state'], 'Jacksonville State': ['jax state'], 'Sam Houston': ['sam houston state']}
POSW = {'QB': 'qb quarterback quarterbacks signal caller', 'RB': 'rb running back tailback halfback', 'WR': 'wr receiver wideout pass catcher', 'TE': 'te tight end', 'OL': 'ol ot og offensive line lineman tackle guard center', 'DL': 'dl dt de edge defensive line lineman end tackle pass rusher rusher',
        'LB': 'lb linebacker edge', 'DB': 'db cb s cornerback corner safety defensive back nickel', 'ST': 'k p ls kicker punter long snapper specialist'}
POSW = {g: re.compile(r'\b(' + '|'.join(sorted(set(v.split()) | ({'running back'} if g == 'RB' else set()), key=len, reverse=True)) + r')\b') for g, v in POSW.items()}

STAY = re.compile(r"\b(re-?signs?|returning (to|for|as)|will return|set to return|to return|is returning|announces? (his )?return|opts? to (stay|return)|(is|are)? ?staying|stays? (put|with|home|at)|withdraws?|(will not|won't|not) (enter|transfer|entering|leaving)|denies|shuts? down|runs? it back|coming back|back for 2027|signs? (new deal|extension)|(takes?|pulls?|withdraws?) (his )?name out of (the )?(transfer )?portal|refutes?|removes? (his )?name)\b")
# "to return vs. Iowa in CFP", "returns to practice": back on the field, which says nothing about next season
PLAYS = re.compile(r"\b(return(s|ing)?|coming back|back)\b[^.;|:]{0,30}?\b(vs|versus|against|practice|practicing|lineup|the field|action|game|bowl|cfp|playoffs?|quarterfinals?|semifinals?|from (an? |his )?(\w+ )?(injury|surgery|suspension|concussion)|this week|(sun|mon|tues|wednes|thurs|fri|satur)day)\b")
NEXT = re.compile(r"\b(2027|next (season|year)|(another|one more|final|senior|junior|sophomore|fourth|fifth|sixth) (season|year)|re-?sign\w*|new deal|portal)\b|'27\b")
DRAFT = re.compile(r'\b(declares?|declared|declaring)\b.*\bdraft\b|\b(enter(s|ing)?|headed|heading|off) (to )?(the )?(2027 )?nfl( draft)?\b')
ENTER = re.compile(r"\b(enter(s|ed|ing)?|hits?|hitting|in|into|joins?|jumps?|jumping|heads?|heading|headed|head|test(s|ing)?|to|opt(s|ing) for|explor(e|es|ing)|via)\b[^.;|]{0,45}\bportal\b|\b(will|to|plans? to|intends? to|set to|opts? to|elects? to|decides? to|going to) transfer\b|\btransferring (from|out|after|again)\b|\bportal (entry|entrant|bound|decision)\b|\bloses?\b.*\b(to|in)\b.*\bportal\b|\bportal (departures|exodus)\b|\bplanning\b.{0,20}\b(portal|transfer) (move|entry|exit)\b|\b(leav(es|ing)|depart(s|ing)|parts? ways)\b.*\b(portal|program)\b")
FIRM = re.compile(r"\b(plans? to|planning to|intends? to|enters|entered|entering|to enter|will enter|will transfer|set to (enter|hit|transfer|leave)|planning\b.{0,20}\b(portal|transfer) (move|entry|exit)|(headed|heading) (for|to|into) (the )?(ncaa )?(transfer )?portal|hits|to (transfer|hit|leave)|(is )?leaving|lea(ves|ving)\b.*\bfor (the )?(ncaa )?(transfer )?portal|joins\b.*\bportal (departures|exodus)|loses?\b.*\bto (the )?(ncaa )?(transfer )?portal|in the (ncaa )?(transfer )?portal|announces?|announced|is transferring|officially)\b")
SOFT = re.compile(r"\b(could|might|may|if|considering|contemplating|mulling|rumou?r(s|ed)?|speculation|candidates?|potential(ly)?|should|would|likely|watch|eyeing|uncertain|undecided|weighing|future|what if|who could|expected to)\b")
COMMIT = re.compile(r"\b(commits?|committed|commitment|signs?|signed|signing|pledges?|transfers?|transferring|headed|heading|picks?|picked|chooses?|chose|lands?|landed|lands at|joins?|joining|flips?|adds?|gets?|secures?|bolsters?)\b")
COMMIT_TO = re.compile(r"\b(announces? (his )?commitment|commits?|committed|signs?|signed|signing|pledges?|transfers?|transferring|headed|heading|flips?) (to|with|for) (the )?")
PICKS = re.compile(r"\b(picks?|chooses?|chose|joins?|lands (at|with)) (the )?")
ADDS = re.compile(r"\b(lands|landed|adds|added|signs|signed|gets|secures|picks up|wins)\b")
# "gets second shot at", "lands visit from", "signs of interest in": the school got something, but not the player
NOT_HIM = re.compile(r"\b(shot|chance|look|news|boost|updates?|visits?|interest|word|answer|help|meeting|call|offer|wish|(?<!commitment )(?<!pledge )of|on|as|after|before|out|misses|coach|coordinator|while|for|against|race|battle)\b")
# "gets Bryce Underwood transfer update", "adds him to its wish list": what follows the name says the same
NOT_YET = re.compile(r"^( (transfer|portal|ncaa))* (updates?|news|rumou?rs?|buzz|sweepstakes|race|odds|visit|interest|prediction|decision|to (the |its |their )?(?!commit)(\w+ ){0,3}(list|board|targets))\b")
# "once committed to", "not headed to", "close to signing with"
UNDONE = re.compile(r"\b(not|never|no longer|isn t|once|originally|initially|previously|formerly|was|had|been|almost|nearly|nears?|nearing|close to|closer to|closing in on|before|spurned|instead of)( \w+){0,2} $")
# "transfers to Notre Dame, and 4 other destinations", "to Colorado odds", "signed with LSU rival Michigan"
AIMLESS = re.compile(r"\b(destinations|landing spots|fits)\b")
TAIL = re.compile(r"^ (rivals?|odds|visit|for (a |an )?(official )?visit)\b")
ENTERS = re.compile(r"\b(enters|to enter|will enter|is entering)\b.{0,30}\bportal\b")
MOVING = re.compile(r"\b(transfers?|transferring|portal|former|ex)\b")
MAYBE = re.compile(r"\b(chance|must|why|should|claims?|can|how|need(s)?|want(s)?|hopes?|trying|to land|would|if|would be|three.star|four.star|five.star|[2345].star|class of|signing day|ath|recruit)\b")
LEAD = re.compile(r"\b(favou?rites?|leads?|leader|leading|front-?runners?|crystal ball|prediction|predicted|expected to land|trending|top choice|team to beat)\b")
# stricter than LEAD, for moving the odds: "Lead NFL analyst suggests" and "Lopez leads the way" name no favorite
FAVORED = re.compile(r"\b(favou?rites?|front-?runners?|crystal ball|predicted|predicts|prediction|expected to land|trending (toward|towards|to land)|top choice|team to beat|leads? (the )?(race|pack|chase|sweepstakes|for))\b")
# talk about a move nobody has made
SUPPOSE = re.compile(r"\b(suggests?|hypothetical(ly)?|i could see|could see|if [^,;:]{0,60}\b(enters?|transfers?|leaves?|portal))\b")
VISIT = re.compile(r"\b(visit(s|ed|ing)?|on campus|in town|host(s|ed|ing)?|official)\b")
LINK = re.compile(r"\b(interest(ed)?|targets?|targeting|contact(ed)?|landing spots?|destinations?|fits?|pursu(e|es|ing|it)|linked|eyeing|suitors?|in the mix|finalists?|top (3|5|three|five)|offers?|reunion|connection|perfect)\b")
# What a headline says about a school decides how much it counts (fit_rumors.py measures each kind). From strongest to weakest:
#   visit: a trip is set, under way or done     lead: someone predicts the school or calls it the favorite
#   link: reported contact or interest          idea: a writer's suggestion ("top landing spots", "why X should pursue him"), which is not reporting
CONTACT = re.compile(r"\b(linked|interest(ed)?|contact(ed|s)?|in touch|heard from|hearing from|offer(s|ed)?|(?<!heisman )(?<!award )finalists?|final (two|three|four|five|\d)|in the mix|pursuing|pursuit|pursues|rumou?red|suitors?|making a push|makes? (a )?push|narrow(s|ed)|(?<!worth )considering|down to)\b")
IDEA = re.compile(r"\b(landing spots?|destinations?|fits?|should|shouldn't|could|would|may|might|must|why|what if|how|perfect|ideal|best|potential(ly)?|possible|candidates?|names? to know|opens? the door|makes sense|take a chance|boom or bust|connection|reunion|warns?|pass|wish ?list|legitimate|recruiting history)\b|\?")
# a rumored destination is a report even though "destination" usually marks a list
TOLD = re.compile(r"\b(linked (to|with)|rumou?red destination|has (contacted|offered)|(shows?|showing|expresse[sd]) interest|expected to be in the mix)\b")
STATS = re.compile(r"\b(nation's |team's |acc's |sec's )?leading (rusher|tackler|receiver|passer|running back|scorer|returner|sacker)s?\b|\bleads? (the )?(nation|team|league|conference|sec|acc|big ten|big 12)\b")
NOT_GOING = re.compile(r"\b(no longer|won t|will not|not|cancel(s|led|ed)?|lost|loses|skips?|scraps?|called off) (\w+ ){0,3}(visit(s|ing)?|interested|pursuing|considering|hosting)\b|\blost visit\b|\b(should|must|needs? to) (pass|avoid|stay away)\b|\bwhy (the )?\w+ should(n t| not)\b|\bagainst (pursuing|adding|signing|taking)\b|\brul(es|ed|ing) out\b|\bout of the (running|mix)\b|\bturn(s|ed) down\b|\bmiss(es|ed)? (out )?on\b")
OFF = re.compile(r"\bno longer (\w+ ){0,2}visit(ing)?\b|\bcancel(s|led|ed)? (\w+ ){0,4}visits?\b|\b(lost|loses) (\w+ )?visit\b|\brul(es|ed) out\b|\bout of the running\b|\bturn(s|ed) down\b")
HOPED = re.compile(r"\b(eyeing|hopes?|hoping|working to|trying to|wants?|could (?!take)|might|may|should|seeks?|seeking|push(ing)? for)\b[^.;|]{0,40}\bvisits?\b")
VAGUE = re.compile(r'\b(stay.or.go|decisions?\b.*\bothers|stay or leave)\b')
# someone else's move: "A sends message after B enters the portal", "why A never left"
AFTER = re.compile(r"\b(after|following|as|with|amid|on|about|over|regarding)\b")
NEVER = re.compile(r"\bnever (left|leaving|entered|considered|thought|wanted)\b|\b(sends?|has|shares?|posts?|drops?)\b[^:]{0,30}\b(message|reaction|thoughts|words)\b[^:]{0,20}\b(after|on|about|to|following)\b")
RUMOR = re.compile(r"\b(rumou?rs?|speculation|prediction|what if)\b")
# wanting to stay is not deciding to
WISH = re.compile(r"\b(wants? to|hopes? to|interest(ed)? in|expresses|indicates|would like|open to|plans? on|but|return(ing)? to college football|refutes?)\b")
# "Will he return or enter the draft?" settles nothing
ASKS = re.compile(r"^(will|is|are|should|could|can|does|did|would|where|who|what)\b.*\?")
LIST = re.compile(r'\b(tracker|top \d+|best|rankings?|who|names? to know|live updates|mock|mailbag|takeaways|recruiting class|high school|\d-star recruit)\b')


class Reader:
    def __init__(self, players, teams, fcs_names=(), coaches=()):
        """players: [{id, name, team, t, g}] everyone on a roster. teams: data/teams.json."""
        self.byname = defaultdict(list)
        for p in players: self.byname[nkey(p['name'])].append(p)
        self.byname.pop('', None)
        # names that mean someone else in a headline: head coaches, and schools named after people (James Madison, Sam Houston)
        for n in [nkey(c) for c in coaches] + [nkey(v[k]) for v in teams.values() for k in ('name', 'loc')]: self.byname.pop(n, None)
        self.shared = set(); self.last = defaultdict(list)
        for p in players:
            k = nkey(p['name']).split()
            if len(k) > 1 and p['g'] and len(k[-1]) > 3: self.last[p['team'], k[-1]].append(p)
        self.first = {k.split()[0] for k in self.byname if ' ' in k}
        al = {}
        for t, v in teams.items():
            for a in {v['name'], v['full'], v['loc']} | set(NICK.get(v['name'], [])): al[nkey(a)] = v['name']
        nick = defaultdict(set)
        for v in teams.values(): nick[nkey(v['nick'])].add(v['name'])
        for k, s in nick.items():
            if len(s) == 1 and k not in al: al[k] = next(iter(s))
        for n in fcs_names: al.setdefault(nkey(n), n)
        self.alias = al; self.teamwords = {w for a in al for w in a.split()} | {'portal', 'transfer', 'football', 'quarterback', 'receiver', 'running', 'back', 'tight', 'defensive', 'offensive', 'lineman', 'safety', 'corner', 'power', 'prediction', 'spots', 'young', 'freshman', 'senior', 'former', 'star', 'coach', 'best', 'early', 'price', 'money', 'means', 'plans', 'home'}
        self.tre = re.compile(r'\b(' + '|'.join(re.escape(a) for a in sorted(al, key=len, reverse=True) if len(a) > 2) + r')\b')

    def teams_in(self, text):
        """[(school, start, end)] in normalised text, longest names first so 'Miami Ohio' never reads as 'Miami'."""
        return [(self.alias[m.group(1)], m.start(), m.end()) for m in self.tre.finditer(text)]

    def players_in(self, text, hint=None):
        w = text.split(); out, i = [], 0
        tm = {t for t, _, _ in self.teams_in(text)} | ({hint} if hint else set())
        while i < len(w) - 1:
            hit = None
            if w[i] in self.first:
                for n in (4, 3, 2):
                    k = ' '.join(w[i:i + n])
                    if i + n <= len(w) and k in self.byname: hit = (k, n); break
            if hit:
                c = self.byname[hit[0]]; same = [p for p in c if p['team'] in tm]; pos = [p for p in c if p['g'] and POSW[p['g']].search(text)]
                both = [p for p in same if p in pos]
                pick = (both if len(both) == 1 else None) or (same if len(same) == 1 else None) or (pos if len(pos) == 1 and not same else None) or (c if len(c) == 1 and not same else None)
                if pick: out.append((pick[0], pick[0]['team'] in tm, pick[0] in pos, hit[0]))
                i += hit[1]
            else: i += 1
        if not out and len(tm) == 1:   # "Jackets' QB Mendoza", "Florida State RB Tre Wisner": one team, one such last name at that position
            t = next(iter(tm)); c = {p['id']: (p, x) for x in w for p in self.last.get((t, x), []) if x not in self.teamwords and POSW[p['g']].search(text)}
            if len(c) == 1: p, x = next(iter(c.values())); out.append((p, True, True, x))
        return out

    def namesakes(self, titles):
        """Players who share a name with a coach in the news (LSU's coordinator and Louisiana Tech's quarterback are both Blake Baker).
        From then on a headline counts for the player only if it also gives the player's school or position."""
        for t in titles:
            x = nkey(re.sub(r"'s\b", ' ', t.replace('’', "'")).replace('-', ' '))
            for m in re.finditer(r'\b(?:dc|oc|coordinator|coach|hir(?:e|es|ed|ing)|hiring of) (\w+ \w+)|\b(\w+ \w+) (?:(?:hired )?as|is ideal as) (?:[a-z]+ ){0,3}(?:coordinator|coach|dc|oc)\b', x):
                k = m.group(1) or m.group(2)
                if k in self.byname: self.shared.add(k)

    def short(self, title):
        """RotoWire's "Miles Burris News: Entering transfer portal". The school is rarely named, so the full name has to belong to exactly
        one quarterback, back, receiver or tight end (all RotoWire covers) and to nobody else on any roster."""
        m = re.match(r"(.{4,40}?)(?: News| Injury)?: (.+)$", title.replace('’', "'"))
        c = self.byname.get(nkey(m.group(1)), []) if m else []
        if len(c) != 1 or c[0]['g'] not in ('QB', 'RB', 'WR', 'TE'): return []
        p, low = c[0], m.group(2).lower(); st, firm, schools = None, not SOFT.search(low), []
        T = [t for t, _, _ in self.teams_in(nkey(low))]; to = next((t for t in T if t != p['team']), None)
        if re.search(r'\b(withdraw\w*|out of (the )?(transfer )?portal|won\'t (enter|transfer)|not (entering|transferring))\b', low) or (p['team'] in T and re.search(r'\b(re-?sign\w*|stay\w*|return\w*|remain\w*) (with|at|to|in)\b', low)): st = 'staying'
        elif re.search(r'\bportal\b|\bto transfer\b', low): st = 'portal' if re.search(r'\b(enter\w*|hit\w*|in|into|to transfer|join\w*|head\w*|explor\w*|test\w*)\b', low) else 'mention'
        elif to and re.search(r'\b(commit\w*|transfer\w*|sign\w*|pledg\w*) (to|with)\b', low): st, schools = 'committed', [(to, 'commit')]
        elif re.search(r'\bdeclar\w* for\b.*\bdraft\b', low): st = 'draft'
        return [{'p': p, 'status': st, 'firm': firm and st != 'mention', 'sure': bool(p['t']), 'clash': False, 'list': False, 'schools': schools}] if st else []   # below FBS it needs a second report that names the school

    def says(self, low, text, key, t, a, b):
        """What one headline says about one school: 'visit', 'lead', 'link', 'idea', 'off' when a visit or interest has ended, or None when it is no sign either way."""
        at = text.find(key); pre, post = text[:a], text[b:]
        if re.search(r"\b(former|ex|formerly)( \w+)? $", pre) or re.match(r" (transfers|native|commit|decommit|signee|alum|schools?)\b", post): return None   # his old school, or "LSU transfers"
        if at >= b and re.fullmatch(r"( (s|starting|star|elite|former|transfer|qb|quarterback|\d|[a-z]{1,2}|receiver|linebacker|edge|safety|cornerback|running back|starter|standout))* ?", text[b:at]): return None   # "Hawaii's Jaron-Keawe Sagapolutele" says where he is from
        if re.search(r"\b(over|instead of|rather than|unlike) (the )?$", pre): return None
        if OFF.search(text) and not low.rstrip().endswith('?'): return 'off'
        if NOT_GOING.search(text) or re.search(r"\bnot (named )?" + re.escape(key), text) or re.search(r"\bshouldn t be\b", text): return None
        if re.search(r"\bamid (the )?$", pre) and re.match(r" (rumou?rs|interest|buzz|links?|talk)\b", post): return 'link'
        visit, lead = VISIT.search(low), FAVORED.search(low)
        if visit and not low.rstrip().endswith('?'): return 'link' if HOPED.search(low) else 'visit'
        if re.search(r"\breplac(e|es|ing) (\w+ )?" + re.escape(key), text): return None
        if SUPPOSE.search(low): return 'idea'
        if TOLD.search(low): return 'link'
        if AIMLESS.search(low): return 'idea'
        if lead and not low.rstrip().endswith('?'): return 'lead'
        if CONTACT.search(low) and not IDEA.search(low): return 'link'
        return 'idea' if LINK.search(low) else None

    def read(self, title, hint=None):
        """-> [{player, status, firm, sure, schools: [(school, kind)]}] for one headline or post."""
        low = title.lower().replace('’', "'").replace('‘', "'").replace('reportedly ', ''); text = nkey(re.sub(r"'s\b", ' ', title.replace('’', "'")).replace('-', ' ')); found = self.players_in(text, hint); out = []
        if not found: return out
        spans = [(text.find(k), text.find(k) + len(k)) for _, _, _, k in found]   # the Marshall in "Malachi Marshall" is not the school
        T = [(t, a, b) for t, a, b in self.teams_in(text) if not any(a >= x and b <= y for x, y in spans)]
        for p, team_ok, pos_ok, key in found:
            if key in self.shared and not team_ok and not pos_ok: continue
            if re.search(re.escape(key) + r's? (brother|father|dad|teammate|mom|coach)\b(?! of)|(reacts|responds|reaction|reacting) to|urges \w* ?' + re.escape(key) + r'|after ' + re.escape(key) + r' news', text): continue
            st, firm = None, False
            # "Tracking Texas targets: Pitt guard B.J. Williams to enter portal": judge the part that is about him
            parts = re.split(r'(?<=\w)[:|] | [–—] ', low); mine = next((q for q in parts if key in nkey(re.sub(r"'s\b", ' ', q).replace('-', ' ')) and ENTER.search(q)), low) if len(parts) > 1 else low
            soft = bool(SOFT.search(mine) or VAGUE.search(low) or (mine is not low and RUMOR.search(low))); others = [(t, a, b) for t, a, b in T if t != p['team']]
            schools = []
            if re.search(re.escape(key) + r' (jr |ii |iii |iv )?to (the )?nfl\b', text): st, firm = 'draft', not soft
            elif PLAYS.search(low) and not NEXT.search(low) and not DRAFT.search(low): st = 'mention'
            elif STAY.search(low) and not re.search(r'\bportal\b.*\bafter\b.*\breturn', low):
                own = next((q for q in re.split(r'(?<=\w)[:|] | [–—] ', low) if STAY.search(q)), low)   # the part that says who is staying
                st = 'staying' if len(found) == 1 or key in nkey(re.sub(r"'s\b", ' ', own).replace('-', ' ')) else 'mention'
                firm = st == 'staying' and not soft and not WISH.search(low) and not own.rstrip().endswith('?')
            elif DRAFT.search(low): st, firm = 'draft', not soft
            else:
                at = text.find(key); com = None; ends = [b for _, _, b in T]
                for t, a, b in others:
                    pre = text[max(0, a - 34):a]
                    gap = lambda m: a - len(pre) + m[-1].end()   # nothing may stand between the verb and the school: "commits to Oregon over Texas Tech" is Oregon
                    if (m := list(COMMIT_TO.finditer(pre))) and len(pre) - m[-1].end() <= 12:
                        if not any(gap(m) < e < a for e in ends) and not re.search(r'\b(over|from|and)\b', pre[m[-1].end():]) and not UNDONE.search(text[:a - len(pre) + m[-1].start()]) and not TAIL.search(text[b:]) and not ENTERS.search(low): com = t
                    elif (m := list(PICKS.finditer(pre))) and len(pre) - m[-1].end() <= 3 and at < a: com = t
                    elif a < at and (m := ADDS.search(text[b:at])) and m.start() <= 22 and not NOT_HIM.search(text[b + m.end():at]) and not NOT_YET.search(text[at + len(key):]) and not re.search(r'\bportal\b.*\b(enter|plan)', low): com = t
                if com and not soft and MOVING.search(text) and not MAYBE.search(text) and not LEAD.search(STATS.sub(' ', low)) and not AIMLESS.search(low) and 'visit' not in low and not low.rstrip().endswith('?'): st, firm = 'committed', True; schools.append((com, 'commit'))
                elif ENTER.search(low) or re.search(r'\bportal\b|\btransfer', low):
                    ent = bool(ENTER.search(low)); st = 'portal' if ent or len(found) == 1 else 'mention'; firm = bool(ent and FIRM.search(mine) and not soft)
                    if re.search(r'\b(why|must|should|how)\b', low) and not firm: st = 'mention'
                    if not ent and not firm: st = 'mention'
                    # the player comes first, then "after ... enters": the move belongs to the name after it
                    tail = text[at + len(key):] if at >= 0 else ''
                    if NEVER.search(low) or ((m := AFTER.search(tail)) and not ENTER.search(tail[:m.start()]) and ENTER.search(tail) and ENTER.search(tail).start() > m.start() and any(text.find(k2) > at + len(key) + m.start() for _, _, _, k2 in found if k2 != key)): st, firm = 'mention', False
            if st in ('portal', 'mention', None):
                if MOVING.search(text) or st == 'portal':
                    for t, a, b in others:
                        k = self.says(low, text, key, t, a, b)
                        if k: schools.append((t, k))
            if st is None and not schools: continue
            # "Rutgers CB Mikey Munn" when our Mikey Munn plays elsewhere: probably not the same person
            pre = text[max(0, text.find(key) - 40):max(0, text.find(key))]; clash = not team_ok and any(t != p['team'] and b > text.find(key) - 26 and a < text.find(key) for t, a, b in T) and not re.search(r'\b(former|ex|transfer)\b', pre) and st != 'committed'
            out.append({'p': p, 'status': st or 'mention', 'firm': firm and not clash and not ASKS.search(low), 'sure': (team_ok or pos_ok) and not clash, 'clash': clash, 'list': bool(LIST.search(low)), 'schools': list(dict.fromkeys(schools))})
        return out
