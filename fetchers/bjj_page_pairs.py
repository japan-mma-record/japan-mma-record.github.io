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
  python3 fetchers/bjj_page_pairs.py rare   … move と同じ読みの組を、ジムを見ないで、珍しい名前（同じ読みの別の人がいる見込みが小さい）だけ出す。頭の数字はその見込みの人数
                                              （0.02 以下ならほぼ同じ人。帯・階級・年・地域が合うか目で見る。作業H 2026-12-16 12回目）
  python3 fetchers/bjj_page_pairs.py bout   … 入賞が無く試合だけの柔術の選手（ADCC・アブダビなど）と、名前の音が同じページ（カタカナ・ローマ字・名前の一部を省いた書き方。所属は見ない）
  python3 fetchers/bjj_page_pairs.py belt   … 茶帯・黒帯の入賞があるカタカナの名前のページと、音が同じローマ字の名前のページ（所属は見ない）
                                              bout・belt は、合う人が1人だけの行を目で見て data/bjj_same_page.tsv に書く（作業H 2026-12-16 11回目）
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


def move(rare=False):
    F, by = C.load()
    ev = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    pool = collections.defaultdict(list)   # (選手, 漢字の名前) → [(日付, 所属, 区分)]
    for k, bs in json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8')).items():
        for b in bs:
            for n, g in ((1, 16), (3, 17)):
                if len(b) > g and b[g] and C.JA.search(b[n + 1] or ''):
                    pool[b[n], norm(b[n + 1])].append((ev[k][1], EL.canon(b[g]), b[9] or ''))
    by = {f: v for f, v in by.items() if f in F}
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
    if rare:   # 姓の読み・名の読みの珍しさ（漢字の名前の選手ぜんぶで数える）
        cs, cg = collections.Counter(), collections.Counter()
        for a, s in idx.items():
            cs[a] = len(s)
            for x in s:
                for y in rd('名', x[2]):
                    cg[y] += 1 / max(1, len(rd('姓', x[1][:len(x[1]) - len(x[2])])))
        total = len({f for f, n in pool})
    for f, v in by.items():
        w = [EL.rn(x) for x in EL.name_key(v[0][5]).split()]
        mine = {r[6] for r in v} - NG
        if C.JA.search(F[f][0]) or len(w) != 2 or not mine:
            continue
        same = {(pf, n) for x, y in (w, w[::-1]) for pf, n, g in idx.get(x, ()) if y in rd('名', g)}
        near = mine.union(*(partner[g] for g in mine))
        good = []
        if rare:
            if len({n for _, n in same}) != 1:
                continue
            exp = min(cs[a] * cg[b] / total for a, b in (w, w[::-1]) if any(b in rd('名', g) for _, _, g in idx.get(a, ())))
            if exp > 0.15:
                continue
            for pf, n in same:
                if not pool[pf, n] or (pf in by and not C.fits(v, by[pf])):
                    continue
                gap = min(abs(C.day(r[1]) - C.day(d or '1990')) for r in v for d, _, _ in pool[pf, n]) / 365
                if gap <= 4:
                    good.append((gap, pf, n))
            if len(good) == 1:
                gap, pf, n = good[0]
                m = max((co[a, b], f'{a}⇔{b}') for a in mine for b in G[pf, n] or {''})
                out.append((round(exp, 3), gap, f, pf, f'{n}（{m[1]} {m[0]}人）'))
            continue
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
        print(c, f'{gap:.1f}年', show(F, f, [(r[1], r[6], r[3]) for r in by[f]]), n, show(F, pf, pool[pf, n.split('（')[0]]), sep='\t')


def main(m):
    if m in ('move', 'rare', 'rare'):
        return move(m == 'rare')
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
        if f not in F or not C.JA.search(F[f][0]):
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


def loose(mode):
    """所属を見ずに、名前の音だけで比べる（bout＝試合だけのページ、belt＝茶帯・黒帯のカタカナのページ）"""
    import pykakasi
    kk = pykakasi.kakasi()
    rom = lambda s: ''.join(x['hepburn'] for x in kk.convert(s)).lower()
    F, by = C.load()
    ev = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    bjj = set(json.load(open(os.path.join(ROOT, 'data', 'site.json'), encoding='utf-8')).get('bjj_promotions', []))
    rows, inb = {f: list(v) for f, v in by.items()}, set()
    for k, bs in json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8')).items():
        for b in bs:
            for n, g in ((1, 16), (3, 17)):
                if b[n] in F:
                    rows.setdefault(b[n], []).append((b[n], ev[k][1], k + '*', b[9] or '', '', b[n + 1], (b[g] if len(b) > g else '') or ''))
                    if ev[k][2] in bjj:
                        inb.add(b[n])
    W, ix = {}, collections.defaultdict(set)
    for f in rows:
        if f not in F or re.search('[一-龥ぁ-ん]', F[f][0]) or not (f in by or f in inb):
            continue
        w = [C.sound(rom(x) if C.JA.search(x) else x) for x in re.split(r'[\s.・･\-]+', F[f][0]) if len(x) > 1 and x.lower().strip('.') not in C.STOP]
        if len(w) >= 2 and min(map(len, w)) >= 2:
            W[f] = w
            for t in w:
                ix[t[:2]].add(f)
    dark = lambda f, p: any(re.search(p, x[3]) for x in by.get(f, ()))
    src = [f for f in W if (f not in by if mode == 'bout' else C.JA.search(F[f][0]) and dark(f, '茶|黒'))]
    out = []
    for f in src:
        w, hit = W[f], []
        for e, n in collections.Counter(e for t in {x[:2] for x in w} for e in ix[t]).items():
            if e == f or n < 2 or mode == 'belt' and (C.JA.search(F[e][0]) or not dark(e, '茶|黒')):
                continue
            a, b = (w, W[e]) if len(w) <= len(W[e]) else (W[e], w)
            sc = [max(C.ratio(t, x) for x in b) for t in a]
            if min(sc) < 0.8 or sum(sc) / len(sc) < 0.94 or len({max(range(len(b)), key=lambda i: C.ratio(t, b[i])) for t in a}) < 2:
                continue
            x, y, z = C.bad(rows[f]), C.bad(rows[e]), C.bad(rows[f] + rows[e])
            if z[0] > x[0] + y[0] or z[1] > max(x[1], y[1]) or {p[2] for p in rows[f]} & {p[2] for p in rows[e]}:
                continue
            hit.append((round(sum(sc) / len(sc), 2), e))
        if 0 < len(hit) <= 3:
            out.append((len(hit), f, sorted(hit, reverse=True)))
    for _, f, hit in sorted(out, key=lambda x: (x[0], -x[2][0][0], x[1])):
        print('\t'.join([show(F, f, [(p[1], p[6], p[3]) for p in rows[f]])] + [f'{s} ' + show(F, e, [(p[1], p[6], p[3]) for p in rows[e]]) for s, e in hit]))


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('sport', 'split', 'romaji', 'move', 'rare', 'bout', 'belt'):
        print(__doc__)
    elif sys.argv[1] in ('bout', 'belt'):
        loose(sys.argv[1])
    else:
        main(sys.argv[1])
