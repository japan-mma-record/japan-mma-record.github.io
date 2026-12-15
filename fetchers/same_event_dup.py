"""同じ大会の中で、同じ試合が名前の書き方違い（「MIREY」と「ミレー」、「風来坊」と「FURAIBOU」、1字違い、リングネームと本名）で二重に入っていないかを見る（調べもの用。作業A 122回目）。

使い方：python3 build.py のあと python3 fetchers/same_event_dup.py
片方の選手が同じで、勝ち負け・R・時間・決まり手の種類が食い違わない2試合のうち、相手の名前が似ている（1字違いなど）か、片方だけがローマ字のものを出す。
トーナメント（1日に2試合以上）・きょうだいの選手の本当の2試合もたくさん出るので、出典を見てから data/exclude.tsv で外すこと。
data/exclude.tsv は aliases.tsv で名前をそろえたあとの名前で書く。2試合とも同じ名前になるときは5列目（keep_first）に 1。
"""
import collections, difflib, json, re

BJJ = {'jbjjf', 'asjjf', 'sjjjf', 'ibjjf', 'sjjif'}


def nz(s):
    return re.sub(r'[\s・“”"]', '', s or '').lower()


def latin(s):
    return not re.search('[ぁ-んァ-ヶ一-龥]', s or '')


def kind(m):
    m = re.sub('^(再?延長|本戦)', '', m or '')
    return {'TK': 'KO'}.get(m[:2], m[:2])


def dups(b):
    """試合一覧（bouts.json の形）から二重らしい組を出す"""
    c = collections.defaultdict(list)
    for x in b:
        for i in (1, 3):
            if x[i]:
                c[x[i]].append((x, i))
    out, seen = [], set()
    for l in c.values():
        for q in range(len(l)):
            for (y, j) in l[q + 1:]:
                x, i = l[q]
                o1, o2 = x[4 if i == 1 else 2], y[4 if j == 1 else 2]
                res = lambda z, n: z[5] if z[5] in ('d', 'nc', '') else (z[5] == 1) == (n == 1)
                if x[4 - i] == y[4 - j] or res(x, i) != res(y, j) or x[11] != y[11]:
                    continue
                if any(x[n] and y[n] and str(x[n]) != str(y[n]) for n in (7, 8)) or (x[6] and y[6] and kind(x[6]) != kind(y[6])):
                    continue
                a, d = nz(o1), nz(o2)
                near = difflib.SequenceMatcher(None, a, d).ratio() >= .75 or (len(a) == len(d) >= 3 and sum(u != v for u, v in zip(a, d)) == 1)
                both = all('回戦' in (z[9] or '') or '決勝' in (z[9] or '') for z in (x, y))
                if (near or (latin(o1) != latin(o2) and not both)) and (x[0], y[0], x[2]) not in seen:
                    seen.add((x[0], y[0], x[2]))
                    out.append((x, y))
    return out


if __name__ == '__main__':
    ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
    for k, b in json.load(open('_site/data/bouts.json', encoding='utf-8')).items():
        if ev[k][2] not in BJJ:
            for x, y in dups(b):
                print(k, ev[k][1], ev[k][2], *[f'{z[0]} {z[2]} vs {z[4]}［{z[5]} {z[6]} {z[7]}R {z[8]} {z[9][:20]}］' for z in (x, y)], sep='\t')
