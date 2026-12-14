"""格闘技 Wiki（bout.fandom.com/ja）の選手の記事の戦績表から、今の日本語版 Wikipedia の記事に無いキックの試合を data/fandom_wiki/rows.tsv に書く（106回目、手で一度だけ）。

格闘技 Wiki は2011年ごろの日本語版 Wikipedia の格闘家の記事の写し（約1,190記事）。その後 Wikipedia で記事が消えた選手や、
記事から消えた行の試合が残っている。build.py は data/sb_wiki/rows.tsv（今の Wikipedia）と同じやり方で、
日本のキックの団体の2020年以前の試合だけを使う（その日のキックの大会に同じ組み合わせがあれば足さない）。

使い方：
  1. probe-web で https://bout.fandom.com/ja/api.php?action=query&list=allpages&aplimit=500&format=json（apcontinue で続き）を取り、記事名の一覧を作る。
  2. 40記事ずつ https://bout.fandom.com/ja/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&redirects=1&format=json&formatversion=2&titles=… を取る。
  3. python3 fetchers/fandom_wiki.py 取ったJSONのファイル…   → data/fandom_wiki/rows.tsv
勝敗は表（{{Fight-cont|○|相手|決まり手|大会|日付}}）の印をそのまま書く（推測しない）。
使う行：記事が今の Wikipedia（data/sb_wiki/rows.tsv）に無い選手の行と、今の記事に同じ相手の行が1つも無い行（日付を直された行を二重に入れないため）。
"""
import csv
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'fandom_wiki')
FIELDS = ['page', 'section', 'result', 'opponent', 'method', 'event', 'date', 'date_raw', 'src']
KICK = re.compile(r'MA日本キック|マーシャルアーツ日本キック|MAキック|全日本キック|新日本キック|ニュージャパンキック|NJKF|J-NETWORK|J－NETWORK|日本キックボクシング連盟|NKB|M-1|IKUSA|REBELS|KNOCK OUT|WPMF|INNOVATION|イノベーション|ジャパンキック|K-1|DEEP☆KICK|Bigbang|BigBang|ビッグバン|HOOST CUP|BOM|Battle Of Muaythai|ムエローク|Muay Lok')


def clean(s):
    s = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r"'''?|<br\s*/?>|<[^>]+>", ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def jdate(s):
    m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', s)
    return '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else ''


def parse(title, text):
    """記事の wikitext から Fight-cont の行を読む（見出しを section にする）。"""
    rows, sec = [], ''
    if re.match(r'#(redirect|転送)', text.strip(), re.I):
        return rows
    for line in text.split('\n'):
        h = re.match(r'^(=+)\s*(.*?)\s*\1\s*$', line)
        if h:
            sec = clean(h[2])
            continue
        for m in re.finditer(r'\{\{\s*Fight-cont\s*\|(.*?)\}\}\s*$', line):
            body = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', m[1])
            body = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', body)   # [[記事|表示]] の | で切らない
            parts = [clean(x) for x in body.split('|')]
            if len(parts) < 5:
                continue
            res, opp, meth, ev, dr = parts[:5]
            rows.append({'page': title, 'section': sec, 'result': res, 'opponent': opp, 'method': meth, 'event': ev,
                         'date': jdate(dr), 'date_raw': dr,
                         'src': 'https://bout.fandom.com/ja/wiki/' + urllib.parse.quote(title.replace(' ', '_'))})
    return rows


def main(files):
    pages = {}
    for f in files:
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for p in d.get('query', {}).get('pages', []):
            if p.get('revisions'):
                pages[p['title']] = p['revisions'][0]['slots']['main']['content']
    rows = [r for t, x in sorted(pages.items()) for r in parse(t, x)]
    with open(os.path.join(ROOT, 'data', 'sb_wiki', 'rows.tsv'), encoding='utf-8') as fp:
        cur = list(csv.DictReader(fp, delimiter='\t'))
    nz = lambda s: re.sub(r'[\s・ー\-（）()]', '', s or '')
    have = {(r['page'], r['date']) for r in cur}
    havep = {r['page'] for r in cur}
    cur_po = {(r['page'], nz(r['opponent'])) for r in cur}
    sel = [r for r in rows if (r['page'], r['date']) not in have and (r['page'] not in havep or (r['page'], nz(r['opponent'])) not in cur_po)
           and r['date'] and r['date'] < '2021' and KICK.search(r['event'])]
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'rows.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sel)
    print(f'{len(pages)}記事・{len(rows)}行のうち {len(sel)}行を書いた')


if __name__ == '__main__':
    main(sys.argv[1:])
