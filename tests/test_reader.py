"""Headlines the reader must get right. Run: python tests/test_reader.py"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
from reader import Reader
from history import GROUP
teams = json.loads((Path(__file__).resolve().parent.parent / 'data/teams.json').read_text(encoding='utf-8'))
tid = {t['name']: i for i, t in teams.items()}
P = [('1', 'CJ Bailey', 'NC State', 'QB'), ('2', 'Jackson Cantwell', 'Miami', 'OL'), ('3', 'Demond Williams Jr.', 'Washington', 'QB'), ('4', 'Isaac Smith', 'Mississippi State', 'S'), ('5', 'Isaac Smith', 'Michigan State', 'EDGE'), ('6', 'Mason Heintschel', 'Pittsburgh', 'QB'),
     ('7', 'Kameryn Crawford', 'USC', 'EDGE'), ('8', 'DJ Lagway', 'Baylor', 'QB'), ('9', 'Marcel Reed', 'Texas A&M', 'QB'), ('10', 'Alberto Mendoza', 'Georgia Tech', 'QB'), ('11', 'Will Hammond', 'Texas Tech', 'QB'), ('12', 'Drew Mestemaker', 'Oklahoma State', 'QB'), ('13', 'Quintrevion Wisner', 'Florida State', 'RB'), ('14', 'Gio Lopez', 'Wake Forest', 'QB'), ('15', 'Ashton Taylor', 'Middle Tennessee', 'DB'), ('16', 'Jared Curtis', 'Vanderbilt', 'QB'), ('17', 'Kip Lewis', 'Oklahoma', 'LB'), ('18', 'Ashton Daniels', 'Florida State', 'QB'), ('19', 'Malachi Marshall', 'Florida State', 'QB'),
     ('20', 'Chris Henry Jr.', 'Ohio State', 'WR'), ('21', 'JaQuail Smith', 'Colorado', 'RB'), ('22', 'BJ Williams', 'Pittsburgh', 'OL'), ('23', 'Greg Wilfred', 'West Virginia', 'WR'), ('24', 'AJ Ia', 'Arizona State', 'TE'), ('25', 'James Madison II', 'UTSA', 'WR'), ('26', 'Michael Scott', 'James Madison', 'WR'), ('27', 'Fran Brown Jr.', 'Syracuse', 'LS'),
     ('28', 'Dante Moore', 'Oregon', 'QB'), ('29', 'Dylan Raiola', 'Oregon', 'QB'), ('30', 'Aidan Chiles', 'Northwestern', 'QB'), ('31', 'Malik Washington', 'Maryland', 'QB'), ('32', 'Jide Abasiri', 'USC', 'DL'), ('33', 'Mikey Munn', 'South Dakota', 'DB'), ('34', 'Devin Murphy', 'Northern Arizona', 'DL'), ('35', 'LaDainian Fields', 'Oklahoma State', 'CB'), ('36', 'Tylik Hill', 'Syracuse', 'RB'), ('37', "Ka'Morreun Pimpton", 'TCU', 'TE')]
R = Reader([{'id': i, 'name': n, 'team': t, 't': tid.get(t), 'g': GROUP[p]} for i, n, t, p in P], teams, fcs_names=['Northern Arizona', 'South Dakota'], coaches=['Fran Brown'])
C = [('NC State quarterback CJ Bailey plans to enter NCAA transfer portal', '1', 'portal', True, []),
     ('Sources: Miami OL Jackson Cantwell plans to enter transfer portal', '2', 'portal', True, []),
     ('Jackson Cantwell Transfer Portal Landing Spots: Missouri, Georgia among top fits', '2', 'mention', False, ['Missouri', 'Georgia']),
     ('Demond Williams Jr. returning to Washington for 2027 season', '3', 'staying', True, []),
     ('Mississippi State safety Isaac Smith enters transfer portal', '4', 'portal', True, []),
     ('Isaac Smith enters transfer portal', None, None, None, None),
     ('Pittsburgh QB Mason Heintschel re-signs with Panthers, set for return in 2027', '6', 'staying', True, []),
     ('Kameryn Crawford Transfer Portal Prediction: Tennessee Leads the Top Landing Spots', '7', 'mention', False, ['Tennessee']),
     ('Former Baylor QB DJ Lagway commits to Florida State', '8', 'committed', True, ['Florida State']),
     ('Ohio State lands transfer QB DJ Lagway', '8', 'committed', True, ['Ohio State']),
     ('Marcel Reed denies transfer portal report', '9', 'staying', True, []),
     ('Texas A&M QB Marcel Reed could enter transfer portal', '9', 'portal', False, []),
     ('Alberto Mendoza to enter transfer portal after 1 season with Georgia Tech', '10', 'portal', True, []),
     ('Transfer QB Will Hammond to visit Oregon this weekend', '11', 'mention', False, ['Oregon']),
     ('Oklahoma State QB Drew Mestemaker declares for 2027 NFL Draft', '12', 'draft', True, []),
     ('Florida State RB Tre Wisner plans to enter NCAA Transfer Portal', '13', 'portal', True, []),
     ("Jackets' QB Mendoza intends to enter the transfer portal", None, None, None, None),
     ("Georgia Tech QB Mendoza intends to enter the transfer portal", '10', 'portal', True, []),
     ("Georgia Tech QB Alberto Mendoza, brother of Raiders' Fernando Mendoza, reportedly plans to enter transfer portal", '10', 'portal', True, []),
     ('Three-star running back Ashton Taylor commits to BYU two years after receiving offer', None, None, None, None),
     ("Vanderbilt QB Jared Curtis Reacts to Jayvontay Conner’s Decision to Enter Transfer Portal", None, None, None, None),
     ('Why Michigan must pick up Miami OT Jackson Cantwell in transfer portal', '2', 'mention', False, []),
     ('Miami Ohio quarterback plans to enter the transfer portal', None, None, None, None),
     ('Kip Lewis explains why he never left Oklahoma in the transfer portal', '17', 'mention', False, []),
     ('Ashton Daniels Sends Message After Florida State QB Malachi Marshall Enters Transfer Portal', '18', 'mention', False, []),
     ('Ohio State WR Chris Henry Jr. Sends Strong Message After Transfer Portal Decision', '20', 'mention', False, []),
     ('Colorado’s 2026 lead rusher JaQuail Smith enters transfer portal', '21', 'portal', True, []),
     ('Colorado football: Buffs leading rusher JaQuail Smith to transfer', '21', 'portal', True, []),
     ('Tracking potential Texas transfer portal targets: Pitt OG BJ Williams to enter portal', '22', 'portal', True, None),
     ('West Virginia WR Greg Wilfred Joins Growing List of Portal Departures', '23', 'portal', True, []),
     ('After Promising Recruitment, Arizona State Tight End AJ Ia Plans To Enter Transfer Portal', '24', 'portal', True, []),
     ('LSU football rumors: Kameryn Crawford could set the market in transfer portal', '7', 'portal', False, None),
     ('James Madison WR/KR Michael Scott, On3 All-American, plans to enter NCAA Transfer Portal', '26', 'portal', True, []),
     ('Syracuse cornerback who followed Fran Brown from Georgia intends to transfer (report)', None, None, None, None),
     ('Dante Moore returning to Oregon: What it means for Ducks, Dylan Raiola and 2027 NFL Draft', '28', 'staying', True, []),
     ('Will Aidan Chiles stay at Northwestern?', '30', 'staying', False, []),
     ("Malik Washington's mother said he wants to stay at Maryland, but he gave a different answer", '31', 'staying', False, []),
     ('The Trojans Lose Marcelles Williams To The Portal And Jide Abasiri To The NFL', '32', 'draft', True, None),
     ('Rutgers Football CB Mikey Munn plans to enter the Transfer Portal', '33', 'portal', False, []),
     ('Northern Arizona star edge rusher Devin Murphy entering transfer portal', '34', 'portal', True, []),
     ('Will LaDainian Fields return to Oklahoma State football or enter NFL Draft? DB has options', '35', 'draft', False, []),
     ('TCU TE Ka’Morreun Pimpton planning transfer portal move', '37', 'portal', True, []),
     ('Leap Frog: TCU Tight End Ka’Morreun Pimpton Headed For Transfer Portal', '37', 'portal', True, []),
     ('Syracuse RB Tylik Hill will reportedly enter transfer portal', '36', 'portal', True, []),
     ('Baylor RB DJ Lagway to return vs. Iowa in CFP', '8', 'mention', False, []), ('Baylor QB DJ Lagway returns to practice ahead of bowl', '8', 'mention', False, []), ('Baylor QB DJ Lagway to return from knee injury', '8', 'mention', False, []),
     ("DJ Lagway to return to Baylor in '27 after ACL tear", '8', 'staying', True, []), ('DJ Lagway will return to Baylor after season ended because of concussion', '8', 'staying', True, []),
     ('Baylor QB DJ Lagway withdraws from transfer portal, will return to Baylor', '8', 'staying', True, []),
     # a school that "gets" news about a player has not got the player (all four ran in December 2026, about other players)
     ('Missouri Gets DJ Lagway Transfer Update', '8', 'mention', False, []),
     ('Indiana Gets Surprise DJ Lagway Transfer Update', '8', 'mention', False, []),
     ('Auburn gets second shot at 5-star QB DJ Lagway in transfer portal', '8', 'portal', False, []),
     ('Texas Gets Exciting News Involving Baylor Transfer QB DJ Lagway', '8', 'mention', False, []),
     ('LSU adds DJ Lagway to transfer portal wish list', '8', 'portal', False, []),
     ('LSU lands transfer WR, misses on DJ Lagway', '8', 'mention', False, []),
     ('DJ Lagway, once committed to LSU, enters transfer portal', '8', 'portal', True, []),
     ('Transfer QB DJ Lagway not committed to LSU', '8', 'mention', False, []),
     ('DJ Lagway Not Headed to Notre Dame After Transfer Decision', '8', 'mention', False, []),
     ('DJ Lagway Transfers to Notre Dame, and 4 Other Destinations After Star QB Enters Portal', '8', 'portal', None, None),
     # the school beside the verb, not the one he turned down or left
     ('Ex-Baylor star DJ Lagway commits to Oregon over Texas Tech', '8', 'committed', True, ['Oregon']),
     ('No. 1 transfer portal QB DJ Lagway flips to Texas from Alabama, per report', '8', 'committed', True, ['Texas']),
     ('Former Baylor QB DJ Lagway commits to Louisiana State University', '8', 'committed', True, ['LSU']),
     ('Highly-sought transfer QB DJ Lagway announces commitment to Texas', '8', 'committed', True, ['Texas']),
     ('Texas football lands commitment of Baylor transfer DJ Lagway', '8', 'committed', True, ['Texas']),
     ('Purdue adds former Baylor QB DJ Lagway to commit list', '8', 'committed', True, ['Purdue']),
     ('Ole Miss Adds Tough, Proven Quarterback in Baylor Transfer DJ Lagway', '8', 'committed', True, ['Ole Miss'])]
R.namesakes(['LSU DC Greg Wilfred officially departing for Ohio State', 'Kentucky QB enters portal'])   # a coach with a player's name
C += [("Buckeyes Target LSU Transfers After Adding Greg Wilfred", None, None, None, None), ("West Virginia WR Greg Wilfred plans to enter transfer portal", "23", "portal", True, [])]
bad = 0
K = [('Baylor transfer QB DJ Lagway set to visit Texas', 'Texas', 'visit'), ('Baylor QB transfer DJ Lagway checks out Texas, could take several more visits', 'Texas', 'visit'), ('Transfer QB DJ Lagway no longer visiting Texas', 'Texas', 'off'),
     ('Oregon a favorite for Baylor transfer QB DJ Lagway', 'Oregon', 'lead'), ('LSU linked to Baylor transfer QB DJ Lagway', 'LSU', 'link'), ('Oregon has contacted Baylor transfer QB DJ Lagway', 'Oregon', 'link'),
     ('DJ Lagway Enters Transfer Portal! Top 5 Landing Spots: Arkansas, Texas & More', 'Texas', 'idea'), ('Why UCLA should pursue DJ Lagway in transfer portal', 'UCLA', 'idea'), ('Could Oregon target Baylor transfer DJ Lagway?', 'Oregon', 'idea'),
     ('Newsstand: Lead NFL Network Draft Analyst suggests DJ Lagway transfer to Notre Dame', 'Notre Dame', 'idea'), ('Oregon expected to replace DJ Lagway with Texas transfer', 'Texas', None),
     ("Auburn: DJ Lagway TRANSFER Portal Fits, Why the Tigers Should PASS", 'Auburn', None), ('Ex-Florida QB DJ Lagway predicted to transfer within SEC', 'Florida', None), ("Texas Hosting Star Transfer Portal Target and It's Not DJ Lagway", 'Texas', None)]
for title, school, kind in K:   # what a story says about a school decides how much it counts
    got = {s: k for r in R.read(title) if r['p']['id'] == '8' for s, k in r['schools']}.get(school)
    if got != kind: bad += 1; print('FAIL', title, '->', got, 'not', kind)
for title, pid, st, firm, sch in C:
    r = R.read(title); got = r[0] if r else None
    ok = (got is None) if pid is None else bool(got and got['p']['id'] == pid and got['status'] == st and (firm is None or got['firm'] == firm) and (sch is None or {s for s, _ in got['schools']} == set(sch)))
    if not ok: bad += 1; print('FAIL', title, '->', got and (got['p']['id'], got['status'], got['firm'], got['schools']))
S = [("Ka'Morreun Pimpton News: Entering transfer portal", '37', 'portal', True), ("Ka'Morreun Pimpton Injury: Set to enter transfer portal", '37', 'portal', True), ("Ka'Morreun Pimpton News: Expected to explore portal", '37', 'portal', False), ("Ka'Morreun Pimpton: Won't enter portal", '37', 'staying', True),
     ("Ka'Morreun Pimpton: Re-signing with TCU", '37', 'staying', True), ("Ka'Morreun Pimpton News: Commits to Oklahoma", '37', 'committed', True), ("Ka'Morreun Pimpton News: Scores twice in loss", None, None, None), ('Josh Jacobs: Returns to practice Friday', None, None, None), ('Somebody Unknown News: Entering transfer portal', None, None, None)]
for title, pid, st, firm in S:
    r = R.short(title); got = r[0] if r else None
    if not ((got is None) if pid is None else bool(got and got['p']['id'] == pid and got['status'] == st and got['firm'] == firm)): bad += 1; print('FAIL', title, '->', got and (got['p']['id'], got['status'], got['firm']))
C += S + K
print(len(C) - bad, 'of', len(C), 'headlines read correctly'); sys.exit(bad > 0)
