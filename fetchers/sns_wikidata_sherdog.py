"""海外の選手（UFC・PFL・ONE・LFA・Cage Warriors など）の本人の SNS（X・Instagram）を、Wikidata から海外の記録サイトの選手番号で引く（作業9 2026-12-25）。

Wikidata の項目には、海外の記録サイトの選手番号（P2818）と、X のユーザー名（P2002）・Instagram のユーザー名（P2003）を持つものが多い。
このサイトの選手ページと海外の記録サイトの選手番号の対応（data/sherdog/fighter_map.tsv。fetchers/sherdog_match.py が作る）で結び、
日本語版 Wikipedia に記事の無い海外の選手にも本人のアカウントを付ける。
- 番号は URL の最後の数字だけで比べる（大文字・小文字や名前の書き方の違いに左右されないため）。
- 同じサービスでアカウントが2つ以上ある項目、2つ以上の項目に出るアカウントは載せない（どれが本人か決められないため）。
- 1つの番号に選手ページが2つ以上結ばれているときは載せない。
使い方: python3 fetchers/sns_wikidata_sherdog.py  → data/sns/wikidata_sherdog.tsv（fighter_id, sd_id, x, instagram）
GitHub Actions（.github/workflows/sns.yml）で毎月動かす。build.py は日本語版の記事の Wikidata・外部リンクの次に使う（無い方だけ足す）。
"""
import collections, csv, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)',
      'Accept': 'application/sparql-results+json'}
Q = '''SELECT ?sd ?x ?ig WHERE {
  ?item wdt:P2818 ?sd .
  OPTIONAL { ?item wdt:P2002 ?x . }
  OPTIONAL { ?item wdt:P2003 ?ig . }
  FILTER(BOUND(?x) || BOUND(?ig))
}'''


# Wikidata に X・Instagram が無いが英語版の記事がある項目（記事の External links から集める。作業9 2026-12-25）
Q_EN = '''SELECT ?sd ?article WHERE {
  ?item wdt:P2818 ?sd .
  ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> .
  FILTER NOT EXISTS { ?item wdt:P2002 ?x . }
  FILTER NOT EXISTS { ?item wdt:P2003 ?ig . }
}'''


def ask(q=None):
    body = urllib.parse.urlencode({'query': q or Q}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql', data=body, headers=dict(UA, **{'Content-Type': 'application/x-www-form-urlencoded'}))
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)['results']['bindings']
        except Exception as e:
            print('retry', i, e, flush=True)
            time.sleep(20 * (i + 1))
    return None


API = 'https://www.wikidata.org/w/api.php'


def bindings_from_entities(ents):
    """wbgetentities の entities から、SPARQL の結果と同じ形（sd・x・ig）の行を作る（fetchers/test_all.py で確かめる）。
    1つの項目の番号とアカウントの組ごとに1行。rows_from がそのまま使える。"""
    def vals(e, p):
        return [c['mainsnak']['datavalue']['value'] for c in e.get('claims', {}).get(p, [])
                if c.get('mainsnak', {}).get('datavalue') and isinstance(c['mainsnak']['datavalue'].get('value'), str)]
    out = []
    for e in ents.values():
        for sd in vals(e, 'P2818'):
            for x in vals(e, 'P2002'):
                out.append({'sd': {'value': sd}, 'x': {'value': x}})
            for ig in vals(e, 'P2003'):
                out.append({'sd': {'value': sd}, 'ig': {'value': ig}})
    return out


def ask_api():
    """SPARQL（query.wikidata.org）が 429 などで読めないとき（GitHub Actions から多い）に、Wikidata の API の検索
    （haswbstatement）で「海外の記録サイトの選手番号と X か Instagram を持つ項目」を集め、wbgetentities で読む（作業9 2027-01-01）。"""
    def get(params):
        u = API + '?' + urllib.parse.urlencode(dict(params, format='json'))
        for i in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA['User-Agent']}), timeout=90) as r:
                    return json.load(r)
            except Exception as e:
                print('retry', i, e, flush=True)
                time.sleep(10 * (i + 1))
        return None
    qids = set()
    for q in ('haswbstatement:P2818 haswbstatement:P2003', 'haswbstatement:P2818 haswbstatement:P2002'):
        off = 0
        while off is not None and off < 10000:
            j = get({'action': 'query', 'list': 'search', 'srsearch': q, 'srnamespace': 0, 'srlimit': 500, 'srprop': '', 'sroffset': off})
            if not j:
                return None
            qids.update(s['title'] for s in j.get('query', {}).get('search', []))
            off = j.get('continue', {}).get('sroffset')
            time.sleep(1)
    qids = sorted(qids)
    print('Wikidata の API の検索で見つけた項目', len(qids), flush=True)
    ents = {}
    for k in range(0, len(qids), 50):
        j = get({'action': 'wbgetentities', 'ids': '|'.join(qids[k:k + 50]), 'props': 'claims'})
        if not j:
            return None
        ents.update(j.get('entities', {}))
        time.sleep(1)
    return bindings_from_entities(ents)


def num(s):
    m = re.search(r'(\d+)\s*/?\s*$', s or '')
    return m.group(1) if m else ''


def rows_from(res, fmap):
    """res: SPARQL の結果。fmap: 番号 → 選手ページの番号の集合。fighter_id, sd_id, x, instagram の行を返す（fetchers/test_all.py で確かめる）。"""
    xs, igs = collections.defaultdict(set), collections.defaultdict(set)
    for b in res:
        n = num(b['sd']['value'])
        if not n:
            continue
        if 'x' in b:
            xs[n].add(b['x']['value'].lstrip('@'))
        if 'ig' in b:
            igs[n].add(b['ig']['value'].lstrip('@'))
    cx = collections.Counter(a.lower() for s in xs.values() for a in s)
    ci = collections.Counter(a.lower() for s in igs.values() for a in s)
    out = []
    for n in sorted(set(xs) | set(igs), key=int):
        fs = fmap.get(n) or set()
        if len(fs) != 1:
            continue
        x = next(iter(xs[n])) if len(xs[n]) == 1 else ''
        ig = next(iter(igs[n])) if len(igs[n]) == 1 else ''
        x = x if x and cx[x.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_]{1,15}', x) else ''
        ig = ig if ig and ci[ig.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_.]{1,30}', ig) else ''
        if x or ig:
            out.append([next(iter(fs)), n, x, ig])
    return out


def enwiki_rows(fmap, rows):
    """Wikidata に SNS が無い項目の英語版の記事の External links から（fetchers/sns_wikipedia.py の parse・to_rows と同じ決まり）。
    番号に選手ページが1つだけ結ばれていて、Wikidata の行にまだ無い選手・アカウントだけ。"""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import sns_wikipedia as sw
    except Exception as e:
        print('sns_wikipedia を読めない', e)
        return []
    res = ask(Q_EN)
    if not res:
        print('Wikidata（英語版の記事）につながらなかった', flush=True)
        return []
    have = {r[0] for r in rows}
    used = {a.lower() for r in rows for a in (r[2], r[3]) if a}
    page2 = {}
    for b in res:
        n = num(b['sd']['value'])
        fs = fmap.get(n) or set()
        if len(fs) != 1 or next(iter(fs)) in have:
            continue
        t = urllib.parse.unquote(b['article']['value'].rsplit('/wiki/', 1)[-1]).replace('_', ' ')
        page2.setdefault(t, set()).add((next(iter(fs)), n))
    page2 = {t: v for t, v in page2.items() if len(v) == 1}
    pages = sorted(page2)
    print('英語版の記事（Wikidata に SNS なし）', len(pages), flush=True)
    found, bad = {}, 0
    for k in range(0, len(pages), 40):
        r_ = sw.fetch(pages[k:k + 40], 'https://en.wikipedia.org/w/api.php')
        if r_ is None:
            bad += 1
            continue
        for t, text in r_.items():
            if t in page2:
                found[t] = sw.parse(text, en=True)
        time.sleep(2)
    out = []
    for t, x, ig in sw.to_rows(found):
        fid, n = next(iter(page2[t]))
        x = x if x and x.lower() not in used else ''
        ig = ig if ig and ig.lower() not in used else ''
        if x or ig:
            out.append([fid, n, x, ig])
    print('英語版の記事から足した選手', len(out), flush=True)
    return out


def main():
    fmap = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        n = num(r.get('url'))
        if n and r.get('fighter_id'):
            fmap[n].add(r['fighter_id'])
    print('番号の結ばれた選手ページ', len(fmap), flush=True)
    res = ask()
    if not res:
        print('SPARQL が読めないので Wikidata の API の検索で読む', flush=True)
        res = ask_api()
    if not res:
        sys.exit('!!! Wikidata につながらなかったので書き込まない')
    print('Wikidata の項目（SNS あり）', len(res), flush=True)
    rows = rows_from(res, fmap)
    if len(rows) < 50:
        sys.exit('!!! 結べた選手が少なすぎるので書き込まない')
    rows += enwiki_rows(fmap, rows)
    with open(os.path.join(HERE, 'data', 'sns', 'wikidata_sherdog.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram'])
        w.writerows(rows)
    print('書いた選手', len(rows), 'X', sum(1 for r in rows if r[2]), 'Instagram', sum(1 for r in rows if r[3]))


if __name__ == '__main__':
    main()
