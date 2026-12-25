"""日本語版 Wikipedia の1つの記事の2つ以上の名前（記事名・リングネーム・本名・冒頭の太字・転送）が、このサイトの別々の選手ページになっている組を出す（作業4 2026-12-26。調べもの用。自動では直さない。build のあとに実行）。

  python3 fetchers/wiki_ringname_pairs.py 名前.tsv > 候補.tsv
名前.tsv は fetchers/wiki_ringnames.py の出力（.github/workflows/wiki_ringnames.yml のログから取り出す）。
出力：記事・まとめ先の候補（試合のいちばん多いページ）・分かれたページ・その名前・名前の種類・試合の期間。
サイトに同じ名前のページが2つ以上ある名前は使わない（別の人のことが多い）。愛称（nickname）は別の人のことがあるので印を付ける。
出た組は page_merge_rows.py show で所属・階級・時期を見てから data/bout_ids.tsv に書く。
"""
import csv, json, re, collections, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = json.load(open(os.path.join(ROOT, '_site/data/fighters.json'), encoding='utf-8'))
B = json.load(open(os.path.join(ROOT, '_site/data/bouts.json'), encoding='utf-8'))
EV = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site/data/events.json'), encoding='utf-8'))}


def norm(s):
    s = re.sub(r'[\s・･=＝"“”\'’]', '', s or '')
    return s.replace('髙', '高').replace('﨑', '崎').replace('邊', '辺').replace('邉', '辺').lower()


byname = collections.defaultdict(list)
for k, v in F.items():
    byname[norm(v[0])].append(k)
dates = collections.defaultdict(list)
evs = collections.defaultdict(set)
for k, bs in B.items():
    d = EV.get(k, [k, ''])[1]
    for b in bs:
        for i in (1, 3):
            if b[i]:
                dates[b[i]].append(d)
                evs[b[i]].add(k)
NICK = {'nickname', 'ニックネーム', '愛称', '通称'}
arts = collections.defaultdict(list)
for l in open(sys.argv[1], encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) == 3:
        arts[r[0]].append((r[1], r[2]))
for a, ns in sorted(arts.items()):
    pages = {}
    for kind, n in ns:
        nn = norm(n)
        if len(nn) < 2:
            continue
        ids = [p for p in byname.get(nn, []) if F[p][4] > 0]
        if len(ids) == 1:
            p = ids[0]
            if p not in pages or pages[p][1] in NICK:
                pages[p] = (n, kind)
    if len(pages) < 2:
        continue
    strong = {p: v for p, v in pages.items() if v[1] not in NICK}
    if not strong:
        continue
    main = max(strong, key=lambda p: (len(dates[p]), p.startswith('f')))
    for p, (n, kind) in pages.items():
        if p == main:
            continue
        ds = sorted(x for x in dates[p] if x)
        md = sorted(x for x in dates[main] if x)
        flag = 'SAMEEV' if evs[p] & evs[main] else ''
        print(a, main, F[main][0], len(md), f'{md[0] if md else ""}〜{md[-1] if md else ""}', p, F[p][0], kind, len(ds),
              f'{ds[0] if ds else ""}〜{ds[-1] if ds else ""}', flag, sep='\t')
