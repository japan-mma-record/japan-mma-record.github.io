"""柔術・グラップリングだけの漢字の名前の2ページで、名前が1字だけ違い、同じ所属（gym_aliases でそろえて）に出ているものを出す（作業10 2027-01-02。決め事(ch) の広げ）。

作業4 の podium_page_1char_sagyo4.tsv は「入賞だけのページ」と「ほかのページ」の組だけ。こちらは柔術・グラップリングの記録だけのページどうしを全部見る。
出すのは：①同じ長さで1字だけ違う ②同じ所属に両方が出ている ③同じ日の大会に両方の名前が無い ④帯・年齢・男女・階級の流れ（bjj_same_candidates.fits）が合う。
印：yomi＝pykakasi の読みが同じ／off＝公式の読み（bjj_readings など）が同じ／offNG＝公式の読みが違う（別の人）。
使い方：build のあとに python3 fetchers/bjj_kanji_1char.py > 出力。K1_REL=4 を付けると、所属は違うが同じ系列のジム（同じ年に両方の所属で出ている選手が4人以上）で読みが同じ組を出す（中村清貴→中村清隆・斉藤大和→齋藤大和）。同じ名前の2ページは split_person で分けたものなので見ない。目で見て data/bjj_same_page.tsv に足す。
"""
import sys, os, json, collections, re, contextlib, io
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
with contextlib.redirect_stdout(io.StringIO()):
    import bjj_romaji_pages as RP
import bjj_same_candidates as C, en_links as EL
import pykakasi
kk = pykakasi.kakasi()
ev = RP.ev
BJ = re.compile('柔術|グラップ|帯|ノーギ|サブミッション|ADCC|寝技|コンバットレスリング')
KAN = re.compile(os.environ.get('K1_RE', '^[一-龥々ヶ]+$'))
allbjj = collections.defaultdict(lambda: True)
for k, bs in json.load(open('_site/data/bouts.json')).items():
    for b in bs:
        ok = bool(BJ.search(str(b[11] if len(b) > 11 else '') + str(b[9] or '')))
        for n in (1, 3):
            if b[n] and not ok:
                allbjj[b[n]] = False
OFF = collections.defaultdict(set)
for f in ('bjj_readings.tsv', 'auto/jbjjf/readings.tsv'):
    for r in EL.tsv(f):
        OFF[re.sub(r'[\s　]', '', r['name_ja'])].add(' '.join(sorted(r['reading'].lower().split())))
old = {l.split('\t')[0].split('@')[0] for l in open('data/bjj_same_page.tsv', encoding='utf-8')}
NG = RP.NG
pages = {}
for i, v in RP.rec.items():
    n = re.sub(r'[\s　]', '', RP.F.get(i, [''])[0])
    if not KAN.match(n) or len(n) < int(os.environ.get('K1_MIN', '3')) or not allbjj[i]:
        continue
    if not all(BJ.search(r[2]) or BJ.search(str(ev.get(r[1], ['', '', '', ''])[3])) for r in v):
        continue
    pages[i] = n
REL = int(os.environ.get('K1_REL', '0'))   # K1_REL=4：同じ年に両方の所属で出ている選手が4人以上の所属の組を同じ系列とみる（作業10 2027-01-02）
FAM = {}
if REL:
    import itertools
    co = collections.Counter()
    for _v in RP.rec.values():
        _by = collections.defaultdict(set)
        for _r in _v:
            _g = EL.canon(_r[3])
            if _g not in NG:
                _by[_r[0][:4]].add(_g)
        _ps = set()
        for _gs in _by.values():
            _ps |= set(itertools.combinations(sorted(_gs), 2))
        for _p in _ps:
            co[_p] += 1
    _P = {}

    def _f(x):
        while _P.get(x, x) != x:
            x = _P[x]
        return x
    for (_a, _b), _c in co.items():
        if _c >= REL:
            _ra, _rb = _f(_a), _f(_b)
            if _ra != _rb:
                _P[max(_ra, _rb)] = min(_ra, _rb)
    FAM = {g: _f(g) for g in set(_P) | set(_P.values())}
bykey = collections.defaultdict(set)
yo = lambda n: ''.join(x['hepburn'] for x in kk.convert(n))
YOMI = os.environ.get('K1_YOMI')   # K1_YOMI=1：1字違いでなく、pykakasi の読みが同じ（字は何字違ってもよい）2ページを出す（作業10 2027-01-02）
for i, n in pages.items():
    if YOMI:
        if len(n) >= 3:
            bykey[yo(n)].add(i)
        continue
    for p in range(len(n)):
        bykey[n[:p] + '*' + n[p + 1:]].add(i)
seen = set()
for key, ids in bykey.items():
    if len(ids) < 2:
        continue
    for i in ids:
        for j in ids:
            if i >= j or (i, j) in seen:
                continue
            seen.add((i, j))
            a = [(i,) + (r[0], r[1], r[2], 1, '', r[3]) for r in RP.rec[i]]
            b = [(j,) + (r[0], r[1], r[2], 1, '', r[3]) for r in RP.rec[j]]
            ga = {EL.canon(r[3]) for r in RP.rec[i]} - NG
            gb = {EL.canon(r[3]) for r in RP.rec[j]} - NG
            if REL:   # 系列版：所属は違うが同じ系列（FAM）で、読みが同じ組だけ
                if ga & gb or not any(FAM.get(x) and FAM.get(x) == FAM.get(y) for x in ga for y in gb):
                    continue
                if yo(pages[i]) != yo(pages[j]):
                    continue
            elif not ga & gb:
                continue
            if {r[0] for r in RP.rec[i]} & {r[0] for r in RP.rec[j]}:
                continue
            if not C.fits(a, b):
                continue
            ni, nj = pages[i], pages[j]
            oi, oj = OFF.get(ni, set()), OFF.get(nj, set())
            tag = []
            if yo(ni) == yo(nj):
                tag.append('yomi')
            if oi and oj:
                tag.append('off' if oi & oj else 'offNG')
            elif oi or oj:
                tag.append('off1:' + '/'.join(sorted(oi | oj)))
            ra, rb = sorted(RP.rec[i]), sorted(RP.rec[j])
            print('\t'.join([','.join(tag), ni, i, str(len(ra)), nj, j, str(len(rb)), ('・'.join(sorted(ga & gb)) if not REL else '／'.join(sorted(ga)) + ' | ' + '／'.join(sorted(gb))),
                             f'{ra[0][0][:7]}〜{ra[-1][0][:7]} {ra[0][2]}〜{ra[-1][2]}', f'{rb[0][0][:7]}〜{rb[-1][0][:7]} {rb[0][2]}〜{rb[-1][2]}',
                             'old' if ni in old or nj in old else '']))
