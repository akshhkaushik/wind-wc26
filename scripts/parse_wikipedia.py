import json, re, csv
import os

def clean(s):
    s = s.replace('&nbsp;', ' ')
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<ref[^>]*/>', '', s)
    return s.strip()

def teamcode(t):
    m = re.search(r'\{\{#invoke:flag\|[^|]*\|([^}|]+)', t)
    return m.group(1).strip() if m else clean(t)

def goals_minutes(g):
    out = []
    for line in g.split('\n'):
        line = line.strip().lstrip('*').strip()
        if not line: continue
        # drop wiki links (player names) and goal templates, keep minute tokens
        line = re.sub(r"\{\{goal\|([^}]+)\}\}", lambda mm: ' '.join(re.findall(r"\d+(?:\+\d+)?", mm.group(1))), line)
        line = re.sub(r"\[\[[^\]]*\]\]", '', line)
        line = re.sub(r"\{\{[^}]*\}\}", '', line)
        out.extend(re.findall(r"\d+(?:\+\d+)?", line))
    return out

def first_half(mins):
    n = 0
    for m in mins:
        base = int(m.split('+')[0])
        if base <= 45: n += 1
    return n

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [os.path.join(ROOT,'raw','wikitext',f'group_{c}.json') for c in 'ABCDEFGHIJKL'] + [os.path.join(ROOT,'raw','wikitext',n) for n in ('knockout.json','r32.json','final.json')]
rows, seen = [], set()
for fn in FILES:
    wt = json.load(open(fn))['parse']['wikitext']['*']
    for m in re.finditer(r'\{\{#invoke:[Ff]ootball box\|main(.*?)\n\}\}', wt, re.S):
        block = m.group(1)
        fields = {}
        cur = None
        for line in block.split('\n'):
            fm = re.match(r'^\s*\|\s*([\w ]+?)\s*=\s*(.*)$', line)
            if fm:
                cur = fm.group(1).strip()
                fields[cur] = fm.group(2)
            elif cur is not None:
                fields[cur] += '\n' + line
        def field(name):
            return clean(fields.get(name, ''))
        date_m = re.search(r'\{\{Start date\|(\d+)\|(\d+)\|(\d+)', block)
        date = f"{date_m.group(1)}-{int(date_m.group(2)):02d}-{int(date_m.group(3)):02d}" if date_m else ''
        time_raw = field('time')
        tm = re.search(r'(\d+):(\d+)\s*([ap])\.m\.', time_raw)
        off = re.search(r'UTC(\+|\u2212|-)(\d+)', time_raw)
        hh = int(tm.group(1)) if tm else None
        if tm and tm.group(3)=='p' and hh!=12: hh+=12
        if tm and tm.group(3)=='a' and hh==12: hh=0
        kickoff = f"{hh:02d}:{tm.group(2)}" if tm else ''
        sign = -1 if (off and off.group(1) in ('\u2212','-')) else 1
        utc_off = sign*int(off.group(2)) if off else None
        score_raw = field('score')
        stage = 'knockout' if ('knockout' in score_raw or 'round of 32' in score_raw) else 'group'
        sm = re.findall(r'(\d+)\s*[\u2013-]\s*(\d+)', score_raw)
        s1, s2 = (sm[-1] if sm else ('',''))
        stad = field('stadium')
        stm = re.search(r'\[\[([^\]|]+)(?:\|[^\]]*)?\]\]\s*,\s*\[\[([^\]|]+)', stad)
        g1 = goals_minutes(field('goals1')); g2 = goals_minutes(field('goals2'))
        pen_m = re.search(r'penaltyscore\s*=\s*(\d+)\D+(\d+)', block)
        url_m = re.search(r'https://www\.fifa\.com/en/match-centre/match/[^\s\]"]+', block)
        fifa_url = url_m.group(0) if url_m else ''
        key = (date, teamcode(field('team1')), teamcode(field('team2')))
        if key in seen: continue
        seen.add(key)
        rows.append(dict(stage=stage, date=date, kickoff_local=kickoff, utc_offset=utc_off,
                         team1=key[1], team2=key[2], score1=s1, score2=s2,
                         aet=int('aet=yes' in block), penalties=(pen_m.group(1)+'-'+pen_m.group(2)) if pen_m else '',
                         stadium=stm.group(1) if stm else stad, city=stm.group(2) if stm else '', fifa_url=fifa_url,
                         goals1_minutes=';'.join(g1), goals2_minutes=';'.join(g2),
                         fh_goals1=first_half(g1), fh_goals2=first_half(g2)))

rows.sort(key=lambda r: (r['date'], r['kickoff_local']))
import collections
print('total:', len(rows), collections.Counter(r['stage'] for r in rows))
bad = [r for r in rows if not r['score1'] or not r['date'] or not r['kickoff_local']]
print('bad rows:', len(bad), bad[:2])
with open(os.path.join(ROOT,'data','matches.csv'),'w',newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
# sanity: goals vs score
mism = [r for r in rows if r['score1'] and (r['score1']+r['score2']) != str(len(r['goals1_minutes'].split(';')) if r['goals1_minutes'] else 0)+'x' ]
for r in rows[:3]: print(r)
gcheck = [(r['team1'],r['score1'],len(r['goals1_minutes'].split(';')) if r['goals1_minutes'] else 0) for r in rows]
gerr = [g for g in gcheck if int(g[1])!=g[2]]
print('goalcount mismatches team1:', len(gerr), gerr[:5])
