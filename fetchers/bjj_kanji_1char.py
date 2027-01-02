"""柔術・グラップリングだけの漢字の名前の2ページで、名前が1字だけ違い、同じ所属（gym_aliases でそろえて）に出ているものを出す（作業10 2027-01-02。決め事(ch) の広げ）。

作業4 の podium_page_1char_sagyo4.tsv は「入賞だけのページ」と「ほかのページ」の組だけ。こちらは柔術・グラップリングの記録だけのページどうしを全部見る。
出すのは：①同じ長さで1字だけ違う ②同じ所属に両方が出ている ③同じ日の大会に両方の名前が無い ④帯・年齢・男女・階級の流れ（bjj_same_candidates.fits）が合う。
印：yomi＝pykakasi の読みが同じ／off＝公式の読み（bjj_readings など）が同じ／offNG＝公式の読みが違う（別の人）。
使い方：build のあとに python3 fetchers/bjj_kanji_1char.py > 出力。目で見て data/bjj_same_page.tsv に足す。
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
KAN = re.compile('^[一-龥々ヶ]+$')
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
    if not KAN.match(n) or len(n) < 3 or not allbjj[i]:
        continue
    if not all(BJ.search(r[2]) or BJ.search(str(ev.get(r[1], ['', '', '', ''])[3])) for r in v):
        continue
    pages[i] = n
bykey = collections.defaultdict(set)
for i, n in pages.items():
    for p in range(len(n)):
        bykey[n[:p] + '*' + n[p + 1:]].add(i)
yo = lambda n: ''.join(x['hepburn'] for x in kk.convert(n))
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
            if not ga & gb:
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
            print('\t'.join([','.join(tag), ni, i, str(len(ra)), nj, j, str(len(rb)), '・'.join(sorted(ga & gb)),
                             f'{ra[0][0][:7]}〜{ra[-1][0][:7]} {ra[0][2]}〜{ra[-1][2]}', f'{rb[0][0][:7]}〜{rb[-1][0][:7]} {rb[0][2]}〜{rb[-1][2]}',
                             'old' if ni in old or nj in old else '']))
