"""NAGOYA KICK（キックセントラルジャパンリーグ KCJ）の公式の大会データベース（http://kickcentral.jp/db/events/event/1〜27、2007〜2012年の27大会）の全試合
（2026-12-16・作業A 124回目。終わった団体なので、手で一度だけ動かした）。→ data/kcj_official/events.tsv・bouts.tsv
使い方：python3 fetchers/kcj.py ページの.html …（probe-web3 の枝で取ったもの）。勝者は○×の印だけで決める（印が無い試合は勝者を空に）。"""
import csv
import html
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'kcj_official')


VENUE = {'名古屋市公会堂': '愛知・名古屋市公会堂', 'アスナルホール': '愛知・アスナルホール', 'ツインメッセ静岡': '静岡・ツインメッセ静岡', 'デザインホール': '愛知・名古屋 デザインホール',
         'ZEPP NAGOYA': '愛知・Zepp Nagoya', 'ダイヤモンドホール': '愛知・名古屋 ダイヤモンドホール'}


def tx(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def name(s):
    s = unicodedata.normalize('NFKC', s).strip()
    return re.sub(r'(?<=[^\x00-\x7f])\s+(?=[^\x00-\x7f])', '', s)


def result(c):
    """判定・KO の文 → (決まり手, R, 時間)"""
    c = unicodedata.normalize('NFKC', re.sub(r'(?:[＊※]|\n\*).*', '', c, flags=re.S)).replace('\n', ' ').strip()
    c = re.sub(r'(?<=\d)\s*[−ー–‐]\s*(?=\d)', '-', c)
    r = re.search(r'(\d)\s*R', c)
    t = re.search(r"(\d{1,2})\s*[:分'\u2032\u2019]\s*(\d{2})(?!\s*-)", re.sub(r'\([^)]*\d+-\d+[^)]*\)', '', c))
    m = re.sub(r'^判定\s*(?=判定|本戦|延長)', '', c)
    if re.search(r'判定|ドロー|引き分け', c) and not re.search(r'KO|反則', c):
        e = re.search(r'延長.*?(\d\s*[-ー]\s*\d)', m)
        s = re.search(r'(?:判定|ドロー)\s*(\d\s*-\s*\d)', m)
        k = '延長判定' + re.sub(r'\s', '', e[1]) if e else ('判定' + re.sub(r'\s', '', s[1]) if s else '判定')
        x = re.search(r'(\d)-(\d)', k)
        if x:   # 点は大きい方を前に（「判定0-3」は右の選手の勝ち。勝者は印で決める）
            k = k[:x.start()] + '-'.join(sorted(x.groups(), reverse=True)) + k[x.end():]
        return k, '', ''
    k = 'TKO' if 'TKO' in c else 'KO' if 'KO' in c else '反則' if '反則' in c else re.sub(r'\s*\(.*', '', c)
    return k, r[1] if r else '', f'{int(t[1])}:{t[2]}' if t else ''


def parse(h, url):
    f = lambda k: tx((re.search(k + r'\s*</dt>\s*<dd[^>]*>(.*?)</dd>', h, re.S) or re.search(k + r'.*?</t[hd]>\s*<td[^>]*>(.*?)</td>', h, re.S) or [0, ''])[1])
    i = h.find('対戦カード')
    ev = {'date': f('開催日')[:10], 'name': f('大会名'), 'venue': next((v for k, v in VENUE.items() if f('会場').startswith(k)), f('会場'))}
    bs = []
    for c in re.split(r'<div class="fight_cards">', h[i:])[1:]:
        t = tx(re.search(r'class="fight_title">(.*?)</div>', c, re.S)[1])
        side = []
        for k in ('left', 'right'):
            d = re.search(r'class="fight_' + k + r'">.*?<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', c, re.S)
            n = tx(d[1])
            mk = re.match(r'^[○〇×△●－\-―]', n)
            side.append((mk[0] if mk else '', name(n[1:] if mk else n), unicodedata.normalize('NFKC', tx(d[2]))))
        cm = re.search(r'class="fight_comment">(.*?)</div>', c, re.S)
        cm = html.unescape(re.sub(r'<[^>]+>', '', cm[1])).strip() if cm else ''
        bs.append((t, side, cm))
    return ev, bs


def main():
    E, B = [], []
    for p in sys.argv[1:]:
        h = open(p, encoding='utf-8', errors='replace').read()
        ev, bs = parse(h, '')
        if not bs:
            continue
        num = re.search(r'wp-link-pages|db/events/event/(\d+)', h)
        sid = ev['date'].replace('-', '')
        E.append({'sb_id': sid, **ev, 'url': 'http://kickcentral.jp/db/events/event/' + URL[p] if p in URL else ''})
        for i, (t, ((m1, n1, g1), (m2, n2, g2)), cm) in enumerate(bs):
            w = {'○×': '1', '×○': '2', '△△': 'draw', '○●': '1', '●○': '2'}.get((m1 + m2).replace('〇', '○'), '')
            me, r, tm = result(cm)
            if sid in GBR and (n1, n2) not in GBR[sid]:
                continue
            if w == 'draw':
                me = '引き分け' + (f'（{me}）' if re.search(r'\d-\d', me) else '')
            B.append({'sb_id': sid, 'match_no': len(bs) - i, 'label': '', 'title': unicodedata.normalize('NFKC', t), 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': me, 'round': r, 'time': tm, 'video': '', '_c': cm})
    os.makedirs(OUT, exist_ok=True)
    for f, rows, cols in (('events.tsv', sorted(E, key=lambda e: e['date']), ['sb_id', 'date', 'name', 'venue', 'url']), ('bouts.tsv', B, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'])):
        with open(os.path.join(OUT, f), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)
    return E, B


URL = {}
# GBR の記事（data/gbr_nagoyakick）に全試合がある大会は、そこに無い試合だけ入れる（名前の書き方違い・同じ選手の別の名前の二重を防ぐ。124回目に全試合を照らした）
GBR = {'20070506': (), '20070930': (), '20071216': (), '20080302': (), '20080511': (('杉下大地', '日下部竜也'),), '20081223': (), '20090308': (('冨田健祐', '玉川和輝'),), '20090510': (), '20090705': (), '20091011': (),
       '20100131': (), '20100314': (), '20100725': (), '20100905': (), '20101031': (('森田蓮', '内藤大樹'),)}
if __name__ == '__main__':
    for p in sys.argv[1:]:   # probe/out/N.html の番号 → 大会の番号（index.txt の順）
        n = re.search(r'(\d+)\.html$', p)
        idx = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(p))), 'index.txt')
        u = next((x.split()[-1] for x in open(idx) if n and x.split()[0] == n[1]), '')
        URL[p] = u.rsplit('/', 1)[-1]
    E, B = main()
    for e in E:
        print(e['date'], e['name'], '|', e['venue'], '|', sum(b['sb_id'] == e['sb_id'] for b in B), e['url'])
    if '-v' in os.environ.get('KCJ', ''):
        for b in B:
            print(b['sb_id'], b['title'], b['fighter1'], b['fighter2'], b['winner'] or '?', b['method'], b['round'], b['time'], '<<', b['_c'].replace('\n', ' '))
