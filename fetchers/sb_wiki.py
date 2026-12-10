"""Wikipedia（日本語）の選手の記事にある戦績表を集める（掲載している選手の戦績を Wikipedia で確かめ、足りない試合を埋めるため）。

GitHub Actions で動かす（ja.wikipedia.org の API を使う）。
読むページ：Category:総合格闘家・Category:キックボクサー（下のカテゴリも2段まで）・Category:シュートボクサーの選手、
戦績表のテンプレート（Fight-cont・MMA recordbox・Kickboxing recordbox）を使っている記事（全文検索）、
「シュートボクシング王者一覧」「シュートボクシング」「S-cup」からリンクされた記事、さらにそれらの戦績表に出てくる対戦相手の記事（1段だけ）。
戦績表（見出しに「対戦相手」「大会」「日」がある表）の行をそのまま
data/sb_wiki/rows.tsv（page, section, result, opponent, method, event, date, date_raw）に書く。
勝敗は表の「勝敗」欄（○・×・△など）をそのまま書く（推測しない）。どの試合を使うかは build.py で決める。
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'sb_wiki')
API = 'https://ja.wikipedia.org/w/api.php'
UA = 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)'


def api(**p):
    p.update(format='json', formatversion='2')
    url = API + '?' + urllib.parse.urlencode(p)
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            return json.loads(urllib.request.urlopen(req, timeout=60).read().decode('utf-8'))
        except Exception:
            time.sleep(3 + i * 5)
    return {}


def links(title):
    out, cont = [], {}
    while True:
        j = api(action='query', prop='links', titles=title, pllimit='max', plnamespace=0, **cont)
        for pg in (j.get('query') or {}).get('pages', []):
            out += [x['title'] for x in pg.get('links', [])]
        if 'continue' not in j:
            return out
        cont = {'plcontinue': j['continue']['plcontinue']}


def catmembers(cat):
    out, cont = [], {}
    while True:
        j = api(action='query', list='categorymembers', cmtitle=cat, cmlimit='max', cmnamespace=0, **cont)
        out += [x['title'] for x in (j.get('query') or {}).get('categorymembers', [])]
        if 'continue' not in j:
            return out
        cont = {'cmcontinue': j['continue']['cmcontinue']}


def search(q):
    out, off = [], 0
    while off < 10000:
        j = api(action='query', list='search', srsearch=q, srnamespace=0, srlimit='max', srprop='', sroffset=off)
        out += [x['title'] for x in (j.get('query') or {}).get('search', [])]
        if 'continue' not in j:
            return out
        off = j['continue']['sroffset']
    return out


def txt(s):
    s = re.sub(r'<sup[^>]*>.*?</sup>', '', s or '', flags=re.S)
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def jdate(s):
    m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', s or '')
    if m:
        return f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}'
    m = re.search(r'(\d{4})[./-](\d{1,2})[./-](\d{1,2})', s or '')
    return f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}' if m else ''


def tables(page_html):
    """[(見出し, [行のセルの文字, ...], [対戦相手のリンク先])]"""
    out = []
    pos = 0
    heads = [(m.start(), txt(m[2])) for m in re.finditer(r'<h([234])[^>]*>(.*?)</h\1>', page_html, re.S)]
    for m in re.finditer(r'<table[^>]*>(.*?)</table>', page_html, re.S):
        sec = ''
        for p, h in heads:
            if p < m.start():
                sec = h
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', m[1], re.S)
        if not rows:
            continue
        hd = [txt(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', rows[0], re.S)]
        if not (any('対戦相手' in h for h in hd) and any('大会' in h for h in hd) and any('日' in h for h in hd)):
            continue
        idx = lambda *ks: next((i for i, h in enumerate(hd) if any(k in h for k in ks)), -1)
        iR, iO, iM, iE, iD = idx('勝敗', '結果'), idx('対戦相手'), idx('試合結果', '決まり手', '内容'), idx('大会'), idx('日')
        if iM == iR:
            iM = idx('試合結果', '決まり手', '内容', '方法')
        body = []
        for r in rows[1:]:
            cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)
            if len(cells) < len(hd):
                continue
            c = [txt(x) for x in cells]
            lk = re.findall(r'href="/wiki/([^"#]+)"', cells[iO]) if iO >= 0 else []
            body.append(([c[iR] if iR >= 0 else '', c[iO] if iO >= 0 else '', c[iM] if iM >= 0 else '', c[iE] if iE >= 0 else '', c[iD] if iD >= 0 else ''],
                         [urllib.parse.unquote(x).replace('_', ' ') for x in lk]))
        out.append((sec, body))
    return out


def subcats(cat, depth):
    out, cont = [], {}
    while True:
        j = api(action='query', list='categorymembers', cmtitle=cat, cmlimit='max', cmtype='subcat', **cont)
        out += [x['title'] for x in (j.get('query') or {}).get('categorymembers', [])]
        if 'continue' not in j:
            break
        cont = {'cmcontinue': j['continue']['cmcontinue']}
    res = list(out)
    if depth > 1:
        for c in out:
            res += subcats(c, depth - 1)
    return res


def run():
    t0 = time.time()
    cats = set()
    for root in ('Category:総合格闘家', 'Category:キックボクサー'):
        cats |= {root} | set(subcats(root, 2))
    people = set()
    for c in sorted(cats):
        if re.search(r'架空|フィクション|漫画|アニメ|ゲーム|映画|テレビ', c):
            continue
        people |= set(catmembers(c))
    # カテゴリに入っていない選手（柔道家・プロレスラー・ボクサーなどのカテゴリだけの記事）も、戦績表のテンプレートを使っている記事は全文検索で拾う
    for q in ('insource:"Fight-cont"', 'insource:"MMA recordbox"', 'insource:"Kickboxing recordbox"'):
        people |= set(search(q))
    seeds = set(catmembers('Category:シュートボクサー'))
    for t in ('シュートボクシング王者一覧', 'シュートボクシング', 'S-cup'):
        seeds |= set(links(t))
    seeds = {t for t in seeds if not re.match(r'(Category|Template|Wikipedia):', t)}
    done, queue, rows = set(), sorted(seeds) + sorted(people - seeds), []
    first = set(seeds)
    print(f'カテゴリ {len(cats)}・選手の記事 {len(people)}')
    while queue and len(done) < 20000 and time.time() - t0 < 5 * 3600:
        t = queue.pop(0)
        if t in done:
            continue
        done.add(t)
        j = api(action='parse', page=t, prop='text', redirects=1)
        h = ((j.get('parse') or {}).get('text')) or ''
        if not h:
            continue
        title = (j.get('parse') or {}).get('title') or t
        for sec, body in tables(h):
            for (res, opp, meth, ev, dt), lk in body:
                d = jdate(dt)
                rows.append([title, sec, res, opp, meth, ev, d, dt])
                if t in first:   # 1段目の選手の対戦相手の記事も読む
                    for x in lk:
                        if x not in done:
                            queue.append(x)
        time.sleep(0.1)
    os.makedirs(OUT, exist_ok=True)
    from common import shrank
    if shrank(os.path.join(OUT, 'rows.tsv'), len(rows)):
        print('!!! 読めた行が前より大きく少ないので書き込まない（Wikipedia の作りが変わったかもしれない）', len(rows)); sys.exit(1)
    with open(os.path.join(OUT, 'rows.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['page', 'section', 'result', 'opponent', 'method', 'event', 'date', 'date_raw'])
        w.writerows(rows)
    print(f'Wikipedia の戦績表：{len(done)}ページ・{len(rows)}行')


if __name__ == '__main__':
    run()
