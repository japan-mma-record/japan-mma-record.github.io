"""英語版 Wikipedia の選手の記事の External links から SNS を探すための候補の一覧を作る（作業9 2026-12-27）。
`python3 build.py` のあとに動かす → data/sns/en_names.tsv（title, name_ja, opponents）。
- 候補：SNS がまだ無く、英字の名前（選手ページの en）があり、柔術・グラップリング以外の試合がある選手で、サイトにその日本語の名前の選手が1人だけの人。
- opponents：その選手の試合の相手の英字の名前（「|」区切り、20人まで）。fetchers/sns_wikipedia.py ennames は、記事の本文に相手の名前が1つも出ない記事を使わない（同じ名前の別人の記事を避けるため）。
"""
import collections, csv, json, os, unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(HERE, '_site')


def main():
    B = json.load(open(os.path.join(S, 'data', 'bouts.json'), encoding='utf-8'))
    opp = collections.defaultdict(set)
    nonbjj = set()
    name = {}
    for eid, bl in B.items():
        for b in bl:
            for i, j in ((1, 3), (3, 1)):
                fid, oid = b[i], b[j]
                if not fid:
                    continue
                name[fid] = b[i + 1]
                if oid:
                    opp[fid].add(oid)
                if b[11] not in ('柔術', 'グラップリング', 'ノーギ'):
                    nonbjj.add(fid)
    F = json.load(open(os.path.join(S, 'data', 'fighters.json'), encoding='utf-8'))
    cnt = collections.Counter(unicodedata.normalize('NFKC', v[0]) for v in F.values())
    prof = {}

    def p(fid):
        if fid not in prof:
            try:
                prof[fid] = json.load(open(os.path.join(S, 'pr', fid + '.json'), encoding='utf-8')).get('p', {})
            except Exception:
                prof[fid] = {}
        return prof[fid]
    rows = []
    for fid in sorted(nonbjj):
        v = F.get(fid)
        if not v or cnt[unicodedata.normalize('NFKC', v[0])] != 1:
            continue
        pp = p(fid)
        en = (pp.get('en') or '').strip()
        if not en or pp.get('x') or pp.get('ig') or len(en.split()) < 2:
            continue
        ops = sorted({(p(o).get('en') or '').strip() for o in opp[fid]} - {''})[:20]
        if not ops:
            continue
        rows.append([en, v[0], '|'.join(ops)])
    with open(os.path.join(HERE, 'data', 'sns', 'en_names.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['title', 'name_ja', 'opponents'])
        w.writerows(rows)
    print('候補', len(rows))


if __name__ == '__main__':
    main()
