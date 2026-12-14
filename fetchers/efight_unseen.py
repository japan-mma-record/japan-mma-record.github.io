"""eFight の「試合結果」の記事の一覧から、このサイトの出典に使っていない記事を【タグ】ごとに数える（調べもの用。108回目）。

使い方:
  1. probe の枝（probe-web3 など）の probe/urls.txt に次の86行を書いて、ページを取る（カテゴリ4＝試合結果。2026年12月で約8,600本）
       https://efight.jp/wp-json/wp/v2/posts?categories=4&per_page=100&page=N&_fields=date,link,title   （N=1〜86）
  2. 取れた JSON（probe/out/1.html …）を1つのフォルダに置き、python3 build.py のあとで
       python3 fetchers/efight_unseen.py フォルダ [タグ ...]
     タグを書かなければタグごとの数、書けばそのタグの記事と、記事の日付から7日前までのこのサイトの大会を出す。
  記事のタグの住所（https://efight.jp/t/…）は記事のページの中のリンクで分かる。毎週の取り込みに足すときは fetchers/efight_kick.py の TAGS と
  build.py の「for SRCDIR…」の一覧に足し、新しい大会が入ったら fetchers/test_all.py の「二重かもしれない」と、同じ大会の中の名前の似た試合を見る。
"""
import collections
import csv
import datetime
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    folder, tags = sys.argv[1], sys.argv[2:]
    posts = []
    for f in glob.glob(os.path.join(folder, '*')):
        try:
            posts += json.load(open(f, encoding='utf-8'))
        except Exception:
            pass
    ev = json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))
    used = {u.rstrip('/') for e in ev for u in e[5]}
    for f in glob.glob(os.path.join(ROOT, 'data', '*', 'events.tsv')):
        for r in csv.DictReader(open(f, encoding='utf-8'), delimiter='\t'):
            for u in (r.get('url') or r.get('sources') or '').split():
                used.add(u.rstrip('/'))
    byday = collections.defaultdict(list)
    for e in ev:
        byday[e[1]].append(e)
    cnt = collections.Counter()
    for p in sorted(posts, key=lambda p: p['date']):
        link = p['link'].rstrip('/')
        if link in used:
            continue
        t = html.unescape(p['title']['rendered'])
        m = re.match(r'^【([^】]+)】', t)
        tag = m[1] if m else ''
        cnt[tag] += 1
        if tags and tag in tags:
            d = datetime.date.fromisoformat(p['date'][:10])
            near = [f'{x[1][5:]}:{x[3][:14]}({x[2]})' for k in range(8) for x in byday[(d - datetime.timedelta(days=k)).isoformat()]]
            print(p['date'][:10], t[:60], link, '||', ' / '.join(near[:6]))
    if not tags:
        for k, v in cnt.most_common():
            print(v, k or '（タグ無し）')


if __name__ == '__main__':
    main()
