"""ローマ字のままの柔術の選手ページと、漢字の名前のページで、同じ大会・同じ区分・同じ所属に出ていて、
漢字の名前の pykakasi の読みがローマ字と同じ組を出す（作業10 2027-01-02）。

bjj_romaji_pages.py は公式の読み（bjj_readings.tsv など）がある漢字の名前だけを見る。こちらは公式の読みが無くても、
①同じ大会・同じ区分（帯・年齢・階級）に両方の名前が出ていて、②所属が同じ（gym_aliases でそろえたあと）で、
③漢字の名前の pykakasi の読み（姓と名の両方）がローマ字の名前と同じ（en_links.rn でそろえる）で、
④その大会・区分で読みが合う漢字の名前が1つだけ、⑤ローマ字側のほかの大会の所属の半分以上が漢字側の所属のどれかと同じ、
⑥帯・年齢・男女が食い違わない、ものを OK にする。漢字は出典（その大会の公式の入賞・結果）に書かれたものだけ。
使い方：build のあとに python3 fetchers/bjj_romaji_kakasi.py。出た行を目で見て data/bjj_same_page.tsv に足す。
  python3 fetchers/bjj_romaji_kakasi.py flow … 同じ大会に出ていない組（bjj_romaji_flow.py の読みを pykakasi にしたもの）
  python3 fetchers/bjj_romaji_kakasi.py near … 同じ所属（柔術の入賞か、総合・グラップリングなどの試合）の漢字の選手で、読みが同じか近いのが1人だけの組
  （漢字の読みは pykakasi の1つだけなので、名の読み方が違うもの〔大翔＝Hiroto など〕は出ない。同じ読みが2人以上・所属が合わないものは出さない）
"""
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()):
    from bjj_romaji_pages import *
import pykakasi
kk = pykakasi.kakasi()


def yomi(n):
    parts = [p for p in re.split(r'[\s　・]+', n) if p]
    out = []
    for p in parts:
        out.append(''.join(x['hepburn'] for x in kk.convert(p)))
    return out


KY = {}
for i in F:
    n = F[i][0]
    if JP.search(n) and not re.search('[ァ-ヶ]', n):
        ws = yomi(n)
        if len(ws) == 1:   # 姓名の間に空白が無い：全体の読みを1つのかたまりで
            KY[i] = ('one', EL.rn(ws[0]))
        elif len(ws) == 2:
            KY[i] = ('two', tuple(sorted(EL.rn(w) for w in ws)))


def match(i, j):
    n = F[i][0]
    ws = [EL.rn(x) for x in re.split(r'[\s　]+', n) if EL.rn(x)]
    if len(ws) != 2 or j not in KY:
        return False
    t, v = KY[j]
    if t == 'two':
        return tuple(sorted(ws)) == v
    return v in (ws[0] + ws[1], ws[1] + ws[0])


OKs = []; part = []
for i, v in rec.items():
    n = F.get(i, [''])[0]
    if not n or JP.search(n) or n in old:
        continue
    hit = collections.Counter(); cand = collections.defaultdict(set)
    for d, k, x, g in v:
        g = EL.canon(g)
        if g in NG:
            continue
        js = {j for j, gj in S[k, dv(x)] if gj == g and (i, j) not in vs and match(i, j)}
        if len(js) == 1:
            j = next(iter(js)); hit[j] += 1
    if len(hit) != 1:
        continue
    j = next(iter(hit))
    gi = [EL.canon(r[3]) for r in v if EL.canon(r[3]) not in NG]
    gj = {EL.canon(r[3]) for r in rec[j]}
    same = sum(g in gj for g in gi)
    a = [(j,) + (r[0], r[1], r[2], 1, '', r[3]) for r in rec[j]]
    b = [(i,) + (r[0], r[1], r[2], 1, '', r[3]) for r in v]
    z, x, y = C.bad(a + b), C.bad(a), C.bad(b)
    good = not any(y) and z[0] <= x[0] and z[1] <= x[1] and same * 2 >= len(gi)
    (OKs if good else part).append((n, F[j][0], i, j, len(v), len(rec[j]), hit[j], same, len(gi), z))
print(len(OKs), len(part))
for r in sorted(OKs):
    print('OK', *r, sep='|')
for r in sorted(part):
    print('NG', *r, sep='|')
if '--add' in sys.argv:
    with open('data/bjj_same_page.tsv', 'a', encoding='utf-8') as f:
        for r in sorted(OKs):
            f.write(f'{r[0]}\t{r[1]}\t作業10 2027-01-02：同じ大会・同じ区分・同じ所属の入賞（{r[6]}大会）で、漢字の名前の読みがローマ字と同じ（bjj_romaji_kakasi.py）\n')


def flow():
    """同じ大会に出ていなくても：漢字の名前の pykakasi の読みがローマ字と同じ漢字のページがサイトに1人だけで、
    所属が同じ・ローマ字側の所属の半分以上が漢字側と同じ・2年以内に帯・年齢・階級が続く・同じ大会に両方の名前で出ていない組（bjj_romaji_flow.py の読みを pykakasi にしたもの）。
    python3 fetchers/bjj_romaji_kakasi.py flow"""
    import bjjsame
    with contextlib.redirect_stdout(io.StringIO()):
        import bjj_romaji_flow as RF
    KJ = collections.defaultdict(set)
    for j, (t, v) in KY.items():
        if rec.get(j):
            KJ[v if t == 'one' else '|'.join(v)].add(j)
    out = []; why = collections.Counter()
    for i, v in rec.items():
        n = F.get(i, [''])[0]
        if not n or JP.search(n) or n in old:
            continue
        ws = [EL.rn(x) for x in re.split(r'[\s　]+', n) if EL.rn(x)]
        if len(ws) != 2:
            continue
        js = KJ['|'.join(sorted(ws))] | KJ[ws[0] + ws[1]] | KJ[ws[1] + ws[0]]
        if not js:
            continue
        gi = {EL.canon(r[3]) for r in v} - NG
        hit = [j for j in js if gi & ({EL.canon(r[3]) for r in rec[j]} - NG)]
        j = (hit or list(js))[0]
        w = '候補が2人以上' if len(js) > 1 else 'ジムが重ならない' if not hit else '試合をしている' if (i, j) in vs else '' if C.fits(RF.rows(i), RF.rows(j)) else '流れが合わない・同じ大会'
        if not w:
            gj = {EL.canon(r[3]) for r in rec[j]}
            if 2 * sum(EL.canon(r[3]) in gj for r in v) < len(v):
                w = 'ほかのジムのほうが多い'
            elif not any(f([(r[0], r[1], r[2]) for r in v], [(r[0], r[1], r[2]) for r in rec[j]]) for f in (bjjsame.close, RF.near)):
                w = '2年以内に続かない'
        why[w or 'OK'] += 1
        out.append((w or 'OK', n, F[j][0], len(v), len(rec[j]), sorted(v)[-1], sorted(rec[j])[-1], i, j, ','.join(F[x][0] for x in js)))
    print(dict(why))
    for r in sorted(out, key=lambda r: (r[0] != 'OK', r[0], -r[3])):
        print(*r, sep='|')


if 'flow' in sys.argv:
    flow()


def gyms_all():
    """所属 → その所属で入賞・試合のある漢字の名前のページ（柔術の入賞と、総合・グラップリングなどの試合の所属）"""
    GY = collections.defaultdict(set)
    for j in KY:
        for r in rec.get(j, ()):
            GY[EL.canon(r[3])].add(j)
    for k, bs in json.load(open('_site/data/bouts.json')).items():
        for b in bs:
            if len(b) > 17:
                for n, g in ((1, 16), (3, 17)):
                    if b[n] in KY and b[g]:
                        GY[EL.canon(b[g])].add(b[n])
    return GY


def near():
    """python3 fetchers/bjj_romaji_kakasi.py near … 同じ所属（柔術の入賞か試合）の漢字の選手で、読みがぴったり同じ（mma：柔術の入賞の無いページも）、
    または姓の読みが同じで名の読みが近い（0.8 以上。名の読み方の違い〔理久＝Riku〕・ローマ字の書き違い〔Tasuya〕）のが1人だけの組を出す。
    目で見て、名の読みがその漢字の読み方としてあり得るもの・書き違いとわかるものだけ data/bjj_same_page.tsv に書く（作業10 2027-01-02）"""
    import difflib
    GY = gyms_all()
    RD = {}
    for j, (t, v) in KY.items():
        RD[j] = v if t == 'one' else EL.rn(''.join(x['hepburn'] for x in kk.convert(re.sub(r'[\s　・]', '', F[j][0]))))
    for i, v in rec.items():
        n = F.get(i, [''])[0]
        if not n or JP.search(n) or n in old:
            continue
        ws = [EL.rn(x) for x in re.split(r'[\s　]+', n) if EL.rn(x)]
        if len(ws) != 2 or min(map(len, ws)) < 2:
            continue
        gi = {EL.canon(r[3]) for r in v} - NG
        same, close = set(), set()
        for g in gi:
            for j in GY[g]:
                R = RD[j]
                if R in (ws[0] + ws[1], ws[1] + ws[0]):
                    same.add(j)
                    continue
                for a, b in ((ws[0], ws[1]), (ws[1], ws[0])):
                    if R.startswith(a) and len(a) >= 3 and difflib.SequenceMatcher(None, b, R[len(a):]).ratio() >= 0.8:
                        close.add(j)
        for kind, c in (('same', same), ('close', close - same if not same else set())):
            if len(c) == 1:
                j = next(iter(c))
                print(kind, n, F[j][0], RD[j], sorted(v)[0][:3], sorted(v)[-1][:4], sorted(rec.get(j, [('', '', '', '')]))[-1][:4], sep='|')


if 'near' in sys.argv:
    near()
