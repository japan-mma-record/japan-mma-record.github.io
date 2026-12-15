#!/usr/bin/env python3
"""公開の直前に、サイト全体（_site）の大きさを確かめ、GitHub Pages で公開できる大きさ（1GB＝1,073,741,824バイト）を超えそうなときだけ減らす（119回目）。
update.yml の「サイトを作る」のあとで動く。ふだん（LIMIT より小さいとき）は何もしない。
超えそうなときは、見る人が困らない順に、入るところまで減らす：
  1. data/bouts.json … data/b/<年>.json と同じ中身を1つにまとめたもの。画面は使っていない（xpost.py は無ければ data/b/ を読む）
  2. 名前だけの選手（番号 n…）の静的ページの <head> の中の、画面に出ない検索エンジン・共有カード向けの書き足し（構造化データと、title・description・
     canonical と同じことをもう一度書いている og:description・og:type・og:url）。ページの見え方は変わらない。共有カードは description を使う（123回目）
  3. それでも超えるとき：名前だけの選手（番号 n…）の静的ページ f/n….html を、小さい（試合の少ない）ものから。
     そのページへのリンクは 404.html がサイト内の選手の画面（index.html#f-番号）に移すので、今までどおり見られる。サイトマップからも外す
使い方: python3 trim_site.py [_site]"""
import glob, os, re, sys

LIMIT = 1_045_000_000


def total(d):
    return sum(os.path.getsize(os.path.join(p, f)) for p, _, fs in os.walk(d) for f in fs)


_LEAN = [re.compile(r'<script type="application/ld\+json">.*?</script>\n?', re.S), re.compile(r'<meta property="og:(?:description|type|url)" content="[^"]*">\n?'), re.compile(r'<link rel="preconnect"[^>]*>\n?')]


def lean(page):
    i = page.find('</head>')
    h = page[:max(i, 0)]
    for r in _LEAN:
        h = r.sub('', h)
    return h + page[max(i, 0):]


def trim(d, limit=LIMIT):
    size = total(d)
    msg = [f'サイトの大きさ {size / 1e6:,.0f}MB（上限の目安 {limit / 1e6:,.0f}MB）']
    b = os.path.join(d, 'data', 'bouts.json')
    if size > limit and os.path.exists(b):
        size -= os.path.getsize(b)
        os.remove(b)
        msg.append('data/bouts.json を公開分から外した')
    gone = set()
    if size > limit:
        n = 0
        for p in glob.glob(os.path.join(d, 'f', 'n*.html')):
            x = open(p, encoding='utf-8', newline='').read()
            y = lean(x)
            if y != x:
                n += len(x.encode()) - len(y.encode())
                with open(p, 'w', encoding='utf-8', newline='') as fp:
                    fp.write(y)
        if n:
            size -= n
            msg.append(f'名前だけの選手の静的ページの、画面に出ない書き足し {n / 1e6:,.0f}MB を省いた')
    if size > limit:
        for s, p in sorted((os.path.getsize(p), p) for p in glob.glob(os.path.join(d, 'f', 'n*.html'))):
            os.remove(p)
            size -= s
            gone.add('f/' + os.path.basename(p))
            if size <= limit:
                break
        for p in glob.glob(os.path.join(d, 'sitemap*.xml')):
            x = open(p, encoding='utf-8').read()
            y = re.sub(r'<url><loc>[^<]*/(f/n[^<]*)</loc>.*?</url>\n?', lambda m: '' if m[1] in gone else m[0], x)
            if y != x:
                open(p, 'w', encoding='utf-8').write(y)
        msg.append(f'試合の少ない名前だけの選手の静的ページ {len(gone):,} を公開分から外した（サイト内の画面では見られる）')
    return size, msg, gone


if __name__ == '__main__':
    size, msg, _ = trim(sys.argv[1] if len(sys.argv) > 1 else '_site')
    print('\n'.join(msg))
    if len(msg) > 1:
        print(f'::warning::{"。".join(msg)}。減らしたあと {size / 1e6:,.0f}MB（HANDOVER.md の「公開できる大きさ」）')
