"""決勝の相手から、分かれたページを探す（作業H・11回目）。

同じ大会の決勝の試合（勝ち＝優勝、負け＝準優勝）と入賞者の一覧を突き合わせ、
片方の選手は一致するのに、もう片方の名前のページが違うものを出す。
例：決勝はカタカナ「セルジオ・ヒオス」、入賞はローマ字「Sergio Rios」。
IBJJF のキッズの頭文字だけの名前（公式がわざと伏せている）は出さない。つながないこと。
出たものを目で見て、同じ人なら data/bjj_same_page.tsv に足す。
使い方：python3 build.py のあと python3 fetchers/bjj_final_pairs.py
"""
import json, os, re, collections
ev = {e[0]: e for e in json.load(open('_site/data/events.json'))}
F = json.load(open('_site/data/fighters.json'))
bo = json.load(open('_site/data/bouts.json'))
BELT = [('白', 'white'), ('青', 'blue'), ('紫', 'purple'), ('茶', 'brown'), ('黒', 'black'), ('灰', 'gr[ae]y'), ('黄', 'yellow'), ('橙|オレンジ', 'orange'), ('緑', 'green')]
def belt(s):
    return {a for a, b in BELT if re.search(a + '|' + b, s, re.I)}
OP = re.compile('オープン|無差別|アブソ|open|absol', re.I)
seen = set()
for fn in sorted(os.listdir('_site/pd')):
    eid = fn[:-5]
    if eid not in bo or eid not in ev: continue
    D = collections.defaultdict(dict)
    for p in json.load(open('_site/pd/' + fn)):
        if p[1] in (1, 2, '1', '2'): D[p[0]].setdefault(int(p[1]), []).append((p[5], p[2] or p[3], p[4]))
    for b in bo[eid]:
        s = ' '.join(x for x in b[6:] if isinstance(x, str))
        if '決勝' not in s or re.search('準決勝|準々決勝|3位決定', s) or b[5] not in (1, 2): continue
        w, l = (1, 3) if b[5] == 1 else (3, 1)
        for d, q in D.items():
            if not belt(d) & belt(b[9] or '') or bool(OP.search(d)) != bool(OP.search(b[9] or '')): continue
            g1, g2 = q.get(1, []), q.get(2, [])
            if len(g1) != 1 or len(g2) != 1: continue
            for me, (mine, his) in ((w, (g1[0], g2[0])), (l, (g2[0], g1[0]))):
                o = l if me == w else w
                if b[o] and b[o] == his[0] and b[me] and mine[0] and b[me] != mine[0]:
                    if re.match(r'[A-Z]\. ', F.get(mine[0], ['?'])[0]): continue
                    k = (b[me], mine[0])
                    if k in seen: continue
                    seen.add(k)
                    t = b[16 if me == 1 else 17] if len(b) > 17 else ''
                    print(ev[eid][1], ev[eid][3], b[9], d, F.get(b[me], ['?'])[0] + '(' + t + ')' + b[me], '×', F.get(mine[0], ['?'])[0] + '(' + (mine[2] or '') + ')' + mine[0], sep='\t')
