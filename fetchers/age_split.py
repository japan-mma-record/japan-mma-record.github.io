"""新しく足したアマチュアの大会（K-1アマチュアなど）の選手が、同じ名前の年の違う別の人のページに入っていないかを調べて、分ける行を作る（手で動かす。作業E 17回目）。

試合の区分（キッズ○年生・ジュニア（中学生）・マスターズ・プロの試合 など）と年から「生まれた年の幅」を出し（fetchers/age_check.py と同じ考え方）、
1つのページの試合を幅が重なるものどうしでまとめる。まとまりが2つ以上あるページで、新しい大会の試合が、前からの試合の多いまとまりと別のまとまりにあれば、
生まれた年が3年以上離れていて同じジムの試合も無いとき、そのまとまりの試合を新しい番号のページに移す行を data/bout_ids.tsv の形で出す。
使い方: python3 build.py のあと python3 fetchers/age_split.py mh6f mh6h …（大会番号の頭。出た行を data/bout_ids.tsv に足して、もう一度ビルドする）
"""
import collections
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import age_check as C   # noqa: E402

D = os.path.join(C.ROOT, '_site', 'data')


def rng(w, name, rule):
    w = re.sub(r'(?:中学|高校)生以下', '', w)
    if '小学' in w:
        w = re.sub('ジュニア', '', w)
    if re.search(r'マスターズ', w) and '帯' not in w:
        return (35, 80)
    q = re.search(r'(\d)\s*[~～〜-]\s*(\d)\s*年', w)
    j = re.search(r'ジュニア|中学', w)
    if q and not j and re.search('キッズ|小学', w):
        return (5 + int(q[1]), 7 + int(q[2]))
    if q and j:
        return (11 + int(q[1]), 13 + int(q[2]))
    a = C.age(w)
    if a:
        return a
    if re.search(r'ジュニア', w) and re.search(r'K-?1アマ', name):
        return (12, 16)
    if re.search('チャレンジ', w) and re.search(r'K-?1アマ', name):
        return (14, 60)
    k = re.search(r'(?<![\d.+])(\d\d)(?:\.\d+)?\s*kg', w)
    if rule in ('', 'キック') and not re.search(r'アマ|Jr|Junior|ジュニア|Youth|キッズ|U-?1|kg以下|KID|クラス', w + name, re.I) and not (k and int(k[1]) < 50):   # 軽い体重は子どもの試合のことがある
        return (14, 60)
    return None


def main(heads):
    E = {e[0]: e for e in json.load(open(os.path.join(D, 'events.json'), encoding='utf-8'))}
    B = json.load(open(os.path.join(D, 'bouts.json'), encoding='utf-8'))
    d = collections.defaultdict(list)
    for k, bs in B.items():
        e = E.get(k)
        if not e or not re.match(r'\d{4}', e[1]):
            continue
        y, new = int(e[1][:4]), k.startswith(tuple(heads))
        for b in bs:
            for i, n in ((1, 2), (3, 4)):
                if b[i]:
                    d[b[i]].append((k, b[0], b[n], new, y, b[9] or '', e[3], b[11] if len(b) > 11 else '', re.sub(r'[\W_]', '', b[16 if i == 1 else 17] or '').lower()[:4] if len(b) > 17 else ''))
    out, npg = [], 0
    for fid, l in d.items():
        if not any(x[3] for x in l):
            continue
        C0 = []   # [lo, hi, 試合]
        for x in sorted(l, key=lambda x: x[4]):
            a = rng(x[5], x[6], x[7])
            lo, hi = (x[4] - a[1], x[4] - a[0]) if a else (None, None)
            if a is None:
                continue
            c = [c for c in C0 if lo <= c[1] + 2 and hi >= c[0] - 2]
            if c:
                c = max(c, key=lambda c: min(hi, c[1]) - max(lo, c[0]))
                c[0], c[1] = max(c[0], lo), min(c[1], hi)
                if c[0] > c[1]:
                    c[0] = c[1] = (c[0] + c[1]) // 2
                c[2].append(x)
            else:
                C0.append([lo, hi, [x]])
        if len(C0) < 2:
            continue
        old = lambda c: (sum(not x[3] for x in c[2]), len(c[2]))
        main_ = max(C0, key=old)
        npg += 1
        for n, c in enumerate(C0):
            if c is main_ or not any(x[3] for x in c[2]):
                continue
            if max(c[0], main_[0]) - min(c[1], main_[1]) < 3:
                continue
            mine = {(x[0], x[1]) for x in c[2]}
            if {x[8] for x in c[2] if x[8]} & {x[8] for x in l if x[8] and (x[0], x[1]) not in mine and x not in c[2]}:   # 同じジムの試合が残る方にもある＝同じ人
                continue
            nid = 'n' + hashlib.md5(('%s|%s|%d' % (c[2][0][2], fid, c[0])).encode()).hexdigest()[:9]
            for x in c[2]:
                out.append('\t'.join([x[0], str(x[1]), x[2], nid, x[2], '年齢（%d〜%d年生まれのはず）が合わないので、同じ名前の別の人（作業E 17回目、age_split.py）' % (c[0], c[1])]))
    print('\n'.join(out))
    print(npg, 'ページ', len(out), '試合', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1:])
