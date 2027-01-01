"""bjj.space（JJFJ の smoothcomp の大会の写し）から読んだ JJFJ の大会の試合（data/bjjspace/jjfj_*.tsv）を、取り込み用の表（bouts.tsv・gyms.tsv）にする。
JJFJ の smoothcomp は昔の大会がログインしても見られない（会話の Claude が 2026-12-24 にユーザーの Chrome で読んだ）。
ローマ字の名前は data/en_links.tsv に「同じフルネーム・同じ所属」で日本語名が1つだけ載っていれば、その日本語名にする。サイトに大会が無い分（西日本2019）は入れない。"""
import csv, re, glob, collections, os
D = os.path.join(os.path.dirname(__file__), '..', 'data')
EV = {'rickson-gracie-cup-international-jiu-jitsu-championship-2018': 'j022fec82', 'all-japan-jiu-jitsu-championship-2019': 'j4b84e2fe',
      'all-japan-jiu-jitsu-championship-2018': 'j9d0506e7', 'east-japan-jiu-jitsu-championship-2018': 'je9018038',
      'west-japan-jiu-jitsu-championship-2018': 'j194cf627'}
k = lambda n: ' '.join(sorted(re.findall(r'[a-z]+', (n or '').lower())))
t = lambda n: re.sub(r'[^a-z0-9]', '', (n or '').lower())
ja = collections.defaultdict(set)
for r in csv.DictReader(open(os.path.join(D, 'en_links.tsv'), encoding='utf-8'), delimiter='\t'):
    if r.get('name_ja'):
        for tm in (r.get('team'), r.get('team_ja')):
            if tm:
                ja[(k(r['name_en']), t(tm))].add(r['name_ja'].strip())
def name(n, g):
    s = ja.get((k(n), t(g))) if re.search('[A-Za-z]', n or '') else None
    return next(iter(s)) if s and len(s) == 1 else n
def div(s):
    s = re.sub(r'\s*Bracket\s*$', '', s or '').strip()
    p = [x.strip() for x in re.split(r'\s*/\s*', s)]
    if len(p) != 4:
        return s
    w = p[3]
    m = re.search(r'\(([^)]+)\)', w)
    w = m.group(1) if m else re.sub(r'^[-+]+[\d,\.]+\s*kg\s*', '', w).strip() or w
    return ' / '.join([p[0], p[2], p[1], w])
def meth(s):
    m = re.match(r'(\w+),\s*(\d+)[–-](\d+)', s or '')
    if not m:
        return ''
    a, x, y = m.group(1).lower(), m.group(2), m.group(3)
    if a in ('points', 'advantages') and int(x) < int(y):   # 写しの数字は勝者が先とは限らない（「Points, 0–3」で左の選手の勝ち）。ポイント・アドバンテージの勝ちは勝者の数が多いので、多い方を先に（作業8 2027-01-01）
        x, y = y, x
    return {'points': f'ポイント{x}-{y}', 'submission': '一本', 'decision': 'レフェリー判定', 'dq': '反則', 'advantages': f'アドバンテージ{x}-{y}'}.get(a, '')
def fix_row(r):
    """写しの読み違い（作業8 2026-12-30）：相手の欄に、同じ区分の「X No Show, 0–0 Match 2 A def. B … Match 3 W def. L」が続けて入っている行は、
    最後の「Match N W def. L」の W が勝者の欄と同じ名前のときだけ L を相手にする（違えば None＝入れない）。「Unnamed athlete」（名前の無い選手）との試合も入れない。"""
    if 'Unnamed athlete' in r['fighter1'] + r['fighter2']:
        return None
    wk = 'fighter1' if r['winner'] == '1' else 'fighter2'
    for a in ('fighter1', 'fighter2'):
        if ' def. ' in r[a] or re.search(r'Match \d', r[a]):
            m = re.match(r'\d+ (.+?) def\. (.+?)\s*$', r[a].split('Match ')[-1])
            if a == wk or not m or k(m.group(1)) != k(r[wk]) or not m.group(2).strip():
                return None
            r = dict(r, **{a: m.group(2).strip()})
    return r
rows = []
for fn in sorted(glob.glob(os.path.join(D, 'bjjspace', 'jjfj_*.tsv'))):
    rows += list(csv.DictReader(open(fn, encoding='utf-8'), delimiter='\t'))
out, gy, n = [], [], {}
for r in rows:
    eid = EV.get(r['event'])
    if not eid or r['winner'] not in ('1', '2'):
        continue
    n[eid] = n.get(eid, 0) + 1; no = str(950000 + n[eid])   # 番号は入れない行でも進める（ほかの表の試合の番号を変えないため）
    # 写しの読み違い（作業8 2026-12-30）：相手の欄に、同じ区分の「X No Show, 0–0 Match 2 A def. B … Match 3 W def. L」が続けて入っている行は、
    # 最後の「W def. L」の W が勝者の欄と同じ名前のときだけ L を相手にする（違えばこの行は入れない）。「Unnamed athlete」（名前の無い選手）との試合は入れない。
    r = fix_row(r)
    if r is None:
        continue
    f1, f2 = name(r['fighter1'], r['team1']), name(r['fighter2'], r['team2'])
    out.append({'event_id': eid, 'match_no': no, 'fighter1_id': '', 'fighter1': f1, 'fighter2_id': '', 'fighter2': f2, 'winner': r['winner'],
                'method': meth(r['result']), 'round': '', 'time': '', 'weight': div(r['division']), 'note': '', 'rule': '柔術',
                'source': r['bracket_url'] + ' （bjj.space に残る JJFJ の smoothcomp の対戦表）'})
    for nm, g in ((f1, r['team1']), (f2, r['team2'])):
        if g:
            gy.append({'event_id': eid, 'match_no': no, 'name': nm, 'gym': g, 'source': r['bracket_url']})
F = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule', 'source']
with open(os.path.join(D, 'bjjspace', 'bouts.tsv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, F, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(out)
with open(os.path.join(D, 'bjjspace', 'gyms.tsv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, ['event_id', 'match_no', 'name', 'gym', 'source'], delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(gy)
print(n, len(out), sum(1 for o in out if not re.search('[A-Za-z]', o['fighter1'])))
