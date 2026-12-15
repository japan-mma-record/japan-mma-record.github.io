"""同じ試合が、別の日・別の番号の大会に二重に入っていないかを探す（手で動かす。作業A 122回目）。

同じ2人・同じ勝者（と決まり手・区分）の試合がいくつも重なる2つの大会を出す。これまでに見つかったもの：
  ・1つの記事に2日分の結果がある大会（JBJJF の2日に分かれた大会）で、両方の日に同じ試合が入っていた
  ・記事の日付の書き間違い（マーシャルワールド杯2023）・出典のページの入れ違い（沖縄アマキック第50回と第53回の PDF）
  ・決勝だけ別の日の大会で行われたトーナメント（K-1カレッジ2016・2018）
  ・同じ日・同じ名前の大会が2つに分かれていたもの
年に何度も当たるキッズ・柔術の選手どうしの本当の再戦も出るので、必ず出典を見てから直す（道着とノーギの同じ日の大会は出さない）。
使い方: python3 build.py のあと python3 fetchers/cross_event_dup.py
"""
import collections
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOGI = re.compile(r'no-?gi|n0-gi|ノーギ', re.I)


def pairs(events, bouts, days=400):
    """[(重なる試合数, 小さい方の大会に占める割合, 日数の差, 大会1, 大会2)]"""
    d = collections.defaultdict(list)
    for k, bs in bouts.items():
        e = events.get(k)
        if not e or len(e[1]) != 10:
            continue
        for b in bs:
            a, w = (b[1], b[3]), b[5]
            if not a[0] or not a[1]:
                continue
            if a[0] > a[1]:
                a, w = a[::-1], {1: 2, 2: 1}.get(w, w)
            cat = re.sub(r'[（(].*?[）)]|\s|級|契約', '', b[9] or '')
            d[a + (w, re.sub(r'（.*?）', '', b[6] or ''), cat)].append(k)
    n = collections.Counter()
    for ks in d.values():
        ks = sorted(set(ks), key=lambda k: (events[k][1], k))
        for i, x in enumerate(ks):
            for y in ks[i + 1:]:
                n[(x, y)] += 1
    out = []
    for (x, y), c in n.items():
        ex, ey = events[x], events[y]
        dd = (datetime.date.fromisoformat(ey[1]) - datetime.date.fromisoformat(ex[1])).days
        r = c / min(len(bouts[x]), len(bouts[y]))
        if dd > days or bool(NOGI.search(ex[3])) != bool(NOGI.search(ey[3])):
            continue
        if c >= 10 and r >= 0.12 or c >= 3 and r >= 0.4 or dd == 0:
            out.append((c, round(r, 2), dd, x, y))
    return sorted(out, key=lambda t: (-t[1], -t[0]))


if __name__ == '__main__':
    ev = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    bo = json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    for c, r, dd, x, y in pairs(ev, bo):
        print('\t'.join(map(str, (c, r, dd, x, ev[x][1], ev[x][3][:40], len(bo[x]), y, ev[y][1], ev[y][3][:40], len(bo[y])))))
