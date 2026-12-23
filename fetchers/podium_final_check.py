#!/usr/bin/env python3
"""柔術などの入賞の1位・2位が、試合の表の決勝の勝ち負けと逆になっている組を拾い出す（作業5 2026-12-24）。

ビルドのあと（_site/ ができてから）動かす:
    python3 fetchers/podium_final_check.py
出力: data/team/work/podium_final_mismatch.tsv

やり方: 同じ大会（ビルドでまとまった大会の番号）の入賞（_site/pd/<大会>.json）で、
同じ区分の1位と2位の選手番号を取り、その大会の試合（_site/data/b/<年>.json）に
同じ2人の試合があるかを見る。2人の試合がその大会に1つだけ、または全部が同じ勝者で、
その勝者が2位の人なら「逆」として出す。2人の試合の勝者が試合ごとに違う
ときは、2人の最後の試合（試合の番号が大きいほう＝決勝）の勝者で見る。最後の試合を
2位の人が勝っていて、前の試合を1位の人が勝っているものは kind=mixed。
選手番号が無い入賞（名前だけ）はくらべない。
"""
import collections
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, '_site')
OUT = os.path.join(ROOT, 'data', 'team', 'work', 'podium_final_mismatch.tsv')


def norm(s):
    s = re.sub(r'[（(][^）)]*kg[^）)]*[）)]', '', str(s or ''))   # 「ミドル級（-82.3kg）」の重さは区分の名前に入っていないことがある
    return re.sub(r'[\s　()（）・]', '', s).lower()


def load():
    ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
    bouts = {}
    for p in glob.glob(os.path.join(SITE, 'data', 'b', '*.json')):
        bouts.update(json.load(open(p, encoding='utf-8')))
    return ev, bouts


def check(ev, bouts):
    out = []
    for p in sorted(glob.glob(os.path.join(SITE, 'pd', '*.json'))):
        eid = os.path.basename(p)[:-5]
        rows = bouts.get(eid)
        if not rows:
            continue
        pod = json.load(open(p, encoding='utf-8'))
        bydiv = collections.defaultdict(dict)
        for r in pod:
            if len(r) > 5 and r[5] and str(r[1]) in ('1', '2'):
                bydiv[r[0]].setdefault(str(r[1]), []).append(r)
        divs = {norm(k) for k in bydiv} | {norm(r[0]) for r in pod}
        pair = collections.defaultdict(list)
        for i, b in enumerate(rows):
            if b[1] and b[3] and b[1] != b[3]:
                pair[frozenset((b[1], b[3]))].append((i, b))
        for div, d in bydiv.items():
            if len(d.get('1', [])) != 1 or len(d.get('2', [])) != 1:
                continue   # 1位・2位が1人ずつでない区分（同時優勝など）はくらべない
            a, b2 = d['1'][0], d['2'][0]
            bs = pair.get(frozenset((a[5], b2[5])))
            if not bs:
                continue
            # 試合の区分（weight の欄）がこの区分と同じものだけ。区分の書いていない試合は、
            # 2人が1位・2位で並ぶ区分がほかに無いときだけ使う（階級別と無差別の両方で決勝、を分けるため）
            same = [x for x in bs if norm(x[1][9]) == norm(div)]
            if not same:
                other = [x for x in bs if norm(x[1][9]) in divs]
                if other or sum(1 for dd in bydiv.values() if len(dd.get('1', [])) == 1 and len(dd.get('2', [])) == 1
                                and {dd['1'][0][5], dd['2'][0][5]} == {a[5], b2[5]}) > 1:
                    continue
                same = bs
            bs = same
            win = collections.Counter()
            for _, b in bs:
                if b[5] in (1, 2):
                    win[b[1] if b[5] == 1 else b[3]] += 1
            dec = [b for _, b in bs if b[5] in (1, 2)]
            if not dec or (dec[-1][1] if dec[-1][5] == 1 else dec[-1][3]) == a[5]:
                continue   # 2人の最後の試合（決勝）を1位の人が勝っている（3人の区分で1回戦は負けて決勝で勝った、など）
            kind = 'reverse' if not win[a[5]] else 'mixed'
            e = ev.get(eid) or [eid, '', '', '']
            for i, b in bs:
                out.append([kind, eid, e[1], e[2], e[3], div, a[2], a[5], b2[2], b2[5], str(b[0]),
                            b[2] if b[5] == 1 else b[4] if b[5] == 2 else '', b[6] or '', b[9] or '', b[15] if len(b) > 15 else ''])
    return out


def main():
    ev, bouts = load()
    out = check(ev, bouts)
    out.sort(key=lambda r: (r[0] != 'reverse', r[3], r[2], r[1], r[5]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as fp:
        fp.write('kind\tevent_id\tdate\tpromotion\tevent\tdivision\tplace1\tplace1_id\tplace2\tplace2_id\tmatch_no\tbout_winner\tmethod\tweight\tround\n')
        for r in out:
            fp.write('\t'.join(re.sub(r'[\t\n]', ' ', str(x)) for x in r) + '\n')
    c = collections.Counter((r[0], r[3]) for r in out)
    print(f'{len(out)} 行 → {OUT}')
    for k, n in sorted(c.items(), key=lambda x: -x[1]):
        print(k, n)


if __name__ == '__main__':
    main()
