"""Wikipedia（日本語）に記事のある選手の、本人の SNS（X・Instagram）を Wikidata から集める。

Wikidata の「X のユーザー名」（P2002）と「Instagram のユーザー名」（P2003）を、記事名ごとに引く。
アカウントが2つ以上あるときは、どれが今のものか分からないので載せない。
使い方: python3 fetchers/sns_wikidata.py  → data/sns/wikidata.tsv（page, x, instagram）
GitHub Actions（.github/workflows/sns.yml）で毎月動かす。
"""
import collections, csv, json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)',
      'Accept': 'application/sparql-results+json'}
Q = '''SELECT ?title ?x ?ig WHERE {
  VALUES ?title { %s }
  ?art schema:name ?title ; schema:isPartOf <https://ja.wikipedia.org/> ; schema:about ?item .
  OPTIONAL { ?item wdt:P2002 ?x . }
  OPTIONAL { ?item wdt:P2003 ?ig . }
}'''


def ask(titles):
    vals = ' '.join(json.dumps(t, ensure_ascii=False) + '@ja' for t in titles)
    body = urllib.parse.urlencode({'query': Q % vals}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql', data=body, headers=dict(UA, **{'Content-Type': 'application/x-www-form-urlencoded'}))
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)['results']['bindings']
        except Exception as e:
            print('retry', i, e, flush=True)
            time.sleep(10 * (i + 1))
    return None


def add(res, xs, igs):
    """SPARQL の結果（results.bindings）から、記事名ごとの X・Instagram のユーザー名を集める（fetchers/test_all.py で確かめる）。"""
    for b in res:
        t = b['title']['value']
        if 'x' in b:
            xs[t].add(b['x']['value'].lstrip('@'))
        if 'ig' in b:
            igs[t].add(b['ig']['value'].lstrip('@'))


def to_rows(xs, igs):
    """記事名, X, Instagram の行。アカウントが2つ以上ある項目は、どれが今のものか分からないので空にする。"""
    rows = []
    for t in sorted(set(xs) | set(igs)):
        x = next(iter(xs[t])) if len(xs[t]) == 1 else ''
        ig = next(iter(igs[t])) if len(igs[t]) == 1 else ''
        if x or ig:
            rows.append([t, x, ig])
    return rows


def main():
    pages = sorted({r['page'] for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sb_wiki', 'rows.tsv'), encoding='utf-8'), delimiter='\t') if r.get('page')})
    print('記事', len(pages), flush=True)
    xs, igs = collections.defaultdict(set), collections.defaultdict(set)
    bad = 0
    for k in range(0, len(pages), 150):
        res = ask(pages[k:k + 150])
        if res is None:
            bad += 1
            continue
        add(res, xs, igs)
        time.sleep(1)
    if bad > len(pages) / 150 / 2:
        sys.exit('!!! Wikidata に半分以上つながらなかったので書き込まない')
    rows = to_rows(xs, igs)
    os.makedirs(os.path.join(HERE, 'data', 'sns'), exist_ok=True)
    with open(os.path.join(HERE, 'data', 'sns', 'wikidata.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['page', 'x', 'instagram'])
        w.writerows(rows)
    print('SNS のある記事', len(rows), 'X', sum(1 for r in rows if r[1]), 'Instagram', sum(1 for r in rows if r[2]))


if __name__ == '__main__':
    main()
