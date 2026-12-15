"""1つの選手ページに、年齢の合わない試合が混ざっていないかを探す（手で動かす。作業A 122回目）。

区分の書き方（キッズ・ジュニア・小学・高校・アダルト・マスター1〜7 など）と試合の年から「生まれた年の幅」を出し、重ならない試合が1つのページにあれば、
同じ名前の別の人（親子・別の世代の人）。data/split_person.tsv に「名前・所属・理由」を1行足すと分かれる（所属が同じ親子は「所属@キッズ|ジュニア|…」）。
注意：プロの大会に出たキッズの試合は区分が空のことがあり、「一般の試合」と見まちがえる（差が10年より小さく、所属が同じものは、たいてい同じ人）。
後ろの方に「体重」と付けて出る行は、子どもの体重（36kg 以下）で出たすぐあと（または前）に、別の所属で 55kg 以上で出ている人。
使い方: python3 build.py のあと python3 fetchers/age_check.py [差の年数（既定 3）]
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def age(w):
    if re.search(r'マスター\s*([1-7])|シニア\s*([1-9])', w):
        m =re.search(r'マスター\s*([1-7])',w)
        if m and '帯' in w: return (29+5*(int(m[1])-1),99)
        m=re.search(r'シニア\s*([1-9])',w)
        if m and '帯' in w: return (35+5*(int(m[1])-1),99)
    if re.search(r'小学(?:生)?\s*([1-6])',w): n=int(re.search(r'小学(?:生)?\s*([1-6])',w)[1]); return (5+n,7+n)
    if '小学' in w: return (6,13)
    if '中学' in w or 'ハイスクール' in w: return (12,16)
    if re.search(r'高校|甲子園',w): return (15,19)
    if re.search(r'ピーウィー|マイティ|プレティーン|幼児|キッズ[1-6]?[^・]*帯|キッズ修斗|キッズ',w): return (3,16)
    if re.search(r'ジュニア[1-3](?!\d)[^・]*帯',w): return (9,14)
    if re.search(r'ティーン[1-3]?[^・]*帯|ジュニアティーン',w): return (11,17)
    if 'ジュブナイル' in w: return (15,18)
    if re.search(r'アダルト',w): return (17,99)
    return None


def find(events, bouts, gap=3):
    """[(差, 選手番号, 若い方の試合, 年上の方の試合, 試合数)]。試合＝(日付, 大会, 名前, 所属, 区分)"""
    d = collections.defaultdict(list)
    for k, bs in bouts.items():
        e = events.get(k)
        if not e or not re.match(r'\d{4}', e[1]):
            continue
        y = int(e[1][:4])
        for b in bs:
            w = b[9] or ''
            a = age(w)
            if a is None:
                if b[11] in ('', 'キック') and not re.search(r'アマ|Jr|ジュニア|キッズ|U-?1|kg以下|KID', w + e[3], re.I):
                    a = (14, 99)
                else:
                    continue
            for i, n, g in ((1, 2, 16), (3, 4, 17)):
                if b[i]:
                    d[b[i]].append((y - a[1], y - a[0], (e[1], e[3], b[n], b[g] if len(b) > g else '', w)))
    out = []
    for i, l in d.items():
        lo, hi = max(l, key=lambda x: x[0]), min(l, key=lambda x: x[1])
        if lo[0] - hi[1] >= gap:
            out.append((lo[0] - hi[1], i, lo[2], hi[2], len(l)))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def weights(events, bouts):
    """[(選手番号, 子どもの体重の試合, 大人の体重の試合)]。1年に 15kg より速く増えていて、所属が違うもの"""
    d = collections.defaultdict(list)
    for k, bs in bouts.items():
        e = events.get(k)
        if not e or len(e[1]) != 10:
            continue
        for b in bs:
            w = b[9] or ''
            m = re.search(r'(?<![+\d.])(\d{2,3}(?:\.\d+)?)\s*kg', w)
            if not m or re.search(r'以上|超|\+|無差別|オープン|チーム|対抗|総体重|合計', w):
                continue
            for i, n, g in ((1, 2, 16), (3, 4, 17)):
                if b[i] and len(b) > g and b[g]:
                    d[b[i]].append((e[1], float(m[1]), e[3], b[n], b[g]))
    out = []
    for i, l in d.items():
        kid, ad = [x for x in l if 15 <= x[1] <= 36], [x for x in l if x[1] >= 55]
        if not kid or not ad or {x[4] for x in kid} & {x[4] for x in ad}:
            continue
        mon = lambda x: int(x[0][:4]) * 12 + int(x[0][5:7])
        a, c = min(((a, c) for a in kid for c in ad), key=lambda p: mon(p[1]) - mon(p[0]) - (p[1][1] - p[0][1]) / 1.25)
        if mon(c) - mon(a) <= (c[1] - a[1]) / 1.25:
            out.append((i, a, c))
    return sorted(out, key=lambda x: x[0])


if __name__ == '__main__':
    ev = json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))
    bo = json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    r = find({e[0]: e for e in ev}, bo, int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    for x in r:
        print('\t'.join([str(x[0]), x[1], ' / '.join(x[2]), ' / '.join(x[3]), str(x[4])]))
    q = weights({e[0]: e for e in ev}, bo)
    for i, a, c in q:
        print('\t'.join(['体重', i, ' / '.join(map(str, a)), ' / '.join(map(str, c))]))
    print(len(r), '人（年齢）', len(q), '人（体重）', file=sys.stderr)
