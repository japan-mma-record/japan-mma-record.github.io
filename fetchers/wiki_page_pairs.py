"""Wikipedia（日本語版・英語版）と格闘技の記録の wiki の戦績表で、1人の記事の試合が、このサイトの2つ以上の選手ページに分かれているものを出す（作業4 2026-12-25。調べもの用。自動では直さない。build のあとに実行）。

  python3 fetchers/wiki_page_pairs.py > 候補.tsv
出力：記事名・まとめ先の候補（いちばん多いページ）・分かれたページ・そのページの名前・当たった試合（大会 試合番号 日付 相手）。
同じ日に同じ相手と当たった別の人（トーナメントの兄弟など）・同じ大会に両方のページがいる組は出さない。出た組は目で見て、data/bout_ids.tsv に試合ごとに書く（page_merge_rows.py）。
"""
import csv, json, re, collections, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
csv.field_size_limit(10**9)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
EV = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}

TR = str.maketrans({'髙': '高', '﨑': '崎', '邊': '辺', '邉': '辺', '澤': '沢', '齋': '斎', '齊': '斉', '濱': '浜', '櫻': '桜', 'ヴ': 'ブ', '･': '', '・': '', '＝': '', '=': '', '　': '', ' ': '', '.': '', '-': '', '‐': '', '“': '', '”': '', '"': '', "'": ''})
def norm(s):
    s = re.sub(r'[（(].*?[）)]', '', s or '')
    return s.translate(TR).lower().strip()

byday = collections.defaultdict(list)
pagesev = collections.defaultdict(set)
for k, bs in B.items():
    e = EV.get(k)
    if not e:
        continue
    for b in bs:
        for i, n, o, on in ((1, 2, 3, 4), (3, 4, 1, 2)):
            if b[i]:
                byday[e[1]].append((k, b[0], b[i], b[n], b[o], b[on]))
                pagesev[b[i]].add(k)

rows = []  # (article, date, opponent)
for r in csv.reader(open('data/sb_wiki/rows.tsv', encoding='utf-8'), delimiter='\t'):
    if len(r) > 6 and re.match(r'\d{4}-\d\d-\d\d$', r[6]):
        rows.append(('ja:' + re.sub(r'\s*\(.*\)$', '', r[0]), r[6], r[3]))
for r in csv.DictReader(open('data/fandom_wiki/rows.tsv', encoding='utf-8'), delimiter='\t'):
    if re.match(r'\d{4}-\d\d-\d\d$', r.get('date') or ''):
        rows.append(('fd:' + r['page'], r['date'], r['opponent']))
for fn in ('domestic', 'overseas'):
    for r in csv.DictReader(open(f'data/enwiki_kick/{fn}.tsv', encoding='utf-8'), delimiter='\t'):
        if re.match(r'\d{4}-\d\d-\d\d$', r.get('date') or ''):
            a = 'en:' + (r['ja_title'] or r['page'])
            for o in {r['opponent_ja'], r['opponent']}:
                if o:
                    rows.append((a, r['date'], o))

for r in csv.DictReader(open('data/wiki/bouts.tsv', encoding='utf-8'), delimiter='\t'):
    if re.match(r'\d{4}-\d\d-\d\d$', r.get('date') or ''):
        rows.append(('wk:' + r['fighter_id'], r['date'], r['opponent']))

hits = collections.defaultdict(lambda: collections.defaultdict(list))
for a, d, o in rows:
    no = norm(o)
    if len(no) < 2:
        continue
    for (k, bno, pid, nm, opid, onm) in byday.get(d, ()):
        if norm(onm) == no:
            hits[a][pid].append((k, bno, d, onm, nm))

for a, pg in sorted(hits.items()):
    if len(pg) < 2:
        continue
    main = max(pg, key=lambda p: (len(pg[p]), p.startswith('f')))
    for p, l in pg.items():
        if p == main:
            continue
        if pagesev[p] & pagesev[main]:
            # 同じ大会に両方いる：同じ日の別の人の取り違えが多いので印を付ける
            flag = 'SAMEEV'
        else:
            flag = ''
        print(a, main, F.get(main, ['?'])[0], len(pg[main]), p, F.get(p, ['?'])[0], len(l), len(pagesev[p]), flag,
              ' ; '.join(f'{k} {b} {d} vs {o} [{n}]' for k, b, d, o, n in l), sep='\t')
