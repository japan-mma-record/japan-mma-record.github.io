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
  python3 fetchers/bjj_romaji_kakasi.py rel … 所属が違っても同じ系列・支部のジム（同じ年に両方の所属で出ている選手が3人以上）で読みが同じ漢字の選手が1人だけの組
  python3 fetchers/bjj_romaji_kakasi.py yomi … near と同じだが、漢字の読みをサイトの公式の読みに出てくる姓・名の読みの組み合わせで作る
  どれも、漢字の名前に公式の読み（JBJJF のトーナメント表など）があれば照らして OK／NG:読み を出す。NG はローマ字の書き違い〔Tasuya＝tatsuya〕以外は別の人（藤巻心＝shin と Kokoro）
  （near の漢字の読みは pykakasi の1つだけなので、名の読み方が違うもの〔大翔＝Hiroto など〕は出ない。同じ読みが2人以上・所属が合わないものは出さない）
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


OFF = collections.defaultdict(set)   # 漢字の名前 → 公式の読み（JBJJF のトーナメント表など）。これがローマ字と違えば別の人（藤巻心＝shin ≠ Kokoro。作業10 2027-01-02）
for _f in ('bjj_readings.tsv', 'auto/jbjjf/readings.tsv'):
    for _r in EL.tsv(_f):
        OFF[re.sub(r'[\s　]', '', _r['name_ja'])].add(_r['reading'])


def offcheck(i, j):
    """公式の読みが無い → ''、ローマ字と同じ → 'OK'、違う → 'NG:読み'（書き違いのこともあるので目で見る）"""
    rs = OFF.get(re.sub(r'[\s　・]', '', F[j][0]), set())
    if not rs:
        return ''
    key = tuple(sorted(EL.rn(x) for x in re.split(r'[\s　]+', F[i][0]) if EL.rn(x)))
    return 'OK' if any(tuple(sorted(EL.rn(x) for x in r.split())) == key for r in rs) else 'NG:' + '/'.join(sorted(rs))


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
        if not w and offcheck(i, j).startswith('NG'):
            w = '公式の読みが違う'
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
                print(kind, n, F[j][0], RD[j], offcheck(i, j), sorted(v)[0][:3], sorted(v)[-1][:4], sorted(rec.get(j, [('', '', '', '')]))[-1][:4], sep='|')


if 'near' in sys.argv:
    near()


def yomi_dict():
    """python3 fetchers/bjj_romaji_kakasi.py yomi … 漢字の姓・名の読みを、サイトの公式の読み（bjj_readings.tsv・auto/jbjjf/readings.tsv）に出てくる
    読みの組み合わせから作り（「大翔」＝hiroto・「元」＝hajime など。姓の分け目は pykakasi の読みが姓の読みと同じところ）、
    同じ所属（柔術の入賞か試合）の漢字の選手で、その読みがローマ字と同じのが1人だけの組を出す（pykakasi の読みと同じものは near で出るので出さない）。
    目で見て、帯・年齢・階級が続くものだけ data/bjj_same_page.tsv に書く（作業10 2027-01-02）"""
    pk = lambda s: EL.rn(''.join(x['hepburn'] for x in kk.convert(s)))
    SUR = collections.defaultdict(set); GIV = collections.defaultdict(set)
    KAN = re.compile(r'^[一-龥々ヶ]+$')
    for fn in ('bjj_readings.tsv', 'auto/jbjjf/readings.tsv', 'en_links.tsv'):
        for r in EL.tsv(fn):
            n = re.sub(r'[\s　]', '', r['name_ja']); t = [EL.rn(x) for x in (r.get('reading') or r.get('name_en') or '').split() if EL.rn(x)]
            if len(t) != 2 or not KAN.match(n):
                continue
            for k in range(1, len(n)):
                p, q = n[:k], n[k:]
                for a, b in ((t[1], t[0]), (t[0], t[1])):
                    if pk(p) == a:
                        SUR[p].add(a); GIV[q].add(b)
    GY = gyms_all(); CC = {}

    def cands(j):
        n = re.sub(r'[\s　・]', '', F[j][0])
        if not KAN.match(n):
            return set()
        return {tuple(sorted((s, g))) for k in range(1, len(n)) for s in SUR.get(n[:k], set()) | {pk(n[:k])} for g in GIV.get(n[k:], ())}
    for i, v in rec.items():
        n = F.get(i, [''])[0]
        if not n or JP.search(n) or n in old:
            continue
        ws = [EL.rn(x) for x in re.split(r'[\s　]+', n) if EL.rn(x)]
        if len(ws) != 2:
            continue
        c = set()
        for g in {EL.canon(r[3]) for r in v} - NG:
            for j in GY[g]:
                if j not in CC:
                    CC[j] = cands(j)
                if tuple(sorted(ws)) in CC[j]:
                    c.add(j)
        if len(c) == 1:
            j = c.pop()
            if pk(re.sub(r'[\s　・]', '', F[j][0])) not in (ws[0] + ws[1], ws[1] + ws[0]):
                print(n, F[j][0], offcheck(i, j), sorted(v)[0][:3], sorted(v)[-1][:4], sorted(rec.get(j, [('', '', '', '')]))[-1][:4], sep='|')


if 'yomi' in sys.argv:
    yomi_dict()


def rel_mode():
    """python3 fetchers/bjj_romaji_kakasi.py rel … 所属が違っても、同じ系列・支部のジム（同じ年に両方の所属で出ている選手が3人以上いる所属の組。
    トライフォース大島とトライフォース柔術アカデミー、THE BLACKBELT JAPAN とパラエストラ千葉、ARTA と CARPE DIEM MITA など）の漢字の選手で、
    読み（pykakasi か、公式の読みにある姓・名の読みの組み合わせ）がローマ字と同じのが1人だけ・帯と年齢の流れ（C.fits）が合う組を出す。
    列：続く（2年以内）|公式の読み|ローマ字|漢字|ローマ字の番号|漢字の番号|ローマ字の所属|漢字の所属|系列の人数。
    目で見て、帯・年齢・階級が続くものだけ data/bjj_same_page.tsv に書く（同じ名前のページが2つ以上なら「名前@所属」か番号で）（作業10 2027-01-02）"""
    import itertools, bjjsame
    with contextlib.redirect_stdout(io.StringIO()):
        import bjj_romaji_flow as RF
    co = collections.Counter()
    for i, v in rec.items():
        by = collections.defaultdict(set)
        for r in v:
            g = EL.canon(r[3])
            if g not in NG:
                by[r[0][:4]].add(g)
        ps = set()
        for gs in by.values():
            ps |= set(itertools.combinations(sorted(gs), 2))
        for p in ps:
            co[p] += 1
    REL = collections.defaultdict(dict)
    for (a, b), c in co.items():
        if c >= 3:
            REL[a][b] = c; REL[b][a] = c
    pk = lambda s: EL.rn(''.join(x['hepburn'] for x in kk.convert(s)))
    KAN = re.compile(r'^[一-龥々ヶ]+$')
    SUR = collections.defaultdict(set); GIV = collections.defaultdict(set)
    for fn in ('bjj_readings.tsv', 'auto/jbjjf/readings.tsv', 'en_links.tsv'):
        for r in EL.tsv(fn):
            n = re.sub(r'[\s　]', '', r['name_ja']); t = [EL.rn(x) for x in (r.get('reading') or r.get('name_en') or '').split() if EL.rn(x)]
            if len(t) != 2 or not KAN.match(n):
                continue
            for k in range(1, len(n)):
                for a, b in ((t[1], t[0]), (t[0], t[1])):
                    if pk(n[:k]) == a:
                        SUR[n[:k]].add(a); GIV[n[k:]].add(b)
    RD, CC = {}, {}
    for j in KY:
        RD[j] = pk(re.sub(r'[\s　・]', '', F[j][0]))
    def cands(j):
        n = re.sub(r'[\s　・]', '', F[j][0])
        if not KAN.match(n):
            return set()
        return {tuple(sorted((s, g))) for k in range(1, len(n)) for s in SUR.get(n[:k], set()) | {pk(n[:k])} for g in GIV.get(n[k:], ())}
    GY = collections.defaultdict(set)
    for j in KY:
        for r in rec.get(j, ()):
            GY[EL.canon(r[3])].add(j)
    for i, v in rec.items():
        n = F.get(i, [''])[0]
        if not n or JP.search(n) or n in old:
            continue
        ws = [EL.rn(x) for x in re.split(r'[\s　]+', n) if EL.rn(x)]
        if len(ws) != 2 or min(map(len, ws)) < 2:
            continue
        gi = {EL.canon(r[3]) for r in v} - NG
        gs = set(gi)
        for g in gi:
            gs |= set(REL[g])
        c = set()
        for g in gs:
            for j in GY[g]:
                if j not in CC:
                    CC[j] = cands(j)
                if tuple(sorted(ws)) in CC[j] or RD[j] in (ws[0] + ws[1], ws[1] + ws[0]):
                    c.add(j)
        if len(c) != 1:
            continue
        j = c.pop()
        gj = {EL.canon(r[3]) for r in rec[j]} - NG
        if gi & gj or (i, j) in vs or not C.fits(RF.rows(i), RF.rows(j)):
            continue
        cont = any(f([(r[0], r[1], r[2]) for r in v], [(r[0], r[1], r[2]) for r in rec[j]]) for f in (bjjsame.close, RF.near))
        nrel = max([REL[a].get(b, 0) for a in gi for b in gj] or [0])
        print(cont, offcheck(i, j), n, F[j][0], i, j, ','.join(sorted(gi)), ','.join(sorted(gj)), nrel, sep='|')


if 'rel' in sys.argv:
    rel_mode()
