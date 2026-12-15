"""パラエストラの公式ブログ（blog.livedoor.jp/paraestra_news、EUC-JP）の「試合結果/MMA」の記事を読む（作業A 121回目）。
 ・毎週：MMA西日本アマチュア大会の試合 → data/ama_paraestra/（団体 mma_west_japan、大会の番号は build.py で pmw＋記事の番号）。
   主催者のページに結果が無く、このブログ（パラエストラの選手の試合だけ）が唯一の出典。同じ記事からグラップリングの試合を入れる paraestra_news.py の大会に、出典の住所が同じなのでまとまる。
 ・調べもの：read・arts は、ほかの記事（アマ修斗・フリーファイト・プロの大会）も読める（121回目に2005〜2026年の記事を全部読んで、抜けていた試合を data/gap_bouts に足した）。
記事の形：［大会名］［日時］［会場］の行のあと、「【第N試合】区分」「○名前（所属）」「1R 2:04 腕ひしぎ十字固め」「×名前（所属）」「※…」。
勝者は○×の印だけで決める。不戦・欠場は入れない。判定・ポイントの点数は赤-青の順なので、大きい方を先に書く。「郄」は EUC の「髙」の文字化け。
使い方: python3 fetchers/paraestra_mma.py [--pages 2]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ama_shooto as A   # noqa: E402
import paraestra_news as PN   # noqa: E402
from common import decode_euc   # noqa: E402
from ldblog_dump import body, get   # noqa: E402
from ldblog_titles import titles   # noqa: E402

LIST = 'http://blog.livedoor.jp/paraestra_news/archives/cat_50026489.html'
OUT = os.path.join(A.ROOT, 'data', 'ama_paraestra')
WANT = re.compile(r'MMA\s*西日本')
M = '○◯〇●×✕✖△▲'
H1 = re.compile(r'^(?:[A-ZＡ-Ｚ](?:コート|マット|リング)?\s*)?[【\[［<＜■◆▼]*\s*第\s*([0-9０-９]+)\s*(?:試合|競技)[^】\]］]*?[】\]］>＞]?\s*(.*)$')


def person(s):
    """「名前（所属）」→ (名前, 所属)。読めなければ None"""
    s = re.sub(r'\s*[※＊*].*$', '', s.strip(' 　'))
    m = re.match(r'^(.+?)[\s　]*[（(](.+?)[)）]?$', s)
    nm, g = (m[1], m[2]) if m else (s, '')
    nm = re.sub(r'選手$', '', nm).strip(' 　').replace('郄', '髙')
    if re.search('欠場|棄権|不戦|試合|判定|大会|チーム', nm) or not 1 <= len(nm) <= 26:
        return None
    if re.search(r'[一-鿿ぁ-ゟ々]', nm):
        nm = re.sub(r'[\s　]+', '', re.sub(r'(?<=[ァ-ヶー])[ 　]+(?=[ァ-ヶ])', '・', nm))
    elif re.search(r'[ァ-ヶ]', nm):
        nm = re.sub(r'\s+', '・', PN.nf(nm))
    else:
        nm = re.sub(r'\s+', ' ', PN.nf(nm))
    g = re.sub(r'\s*/\s*(先鋒|次鋒|中堅|副将|大将)$', '', g.replace('／', '/'))
    return nm, PN.gym(PN.nf(g))


def bouts(L):
    """本文の行 → [(番号, 区分, (名前1, 所属1), (名前2, 所属2), 勝者, 決まり手の行, 続く※の行)]"""
    L = [re.sub(r'[\x00-\x1f\ufffc\u200b]', '', y) for x in L for y in x.split('\u2028')]   # 行の頭の見えない字・行の中の改行
    out, no, div, i = [], '', '', 0
    while i < len(L):
        x = L[i].strip(' 　')
        m = H1.match(x)
        if m:
            no, div = PN.nf(m[1]), PN.nf(m[2]).strip(' /【】[]<>')
            i += 1
            continue
        m = re.match(r'^[■◎◆★□▼]\s*(.*)$', x)
        if m:
            no, div = '', PN.nf(m[1]).strip(' /')
            i += 1
            continue
        if x and x[0] in M and len(x) > 2:
            y, j, mid = None, i + 1, []
            while j < min(i + 5, len(L)):
                z = L[j].strip(' 　')
                if z and z[0] in M and len(z) > 2:
                    y = z
                    break
                if H1.match(z):
                    break
                mid.append(z)
                j += 1
            if y:
                tail, q = [], j + 1
                while q < min(j + 4, len(L)) and not H1.match(L[q]) and L[q].strip()[:1] not in tuple(M) and not re.match('[■◎◆★□▼]', L[q]):
                    tail.append(L[q].strip())
                    q += 1
                w = {'ox': '1', 'xo': '2', 'dd': 'draw'}.get(PN.MARK[x[0]] + PN.MARK[y[0]], '')
                out.append((no, div, person(x[1:]), person(y[1:]), w, ' '.join(z for z in mid if not re.match(r'(?i)^(versus|vs\.?)$', z)), tail))
                i = j + 1
                continue
        elif no and i and H1.match(L[i - 1]) and not x.startswith('※') and len(x) < 60:   # 区分が次の行にある
            div = (div + ' ' + PN.nf(x)).strip()
        i += 1
    return out


def hilo(a, b):
    return f'{max(int(a), int(b))}-{min(int(a), int(b))}'


def method(me, tail, w):
    """(決まり手, R, 時間)。不戦なら None"""
    s = re.sub('[″”]', '"', re.sub('[′’]', "'", PN.nf(me.replace('　', ' ')))).replace('′', "'").replace('″', '"').replace("''", '"')
    s = re.sub(r'^(◎|■).*$', '', s)
    t = [PN.nf(x) for x in tail if x.startswith('※')]
    if '不戦' in s:
        return None
    m = re.search(r'(\d)\s*R', s)
    rd = m[1] if m else ''
    m = re.search(r"(\d{1,2})\s*(?:[:']|分)\s*(\d{2})", s)
    tm = f'{int(m[1])}:{m[2]}' if m else ''
    sc = re.search(r'(\d+)\s*-\s*(\d+)', re.sub(r'\([^)]*\)', '', s))
    hl = hilo(sc[1], sc[2]) if sc else ''
    note = t[0].lstrip('※').strip() if t and not t[0].startswith('※※') else ''

    def sub(x):
        return bool(PN.SUB.search(x)) and len(x) <= 24 and not re.search('選手|反則|出場停止|ポイント', x)

    if w == 'draw':
        return '引き分け' + (f'（ポイント{hl}）' if 'ポイント' in s and hl else f'（判定{hl}）' if re.fullmatch('[0-3]-[0-3]', hl) else ''), '', ''
    if re.search('失格|反則', s):
        return '反則', rd, tm
    if '棄権' in s:
        return '棄権', rd, tm
    if 'ドクター' in s:
        return 'TKO（ドクターストップ）', rd, tm
    cut = r"\d\s*R|\d+\s*[:'分]\s*\d+\s*[\"秒]?|延長"
    m = re.search(r'T?KO', s)
    if m:
        x = re.sub(r'T?KO|' + cut, ' ', s).strip(' ()/')
        x = x or (note if len(note) <= 20 and not re.search('選手|出場|レフェリーストップ$', note) else '')
        x = re.sub(r'^レフェリーストップ\s*\((.*)\)?$', r'\1', x).strip('() ')
        return m[0] + (f'（{x}）' if x and len(x) <= 20 else ''), rd, tm
    if re.search(r'レフ[ェリ]+ー判定', s):
        return 'レフェリー判定', '', ''
    if '判定' in s and not sub(s.replace('判定', '')):
        return ('延長' if '延長' in s else '') + '判定' + (hl if re.fullmatch(r'[0-5]-[0-5]', hl) else f'（{hl}）' if hl and int(hl.split('-')[0]) >= 15 else ''), '', ''
    if re.match(r'F\s*\d-\d', s):
        return '旗判定' + hl, '', ''
    p = re.search(r'(?:ポイント|^P|組技ポイント)\s*:?\s*(\d+)\s*-\s*(\d+)', s) or re.match(r'^(\d+)\s*-\s*(\d+)', s)
    if p and not sub(s):
        q = re.search(r'(?:アドバンテー?.?ジ|AD|A)\s*(\d+)\s*-\s*(\d+)', s)
        return 'ポイント' + hilo(p[1], p[2]) + (f'・アドバンテージ{hilo(q[1], q[2])}' if q else ''), '', ''
    x = re.sub(r'^(TS|S|テクニカル一本|一本)(?=[\s(]|[ァ-ヶ一-龥]|$)|' + cut, ' ', s).strip(' ()/・')
    x = re.sub(r'^(TS|S)\s+', '', x)
    x = x if sub(x) else note if sub(note) else ''
    if x:
        return f'一本（{x}）', rd, tm
    return '一本' if re.match(r'(TS|S\b|一本|テクニカル一本)', s) else '', rd, tm


def arts(L, posted, title):
    """1つの記事の大会ごとに (大会名, 日付, 会場, 試合)"""
    k = [i for i, x in enumerate(L) if re.match(r'^[［\[]\s*(大会名|大会|イベント名)\s*[］\]]', x)] or [0]
    for a, b in zip(k, k[1:] + [len(L)]):
        yield (*PN.meta(L[a:b], posted, title), bouts(L[a:b]))


def run(pages=2):
    evs, bts = A.read(os.path.join(OUT, 'events.tsv')), A.read(os.path.join(OUT, 'bouts.tsv'))
    have = {r['url'] for r in evs}
    n = 0
    for p in range(1, pages + 1):
        L = titles(get(f'{LIST}?p={p}'))
        print('一覧', p, len(L))
        for no, posted, title in L:
            u = f'http://blog.livedoor.jp/paraestra_news/archives/{no}.html'
            if u in have or not WANT.search(title) or '結果' not in title:
                continue
            for name, date, venue, B in arts(body(get(u)), posted, title):
                rows = []
                for mno, div, a, b, w, me, tail in B:
                    r = method(me, tail, w)
                    if a and b and w and r:
                        rows.append(dict(zip(A.BT, [no, mno, '', div, *a, *b, w, *r, ''])))
                if not (rows and date and WANT.search(name)):
                    continue
                evs.append(dict(zip(A.EV, [no, date, name, venue.replace(' / ', '・'), u])))
                bts += rows
                have.add(u)
                n += 1
                print('入れた', date, name, len(rows))
    os.makedirs(OUT, exist_ok=True)
    A.write(os.path.join(OUT, 'events.tsv'), A.EV, evs)
    A.write(os.path.join(OUT, 'bouts.tsv'), A.BT, bts)
    print('新しい大会', n)


if __name__ == '__main__':
    run(int(sys.argv[sys.argv.index('--pages') + 1]) if '--pages' in sys.argv else 2)
