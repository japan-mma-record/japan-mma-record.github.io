"""柔術の選手ページで、同じ人が2つに分かれていそうな組を出す道具（作業H 2026-12-16 9回目。bjj_same_candidates.py の続き）。

python3 build.py のあとに実行する（_site を読むだけ。自動では直さない。要 pykakasi）。
  python3 fetchers/bjj_page_pairs.py sport  … 同じ名前で、総合・キック・グラップリングの試合のページと、柔術の入賞のページに分かれている組
                                              ◎＝所属も同じ（data/bjj_same_page.tsv に「入賞のページの名前・試合のページの名前」）、○＝所属の系列が同じ、
                                              －＝所属が違う（珍しい名前で時期が続くものだけ、data/same_person.tsv に name と to が同じ行を書く）
  python3 fetchers/bjj_page_pairs.py split  … 同じ名前で分けてある入賞のページのうち、帯・年齢・階級・時期が続いているもの（分けすぎ）。
                                              data/split_person.tsv の所属を「A|B」と1行にまとめる（CARPE DIEM MITA は 2025年の秋に ARTA になった、など）
  python3 fetchers/bjj_page_pairs.py romaji … 公式の結果のローマ字が同じなのに、違う日本語の名前の2ページにつながっている同じ系列のジムの組
                                              （青木真之亜／青木真乃亜、久野智之／ヒサノトモユキ など。data/bjj_same_page.tsv に書く）
  python3 fetchers/bjj_page_pairs.py move   … ローマ字のままの選手と、漢字の名前の選手（柔術でない試合だけの人も）で、読みが同じ・同じ選手が3人以上移っている（または同じ）
                                              ジムどうし・3年以内のもの。頭の数字は、その読みの漢字の名前がサイトに何人いるか（1 ならほぼ同じ人。5 以上は合っていないことが多い）。
                                              「fighter_id|漢字の名前|出典の URL」に書いて fetchers/gym_names.py の add で足す
どれも、合わせても帯が下がらず、生まれ年・男女・階級に無理がなく、同じ大会に別々に出ていないものだけ。1組ずつ目で見ること。
"""
import collections, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import bjj_same_candidates as C
import en_links as EL

OLD = str.maketrans('﨑髙濵濱邉邊澤齋齊廣國眞德瀨惠', '崎高浜浜辺辺沢斎斎広国真徳瀬恵')
norm = lambda s: re.sub(r'[\s・　]', '', unicodedata.normalize('NFKC', s or '')).translate(OLD)


def show(F, f, v):
    v = sorted(v)
    return f"{F[f][0]} {f}（{len(v)}件 {v[0][0][:7]}〜{v[-1][0][:7]} {v[0][2][:18]}→{v[-1][2][:18]} {'/'.join(sorted({x[1] for x in v if x[1]}))[:60]}）"


def move():
    F, by = C.load()
    ev = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    pool = collections.defaultdict(list)   # (選手, 漢字の名前) → [(日付, 所属, 区分)]
    for k, bs in json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8')).items():
        for b in bs:
            for n, g in ((1, 16), (3, 17)):
                if len(b) > g and b[g] and C.JA.search(b[n + 1] or ''):
                    pool[b[n], norm(b[n + 1])].append((ev[k][1], EL.canon(b[g]), b[9] or ''))
    for f, v in by.items():
        if C.JA.search(F[f][0]):
            pool[f, norm(F[f][0])] += [(r[1], r[6], r[3]) for r in v if r[6]]
    NG = {'', 'フリー', 'Other', 'FREE', 'Free', '無所属'}
    G = {k: {x[1] for x in v} - NG for k, v in pool.items()}
    co = collections.Counter()
    for gs in list(G.values()) + [{r[6] for r in v} - NG for f, v in by.items() if not C.JA.search(F[f][0])]:
        co.update((a, b) for a in gs for b in gs if a != b)
    partner = collections.defaultdict(set)
    for (a, b), c in co.items():
        if c >= 3:
            partner[a].add(b)
    R = {'姓': collections.defaultdict(set), '名': collections.defaultdict(set)}
    for r in EL.tsv('name_readings.tsv'):
        R['姓' if r['kind'] == '姓' else '名'][r['kanji']] |= {EL.rn(x) for x in r['readings'].split()}
    cache = {}
    def rd(kind, w):
        if (kind, w) not in cache:
            cache[kind, w] = R[kind].get(w, set()) | {EL.rn(EL.rom(w))}
        return cache[kind, w]
    idx = collections.defaultdict(set)
    for f, n in pool:
        if re.fullmatch(r'[一-龥々ヶぁ-んァ-ヴー]{3,8}', n):
            for i in range(1, min(5, len(n))):
                if n[:i] in R['姓']:
                    for a in rd('姓', n[:i]):
                        idx[a].add((f, n, n[i:]))
    out = []
    for f, v in by.items():
        w = [EL.rn(x) for x in EL.name_key(v[0][5]).split()]
        mine = {r[6] for r in v} - NG
        if C.JA.search(F[f][0]) or len(w) != 2 or not mine:
            continue
        same = {(pf, n) for x, y in (w, w[::-1]) for pf, n, g in idx.get(x, ()) if y in rd('名', g)}
        near = mine.union(*(partner[g] for g in mine))
        good = []
        for pf, n in same:
            if not G[pf, n] & near or (pf in by and not C.fits(v, by[pf])):
                continue
            gap = min(abs(C.day(r[1]) - C.day(d or '1990')) for r in v for d, _, _ in pool[pf, n]) / 365
            if gap <= 3:
                good.append((gap, pf, n))
        if len({x[2] for x in good}) == 1:
            gap, pf, n = min(good)
            out.append((len(same), gap, f, pf, n))
    for c, gap, f, pf, n in sorted(out):
        print(c, f'{gap:.1f}年', show(F, f, [(r[1], r[6], r[3]) for r in by[f]]), n, show(F, pf, pool[pf, n]), sep='\t')


def main(m):
    if m == 'move':
        return move()
    F, by = C.load()
    pod = {f: [(r[1], r[6], r[3]) for r in v] for f, v in by.items()}
    sp = {norm(r['name']) for r in EL.tsv('split_person.tsv')}
    grp = collections.defaultdict(set)
    if m == 'sport':
        ev = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
        R = collections.defaultdict(list, {f: list(v) for f, v in pod.items()})
        for k, bs in json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8')).items():
            for b in bs:
                for n, g in ((1, 16), (3, 17)):
                    if b[n]:
                        R[b[n]].append((ev[k][1], (b[g] if len(b) > g else '') or '', (b[11] or '') + (b[9] or '')))
        for f in R:
            if f in F and C.JA.search(F[f][0]):
                grp[norm(F[f][0])].add(f)
        for k, fs in sorted(grp.items()):
            if len(fs) != 2 or k in sp or not any(f in by for f in fs):
                continue
            a, b = sorted(fs)
            if a in by and b in by and not C.fits(by[a], by[b]):
                continue
            ga, gb = ({x[1] for x in R[f] if x[1]} for f in (a, b))
            t = lambda s: {EL.tk(x)[:5] for x in s}
            gap = min(abs(C.day(x[0] or '1990') - C.day(y[0] or '1990')) for x in R[a] for y in R[b]) / 365
            print('◎' if ga & gb else '○' if t(ga) & t(gb) else '－', f'{gap:.1f}年', show(F, a, R[a]), show(F, b, R[b]), sep='\t')
        return
    for f, v in by.items():
        if not C.JA.search(F[f][0]):
            continue
        if m == 'split':
            grp[norm(F[f][0])].add(f)
        else:
            for r in v:
                if r[5] and not C.JA.search(r[5]):
                    w = [EL.rn(x) for x in EL.name_key(r[5]).split()]
                    if len(w) >= 2 and min(map(len, w)) >= 2:
                        grp[' '.join(sorted(w))].add(f)
    seen = set()
    for k, fs in sorted(grp.items()):
        fs = sorted(fs, key=lambda f: -len(by[f]))
        for i, a in enumerate(fs):
            for b in fs[i + 1:]:
                if (a, b) in seen or not C.fits(by[a], by[b]):
                    continue
                seen.add((a, b))
                ga, gb = ({x[1] for x in pod[f] if x[1] and x[1] not in ('フリー', 'Other')} for f in (a, b))
                if m == 'split' and min(abs(C.day(x[0]) - C.day(y[0])) for x in pod[a] for y in pod[b]) > 900:
                    continue
                if m == 'romaji' and not ga & gb and not {C.tk(x)[:6] for x in ga} & {C.tk(x)[:6] for x in gb}:
                    continue
                print(show(F, a, pod[a]), show(F, b, pod[b]), sep='\t')


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('sport', 'split', 'romaji', 'move'):
        print(__doc__)
    else:
        main(sys.argv[1])
