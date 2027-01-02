"""bjj_same_candidates.py（kana・spell・middle）を、所属を「同じ系列」でまとめて動かす（作業10 2027-01-02）。

bjj_same_candidates.py は同じ所属（名前の頭8字）の2ページだけを比べるので、AXIS横浜とアクシス柔術アカデミー、小川碧南と小川柔術、
ROCHA TOYOKAWA とホシャ柔術のように、同じ系列で書き方の違う所属の2ページは出ない。ここでは、同じ年に両方の所属で出ている選手が
10人以上いる所属の組をつないで1つの系列とみなし、その系列の名前で比べる（ほかの決まり〔帯・年齢・男女・階級・同じ大会〕はそのまま）。
使い方：build のあとに python3 fetchers/bjj_same_candidates_rel.py spell（kana・middle も）。出た組を目で見て data/bjj_same_page.tsv に書く。
もとの bjj_same_candidates.py でも出る組（同じ所属）も出るので、新しい組だけ見るには両方の出力を比べる。
"""
import collections, contextlib, io, itertools, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
os.chdir(ROOT)
with contextlib.redirect_stdout(io.StringIO()):
    import bjj_romaji_pages as RP
import bjj_same_candidates as C
import en_links as EL

NG = {'', 'フリー', 'Other', 'FREE', 'Free', '無所属'}
co = collections.Counter()
for i, v in RP.rec.items():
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
P = {}


def find(x):
    while P.get(x, x) != x:
        x = P[x]
    return x


for (a, b), c in co.items():
    if c >= int(os.environ.get("REL_MIN", "10")):
        ra, rb = find(a), find(b)
        if ra != rb:
            P[max(ra, rb)] = min(ra, rb)
T0 = C.tk


FAMID = {}
ROOTS = set(P.values())


def tk2(s):
    """系列に入る所属は系列の番号（8字以内）に、ほかはもとの tk"""
    g = EL.canon(s) if s else s
    if g in P or g in ROOTS:
        r = find(g)
        if r not in FAMID:
            FAMID[r] = 'fam%05d' % len(FAMID)
        return FAMID[r]
    return T0(s)


C.tk = tk2
C.main(sys.argv[1] if len(sys.argv) > 1 else 'spell')
