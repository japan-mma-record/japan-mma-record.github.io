"""JBJJF の旧公式サイト bjjfj.com（2007〜2012年。今は無い。web.archive.org に残る）のトーナメント表（Excel から書き出した HTML）を読む（作業M 2026-12-17）

表は大会の前のもので、勝ち上がりは書かれていない。罫線から勝ち上がりの木を作り、fetchers/jbjjf_old_bracket.py が読む形
（[[区分, [名前…], 木か null, 「1回戦の敗者」の枠の位置か null], …]）の JSON にする。試合にするのは jbjjf_old_bracket.py（公式の順位と合わせる）。
使い方：python3 fetchers/bjjfj_html.py <index.tsv と N.bin のフォルダ> <出力フォルダ>
  index.tsv は「番号 TAB web.archive.org の住所」。<出力フォルダ> に「<年>__wb_…__….json」と src.json（もとの住所）を書く。
  そのあと python3 fetchers/jbjjf_old_bracket.py <出力フォルダ> --save
"""
import collections, html, json, os, re, sys, unicodedata

nk = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or '')).strip()


def grid(b):
    t = b.decode('cp932', 'replace')
    css = {}
    for m in re.finditer(r'\.(xl\w+)\s*\{(.*?)\}', t, re.S):
        d = {}
        for k, v in re.findall(r'border(-\w+)?\s*:\s*([^;]+);', m[2]):
            w = re.search(r'([\d.]+)pt', v)
            w = float(w[1]) if w else 0
            for s in ((k[1:],) if k else ('top', 'right', 'bottom', 'left')):
                d[s] = w
        css[m[1]] = d
    tb = re.search(r'<table.*</table>', t, re.S | re.I)
    if not tb:
        return [], {}
    occ, cells, r = {}, [], 0
    for tr in re.split(r'(?i)<tr\b', tb[0])[1:]:
        c = 0
        for m in re.finditer(r'(?is)<td\b([^>]*)>(.*?)</td>', tr):
            while (r, c) in occ:
                c += 1
            n = lambda k: int((re.search(k + r'\s*=\s*[\'"]?(\d+)', m[1], re.I) or [0, 1])[1])
            cs, rs = n('colspan'), n('rowspan')
            cl = (re.search(r'class\s*=\s*[\'"]?(\w+)', m[1], re.I) or [0, ''])[1]
            x = nk(html.unescape(re.sub(r'(?s)<!--.*?-->|<[^>]+>', '', m[2])))
            for i in range(r, r + rs):
                for j in range(c, c + cs):
                    occ[(i, j)] = len(cells)
            cells.append((r, c, rs, cs, css.get(cl, {}), x))
            c += cs
        r += 1
    return cells, occ


def charts(b):
    cells, occ = grid(b)
    H, V = set(), set()   # 太い罫線：H(y, 列)＝y 行の上の横線、V(x, 行)＝x 列の左の縦線
    for r, c, rs, cs, d, x in cells:
        if c == 0:
            continue
        for j in range(c, c + cs):
            if 1.4 < d.get('top', 0): H.add((r, j))
            if 1.4 < d.get('bottom', 0): H.add((r + rs, j))
        for i in range(r, r + rs):
            if 1.4 < d.get('left', 0): V.add((c, i))
            if 1.4 < d.get('right', 0): V.add((c + cs, i))
    head = [(r, x) for r, c, rs, cs, d, x in cells if c == 0 and re.search(r'(級|クラス|無差別|以上)$', x)]
    at = {(r, c): x for r, c, rs, cs, d, x in cells}
    last = max([r for r, *_ in cells] or [0]) + 1
    out = []
    for k, (r0, div) in enumerate(head):
        r1 = head[k + 1][0] if k + 1 < len(head) else last
        n = next((int(m[1]) for c in range(1, 9) for m in [re.match(r'(\d+)\s*人$', at.get((r0, c), ''))] if m), None)
        if n is None:
            continue
        ent, slot = [], None
        r = r0 + 1
        while r < r1:
            x = at.get((r, 0), '')
            if x:
                if '敗者' in x:
                    slot = len(ent)
                else:
                    ent.append((r + 1, re.sub(r'\s*\([ァ-ヶー・\s]+\)|^[※★☆\s]+', '', x).strip()))
                r += 2
            else:
                r += 1
        if slot == 3 and len(ent) == 3:   # 2007年の表は「1回戦の敗者」の枠が3人目の下（中身は同じ：1回戦の敗者と3人目が戦う）
            slot = 2
        tr = None
        if slot is None and len(ent) > 2:
            pool = [(y, y, i) for i, (y, _) in enumerate(ent)]   # (いちばん上の行, いちばん下の行, 選手の番号か組)
            seg = []
            for x in sorted({v[0] for v in V}):
                ys = sorted(i for q, i in V if q == x and r0 < i < r1)
                while ys:
                    a = e = ys.pop(0)
                    while ys and ys[0] == e + 1:
                        e = ys.pop(0)
                    seg.append((x, a, e + 1))
            for x, a, e in seg:
                u, v = [p for p in pool if p[0] <= a <= p[1]], [p for p in pool if p[0] <= e <= p[1]]
                if len(u) != 1 or len(v) != 1 or u == v:
                    continue
                o = [y for y in range(a + 1, e) if (y, x) in H]
                pool = [p for p in pool if p not in (u[0], v[0])] + [(o[0], o[0], [u[0][2], v[0][2]]) if len(o) == 1 else (a + 1, e - 1, [u[0][2], v[0][2]])]   # 横線の無い表は、たて線のあいだのどこかから次の回戦へ出る
            tr = pool[0][2] if len(pool) == 1 else None
        out.append((div, n, [e[1] for e in ent], tr, slot))
    return out


def main():
    src, res, bad = {}, collections.OrderedDict(), []
    for l in open(os.path.join(sys.argv[1], 'index.tsv'), encoding='utf-8'):
        i, u = l.split('\t')[:2]
        f = os.path.join(sys.argv[1], i + '.bin')
        m = re.match(r'http://web\.archive\.org/web/(\d+)id_/(.+)$', u)
        if not m or not os.path.exists(f) or 'entry_list' in u:
            continue
        p = re.sub(r'^https?://[^/]+/', '', m[2])
        y = re.search(r'20\d\d|07', p)[0]
        y = '2007' if y == '07' else y
        one = re.search(r'/((?:Adult|Master|Senior\d|Juvenil|Infant|Mirin|All_|Feminino|Premirin)\w*)\.htm$', p)   # 区分ごとのページは、大会のフォルダごとに1つにまとめる
        key = '%s__wb_%s__%s' % (y, re.sub(r'[\W_]+', '_', os.path.dirname(p)), 'all' if one else re.sub(r'[\W_]+', '_', os.path.basename(p)))
        src.setdefault(key, 'https://web.archive.org/web/%s/%s' % (m[1], m[2]))
        for d, n, e, tr, slot in charts(open(f, 'rb').read()):
            if 'to/2007/alljapan-1' in p:   # 第8回全日本の公式結果は、大人の区分に「アダルト」が付いていない
                d = re.sub('^アダルト', '', d)
            if n != len(e) or (slot is None and n > 2 and tr is None):
                bad.append((key, d, n, len(e), tr is not None))
            else:
                res.setdefault(key, []).append([d, e, tr, slot])
    os.makedirs(sys.argv[2], exist_ok=True)
    for k, v in res.items():
        json.dump(v, open(os.path.join(sys.argv[2], k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        print(k, len(v), '区分')
    json.dump(src, open(os.path.join(sys.argv[2], 'src.json'), 'w'))
    print('読めない区分', len(bad), bad[:12])


if __name__ == '__main__':
    main()
