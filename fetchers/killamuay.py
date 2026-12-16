"""アマチュアムエタイ大会「ギーラームエ（KILAA MUAY）」（クラミツムエタイジム主催、2021年〜）の全試合結果を BOUTREVIEW の記事から読む（作業A 126回目）。

記事の形：「ギーラームエ 7」／2022年11月20日（日）ゴールドジムサウス東京アネックス／…／第1部／第1試合 25kg契約 Bクラス／
  高麗 元暉（YKジム） VS 三浦 愛唯（TSK Japan）○ ／ 1RKO   （勝った選手の側に○。△は引き分け。点は左の選手から）
書く所：data/mh_killamuay/events.tsv・bouts.tsv（団体 killamuay）。前に読んだ大会は残す。公式の一覧は無いので、新しい記事が出たら住所を渡して動かす。

使い方: python3 fetchers/killamuay.py 記事の住所=保存したページ …
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save
from rise_nova import z

OUT = os.path.join(S.ROOT, 'data', 'mh_killamuay')
VEN = [('ゴールドジム', '東京・ゴールドジムサウス東京アネックス'), ('GENスポーツ', '東京・GENスポーツパレス'), ('新木場', '東京・新木場1stRING')]
NO = {'2023-11-05': '10', '2024-03-17': '11'}   # 出場者募集の記事の題名にある回（記事 item_98144・item_103932）
FT = re.compile(r'^([○△×●]?)\s*([^()]+?)\s*\((.*?)\)?\s*([○△×●]?)$')


def fighter(s):
    s = re.sub(r'^(?:延長)?判定(?=[○△×])', '', s.strip())
    s = re.sub(r'(?<=[○△×])\s*\d\s*RT?KO\s*', '', s)   # 「○1RKO」は結果（下の r）で読む
    m = FT.match(s)
    if not m:
        return None
    n = m[2] if re.fullmatch(r"[A-Za-z .\-']+", m[2]) else re.sub(r'\s+', '', m[2])
    return (m[1] or m[4]).replace('●', '×'), n, m[3].strip()


def parse(ls, url):
    ls = [z(x) for x in ls]
    k = next(i for i, x in enumerate(ls) if re.match(r'^20\d\d年\d+月\d+日\s*\(.*\)\s*\S', x))
    d = re.match(r'^(20\d\d)年(\d+)月(\d+)日', ls[k])
    date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
    no = re.search(r'ギーラームエ\s*(\d{1,2})(?!\d|\.)', ' '.join(ls[max(0, k - 3):k + 1])) or re.match(r'(\d+)', NO.get(date, ''))
    ev = {'sb_id': date.replace('-', ''), 'date': date, 'name': 'ギーラームエ' + (' ' + no[1] if no else ''), 'venue': next((v for a, v in VEN if a in ls[k]), ''), 'url': url}
    rows, base, last, part, i = [], 0, 0, '', k + 1
    while i < len(ls):
        x = ls[i]
        if re.match(r'^(?:関連|■|Copyright|大会の出場者)', x):
            break
        m = re.match(r'^第(\d+)試合\s*(.*)$', x)
        if not m:
            i += 1
            continue
        n = int(m[1])
        if n <= last:
            base += 200
        last = n
        seg = []
        i += 1
        while i < len(ls) and len(seg) < 4 and not re.match(r'^第\d+(?:試合|部)', ls[i]):
            seg.append(ls[i])
            i += 1
        t = m[2]
        if seg and not re.search(r'\bVS\b|VS', seg[0]) and re.search('級|kg|クラス|トーナメント|マッチ|LEGENDS', seg[0]):
            t = (t + ' ' + seg.pop(0)).strip()
        if len(seg) >= 2 and not any('VS' in y for y in seg) and fighter(seg[0]) and fighter(seg[1]):   # 2人が1行ずつの記事（2024年3月）
            seg[:2] = [seg[0] + ' VS ' + seg[1]]
        j = next((q for q, y in enumerate(seg) if 'VS' in y), None)
        if j is None:
            print('読めない試合', date, x, seg)
            continue
        p = re.split(r'\s*VS\s*', seg[j], maxsplit=1)
        a, b = fighter(p[0]), fighter(p[1])
        r = seg[j + 1] if len(seg) > j + 1 and not re.search('VS|選手|体重|出場', seg[j + 1]) else ''
        k2 = re.search(r'[○×]\s*(\d\s*RT?KO)', seg[j])
        r = k2[1] if k2 else r
        r = '延長判定' if re.match('^延長判定[○△×]', seg[j]) else r
        ext = '延長' if r.startswith('延長') else ''
        r = re.sub('^(?:延長)?(?:判定)?', '', r)
        if not a or not b:
            print('読めない名前', date, x, seg)
            continue
        if re.search('不戦|中止|欠場|エキシ', ' '.join(seg[j:]) + t):
            continue
        w = 'draw' if '△' in (a[0], b[0]) else '1' if a[0] == '○' or b[0] == '×' else '2' if b[0] == '○' or a[0] == '×' else ''
        q = re.match(r'^(\d)\s*-\s*(\d)', r)
        ko = re.search(r'(?:(\d)\s*R\s*)?(TKO|KO|失格|反則)', r)
        if re.search('無効試合|ノーコンテスト', ' '.join(seg[j:j + 2])):
            w, q, ko = 'nc', None, None
        if not w:
            print('勝敗の印が無い', date, x, seg)
            continue
        if q and w not in ('draw', 'nc') and int(q[1]) != int(q[2]) and (int(q[1]) > int(q[2])) != (w == '1'):
            print('印と点が合わない（勝者を空に）', date, x, seg)
            w, q = '', None
        pt = '%d-%d' % (max(int(q[1]), int(q[2])), min(int(q[1]), int(q[2]))) if q else ''
        rows.append({'sb_id': ev['sb_id'], 'match_no': str(base + n), 'label': '', 'title': t, 'fighter1': a[1], 'gym1': a[2], 'fighter2': b[1], 'gym2': b[2], 'winner': w,
                     'method': 'ノーコンテスト' if w == 'nc' else ext + ko[2] if ko else '引き分け（%s判定%s）' % (ext, pt) if w == 'draw' and pt else '引き分け' if w == 'draw' else ext + '判定' + pt if pt or ext else '', 'round': (ko[1] or '') if ko else '', 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）'})
    return ev, rows


def main():
    got = []
    for a in sys.argv[1:]:
        u, p = a.split('=', 1)
        e, rows = parse(S.lines(open(p, encoding='utf-8', errors='replace').read()), u)
        print(e['date'], e['name'], e['venue'], len(rows))
        got.append((e, rows))
    save(OUT, got)


if __name__ == '__main__':
    main()
