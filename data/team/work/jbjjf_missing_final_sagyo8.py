#!/usr/bin/env python3
"""JBJJF（2021年9月から）で、入賞の1位・2位の2人の試合がその大会に無い区分を書き出す（作業8 2027-01-02）。
ビルドのあと: python3 data/team/work/jbjjf_missing_final_sagyo8.py
出力: data/team/work/jbjjf_missing_final_sagyo8.tsv（大会・区分・1位・2位・同じ所属か・区分の試合数・大会の出典）
"""
import collections, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, 'fetchers'))
from podium_final_check import load, norm, SITE  # noqa

ev, bouts = load()
out = []
for p in sorted(glob.glob(os.path.join(SITE, 'pd', '*.json'))):
    eid = os.path.basename(p)[:-5]
    e = ev.get(eid)
    if not e or e[2] != 'jbjjf':
        continue
    if str(e[1]) < '2021-09':
        continue
    pod = json.load(open(p, encoding='utf-8'))
    rows = bouts.get(eid) or []
    pairs = {frozenset((b[1], b[3])) for b in rows if b[1] and b[3]}
    ndiv = collections.Counter(norm(b[9]) for b in rows)
    bydiv = collections.defaultdict(dict)
    for r in pod:
        if str(r[1]) in ('1', '2'):
            bydiv[r[0]].setdefault(str(r[1]), []).append(r)
    for div, d in bydiv.items():
        if len(d.get('1', [])) != 1 or len(d.get('2', [])) != 1:
            continue
        a, b = d['1'][0], d['2'][0]
        if len(a) > 5 and len(b) > 5 and a[5] and b[5] and frozenset((a[5], b[5])) in pairs:
            continue
        ga = a[3] if len(a) > 3 else ''
        gb = b[3] if len(b) > 3 else ''
        out.append([eid, e[1], e[3], div, a[2], ga, b[2], gb, '同じ' if ga and ga == gb else '', str(ndiv.get(norm(div), 0))])
op = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jbjjf_missing_final_sagyo8.tsv')
with open(op, 'w', encoding='utf-8') as f:
    f.write('event_id\tdate\tevent\tdivision\tplace1\tgym1\tplace2\tgym2\tsame_gym\tbouts_in_div\n')
    for r in out:
        f.write('\t'.join(str(x).replace('\t', ' ') for x in r) + '\n')
print(len(out), op)
print(collections.Counter(r[0] + ' ' + r[2] for r in out).most_common(40))
print('same gym', sum(1 for r in out if r[8]))
