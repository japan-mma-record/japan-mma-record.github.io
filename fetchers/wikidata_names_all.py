"""格闘技の選手の Wikidata の項目（職業が総合格闘家・キックボクサー・ボクサー・プロレスラー・柔術家など）の、日本語の名前（ラベル）と日本語の別名（リングネーム・本名・旧姓など）を全部集める（作業4 2026-12-26。選手ページのまとめの調べもの用）。

sns_wikidata_occ.py（作業9）と同じ取り方（ボットの名乗り・職業の項目ごとの問い合わせ）だが、SNS のある項目だけに絞らない。
1つの項目の2つの名前が、このサイトの2つの選手ページになっていれば「同じ人が2ページに分かれた」候補（fetchers/wikidata_name_pairs.py で出す）。
使い方: python3 fetchers/wikidata_names_all.py → data/wikidata_names.tsv（qid, label_ja, alias_ja〔| 区切り〕, birth, kinds）
GitHub Actions（.github/workflows/sns.yml の only に wdnames）で動かす。
"""
import collections, csv, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sns_wikidata_occ import ask, OCC, EXTRA, Q_OCC

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q_LABEL = '''SELECT ?item ?ja ?birth WHERE {
  ?item wdt:P106 wd:%s ; rdfs:label ?ja .
  FILTER(LANG(?ja) = "ja")
  OPTIONAL { ?item wdt:P569 ?birth . }
}'''
Q_ALIAS = '''SELECT ?item ?alias WHERE {
  ?item wdt:P106 wd:%s ; skos:altLabel ?alias .
  FILTER(LANG(?alias) = "ja")
}'''


def main():
    res = ask(Q_OCC % ' '.join(json.dumps(k) + '@en' for k in OCC))
    if not res:
        sys.exit('!!! Wikidata につながらなかったので書き込まない')
    occs = collections.defaultdict(set)
    for b in res:
        occs[OCC[b['l']['value']]].add(b['occ']['value'].rsplit('/', 1)[-1])
    for q, k in EXTRA.items():
        occs[k].add(q)
    items = {}
    bad = 0
    for kind, qs in occs.items():
        for q in sorted(qs):
            for qq, field in ((Q_LABEL, 'ja'), (Q_ALIAS, 'alias')):
                r = ask(qq % q)
                if r is None:
                    bad += 1
                    continue
                for b in r:
                    it = b['item']['value'].rsplit('/', 1)[-1]
                    v = items.setdefault(it, {'ja': set(), 'alias': set(), 'birth': set(), 'kinds': set()})
                    v['kinds'].add(kind)
                    v[field].add(b[field]['value'].strip())
                    if 'birth' in b:
                        v['birth'].add(b['birth']['value'][:10])
                print(kind, q, field, len(r), flush=True)
                time.sleep(2)
    rows = []
    for it in sorted(items, key=lambda s: int(s[1:]) if s[1:].isdigit() else 0):
        v = items[it]
        if len(v['ja']) != 1 or not v['alias']:
            continue
        lab = next(iter(v['ja']))
        al = sorted(a for a in v['alias'] if a and a != lab)
        if al:
            rows.append([it, lab, '|'.join(al), next(iter(v['birth'])) if len(v['birth']) == 1 else '', ' '.join(sorted(v['kinds']))])
    if len(rows) < 100 or bad > 5:
        sys.exit(f'!!! 集まった項目が少ない（{len(rows)}）かつながらない問い合わせが多い（{bad}）ので書き込まない')
    with open(os.path.join(HERE, 'data', 'wikidata_names.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['qid', 'label_ja', 'alias_ja', 'birth', 'kinds'])
        w.writerows(rows)
    print('書いた項目', len(rows))


if __name__ == '__main__':
    main()
