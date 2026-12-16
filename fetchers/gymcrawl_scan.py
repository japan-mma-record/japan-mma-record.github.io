"""gymcrawl.py で集めた柔術ジムのサイトの文字から、ローマ字だけの選手の漢字の名前の候補を出す（作業H 11回目 2026-12-16）。

python3 build.py のあとに実行する（_site を読むだけ。自動では直さない）。
  python3 fetchers/gymcrawl_scan.py <フォルダ（.txt が入っている）> …
サイトごとに「どのジムの選手が多く当たるか」を数え、当たりの多いジムの候補を、前後の文と一緒に出す。
目で見て（ジム・帯・年齢・時期が合うか）、「fighter_id|漢字の名前|出典の URL」を fetchers/gym_names.py add で足す。
1つのサイトで1人しか当たらないジムは、偶然の一致のことが多い（-a を付けると全部出る）。
"""
import collections, csv, glob, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import en_links as EL  # noqa: E402

JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
RUN = re.compile(r'[一-龥々ヶぁ-んァ-ヶー]+(?:[ 　][一-龥々ぁ-んァ-ヶー]+)*')


def readings():
    S, M = collections.defaultdict(set), collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'name_readings.tsv'), encoding='utf-8'), delimiter='\t'):
        (S if r['kind'] == '姓' else M)[r['kanji']] |= {EL.rn(x) for x in r['readings'].split()}
    return S, M


def targets(S, M):
    """ローマ字2語だけの名前の選手ページ → {(姓の読み, 名の読み): [(fid, 名前, [(日付, 区分, 所属)])]}"""
    ev = {e[0]: e[1] for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    F = json.load(open(os.path.join(ROOT, '_site', 'data', 'fighters.json'), encoding='utf-8'))
    rows = collections.defaultdict(list)
    for fn in os.listdir(os.path.join(ROOT, '_site', 'pd')):
        for p in json.load(open(os.path.join(ROOT, '_site', 'pd', fn), encoding='utf-8')):
            if len(p) > 5 and p[5]:
                rows[p[5]].append((ev.get(fn[:-5], ''), p[0] or '', p[3] or ''))
    sr, mr = set().union(*S.values()), set().union(*M.values())
    T = collections.defaultdict(list)
    for f, v in rows.items():
        n = F.get(f, [''])[0]
        w = [x for x in re.split(r'[\s,]+', unicodedata.normalize('NFKD', n)) if x]
        if JP.search(n) or len(w) != 2:
            continue
        a, b = map(EL.rn, w)
        for x, y in ((a, b), (b, a)):
            if x in sr and y in mr:
                T[x, y].append((f, n, sorted(v)))
    return T


def names(line, S, M):
    """行の中の、姓＋名として読める漢字の並び → (漢字の名前, 始まりの位置, 確かさ)"""
    for m in RUN.finditer(line):
        s = m[0]
        if ' ' in s or '　' in s:   # 「山田 太郎」
            w = re.split('[ 　]', s)
            for i in range(len(w) - 1):
                if w[i] in S and w[i + 1] in M:
                    yield w[i], w[i + 1], m.start(), 2
        for t in re.split('[ 　]', s):
            for i in range(len(t) - 1):
                for a in range(1, 4):
                    if t[i:i + a] not in S:
                        continue
                    for b in range(1, 4):
                        g = t[i + a:i + a + b]
                        if len(g) == b and g in M and a + b >= 3:
                            rest = t[i + a + b:]
                            yield t[i:i + a], g, m.start() + i, (i == 0) + (not rest or rest[0] in 'さ選君く様がはのと、')


def main(a):
    al = '-a' in a
    S, M = readings()
    T = targets(S, M)
    for d in [x for x in a if x != '-a']:
        for fn in sorted(glob.glob(os.path.join(d, '*.txt'))):
            url, hit = '', {}
            for line in open(fn, encoding='utf-8'):
                if line.startswith('## '):
                    url = line[3:].strip()
                    continue
                for s, g, at, sc in names(line, S, M):
                    for x in S[s]:
                        for y in M[g]:
                            for f, n, v in T.get((x, y), ()):
                                k = (f, s + g)
                                if sc and (k not in hit or hit[k][0] < sc):
                                    hit[k] = (sc, url, line[max(0, at - 25):at + 35].strip(), n, v)
            cnt = collections.Counter()
            for (f, _), h in {(k[0], 0): h for k, h in hit.items()}.items():
                for t in {x[2] for x in h[4]}:
                    cnt[t] += 1
            big = {t for t, c in cnt.items() if c >= 3 and t}
            if not hit or (not big and not al):
                continue
            print('####', os.path.basename(fn), cnt.most_common(6))
            for (f, ja), h in sorted(hit.items(), key=lambda x: (x[1][3], -x[1][0])):
                ts = list(dict.fromkeys(x[2] for x in h[4]))
                if al or set(ts) & big:
                    print(f'{f}\t{h[3]}\t{ja}\t{h[0]}\t{len(h[4])}件 {h[4][0][0][:7]}〜{h[4][-1][0][:7]} {h[4][-1][1]} {"/".join(ts)[:50]}\t{h[2]}\t{h[1]}')


if __name__ == '__main__':
    main(sys.argv[1:])
