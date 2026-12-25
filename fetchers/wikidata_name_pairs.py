"""Wikidata の1つの項目の2つ以上の日本語の名前（ラベル・別名）が、このサイトの別々の選手ページになっている組を出す（作業4 2026-12-26。調べもの用。自動では直さない。build のあとに実行）。

  python3 fetchers/wikidata_name_pairs.py > 候補.tsv

読むもの：data/wikidata_names.tsv（fetchers/wikidata_names_all.py。全部の選手）と data/sns/wikidata_occ.tsv・wikidata_occ_alias.tsv（SNS のある選手だけ）。
出力：qid と「ページ:名前」の並び。名前がサイトに1ページだけのものだけ出す。
同じ名前の別の人（よくある名前・柔術の同じ名前の人）に当たることがあるので、出た組は page_merge_rows.py show で
所属・階級・時期を見て、Wikipedia の記事（wiki_titles.yml で読める）でリングネーム・本名を確かめてから data/bout_ids.tsv に書く。
"""
import csv, json, re, collections, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))


def norm(s):
    return re.sub(r'[\s・･=＝"“”]', '', s or '').replace('髙', '高').replace('﨑', '崎')


byname = collections.defaultdict(list)
for k, v in F.items():
    byname[norm(v[0])].append(k)
names = collections.defaultdict(set)
for fn in ('data/sns/wikidata_occ.tsv', 'data/sns/wikidata_occ_alias.tsv'):
    if os.path.exists(fn):
        for r in csv.DictReader(open(fn, encoding='utf-8'), delimiter='\t'):
            names[r['qid']].add(r['name_ja'])
if os.path.exists('data/wikidata_names.tsv'):
    for r in csv.DictReader(open('data/wikidata_names.tsv', encoding='utf-8'), delimiter='\t'):
        names[r['qid']].add(r['label_ja'])
        names[r['qid']].update(a for a in r['alias_ja'].split('|') if a)
for q, ns in sorted(names.items()):
    pages = {}
    for n in ns:
        ids = byname.get(norm(n), [])
        if len(ids) == 1 and len(norm(n)) >= 2:
            pages[ids[0]] = n
    if len(pages) >= 2:
        print(q, '\t'.join(f'{p}:{n}({F[p][4]})' for p, n in pages.items()), sep='\t')
