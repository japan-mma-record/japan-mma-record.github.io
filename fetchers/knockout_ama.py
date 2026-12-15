"""KNOCK OUT アマチュア大会（2021年〜）の公式サイトの試合結果を自動で取り込む（作業E 15回目）。

読む所：https://knockoutkb.com/news?tag=KNCOK_OUT_アマチュア（住所のつづりは公式のまま）の「試合結果」の記事
書く所：data/mh_knockout_ama/events.tsv・bouts.tsv（mh_* と同じ形、団体 knockout_ama）。大会の番号は「k＋記事の番号」。
記事の形：第1試合 ／ ジュニア30kgトーナメント一回戦 ／ × 名前/所属 ／ ○ 名前/所属 ／ 判定0-3・KO 1R 0'37"・不戦勝
○◎ は勝ち（◎ は KO）、△◬ は引き分け。部が変わって試合の番号が 1 に戻れば 200 足す。不戦勝・中止は入れない。

使い方: python3 fetchers/knockout_ama.py [--all] [保存したページ…]
"""
import glob
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_knockout_ama')
TAG = 'https://knockoutkb.com/news?tag=KNCOK_OUT_%E3%82%A2%E3%83%9E%E3%83%81%E3%83%A5%E3%82%A2&page='
WIN, LOSE, DRAW = '○〇◯◎⚪⭕', '×✕✖☓●', '△◬▲'


def z(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s)).strip()


def fighter(l):
    m = re.match(r'^([%s%s%s])\s*(.+)$' % (WIN, LOSE, DRAW), l)
    if not m:
        return None
    k = 'W' if m[1] in WIN else 'L' if m[1] in LOSE else 'D'
    b = re.sub(r'[※★☆]+', '', m[2])
    n, _, g = re.sub('／', '/', b).partition('/')
    n = re.sub(r'\s*選手$', '', z(n))
    return k, S.name(n), z(g)


def method(s):
    """「KO 1R 0'37"」「判定0-3」「延長判定2-1」→（決まり手, R, 時間）"""
    t = z(s).replace('’', "'").replace('”', '"').replace('′', "'").replace('″', '"')
    r = re.search(r'([1-5])\s*R', t)
    m = re.search(r"(\d+)\s*(?:'|分)\s*(\d{1,2})", t)
    tm = f'{int(m[1])}:{int(m[2]):02d}' if m else ''
    if 'KO' in t:
        return ('TKO' if 'TKO' in t else 'KO'), (r[1] if r else ''), tm
    p = re.search(r'(\d)\s*[-ー−―]\s*(\d)', t)
    if p:
        return ('延長' if '延長' in t or 'EX' in t else '') + f'判定{max(p[1], p[2])}-{min(p[1], p[2])}', '', ''
    for k in ('反則', '負傷', '棄権'):
        if k in t:
            return t[:20], (r[1] if r else ''), tm
    return ('判定' if '判定' in t else ''), '', ''


def parse(ls, url):
    ls = [re.sub(r'[\s　]+', ' ', x).strip() for x in ls]
    # ページの「rnrn」は改行の書き間違い
    ls = [y.strip() for x in ls for y in re.sub(r'(?:rn)+(?=\s*(?:[%s%s%s第準優判不中]|KO|TKO|ジュニア|アダルト|マスターズ|$))' % (WIN, LOSE, DRAW), '\n', x).split('\n') if y.strip()]
    i = next((k for k in range(len(ls) - 1, -1, -1) if '試合結果を発表' in ls[k]), None)
    if i is None:
        return []
    h = z(ls[i])
    m = re.search(r'(20\d\d)年(\d+)月(\d+)日', h)
    v = re.search(r'\)\s*に?\s*(.+?)で行われ', h)
    if not m:
        return []
    ven = v[1].strip() if v else ''
    ven = {'新宿FACE': '東京・新宿FACE', 'クロスポイント金沢': '石川・クロスポイント金沢', 'ゴールドジム サウス東京ANNEX': '東京・ゴールドジムサウス東京アネックス'}.get(ven, ven)
    d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    sid = 'k' + re.search(r'(\d+)(?:\D*)$', url)[1]
    ev = {'sb_id': sid, 'date': d, 'name': 'KNOCK OUT アマチュア' + ('北陸大会' if '金沢' in ven else '大会'), 'venue': ven, 'url': url}
    # 名前と所属が2行に分かれている・階級が途中で切れている行をつなぐ
    t = []
    for x in ls[i + 1:]:
        if t and (x[0] in '／/' or (re.match(r'^\d*kg', x) and not re.match(r'^第', t[-1]) and t[-1].endswith('.'))):
            t[-1] += x
        elif t and re.fullmatch(r'[%s%s%s]' % (WIN, LOSE, DRAW), t[-1]):
            t[-1] += ' ' + x
        else:
            t.append(x)
    rows, base, last, cur = [], 0, 0, None

    def flush():
        if not cur or len(cur['f']) != 2:
            if cur and cur['f']:
                print('読めない試合', ev['date'], cur)
            return
        a, b = cur['f']
        mt = ' '.join(cur['r'])
        if re.search('不戦|中止|エキシ|欠場', mt + cur['c']):
            return
        me, r, tm = method(mt)
        k = a[0] + b[0]
        w = {'WL': '1', 'LW': '2', 'DD': 'draw'}.get(k, '')
        if not w:
            print('印が合わない', ev['date'], cur)
        if w == 'draw':
            p = re.search(r'(\d)\s*[-ー−―]\s*(\d)', z(mt))
            me = '引き分け' + (f'（判定{p[1]}-{p[2]}）' if p else '')
            r = tm = ''
        if 'ドロー' in mt and w != 'draw':
            w, me = 'draw', '引き分け'
        if re.match('判定|不戦|KO', a[1]) or re.match('判定|不戦|KO', b[1]):
            return
        p = re.search(r'判定\s*(\d)\s*[-ー−―]\s*(\d)', z(mt))
        bad = bool(p and w in '12' and p[1] != p[2] and (p[1] > p[2]) != (w == '1'))
        rows.append({'sb_id': sid, 'match_no': str(cur['n']), 'title': ('アマチュア ' + z(cur['c'])).strip(), 'fighter1': a[1], 'gym1': a[2], 'fighter2': b[1], 'gym2': b[2],
                     'winner': w, 'method': me, 'round': r, 'time': tm, 'rule': 'アマチュア（立ち技）', 'bad': bad})
    for x in t:
        m = re.match(r'^第\s*(\d+)\s*試合\s*(.*)$', z(x))
        if m and not re.search('トーナメント|回戦', x.split('試合')[0]):
            flush()
            n = int(m[1])
            if n + base <= last - 5:
                base += 200
            last = n + base
            cur = {'n': last, 'c': m[2], 'f': [], 'r': []}
            continue
        if not cur:
            continue
        f = fighter(x)
        if f and len(cur['f']) < 2:
            cur['f'].append(f)
        elif len(cur['f']) < 2:
            if not re.match('^第.部$', x):
                cur['c'] += (' ' if cur['c'] else '') + x
        elif len(cur['r']) < 2 and re.search(r'判定|KO|ＫＯ|不戦|中止|失格|反則|ドロー|棄権|^\d', x):
            cur['r'].append(x)
    flush()
    # 印（○×）と点の向きが逆の試合：同じ階級のトーナメントの次の試合に出た方を勝ちにする。分からなければ勝者を空にする
    for i, r in enumerate(rows):
        if r.pop('bad'):
            c = re.match(r'^(.*?トーナメント)', r['title'])
            nx = {x for q in rows[i + 1:] if c and q['title'].startswith(c[1]) for x in (q['fighter1'], q['fighter2'])}
            k = [r['fighter1'] in nx, r['fighter2'] in nx]
            r['winner'] = {(True, False): '1', (False, True): '2'}.get(tuple(k), '')
            print('印と点が逆', ev['date'], r['title'], r['fighter1'], r['fighter2'], r['method'], '→', r['winner'] or '空')
    return [(ev, rows)]


def main():
    a = [x for x in sys.argv[1:] if x != '--all']
    got = []
    if a:
        for p in a:
            n = re.search(r'(\d+)\D*$', os.path.basename(p))[1]
            got += parse(S.lines(open(p, encoding='utf-8').read()), f'https://knockoutkb.com/news/{n}')
    else:
        us = []
        for k in range(1, 7 if '--all' in sys.argv else 2):
            t = S.get(TAG + str(k))
            for m in re.finditer(r'(?s)<a[^>]+href="(https://knockoutkb\.com/news/\d+)"[^>]*>(.*?)</a>', t):
                if '試合結果' in m[2] and m[1] not in us:
                    us.append(m[1])
            time.sleep(1)
        if not us and '--all' in sys.argv:
            sys.exit('記事の一覧が読めない')
        for u in us:
            got += parse(S.lines(S.get(u)), u)
            time.sleep(1)
        if not us:
            print('新しい結果の記事は無い')
            return
    save(OUT, got)


if __name__ == '__main__':
    main()
