"""BJJ Metrics の選手ページから読んだ試合（data/bjjmetrics/matches_*.tsv）を、サイトの取り込み用の表（bouts.tsv・gyms.tsv）にする。
ローマ字の名前は、data/en_links.tsv に「同じフルネーム・同じ所属」で日本語名が1つだけ載っていれば、その日本語名にする（会話の Claude 2026-12-23）。"""
import csv, re, glob, collections, os
D = os.path.join(os.path.dirname(__file__), '..', 'data')
mp = {'3108': 'j9b6756b2', '2928': 'j4d28c622', '2927': 'j9bcb78c4'}
slug = {'3108': 'asian-2026', '2928': 'east-japan-international-open-2025', '2927': 'east-japan-international-open-no-gi-2025'}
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
rows = {}
uq = lambda s: re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s or '')   # 「Dragon\\u0027s Den」→「Dragon's Den」（ページの JSON の書き方のまま入っていた。作業4 2026-12-24）
for fn in sorted(glob.glob(os.path.join(D, 'bjjmetrics', 'matches_*.tsv'))):
    for r in csv.DictReader(open(fn, encoding='utf-8'), delimiter='\t'):
        rows.setdefault(r['match_id'], {x: uq(y) if isinstance(y, str) else y for x, y in r.items()})
out, gy, n = [], [], {}
for r in sorted(rows.values(), key=lambda r: int(r['match_id'])):
    tid = r['tournament_id']
    win = {'Win': '1', 'Loss': '2'}.get(r['result'], '')
    if tid not in mp or not win:
        continue
    eid = mp[tid]; n[eid] = n.get(eid, 0) + 1; no = str(900000 + n[eid])
    p = [x.strip() for x in r['division'].split('/')]
    w = ' / '.join([p[2], p[1], p[0], p[3]]) if len(p) == 4 else r['division']
    f1, f2 = name(r['fighter'], r['fighter_team']), name(r['opponent'], r['opponent_team'])
    out.append({'event_id': eid, 'match_no': no, 'fighter1_id': '', 'fighter1': f1, 'fighter2_id': '', 'fighter2': f2, 'winner': win,
                'method': '', 'round': '', 'time': '', 'weight': w, 'note': '', 'rule': '柔術',
                'source': f'https://bjjmetrics.com/tournament/{slug[tid]} （BJJ Metrics の選手ページの記録。試合ID {r["match_id"]}）'})
    for nm, g in ((f1, r['fighter_team']), (f2, r['opponent_team'])):
        if g:
            gy.append({'event_id': eid, 'match_no': no, 'name': nm, 'gym': g, 'source': f'https://bjjmetrics.com/tournament/{slug[tid]}'})
F = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note', 'rule', 'source']
with open(os.path.join(D, 'bjjmetrics', 'bouts.tsv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, F, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(out)
with open(os.path.join(D, 'bjjmetrics', 'gyms.tsv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, ['event_id', 'match_no', 'name', 'gym', 'source'], delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(gy)
print(n, len(out))
