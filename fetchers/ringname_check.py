"""短いリングネーム（「大輝」「KAZUYA」など）の選手ページに、同じ名前の別の人が混ざっていそうなものを出す（調べもの用。自動では直さない。作業B 12回目・2026-12-15）。

選手番号（f…）の無い試合は名前だけで同じページにまとまるので、短いリングネームでは別の人の戦績が混ざりやすい
（シュートボクシングの海人のページに E.S.G の海人、K-1 の武蔵のページにデビルジムの武蔵、など）。

使い方（python3 build.py のあと）: python3 fetchers/ringname_check.py > /tmp/x.txt
出すもの：
  はさまれ … 別の所属の試合が、主な所属の試合と試合のあいだ（前後2年以内）にはさまれている（移籍ではない）
  間       … 試合の間が7年以上あいて、所属も違う
  種目     … f… のページで、総合の試合の所属と、キックの試合の所属がまったく違う
直し方：data/split_person.tsv に「名前・所属・理由」。理由に「リングネームの別の人」と書くと、ほかの所属の試合は今までどおり自動でつながる。
  所属は「WSR荒川|フェアテックス」のように | で区切ると、同じ1人の所属の書き方違い・移籍先としてまとめる。
  同じジムの書き方違い（REALDEAL とリアルディール、OGUNI と小国 など）・出向（「team VASILEUS」など）・長く続いている選手の移籍は分けない。
"""
import collections, datetime, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from gymperson import gymlike, longname   # noqa: E402

os.chdir(ROOT)
gk = lambda g: re.sub(r"(総合格闘技|ジム|道場|gym|総本部|本部|支部|kickboxing|キックボクシング|team|チーム|クラブ|club|njkf|[\s・/\-'’.])", '', unicodedata.normalize('NFKC', g or '').lower())
day = lambda x: datetime.date.fromisoformat(x[0]).toordinal()


def main():
    E = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
    B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    P = collections.defaultdict(list)
    for k, bl in B.items():
        for b in bl:
            for a, o, g in ((1, 3, 16), (3, 1, 17)):
                P[b[a]].append((E[k][1], b[a + 1], gk(b[g]), b[g] or '', E[k][2], b[o + 1], 'K' if re.search('キック|立ち技', b[11] or '') else 'M'))
    n = 0
    for i, L in sorted(P.items(), key=lambda t: -len(t[1])):
        nm = collections.Counter(x[1] for x in L).most_common(1)[0][0]
        if not i or len(L) < 2 or longname(nm) or '＆' in nm or re.search(r'[A-Za-z]{3,} [A-Za-z]{2,}', nm) or len(re.findall('[ァ-ヶ]', nm)) >= 5:
            continue
        L.sort()
        cl = []
        for x in L:
            if not x[2]:
                continue
            c = next((c for c in cl if any(gymlike(x[2], y[2]) for y in c)), None)
            c.append(x) if c else cl.append([x])
        if len(cl) < 2:
            continue
        why = []
        for c in cl:
            for m in cl:
                if m is c or len(m) < len(c):
                    continue
                ds = [day(x) for x in m]
                if any([d for d in ds if day(x) - 730 <= d <= day(x)] and [d for d in ds if day(x) <= d <= day(x) + 730] for x in c):
                    why.append(f'はさまれ：{c[0][3]}')
                    break
        for x, y in zip(L, L[1:]):
            if day(y) - day(x) >= 7 * 365 and x[2] and y[2] and not gymlike(x[2], y[2]):
                why.append(f'間：{x[3]}→{y[3]}')
        M = {x[2] for x in L if x[6] == 'M' and x[2]}
        K = {x[2]: x[3] for x in L if x[6] == 'K' and x[2]}
        if i[0] == 'f' and M and K and not any(gymlike(a, b) for a in M for b in K):
            why.append('種目：' + '・'.join(list(K.values())[:3]))
        if why:
            n += 1
            print(f'{i} {nm} {len(L)}試合 ' + ' / '.join(why))
            for c in cl:
                print(f"     {len(c)} {c[0][0][:7]}〜{c[-1][0][:7]} {''.join(sorted({x[6] for x in c}))} {'|'.join(list(dict.fromkeys(x[3] for x in c))[:3])[:60]} {c[0][4]} vs {c[0][5]}")
    print(f'{n}ページ')


if __name__ == '__main__':
    main()
