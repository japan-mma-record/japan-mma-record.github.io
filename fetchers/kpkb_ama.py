"""九州プロキックボクシング（KPKB）のアマチュアキックボクシング九州大会の試合結果を自動で取り込む（作業E 15回目）。

読む所：公式 https://www.kyushuprokickboxing.info/ の「アマチュア」の結果の記事（本文に結果があるもの）と、記事から張られた結果の PDF（Google ドライブ）
書く所：data/mh_kpkb_ama/events.tsv・bouts.tsv（mh_* と同じ形、団体 kpkb_ama）。大会の番号は「y＋日付」。
勝者は ○◎×△ の印か「勝者：」の行で決め、判定の点の向きとも比べる。食い違えば勝者を空にする。中止・不戦勝は入れない。
選手の名前の読み（カタカナ）は、名前の後ろに続くものを切り離して使わない。

使い方: python3 fetchers/kpkb_ama.py [保存したページや PDF…]
  （自動のときは pip install pymupdf が要る。ブログは読みすぎると 429 になるので、新しい3つの記事だけ読む）
"""
import html
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_kpkb_ama')
SITE = 'https://www.kyushuprokickboxing.info'
W, L, D = '〇○◯◎⚪', '×✕✖☓✗', '△▲'
KANA = r'[ァ-ヶー・][ァ-ヶー・ 　]*'


def z(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s)).strip()


def who(s, kana_apart=False):
    """「○　※岡本　空来オカモト　ソラ」→（W/L/D/空, 名前）"""
    s = re.sub(r'\s+', ' ', s.replace('　', ' ').replace('？', '')).strip(' ：:')
    m = re.match(r'^([%s%s%s]?)\s*(.*)$' % (W, L, D), s)
    n2 = m[2].split(' ')
    if len(n2) == 2 and n2[0] == n2[1]:   # 「ミコト ミコト」は名前と読み
        m = {1: m[1], 2: n2[0]}
    k = 'W' if m[1] and m[1] in W else 'L' if m[1] and m[1] in L else 'D' if m[1] else ''
    n = re.sub(r'[※★☆]+', '', m[2]).strip()
    if not kana_apart:
        r = re.match(r'^(.+?) ?(%s)$' % KANA, n)
        if r and not re.fullmatch(KANA, n):
            n = r[1].strip()
        elif re.fullmatch(KANA, n) and ' ' in n:
            print('名前がカタカナだけ', n)
    n = S.name(n)
    q = re.sub('[・ ]', '', n)
    if len(q) > 5 and len(q) % 2 == 0 and q[:len(q) // 2] == q[len(q) // 2:]:   # 名前と読みが同じでつながっている
        i = c = 0
        while c < len(q) // 2:
            c += n[i] not in '・ '
            i += 1
        n = n[:i]
    return k, n


def key(n):
    return re.sub(r'[\s　・★☆※]', '', unicodedata.normalize('NFKC', n))


def bout(no, head, a, ga, b, gb, res, ev):
    """1試合分を mh_* の行にする。入れない試合は None"""
    res = re.sub('中 ?止', '中止', z(res))
    if re.search('不戦|中止|欠場|棄権', res + head):
        return None
    (k1, n1), (k2, n2) = a, b
    if not n1 or not n2:
        print('名前が読めない', ev, no, a, b, res)
        return None
    w = {'WL': '1', 'LW': '2', 'DD': 'draw', 'W': '1', 'L': '2'}.get(k1 + k2, '') if k1 else {'W': '2', 'L': '1'}.get(k2, '')
    res = re.sub(r'(勝者\s*:\s*)なし (?=\S)(?!.*ドロー)', r'\1', res)
    v = re.search(r'勝者\s*:\s*(.+?)(?:[()]|→|$| 判定)', res)
    dr = 'ドロー' in res or '引き分け' in res
    if v and not re.match('なし|ドロー', v[1].strip()):
        x = key(v[1])
        y = '1' if x == key(n1) else '2' if x == key(n2) else '?'
        if y == '?':
            print('勝者の名前が合わない', ev, no, n1, n2, '|', res)
            y = '' if not w else w
        if w and w != y:
            print('印と勝者が違う', ev, no, n1, n2, '|', res)
            w = ''
        else:
            w = y
    if dr:
        if w in ('1', '2'):
            print('印とドローが違う', ev, no, n1, n2, '|', res)
            w = ''
        else:
            w = 'draw'
    p = re.search(r'(?:判定\s*[:;/(]?\s*(?:[:]\s*)?)(\d)\s*[-ー−―]\s*(\d)', res)
    ko = bool(re.search('KO(?!G)', res))
    me = r = tm = ''
    if ko:
        me = 'TKO' if 'TKO' in res else 'KO'
        q = re.search(r'(\d)\s*R', res)
        r = q[1] if q else ''
        q = re.search(r'(?:(\d+)分)?\s*(\d+)秒', res)
        tm = f'{int(q[1] or 0)}:{int(q[2]):02d}' if q else ''
    elif '反則' in res:
        me = '反則'
    elif 'ノーコンテスト' in res:
        w, me = 'nc', 'ノーコンテスト'
    elif w == 'draw':
        me = '引き分け' + (f'（判定{p[1]}-{p[2]}）' if p else '')
    elif p:
        me = f'判定{max(p[1], p[2])}-{min(p[1], p[2])}'
    elif '判定' in res:
        me = '判定'
    if p and w in ('1', '2') and p[1] != p[2] and (p[1] > p[2]) != (w == '1'):
        print('印と点が逆', ev, no, n1, n2, w, '|', res)
        w = ''
    if p and not w and not k1 and not k2 and not v:
        print('勝者が無い', ev, no, n1, n2, res)
    if w == '' and not me:
        print('結果が無い', ev, no, n1, n2, res)
        return None
    q = re.search(r'(?:(90)秒|(\d)分)\s*[x×]?\s*(\d)\s*R', z(head))   # 見出しの試合時間「90秒x1R」「2分x2R」（延長は無い）。判定・引き分けは最後の R まで、1R だけの試合の KO は 1R（作業B 19回目）
    if q and me and not re.search('延長', head + res):
        if re.match('判定|引き分け', me) and (not r or r == q[3]):
            r, tm = q[3], tm or ('1:30' if q[1] else q[2] + ':00')
        elif ko and not r and q[3] == '1':
            r = '1'
    t = z(re.sub(r'[★●]|90秒.*$|110秒.*$|\d分\s*[x×]?\s*\d\s*R.*$|\d\d?\s*オンス.*$|\d\d?oz.*$', ' ', z(head)))
    return {'match_no': str(no), 'title': 'アマチュア ' + t, 'fighter1': n1, 'gym1': gy(ga), 'fighter2': n2, 'gym2': gy(gb),
            'winner': w, 'method': me, 'round': r, 'time': tm, 'rule': 'アマチュア（立ち技）'}


def gy(s):
    s = z(s)
    return '' if '勝者' in s else s


def pack(d, name, url, rows, ven='福岡・アクロス福岡'):
    sid = 'y' + d.replace('-', '')
    if not rows:
        return []
    return [({'sb_id': sid, 'date': d, 'name': name, 'venue': ven, 'url': url}, [dict(r, sb_id=sid) for r in rows])]


def ungym(s):
    return re.sub(r'^[(（]\s*|\s*[)）]$', '', s.strip())


def pdf(path, url):
    import pymupdf
    doc = pymupdf.open(path)
    L_ = []
    for i, pg in enumerate(doc):
        for b in pg.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                for s in l['spans']:
                    if s['text'].strip():
                        L_.append((i, s['bbox'][1], s['bbox'][0], s['bbox'][2], s['text']))
    tx = z(''.join(x[4] for x in L_))
    m = re.search(r'(20\d\d)\s*[年.]\s*(\d+)\s*[月.]\s*(\d+)\s*(?:日|開催)', tx)
    if not m:
        return []
    d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    if d == '2022-05-22':
        ls = [x.strip() for pg in doc for x in pg.get_text().split('\n') if x.strip()]
        return text(ls, url, d, 'KPKB アマチュアキックボクシング大会')
    n = re.search(r'(アマチュアキックボクシング九州大会)\s*(20\d\d)?\s*(vol\.?\s*\d+)?', tx)
    name = ' '.join(x for x in (n[1], n[2], (n[3] or '').replace(' ', '')) if x) if n else 'アマチュアキックボクシング九州大会'
    ven = '福岡・アクロス福岡'
    if '熊本大会' in tx:
        name, ven = 'アマチュアキックボクシング熊本大会', '熊本・フードパル熊本'
    # 同じ高さの字を1行にする
    L_.sort(key=lambda x: (x[0], x[1], x[2]))
    lines = []
    for x in L_:
        if lines and lines[-1][0][0] == x[0] and abs(lines[-1][0][1] - x[1]) <= 5:
            lines[-1].append(x)
        else:
            lines.append([x])
    for l in lines:
        l.sort(key=lambda x: x[2])
    bs = []
    for l in lines:
        t = ''.join(x[4] for x in l)
        h = re.match(r'^\s*▼\s*第\s*(\d+)\s*試合(の再試合)?(.*)$', z(t))
        if h:
            bs.append([int(h[1]) + (100 if h[2] else 0), h[3], []])
        elif re.match(r'^\s*(≪|＜|\d+\s*[/／]\s*\d+)', t):
            continue
        elif bs:
            bs[-1][2].append(l)
    rows = []
    for no, head, ls in bs:
        i = next((k for k, l in enumerate(ls) if any(z(x[4]).lower() == 'vs' for x in l)), None)
        if i is None:
            print('vs が無い', d, no, [x[4] for l in ls for x in l][:8])
            continue
        mid = next(x for x in ls[i] if z(x[4]).lower() == 'vs')
        if i and all(re.match('^[(（]', x[4].strip()) for x in ls[i] if x is not mid) and min(x[2] for x in ls[i - 1]) < mid[2] < max(x[2] for x in ls[i - 1]):
            # vs が所属の行にある形（2024-11-03）：前の行が名前
            ls[i - 1:i + 1] = [ls[i - 1] + [mid], [x for x in ls[i] if x is not mid]]
            i -= 1
        head += ' '.join(x[4] for l in ls[:i] for x in l)
        f = []
        for side in (0, 1):
            sp = [x[4] for x in ls[i] if x is not mid and (x[2] > mid[2]) == bool(side)]
            q = [x for x in sp if not re.match(r'^\s*[(（]?\s*※?[^：:]*の\s*勝者\s*[)）]?\s*$', x)]
            sp = q if any(len(x.strip()) > 1 for x in q) else sp
            j = ''.join(sp)
            # 「準決勝①の勝者」などの書き込みを除く（前に名前があればそれを、無ければ後ろの名前を使う）
            c = re.match(r'^(.*?)(?:※?《[^》]*》|★?トーナメント[^の]*|(?:[0-9０-９]+|[一二三準])回?[戦決][^の]*|小学生[^の]*|中学生[^の]*|一般[^の]*)の\s*勝者[：:\s　]*(.*)$', j)
            if c:
                k = re.match(r'^[%s%s%s]' % (W, L, D), c[1].strip())
                q = c[1].strip() if len(c[1].strip()) > 1 else ((k[0] if k else '') + c[2])
                f.append(who(q))
            elif len(sp) >= 2 and re.fullmatch(KANA, sp[-1].strip()):
                f.append(who(''.join(sp[:-1]), not re.fullmatch(KANA, sp[-2].strip())))
            else:
                f.append(who(re.sub(r'^([%s%s%s]?)\s*★?トーナメント[\s　]*.回戦[①-⑨]?' % (W, L, D), r'\1', j)))
        g, res = ['', ''], []
        for l in ls[i + 1:]:
            for x in l:
                t = x[4].strip()
                if re.search('判定|KO(?!G)|ＫＯ(?!Ｇ)|勝者|中　?止|ノーコン|反則|ドロー|不戦|中止|欠場|進出|棄権', t):
                    res.append(t)
                elif not res or x[1] - ls[i][0][1] < 25:
                    if x[1] - ls[i][0][1] < 25 and x[0] == ls[i][0][0]:
                        g[(x[2] + x[3]) / 2 > mid[2]] += x[4]
        for k in (0, 1):   # 印が所属の欄に入っている行
            m = re.match(r'^\s*([%s%s%s])\s*(.*)$' % (W, L, D), g[k])
            if m:
                g[k] = m[2]
                f[k] = (f[k][0] or who(m[1] + 'x')[0], f[k][1])
            g[k] = re.sub(r'[\s　]*※減点.*$', '', g[k])
        r = bout(no, head, f[0], ungym(g[0]), f[1], ungym(g[1]), ' '.join(res), d)
        if r:
            rows.append(r)
    return pack(d, name, url, rows, ven)


def text(ls, url, d, name, ven='福岡・アクロス福岡'):
    """記事の本文の形。「第N試合」から次の「第N試合」まで"""
    bs = []
    for x in ls:
        y = z(x)
        m = re.match(r'^(?:[【■▼]|\s)*(中止)?\s*第?\s*(\d+)\s*試合\s*(.*?)】?$', y)
        if m:
            bs.append([int(m[2]), (m[1] or '') + m[3], []])
        elif bs:
            bs[-1][2].append(x.strip())
    rows = []
    for no, head, b in bs:
        i = next((k for k, x in enumerate(b) if re.match(r'^(vs|VS|ＶＳ)', x.strip())), None)
        if i is None:
            if '中止' not in head:
                print('vs が無い', d, no, b[:5])
            continue

        def side(q):
            """（頭の行, 選手の行…）→ 名前・所属・余り"""
            j = ' '.join(q)
            m = re.match(r'^(.*?)\s*[(（]([^()（）]*(?:[(（][^()（）]*[)）][^()（）]*)*)[)）]?(.*)$', j)
            return (who(m[1]), m[2].strip(), m[3]) if m else (who(j), '', '')
        pre = [x for x in b[:i] if not re.match(r'^[-━─]+$', x)]
        # 名前の行は「（所属）」か印で始まる行から
        s = next((k for k, x in enumerate(pre) if x[0] in W + L + D), None)
        if s is None:
            s = len(pre) - (2 if len(pre) >= 2 and re.match('^[(（]', pre[-1]) else 1)
        head += ' ' + ' '.join(pre[:s])
        rest = []
        for x in b[i + 1:]:
            if re.match(r'^━', x) or re.match('^[≪＜]', x):
                break
            rest.append(x)
        c = next((k for k, x in enumerate(rest) if re.match(r'^-+$|^★?勝者|^★', x)), len(rest))
        A, B = side(pre[s:]), side(rest[:c])
        res = re.sub(r'^(vs|VS|ＶＳ)\s*', '', b[i]) + ' ' + A[2] + B[2] + ' ' + ' '.join(re.sub(r'[（(]★.*$', '', x) for x in rest[c:] if not re.match('^-+$', x))
        if '◎' in ' '.join(pre[s:] + rest[:c]) and d == '2022-05-22' and 'KO' not in res:
            res += ' KO'
        elif d == '2022-05-22' and 'KO' not in z(res):
            res += ' 判定'
        r = bout(no, head, A[0], A[1], B[0], B[1], res, d)
        if r:
            rows.append(r)
    return pack(d, name, url, rows, ven)


def page(t, url):
    ls = S.lines(t)
    i = next((k for k, x in enumerate(ls) if re.search(r'20\d\d年\s*\d+月\s*\d+日', z(x))), None)
    if i is None or not re.search('アマチュア|マチュア', ''.join(ls[:i + 1])):
        return []
    m = re.search(r'(20\d\d)年\s*(\d+)月\s*(\d+)日', z(ls[i]))
    d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    a = z(' '.join(ls[:i + 8]))
    n = re.search(r'アマチュアキックボクシング(?:「福岡」|福岡|熊本|九州)大会\s*(?:20\d\d)?\s*(?:vol\.?\s*\d+)?', a)
    name = re.sub(r'大会\s*(?=20)', '大会 ', re.sub('「福岡」', '福岡', n[0])).strip() if n else 'KPKB アマチュア交流大会'
    v = re.search(r'会場\s*[/:】]?\s*([^\s(]+)', a)
    ven = '福岡・アクロス福岡' if 'アクロス福岡' in a else v[1] if v else ''
    return text(ls[i + 1:], url, d, name, ven)


def get(u, raw=False):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': S.UA}), timeout=90).read()
    return r if raw else r.decode('utf-8', 'replace')


def main():
    a, got = sys.argv[1:], []
    for p in a:
        b = os.path.basename(p)
        if p.endswith('.pdf'):
            got += pdf(p, 'https://drive.google.com/file/d/' + re.search(r'_id_(.+)\.pdf', b)[1] + '/view')
        else:
            t = open(p, encoding='utf-8').read()
            u = re.search(r"<link[^>]+rel=['\"]canonical['\"][^>]*>", t)
            u = u and re.search(r"href=['\"]([^'\"]+)", u[0])
            got += page(t, u[1] if u else SITE)
    if not a:
        f = get(SITE + '/feeds/posts/summary?max-results=40')
        us = []
        for e in re.findall(r'(?s)<entry>(.*?)</entry>', f):
            t = re.search(r'(?s)<title[^>]*>(.*?)</title>', e)
            u = re.search(r"<link rel=['\"]alternate['\"][^>]*href=['\"]([^'\"]+)", e)
            if t and u and 'アマチュア' in t[1] and '結果' in t[1] and '計量' not in t[1]:
                us.append(u[1])
        for u in us[:3]:
            time.sleep(15)
            try:
                t = get(u)
            except OSError as e:
                print('読めない', u, e)
                continue
            g = page(t, u)
            for i in ([] if g else sorted(set(re.findall(r'drive\.google\.com/file/d/([\w-]+)', html.unescape(t))))):
                time.sleep(5)
                try:
                    q = f'/tmp/kpkb_{len(got)}.pdf'
                    with open(q, 'wb') as w:
                        w.write(get('https://drive.google.com/uc?export=download&id=' + i, True))
                    g += pdf(q, u)
                except Exception as e:   # 募集の紙など、結果でない PDF もある
                    print('読めない PDF', i, e)
            got += g
        if not us:
            print('新しい結果の記事は無い')
            return
    best = {}
    for ev, rows in got:
        if ev['sb_id'] not in best or len(rows) > len(best[ev['sb_id']][1]):
            best[ev['sb_id']] = (ev, rows)
    save(OUT, [x for x in best.values() if x[1]])


if __name__ == '__main__':
    main()
