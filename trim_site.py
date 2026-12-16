#!/usr/bin/env python3
"""公開の直前に、サイト全体（_site）の大きさを確かめ、GitHub Pages で公開できる大きさ（1GB＝1,073,741,824バイト）を超えそうなときだけ減らす（119回目）。
update.yml の「サイトを作る」のあとで動く。ふだん（LIMIT より小さいとき）は何もしない。
超えそうなときは、見る人が困らない順に、入るところまで減らす：
  1. data/bouts.json … data/b/<年>.json と同じ中身を1つにまとめたもの。画面は使っていない（xpost.py は無ければ data/b/ を読む）
  2. 名前だけの選手（番号 n…）の静的ページの <head> の中の、画面に出ない検索エンジン・共有カード向けの書き足し（構造化データと、title・description・
     canonical と同じことをもう一度書いている og:description・og:type・og:url）。ページの見え方は変わらない。共有カードは description を使う（123回目）
  3. どのページにもまったく同じものが入っている上の見出し（ロゴ・メニュー・検索の欄）・下の欄・フォントの読み込みと、選手ページの「※日本で開かれた大会…」の
     注意書きを、1つの小さなファイル h.js にまとめて、各ページはそれを読む（126回目）。ブラウザーで見える画面はまったく同じ。
     まず名前だけの選手のページ、まだ超えるときは残りの静的ページ（f・e・p）も。1ページ 約2KB 減る
  4. それでも超えるとき：名前だけの選手（番号 n…）の静的ページ f/n….html を、小さい（試合の少ない）ものから。
     そのページへのリンクは 404.html がサイト内の選手の画面（index.html#f-番号）に移すので、今までどおり見られる。サイトマップからも外す
使い方: python3 trim_site.py [_site]"""
import glob, hashlib, json, os, re, sys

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


_TOP = re.compile(r'</head><body>(<header class=top>.*?</header>)', re.S)
_FOOT = re.compile(r'<footer class=ft>.*?</footer>', re.S)
_FONT = re.compile(r'<link rel="stylesheet" href="https://fonts\.googleapis[^"]*">\n')
_NOTE = re.compile(r'<p class=sub style=[^ >]*>※日本で開かれた大会[^<]*</p>')


# 選手のページの、いつも同じ文字の並び（「トップ › 選手」と、全試合の表の見出し）。build.py の選手ページの形が変わって合わなくなったときは、何もしない（大きさが減らないだけ）
_MAIN = '<main class=wrap><p class=crumb><a class=lnk href=../index.html>トップ</a>　›　<a class=lnk href=../index.html#fighters>選手</a></p><div class=ph><div>'
_HEAD = '<h2 class=sec>全試合</h2><div class=tbl><table><thead><tr><th>結果<th>対戦相手<th>大会<th class=num>日付<th>決まり手<th class=num>R・時間<tbody>'


def parts(page):
    """どのページにも同じ部分（上の見出し・下の欄・フォント・注意書き）を取り出す。無いものは空"""
    g = lambda r, n=0: (lambda m: m[n] if m else '')(r.search(page))
    return {'top': g(_TOP, 1), 'foot': g(_FOOT), 'font': g(_FONT), 'note': g(_NOTE)}


def shared_js(c):
    q = lambda t: json.dumps(t, ensure_ascii=False).replace('</', '<\\/')
    return (f'document.write({q(c["font"] + "</head><body>" + c["top"])});\n'
            f'function F(){{document.write({q(c["foot"])})}}\nfunction N(){{document.write({q(c["note"])})}}\n'
            f'function M(){{document.write({q(_MAIN)})}}\nfunction T(){{document.write({q(_HEAD)})}}\n')


def share(page, c):
    """同じ部分を h.js の読み込みに置きかえる。少しでも違うページは、そのまま返す"""
    a = '</head><body>' + c['top']
    if not c['top'] or not c['foot'] or page.count(a) != 1 or page.count(c['foot']) != 1 or page.index(a) > page.index(c['foot']):
        return page
    page = page.replace(c['font'], '', 1) if c['font'] else page
    page = page.replace(a, f'<script src=../h.js{c.get("v", "")}></script>').replace(c['foot'], '<script>F()</script>')
    page = page.replace(_MAIN, '<script>M()</script>', 1).replace(_HEAD, '<script>T()</script>', 1)
    page = page.replace('</body></html>', '')   # HTML の決まりで書かなくてよい
    return page.replace(c['note'], '<script>N()</script>') if c['note'] else page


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
    c = None
    for label, pats in (('名前だけの選手の静的ページ', ('f/n*.html',)), ('そのほかの静的ページ', ('f/[!n]*.html', 'e/*.html', 'p/*.html'))):
        ps = sorted(p for pat in pats for p in glob.glob(os.path.join(d, pat))) if size > limit else []
        n = 0
        for p in ps:
            x = open(p, encoding='utf-8', newline='').read()
            if c is None:
                c = parts(x)
                if not (c['top'] and c['foot']):
                    c = None
                    continue
                js = shared_js(c)
                c['v'] = '?' + hashlib.md5(js.encode()).hexdigest()[:6]   # 中身が変わったら別の住所になるように（見る人のブラウザーに残った前の h.js が使われないため）
                with open(os.path.join(d, 'h.js'), 'w', encoding='utf-8', newline='') as fp:
                    fp.write(js)
                size += len(js.encode())
            y = share(x, c)
            if y != x:
                n += len(x.encode()) - len(y.encode())
                with open(p, 'w', encoding='utf-8', newline='') as fp:
                    fp.write(y)
        if n:
            size -= n
            msg.append(f'{label}の、どのページにも同じ部分 {n / 1e6:,.0f}MB を h.js にまとめた（画面は同じ）')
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
