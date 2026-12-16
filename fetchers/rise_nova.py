"""RISE のアマチュア大会「RISE Nova」（2020年〜）の公式サイトの試合結果を自動で取り込む（作業E 14回目）。

読む所：https://rise-rc.com/rise-nova/result/ （新しい10大会）・/resultyear/…（年ごと）→ 大会のページ
書く所：data/mh_rise_nova/events.tsv・bouts.tsv（mh_* と同じ形、団体 rise_ama）。大会の番号はページの住所の最後。毎週、新しい10大会だけ読む。
ページの形：「2025年9月14日 北海道・北ガスアリーナ札幌46大会」／【1部】／▼第1試合 ジュニアスターティングCクラス-30㎏ ／ ○秋田 桜輝（S-ROUND） ／ 【KO】 ／ ×池田 壮摩（ALMA FIGHT GYM BASE）※
  【P 4-7】はポイント判定（上の選手から見た点）。※は2試合ある選手の印。部が変わると試合の番号が 1 に戻る（200 ずつ足す）。
中止・不戦勝・エキシビションは入れない。

使い方: python3 fetchers/rise_nova.py [--all] [保存したページ…]
"""
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_rise_nova')
TOP = 'https://rise-rc.com/rise-nova/result/'
YEARS = ['2026%e5%b9%b4', '2025%e5%b9%b4', 'year2024', 'year2023', 'year2022', 'year2021', 'year2020']
DATEFIX = {'20211121eniwa': '2021-11-21'}   # ページの「12月5日」は同じ日の東京大会の書き写し。住所は 20211121、同じ会場の BOUT43 が11月21日（北海道新聞 article/619077）
HEAD = re.compile(r'^[▼■▽]\s*(.*?)第\s*(\d+)([.．]\d)?\s*試合\s*(.*)$')   # 「第39.5試合」（当日に足された試合）もある（作業A 126回目）


def z(s):
    s = unicodedata.normalize('NFKC', s.replace('〇', '○').replace('◯', '○').replace('◎', '○').replace('⚪', '○').replace('⭕', '○').replace('\ufe0e', '').replace('\ufe0f', '').replace('㎏', 'kg'))
    return re.sub(r'\s+', ' ', s).strip()


def fighter(x):
    """「○秋田 桜輝（S-ROUND）※」「◯小川京輝　TARGET　※」→（印, 名前, 所属）"""
    m = re.match(r'^([○×△●])\s*(.+)$', re.sub(r'[※*★☆]+|\(仮\)', ' ', x).strip())
    if not m:
        return None
    b = m[2].strip()
    k = re.match(r'^(.+?)\s*\((.*?)\)?\s*$', b)
    if k:
        n, g = k[1], k[2]
    else:
        t = b.split()
        J = r'[一-龥㐀-鿿豈-﫿ぁ-んァ-ヶ々ー]+'
        if len(t) == 1:
            n, r = t[0], []
        elif len(t) == 2:   # 「新垣繫人　TTD石川道場」／「姓 名」だけ
            n, r = (t[0], t[1:]) if len(t[0]) >= 3 or not re.fullmatch(J, t[1]) else (t[0] + ' ' + t[1], [])
        elif re.fullmatch(J, t[0]) and re.fullmatch(J, t[1]) and len(t[0]) <= 3 and len(t[1]) <= 5 and not re.search('道場|ジム|会|塾', t[1]):
            n, r = t[0] + ' ' + t[1], t[2:]
        else:
            n, r = t[0], t[1:]
        for _ in range(2):   # 「小林 啓太 こばやし けいた SELECT …」のふりがな
            if len(r) > 1 and re.fullmatch('[ぁ-ゔー・]+', r[0]):
                r = r[1:]
        g = ' '.join(r)
    return m[1].replace('●', '×'), S.name(z(n)), z(g)


def parse(ls, url):
    ls = [re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x).replace('〇', '○').replace('◯', '○').replace('◎', '○').replace('⚪', '○').replace('⭕', '○').replace('\ufe0e', '').replace('\ufe0f', '').replace('（', '(').replace('）', ')').strip() for x in ls]
    k = next((i for i, x in enumerate(ls) if re.match(r'^20\d\d年\d+月\d+日', x) and '|' not in x), None)
    if k is None:
        return None, []
    d = re.match(r'^(\d{4})年(\d+)月(\d+)日\s*(.*)$', ls[k])
    pl = z(d[4])
    sid = re.sub(r'\W', '', url.rstrip('/').split('/')[-1])
    date = '%04d-%02d-%02d' % tuple(int(d[i]) for i in (1, 2, 3))
    date = DATEFIX.get(sid, date)
    ven = re.sub(r'(?: ?ワンマッチ)?(?:大会)?$', '', pl).strip()
    ven = '東京・大森ゴールドジム' if '大森ゴールドジム' in ven else '' if re.search('全日本|トーナメント', ven) and '新宿FACE' not in ven else '東京・新宿FACE' if '新宿FACE' in ven else ven.replace(' ', '')
    ev = {'sb_id': sid, 'date': date, 'name': 'RISE Nova ' + pl, 'venue': ven, 'url': url}
    rows, cur, part, base, last, seen = [], None, '', 0, 0, set()

    def flush():
        nonlocal cur
        c, cur = cur, None
        if not c or len(c['f']) < 2:
            if c and c['f']:
                print('読めない試合', sid, c)
            return
        (m1, n1, g1), (m2, n2, g2) = c['f'][:2]
        r = z(re.sub(r'[【】]', ' ', c['r'])).replace('−', '-').replace('ー', '-').replace('–', '-').replace('―', '-')
        if re.search('中止|不戦|エキシビ|欠場|棄権により', r + c['t']):
            return
        w = 'nc' if re.search('ノーコンテスト|無効', r) else 'draw' if m1 == m2 == '△' else '1' if m1 == '○' and m2 == '×' else '2' if m2 == '○' and m1 == '×' else ''
        if not w:
            print('勝敗の印が合わない', sid, c)
            return
        key = (frozenset((n1, n2)), c['t'], part)
        if key in seen:   # 同じ一覧が2回書かれたページ
            return
        seen.add(key)
        p = re.search(r'(?<!\d)(\d+)\s*-\s*(\d+)(?!\d)', r)
        ko = re.search('TKO|KO|反則|失格', r)
        ext = '延長' if '延長' in r else ''
        rd = tm = ''
        if w == 'nc':
            meth = 'ノーコンテスト'
        elif ko:
            meth = ext + ko[0]
            q = re.search(r'(\d)\s*R\s*(?:(\d+)\s*分)?\s*(?:(\d+)\s*秒)?', r)
            if q:
                rd = q[1]
                tm = '%d:%02d' % (int(q[2] or 0), int(q[3] or 0)) if q[2] or q[3] else ''
        else:
            pt = '%d-%d' % (max(int(p[1]), int(p[2])), min(int(p[1]), int(p[2]))) if p else ''
            if p and w in ('1', '2') and int(p[1]) != int(p[2]) and (int(p[1]) > int(p[2])) != (w == '1') and 'P' in r:
                print('印と点が合わない', sid, c)
            kind = ext + ('ポイント判定' if re.search('P', r) or p and max(int(p[1]), int(p[2])) > 3 else '判定')
            meth = ('引き分け' + ('（%s%s）' % (kind, pt) if pt else '')) if w == 'draw' else kind + pt if pt or '判定' in r else ''
        rows.append({'sb_id': sid, 'match_no': str(c['no']), 'label': '', 'title': 'アマチュア ' + c['t'], 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': meth, 'round': rd, 'time': tm, 'video': '',
                     'rule': 'アマチュア（立ち技）'})

    for x in ls[k + 1:]:
        h = HEAD.match(x)
        if h:
            flush()
            n = int(unicodedata.normalize('NFKC', h[2]))
            if n < last or n == last and not h[3]:
                base += 200
            last = n
            cur = {'no': base + n + (5000 if h[3] else 0), 't': z(h[1] + ' ' + h[4]), 'f': [], 'r': ''}
            continue
        y = z(x)
        if re.match(r'^【(?:第?[\d一二三四]部)】', y):
            flush()
            part = y
            continue
        if not cur:
            continue
        if re.match('^[○×△●](?!\\s*【)', x) and len(cur['f']) < 2:
            f = fighter(x)
            if f:
                cur['f'].append(f)
        elif x.startswith('【') and not cur['r']:
            cur['r'] = re.split('】', x)[0] + '】'
        elif not cur['f'] and not cur['r'] and len(x) < 40 and re.search('級|kg|クラス|決勝|トーナメント', x):
            cur['t'] = (cur['t'] + ' ' + y).strip()
    flush()
    return ev, rows


def links(page):
    return [u for u in dict.fromkeys(re.findall(r'https://rise-rc\.com/rise-nova/result/[^"\'/<> ]+/', page)) if not re.search('resultyear|/page/|/feed/', u) and re.search(r'\d{6}', u)]


def lines(page):
    """全角の空白（名前と所属の間）を残すため、seiiki.lines と同じ形で行にする"""
    return S.lines(page)


def main():
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    got = []
    if files:
        for p in files:
            ls = open(p, encoding='utf-8').read().split('\n')
            e, rows = parse(ls[1:], ls[0])
            if rows:
                got.append((e, rows))
    else:
        us = links(S.get(TOP))[:10]
        if '--all' in sys.argv:
            us = list(dict.fromkeys(us + [u for y in YEARS for u in links(S.get(TOP + 'resultyear/' + y + '/'))]))
        for u in us:
            e, rows = parse(lines(S.get(u)), u)
            if rows:
                got.append((e, rows))
            time.sleep(1)
    save(OUT, got)


if __name__ == '__main__':
    main()
