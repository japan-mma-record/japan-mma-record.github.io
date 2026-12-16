"""アマチュアパンクラス（JMMAF。〇〇ケージファイト・マーシャルワールド杯・全日本選手権など）の新しい大会の全試合を、パンクラス公式のアマチュアの「試合結果」の記事の PDF から自動で取り込む（作業E 17回目）。

読む所：https://www.pancrase.co.jp/amateur/category/result/ の1ページ目の「【試合結果】2026年X月X日（日）大会名：会場」の記事と、そこからつながる seesaawiki の PDF。
書く所：data/mh_jmmaf/events.tsv・bouts.tsv（build.py の mh_* と同じ形。sb_id は日付）。
PDF の形は2つ：
  ・トーナメント表：線の太さで勝った方が分かる（fetchers/jmmaf_pdf.py の run）。決まり手（「2R0:26」「TKO」「2R UD」「3R 3-0」「2R1:21 AB」）は、その試合の縦の線のすぐ左にある。
  ・ワンマッチ：「第3試合」の下の1行「奥津佳祐（禅道会横浜）判定0-3◯西村篤志（和術慧舟會Sinz）」「○が勝った方」。見出しの「YouthBルール 4分1R」「52kg」が区分。
2025年までの大会と2026年の大会（12月6日まで）は、前から data/core と data/gap_bouts にあるので読まない（FROM より後の日付の大会だけ）。
線から勝った方が分からない試合・名前の読めない試合があるときは、その試合だけ飛ばす。読めた試合が半分より少ない大会は入れない（ログに出る）。

使い方: python3 fetchers/jmmaf.py               新しい大会
        python3 fetchers/jmmaf.py ファイル.pdf   1つの PDF を読んで画面に出す（調べもの用）
"""
import html
import io
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k1_ama as A   # noqa: E402  get・read・部首の字の直し

OUT = os.path.join(A.ROOT, 'data', 'mh_jmmaf')
LIST = 'https://www.pancrase.co.jp/amateur/category/result/'
FROM = '2026-12-07'
TECH = {'AB': 'アームバー', 'AL': 'アームロック', 'KB': 'ニーバー', 'RNC': 'リアネイキッドチョーク', 'GC': 'ギロチンチョーク', 'AK': 'アンクルホールド'}
N = A.N


def method(s):
    """「2R0:26 TKO」「2R UD」「3R 3-0」「1R1:22アームバー」「0:46 RNC」→ (決まり手, R, 時間)。不戦は None"""
    s = re.sub(r'\s+', ' ', N(s)).strip()
    if re.search(r'WO\b|不戦|欠場|棄権', s):
        return None
    r = re.search(r'(?<![\d:])(\d|EX) ?R(?!NC)', s)
    t = re.search(r'(\d{1,2}):(\d\d)', s)
    r, t = (r[1] if r and r[1] != 'EX' else ''), '%d:%s' % (int(t[1]), t[2]) if t else ''
    k = re.sub(r'(?<![\d:])(?:\d|EX) ?R(?!NC)|\d{1,2}:\d\d', ' ', s).strip()
    q = re.search(r'(\d)-(\d)', k)
    if q:
        return '判定%s-%s' % (max(q[1], q[2]), min(q[1], q[2])), r, t
    if re.search(r'\bUD\b', k):
        return '判定3-0', r, ''
    if re.search(r'\bSD\b|\bMD\b', k):
        return '判定2-1' if 'SD' in k else '判定2-0', r, ''
    m = re.search(r'T?KO', k)
    if m:
        return m[0], r, t
    k = TECH.get(k, k).strip(' ()')
    if k in ('判定', '反則', '失格', 'ドロー', ''):
        return k if k != 'ドロー' else '引き分け', r, t
    return '一本（%s）' % k, r, t


ONE = re.compile(r'^(.+?)\((.*?)\)\s*([○]?)\s*(判定\s*\d-\d|[^○()]*?)\s*([○]?)\s*([^○()\d:]+?)\((.*?)\)?$')
SPL = re.compile(r'^((?:\d ?R(?!NC)\s*)?(?:判定\s*(?:\d-\d)?|\d{1,2}:\d\d\s*(?:T?KO|RNC|AB|AL|KB|UD|SD|[ァ-ヶー一-龥]*?(?:バー|ロック|チョーク|固め|絞め|十字|ホールド|スープレックス|スタンプ|反則))|T?KO|ドロー|引き分け|\d-\d))\s*(.*)$')


def onematch(lines, st):
    """ワンマッチのページの行 → 試合"""
    L = sorted(lines, key=lambda l: (round(l[2] / 4), l[0]))
    out, bad, cls = [], [], ''
    rule, dur = st.get('rule', ''), st.get('dur', '')   # 前のページから続く見出し
    for x0, _, _, t in L:
        t = N(t).replace('◯', '○').replace('〇', '○').strip()
        if re.fullmatch(r'\S{0,12}ルール\S{0,6}', t):
            rule = st['rule'] = t
        elif re.fullmatch(r'\d分\d?R\S*', t):
            dur = st['dur'] = t
        elif re.fullmatch(r'\S{0,12}(?:\d ?kg\S*|級\S*)', t, re.I):
            cls = t
        if '(' not in t or not re.match(r'^[^(]{1,24}\(', t):
            continue
        m = re.match(r'^([^(○]+)\(([^)]*)\)(.*)$', t)
        z = m[3].strip()
        a = z.startswith('○')
        z = z.lstrip('○ ')
        q = SPL.match(z)
        if not q:
            if re.search(r'判定|\d:\d\d|KO|○', t):
                bad.append(t)
            continue
        z2 = q[2].strip()
        b = z2.startswith('○')
        r2 = re.match(r'^([^(]+?)\s*(?:\((.*?)\)?)?$', z2.lstrip('○ '))
        me = method(q[1])
        if not r2 or me is None:
            continue
        w = '1' if a and not b else '2' if b and not a else 'draw' if re.search('ドロー|引き分け', q[1]) else ''
        if not w:
            bad.append(t)
            continue
        out.append(dict(title=' '.join(v for v in (rule, cls) if v), fighter1=A.nm(m[1]), gym1=m[2].strip(), fighter2=A.nm(r2[1]), gym2=(r2[2] or '').strip(), winner=w,
                        method=me[0], round=me[1] or ('1' if re.search('分1R', dur) else ''), time=me[2]))
    return out, bad


def parse(path):
    import jmmaf_pdf as J
    import pdfplumber
    res = J.run(path)
    out, bad, st, big = [], [], {}, ''
    with pdfplumber.open(path) as d:
        for pi, p in enumerate(d.pages, 1):
            L = [(a, b, y, N(t)) for a, b, y, t in J.lines(p)]
            page = [r for r in res if r[0] == pi and r[4][0] not in ('?', '??') and r[5][0] not in ('?', '??')]
            if any(re.search(r'第\d+試合', t) for *_, t in L) and len(page) < 2:
                o, b = onematch(J.lines(p), st)
                out += o
                bad += b
                continue
            new = next((t for _, _, y, t in sorted(L, key=lambda l: l[2])[:8] if re.search(r'クラスルール', t)), '')
            big = re.sub(r'トーナメント|ワンマッチ', '', new).strip() if new and len(new) < 30 else big
            xs = sorted({r[1] for r in page})
            for r in [r for r in res if r[0] == pi]:
                _, x, oy, cls, a, b, w = r[:7]
                if r not in page or not w or '?' in a[0] + b[0] or any(not q[1] and len(q[0]) > 12 for q in (a, b)):   # 最後は名前と所属の境目が読めないもの
                    bad.append('%d %s %s %s %s' % (pi, cls, a[0], b[0], w))
                    continue
                mt = sorted((l for l in L if oy - 13 < l[2] < oy + 4 and x - 140 < l[0] and l[1] < x + 4 and re.search(r'\dR|\d-\d|\d:\d\d|KO|UD|SD|MD|^(?:AB|AL|WO|RNC|KB)$|不戦|判定|バー|ロック|絞|チョーク|固め', l[3])
                             and not re.search(r'[(（]', l[3])), key=lambda l: l[0])
                # 同じ高さに前の試合の決まり手がある事は無いが、左の列の所属（「ALLIANCE」など）を拾わないよう、一番右の R か時間から後だけを使う
                k = max((i for i, l in enumerate(mt) if re.search(r'\dR|\d:\d\d', l[3])), default=0)
                me = method(' '.join(l[3] for l in mt[k:])) if mt else ('', '', '')
                if me is None:
                    continue
                rd = '決勝' if x == max([q[1] for q in page if q[3] == cls]) else ''
                out.append(dict(title=' '.join(v for v in (big, N(cls), 'トーナメント', rd) if v), fighter1=A.nm(a[0]), gym1=N(a[1]).strip(), fighter2=A.nm(b[0]), gym2=N(b[1]).strip(), winner=str(w),
                                method=me[0], round=me[1], time=me[2], _x=(pi, x, oy)))
    return out, bad


def main():
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            o, b = parse(f)
            for r in o:
                print(*(r.get(k, '') for k in A.BTH if k in r), sep=' | ')
            print(len(o), '試合 読めない', len(b), b[:5])
        return
    E = {e['sb_id']: e for e in A.read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in A.read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    t = A.get(LIST).decode('utf-8', 'replace')
    L = [(u, re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip()) for u, x in re.findall(r'(?s)<a[^>]*href="(https://www\.pancrase\.co\.jp/amateur/%[^"]+)"[^>]*>(.*?)</a>', t)]
    L = [(u, x) for u, x in L if '試合結果' in x and re.search(r'20\d\d年\d+月\d+日', N(x))]
    if not L:
        sys.exit('一覧が読めない')
    for u, x in dict(L).items():
        x = N(x)
        d = re.search(r'(20\d\d)年(\d+)月(\d+)日(?:\(.{1,3}?\)|日)?\s*(.*)$', x)
        date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
        i = date.replace('-', '')
        if date < FROM or i in E:
            continue
        name, _, ven = d[4].rpartition(':')
        name, ven = (name or ven).strip(), ven.strip() if name else ''
        pg = A.get(u).decode('utf-8', 'replace')
        rows, bad = [], []
        for p in dict.fromkeys(re.findall(r'href="(https?://image\d*\.seesaawiki\.jp/[^"]+?\.pdf)"', pg)):
            time.sleep(1)
            b = A.get(p)
            if b.startswith(b'%PDF'):
                o, g = parse(io.BytesIO(b))
                rows += o
                bad += g
        print(date, name, ven, len(rows), '試合 読めない', len(bad), bad[:6])
        if not rows or len(bad) > len(rows):
            continue
        E[i] = dict(sb_id=i, date=date, name=re.sub(r'\s+', ' ', name), venue=ven, url=u)
        B[i] = [dict(r, sb_id=i, match_no=str(n), rule='MMA') for n, r in enumerate(rows, 1)]
    os.makedirs(OUT, exist_ok=True)
    order = sorted(E.values(), key=lambda e: e['date'])
    for p, h, rs in (('events.tsv', A.EVH, order), ('bouts.tsv', A.BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))


if __name__ == '__main__':
    main()
