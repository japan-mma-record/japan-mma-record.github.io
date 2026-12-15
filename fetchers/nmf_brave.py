"""東北格闘技連合会（岩手・盛岡）のアマチュア大会「BRAVE」の公式の結果を自動で取り込む（作業E 14回目）。

読む所：公式ブログ https://nmf.jugem.jp/ の「BRAVE-58- 試合結果」の記事（大会の日と会場）と、そこからリンクした PDF（http://nmfight.web.fc2.com/nmf/58result.pdf）
書く所：data/mh_nmf_brave/events.tsv・bouts.tsv（mh_* と同じ形、団体 tohoku_brave）。大会の番号は「57」などの回。
  BRAVE-8〜57 は、21・26・28・32 のほかは前に手で入れてある（data/core の e19901〜e20120 など）ので、自動では 58 から取り込む。
  21・26・28・32 はブログの本文に結果がある古い形（parse_text。ジムは（H）などの略称で、記事の最後に一覧がある）。一度だけ取り込んだ。
PDF の形：1ページが左右2列。左右に分けて pdftotext -layout で読む。「第 1 試合 アマキック公式戦 ライト級 2分×2R」の次の行に「〇 名前 ジム 3-0 × ＊名前 ジム」。
柔術交流戦は別の PDF（58bjjresult.pdf など）なので、ここでは読まない。

使い方: python3 fetchers/nmf_brave.py [--text 保存したブログのページ…]
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_nmf_brave')
BLOG = 'https://nmf.jugem.jp/'
FIRST = 58
MARK = '○×△▲'


def z(s):
    s = unicodedata.normalize('NFKC', s.replace('〇', '○').replace('◯', '○').replace('−', '-').replace('～', '〜'))
    return re.sub(r'\s+', ' ', s).strip()


def rule(t):
    return 'グラップリング' if re.search('グラップリング|G-?rule|Gルール', t) else '柔術' if '柔術' in t else 'MMA' if 'MMA' in t else '空道・その他' if '空手' in t else 'キック'


def result(r, w):
    """「3-0」「1R KO」「2R 三角締め」→（決まり手, R）"""
    r = re.sub(r'^EX\b', '延長', re.sub(r'\s*\*.*$|^VS$', '', z(r)))
    p = re.search(r'(\d)\s*-\s*(\d)', r)
    n = re.match(r'(\d)\s*R\s*(.*)$', r)
    if w == 'draw':
        return '引き分け' + ('（判定%s-%s）' % (max(p[1], p[2]), min(p[1], p[2])) if p else ''), ''
    if p:
        return ('延長' if '延長' in r else '') + '判定%s-%s' % (max(p[1], p[2]), min(p[1], p[2])), ''
    k = (n[2] if n else r).strip()
    if re.fullmatch('T?KO|反則|失格', k):
        return k, n[1] if n else ''
    if re.fullmatch('(?:延長 ?)?判定|一本', k):
        return k.replace(' ', ''), n[1] if n else ''
    return '一本（%s）' % k if k else '', n[1] if n else ''


def row(sid, no, t, a, b, r, rl=None):
    """a・b ＝（印, 名前, ジム）"""
    m1, m2 = a[0].replace('▲', '△'), b[0].replace('▲', '△')
    w = 'draw' if '△' in (m1, m2) else '1' if m1 == '○' or m2 == '×' and not m1 else '2' if m2 == '○' or m1 == '×' and not m2 else ''
    if m1 == m2 and w != 'draw' or not w:
        print('勝敗が読めない', sid, no, t, a, b, r)
        return None
    me, rd = result(r, w)
    return {'sb_id': sid, 'match_no': str(no), 'label': '', 'title': t, 'fighter1': S.name(z(a[1])), 'gym1': z(a[2]), 'fighter2': S.name(z(b[1])), 'gym2': z(b[2]), 'winner': w, 'method': me, 'round': rd, 'time': '', 'video': '', 'rule': rl or rule(t)}


def parse_pdf(halves, sid):
    """左右に分けて読んだ文字から試合の一覧"""
    rows = []
    for txt in halves:
        ls = [x for x in re.sub(r'<?王者>?|挑戦者', ' ', txt.replace('〇', '○').replace('◯', '○').replace('✕', '×').replace('▲', '△')).split('\n') if x.strip()]
        for i, x in enumerate(ls):
            h = re.match(r'^\s*第\s*(\d+)\s*試合\s+(.*)$', z(x))
            if not h or i + 1 >= len(ls):
                continue
            t = re.sub(r'\s*\d分(?:\d+秒)?×.*$', '', h[2]).strip()
            y = re.sub(r'[＊*](?=[^ 　]*\S+[ 　]\S|\S)(?!タオル)', '', ls[i + 1].replace('　', ' '))
            c = [p for p in re.split(r' {2,}', re.sub(r'\s*([○×△]) +', r'  \1@', re.sub(r'(?<=\d)\.(?=-\d)', '', y)).strip()) if p]
            # 結果の列（3-0・1R KO・ドロー …）で左右に分ける
            k = next((j for j, p in enumerate(c) if re.match(r'^(?:\d\s*-\s*\d|\d\s*R\b|EX \d|ドロー|判定|一本|KO|TKO|反則|延長|勝敗|不戦|VS$|キムラ|チョーク|フットロック|アーム|スリーパー|ギロチン|.*(?:固め|十字|絞め|締め|ロック|チョーク)$)', z(p))), None)
            if k is None or k == 0 or k + 1 >= len(c):
                print('読めない試合', sid, h[1], y)
                continue
            rr = re.match(r'^(.*?)\s*([○×△]@.*)?$', c[k])
            L, R = c[:k], ([rr[2]] if rr[2] else []) + c[k + 1:]

            def side(v):
                s = '  '.join(v)
                m = re.match(r'^([○×△])?@?(.+?)(?: {2,}(.+))?$', s)
                n, g = m[2], m[3] or ''
                if not g:   # 名前とジムの間が1つの空白（「リアン・マハルディカ チアフル」「木村 賢太郎 拳武會」）
                    q = n.split(' ')
                    n, g = (q[0], ' '.join(q[1:])) if len(q) == 2 else (' '.join(q[:2]), ' '.join(q[2:]))
                return m[1] or '', n, re.sub(r'\s*/\S+$', '', g)
            if re.search('勝敗|不戦', rr[1]) or not R:
                continue
            q = row(sid, int(h[1]), t, side(L), side(R), rr[1])
            if q:
                rows.append(q)
    return sorted(rows, key=lambda r: int(r['match_no']))


def fetch(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': S.UA}), timeout=60).read()


def get(u):
    return fetch(u).decode('euc_jp', 'replace')   # ブログは EUC-JP


def halves(pdf, f=0.5):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'a.pdf')
        open(p, 'wb').write(pdf)
        i = subprocess.run(['pdfinfo', p], capture_output=True, text=True).stdout
        W, H = (int(float(x)) + 1 for x in re.search(r'Page size:\s*([\d.]+) x ([\d.]+)', i).groups())
        if 'Page rot:        90' in i or 'Page rot:        270' in i:
            W, H = H, W
        w = int(W * f)
        return [subprocess.run(['pdftotext', '-layout', '-x', str(x), '-y', '0', '-W', str(v), '-H', str(H), p, '-'], capture_output=True, text=True).stdout for x, v in ((0, w), (w, W - w))]


def best(pdf, sid):
    """左右の境は回によって少しずれるので、ジムまで読めた試合がいちばん多い分け方を使う"""
    return max((parse_pdf(halves(pdf, w), sid) for w in (0.5, 0.48, 0.46, 0.52, 0.54)), key=lambda rs: sum(bool(r['gym1'] and r['gym2']) for r in rs))


def parse_text(ls, sid):
    """古い形：ブログの本文"""
    ls = [z(re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x)) for x in ls]
    ls = [x for x in ls if x]
    end = next((i for i, x in enumerate(ls) if re.search('聖域】|最優秀選手賞', x)), len(ls))
    G = {m[1]: m[2] for x in ls for m in [re.match(r'^\((\S+?)\)(.+?)(?:/\S+)?$', x)] if m}
    G['FREE'] = G['フリー'] = G['弘'] = ''   # （弘）は一覧に無い
    FG = r'([○×▲△]?)\s*(.+?)\s*\(([^()]+)\)\s*([○×▲△]?)'
    rows = []
    for i, x in enumerate(ls[:end]):
        h = re.match(r'^\*?\s*(\d+)\.\s*(.+)$', x)
        if not h:
            continue
        body = []
        for y in ls[i + 1:end]:
            if re.match(r'^\*?\s*\d+\.\s', y):
                break
            body.append(y)
        one = re.match('^' + FG + r'\s*(\d ?- ?\d|\d ?R ?(?:T?KO|腕十字|膝固め)|ドロー)\s*' + FG + '$', body[0]) if body else None
        if one:
            a, b, r = (one[1] or one[4], one[2], one[3]), (one[6] or one[9], one[7], one[8]), one[5]
        elif len(body) >= 3:
            A, B = (re.match(r'^\*?([○×▲△]?)\s*(.+?)\s*\(([^()]+)\)', body[k]) for k in (0, 2))
            if not A or not B:
                print('読めない試合', sid, x, body[:3])
                continue
            a, b, r = A.groups(), B.groups(), body[1]
        else:
            print('読めない試合', sid, x, body)
            continue
        if '勝敗' in r or re.search('エキ', h[2]):
            continue
        if not any((a[0], b[0])):
            continue
        a, b = ((m, re.sub(r'^\*', '', n), G.get(g, g)) for m, n, g in (a, b))
        r = re.sub(r'(?<=\dR)(?=\S)', ' ', r.replace('drew', 'draw'))
        q = row(sid, int(h[1]), h[2], a, b, '' if r in ('draw', 'ドロー') else r)
        if q:
            rows.append(q)
    seen, out = set(), []   # 同じ番号が2回ある（BRAVE-26 の 25・26）
    for q in rows:
        while q['match_no'] in seen:
            q['match_no'] = str(int(q['match_no']) + 100)
        seen.add(q['match_no'])
        out.append(q)
    return out


def event(no, text, url):
    d = re.search(r'(20\d\d)年(\d+)月(\d+)日\S*\s*([^\n]*)\n?([^\n]*)', text)
    v = d[4].strip() or d[5].strip()
    v = re.sub(r'\s*柔道場|剣道場', '', z(v)) if re.search('館', v) else ''
    return {'sb_id': str(no), 'date': '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])), 'name': '東北格闘技連合会「BRAVE-%s」' % no, 'venue': '岩手・' + v if v else '', 'url': url}


def main():
    page = get(BLOG)
    got = []
    for m in sorted({(int(b), a.replace('http:', 'https:')) for a, b in re.findall(r'<a [^>]*href="(https?://nmf\.jugem\.jp/\?eid=\d+)"[^>]*>\s*(?:<[^>]+>\s*)*BRAVE-(\d+)-\s*試合結果', page)}):
        if m[0] < FIRST:
            continue
        h = get(m[1])
        t = '\n'.join(S.lines(h))
        p = re.search(r'http://nmfight\.web\.fc2\.com/nmf/%d[a-z_]*result[^"/]*\.pdf' % m[0], h)
        if not p:
            print('結果の PDF がまだない', m)
            continue
        t = t[re.search(r'BRAVE-%d-\s*試合結果' % m[0], t).start():]
        rows = best(fetch(p[0]), str(m[0]))
        if len(rows) < 20:
            print('読めた試合が少ないので書かない（PDF の形が変わったかもしれない）', m, len(rows))
            continue
        got.append((event(m[0], t, m[1]), rows))
        time.sleep(1)
    if got:
        save(OUT, got)
    else:
        print('新しい結果はまだない')


if __name__ == '__main__':
    main()
