#!/usr/bin/env python3
"""ボクシングの「その日の全部の試合」の表から、空の会場を入れる（作業7 2026-12-21）。

data/boxing/cards.tsv … 2001〜2006年のプロボクシングの興行の全試合（date, venue, fighter1, fighter2, gym1, gym2, winner, method, round, time, weight, label, url）。
  出典：boxnews.net の月ごとの試合結果（2001〜2004年の18か月）、ameblo.jp/boxmens1 の月ごとの試合結果（2004年5月〜2006年12月）、
  ameblo.jp/arurodgers（2002年4月〜12月・2003年8〜9月）、千里馬神戸ジムの公式の試合結果（2003〜2006年）。
data/boxing_shinjinou/jbc_cards.tsv … JBC の公式の試合報告書の全興行（2006年7月〜。作業2）。
fill(out) は boxing_japan.py（日本王座・OPBF）と boxing_shinjinou_tk.py（新人王戦）の最後から呼ばれる。
同じ日に両方の選手（外国人の書き方が違うときは片方の選手）の試合が1つの会場にだけあるとき、空の会場に入れる。勝敗などは変えない。
"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_shinjinou_jbc as JB

ROOT = JB.ROOT


def index():
    both, one = {}, {}
    def put(d, a, b, v):
        a, b = JB.nk(a), JB.nk(b)
        if v and a and b:
            both.setdefault((d, frozenset((a, b))), set()).add(v)
            for x in (a, b):
                one.setdefault((d, x), set()).add(v)
    for c in JB.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'cards.tsv')):
        put(c['date'], c['fighter1'], c['fighter2'], c['venue'])
    for c in JB.read_tsv(os.path.join(JB.D, 'jbc_cards.tsv')):
        for p in c['fighters'].split('、'):
            if p.count('×') == 1:
                put(c['date'], *p.split('×'), JB.ven_of(c['venue']))
    return both, one


def fill(out, single=True):
    both, one = index()
    n = [0, 0]
    for o in out:
        if o['venue']:
            continue
        a, b = JB.nk(o['fighter1']), JB.nk(o['fighter2'])
        v = both.get((o['date'], frozenset((a, b))), set())
        k = 0
        if not v and single:
            v, k = one.get((o['date'], a), set()) | one.get((o['date'], b), set()), 1
        if len(v) == 1:
            o['venue'] = next(iter(v))
            n[k] += 1
    print('その日の全試合の表（cards.tsv・jbc_cards.tsv）から会場を入れた 両方の名前', n[0], '片方の名前', n[1])
    return out
