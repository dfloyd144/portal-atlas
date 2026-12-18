"""Head-coaching changes from Wikipedia's season articles (CC BY-SA 4.0): who takes over where, and from which school.
    python pipeline/fetch_coaching.py 2021 ... 2026   -> data/coaching.json  {season: [{school, coach, role, from}]}
A change listed for season Y is in force for the transfer window that follows season Y."""
import json, re, sys, urllib.parse
from pathlib import Path
from espn import get_json
ROOT = Path(__file__).resolve().parent.parent


def plain(s):
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{efn.*?\}\}', '', s, flags=re.S)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s); s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\{\{sortname\|([^|}]*)\|([^|}]*)[^}]*\}\}', r'\1 \2', s)
    return re.sub(r"\{\{[^}]*\}\}|'''?|<[^>]+>", '', s).strip()


def rows(table):
    for chunk in re.split(r'\n\|-[^\n]*', table)[1:]:
        cells = []
        for line in re.split(r'\n\|(?!\})', '\n' + chunk.strip())[1:]:
            for c in re.split(r'\|\|', line):
                c = re.sub(r'^\s*(?:rowspan|colspan|style|align|class|data-sort-value)[^|]*\|(?!\|)', '', c)
                cells.append(plain(c))
        if cells: yield cells


def season(y):
    j = get_json('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'parse', 'page': f'{y}_NCAA_Division_I_FBS_football_season', 'prop': 'wikitext', 'format': 'json', 'formatversion': 2}))
    w = j['parse']['wikitext']; m = re.search(r'\n=+\s*Coaching changes\s*=+', w); w = w[m.end():]
    m = re.search(r'\n=+\s*End of season\s*=+', w); w = w[m.end():]
    w = w[:(re.search(r'\n==?[^=]', w) or re.search(r'$', w)).start()]
    out = []
    for c in rows(w):
        if len(c) < 5: continue
        prev = c[-1]; m = re.match(r'(.*?)\s+((?:interim |associate |assistant |co-|offensive|defensive|head|special|run|pass|quarterbacks|tight|wide|running|line).*)$', prev, re.I)
        out.append({'school': c[0], 'coach': re.sub(r'\s*\(.*?\)', '', c[4]), 'interim': '(interim)' in c[4], 'role': m.group(2) if m else prev, 'from': m.group(1) if m else ''})
    return out


if __name__ == '__main__':
    f = ROOT / 'data' / 'coaching.json'; d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    for y in sys.argv[1:]:
        try:
            s = season(y)
            if s: d[y] = s
            print(y, len(s), 'changes')
        except Exception as e: print(y, 'failed, keeping the last list:', e)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding='utf-8')
