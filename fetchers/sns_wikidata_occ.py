"""格闘技の選手の Wikidata の項目（職業が総合格闘家・キックボクサー・ボクサー・柔術家など）から、日本語の名前と本人の SNS（X・Instagram）を集める（作業9 2026-12-25）。

日本語版 Wikipedia の記事に結ばれていない項目（英語版にだけ記事がある日本の選手、記事のない選手など）や、
このサイトの選手ページが記事に結ばれていない選手の分を拾うため。
- 職業（P106）が下の OCC のどれかで、日本語のラベルがあり、X（P2002）か Instagram（P2003）を持つ項目。
- 同じサービスでアカウントが2つ以上ある項目、2つ以上の項目に出るアカウントは載せない（どれが本人か決められないため）。
- 選手ページとの結び付けは build.py がする（名前がこのサイトに1人だけで、その職業の試合があり、生年月日が両方にあれば同じとき。
  カタカナ・英字だけの名前は生年月日が両方にあって同じときだけ）。
使い方: python3 fetchers/sns_wikidata_occ.py  → data/sns/wikidata_occ.tsv（qid, name_ja, birth, kinds, x, instagram）
GitHub Actions（.github/workflows/sns.yml の only に occ）で毎月動かす。
"""
import collections, csv, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)',
      'Accept': 'application/sparql-results+json'}
# 職業の英語のラベル → 種類（build.py で、その種類の試合がある選手だけに結ぶ。プロレスラー〔pro〕は立ち技以外の試合がある選手だけ）
OCC = {
    'mixed martial artist': 'mma', 'kickboxer': 'kick', 'Muay Thai fighter': 'kick', 'Muay Thai practitioner': 'kick',
    'shootboxer': 'kick', 'karateka': 'kick', 'boxer': 'boxing', 'professional wrestler': 'pro',
    'Brazilian jiu-jitsu practitioner': 'bjj', 'grappler': 'bjj', 'submission wrestler': 'bjj', 'judoka': 'mma',
    'sambo fighter': 'mma', 'amateur wrestler': 'mma', 'sport wrestler': 'mma',
    'mixed martial arts fighter': 'mma', 'Muay Thai boxer': 'kick', 'nak muay': 'kick', 'kickboxing practitioner': 'kick',
}
# ラベルで見つからないことのある職業の項目（Q11607585＝総合格闘家）
EXTRA = {'Q11607585': 'mma'}
Q_OCC = '''SELECT DISTINCT ?occ ?l WHERE { VALUES ?l { %s } ?occ rdfs:label ?l . }'''
Q = '''SELECT ?item ?ja ?birth ?x ?ig WHERE {
  ?item wdt:P106 wd:%s ; rdfs:label ?ja .
  FILTER(LANG(?ja) = "ja")
  OPTIONAL { ?item wdt:P2002 ?x . }
  OPTIONAL { ?item wdt:P2003 ?ig . }
  FILTER(BOUND(?x) || BOUND(?ig))
  OPTIONAL { ?item wdt:P569 ?birth . }
}'''


# 日本語の別名（skos:altLabel。リングネーム・旧姓など）も別の表に書く（作業9 2026-12-25 9回目）。build.py は別名ではより厳しく結ぶ
Q_ALIAS = '''SELECT ?item ?alias WHERE {
  ?item wdt:P106 wd:%s ; skos:altLabel ?alias .
  FILTER(LANG(?alias) = "ja")
  FILTER(EXISTS { ?item wdt:P2002 ?x . } || EXISTS { ?item wdt:P2003 ?ig . })
}'''


def alias_rows(res, rows):
    """res: Q_ALIAS の結果。rows: rows_from の行。qid, name_ja（別名）, birth, kinds, x, instagram の行。
    本名と同じ別名、2つ以上の項目に出る別名は載せない（fetchers/test_all.py で確かめる）。"""
    byq = {r[0]: r for r in rows}
    al = {}
    for b in res:
        q = b['item']['value'].rsplit('/', 1)[-1]
        a = b['alias']['value'].strip()
        if q in byq and a and a != byq[q][1]:
            al.setdefault(a, set()).add(q)
    out = []
    for a in sorted(al):
        if len(al[a]) == 1:
            r = byq[next(iter(al[a]))]
            out.append([r[0], a] + r[2:])
    return out


def ask(q):
    body = urllib.parse.urlencode({'query': q}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql', data=body, headers=dict(UA, **{'Content-Type': 'application/x-www-form-urlencoded'}))
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)['results']['bindings']
        except Exception as e:
            print('retry', i, e, flush=True)
            time.sleep(20 * (i + 1))
    return None


def rows_from(items):
    """items: qid → {'ja': set, 'birth': set, 'kinds': set, 'x': set, 'ig': set}。
    qid, name_ja, birth, kinds, x, instagram の行（fetchers/test_all.py で確かめる）。"""
    cx = collections.Counter(a.lower() for v in items.values() for a in v['x'])
    ci = collections.Counter(a.lower() for v in items.values() for a in v['ig'])
    out = []
    for q in sorted(items, key=lambda s: int(s[1:]) if s[1:].isdigit() else 0):
        v = items[q]
        if len(v['ja']) != 1:
            continue
        x = next(iter(v['x'])) if len(v['x']) == 1 else ''
        ig = next(iter(v['ig'])) if len(v['ig']) == 1 else ''
        x = x if x and cx[x.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_]{1,15}', x) else ''
        ig = ig if ig and ci[ig.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_.]{1,30}', ig) else ''
        birth = next(iter(v['birth'])) if len(v['birth']) == 1 else ''
        if x or ig:
            out.append([q, next(iter(v['ja'])), birth, ' '.join(sorted(v['kinds'])), x, ig])
    return out


def add(res, kind, items):
    for b in res:
        q = b['item']['value'].rsplit('/', 1)[-1]
        v = items.setdefault(q, {'ja': set(), 'birth': set(), 'kinds': set(), 'x': set(), 'ig': set()})
        v['ja'].add(b['ja']['value'].strip())
        v['kinds'].add(kind)
        if 'birth' in b and re.match(r'\d{4}-\d\d-\d\d', b['birth']['value']):
            v['birth'].add(b['birth']['value'][:10])
        if 'x' in b:
            v['x'].add(b['x']['value'].lstrip('@'))
        if 'ig' in b:
            v['ig'].add(b['ig']['value'].lstrip('@'))


# SPARQL（query.wikidata.org）が読めないとき（Actions から 429 が多い）の職業の項目（作業9 2027-01-01。OCC のラベルで引いた結果と同じもの）
OCC_QIDS = {'Q11607585': 'mma', 'Q11296761': 'kick', 'Q388513': 'kick', 'Q11338576': 'boxing', 'Q13474373': 'pro',
            'Q20751891': 'bjj', 'Q16303386': 'bjj', 'Q6665249': 'mma', 'Q23927336': 'mma', 'Q12369333': 'mma'}
API = 'https://www.wikidata.org/w/api.php'


def items_from_entities(ents, kind, items, aliases):
    """wbgetentities の entities（labels・aliases は ja、claims）を add と同じ形で items に足し、日本語の別名を aliases に
    （qid → set）集める（fetchers/test_all.py で確かめる）。"""
    def vals(e, pr):
        return [c['mainsnak']['datavalue']['value'] for c in e.get('claims', {}).get(pr, [])
                if c.get('mainsnak', {}).get('datavalue')]
    for q, e in ents.items():
        ja = e.get('labels', {}).get('ja', {}).get('value', '').strip()
        xs = [v for v in vals(e, 'P2002') if isinstance(v, str)]
        igs = [v for v in vals(e, 'P2003') if isinstance(v, str)]
        if not ja or not (xs or igs):
            continue
        v = items.setdefault(q, {'ja': set(), 'birth': set(), 'kinds': set(), 'x': set(), 'ig': set()})
        v['ja'].add(ja)
        v['kinds'].add(kind)
        for b in vals(e, 'P569'):
            t = b.get('time', '') if isinstance(b, dict) else ''
            if re.match(r'\+\d{4}-\d\d-\d\d', t) and not t[6:11].endswith('-00') and t[6:8] != '00':
                v['birth'].add(t[1:11])
        v['x'].update(a.lstrip('@') for a in xs)
        v['ig'].update(a.lstrip('@') for a in igs)
        for a in e.get('aliases', {}).get('ja', []):
            aliases.setdefault(q, set()).add(a['value'].strip())


def main_api():
    """Wikidata の API の検索（haswbstatement・haslabel:ja）と wbgetentities で、main と同じ表を作る。"""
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
    items, aliases = {}, {}
    for occ, kind in OCC_QIDS.items():
        qids = set()
        for q in (f'haswbstatement:P106={occ} haswbstatement:P2003 haslabel:ja', f'haswbstatement:P106={occ} haswbstatement:P2002 haslabel:ja'):
            off = 0
            while off is not None and off < 10000:
                j = get({'action': 'query', 'list': 'search', 'srsearch': q, 'srnamespace': 0, 'srlimit': 500, 'srprop': '', 'sroffset': off})
                if not j:
                    sys.exit('!!! Wikidata の API につながらなかったので書き込まない')
                qids.update(s_['title'] for s_ in j.get('query', {}).get('search', []))
                off = j.get('continue', {}).get('sroffset')
                time.sleep(1)
        qids = sorted(qids)
        print(kind, occ, len(qids), flush=True)
        for k in range(0, len(qids), 50):
            j = get({'action': 'wbgetentities', 'ids': '|'.join(qids[k:k + 50]), 'props': 'labels|aliases|claims', 'languages': 'ja'})
            if j:
                items_from_entities(j.get('entities', {}), kind, items, aliases)
            time.sleep(1)
    rows = rows_from(items)
    if len(rows) < 100:
        sys.exit(f'!!! 集まった項目が少ない（{len(rows)}）ので書き込まない')
    with open(os.path.join(HERE, 'data', 'sns', 'wikidata_occ.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['qid', 'name_ja', 'birth', 'kinds', 'x', 'instagram'])
        w.writerows(rows)
    print('書いた項目', len(rows))
    ares = [{'item': {'value': q}, 'alias': {'value': a}} for q, s_ in aliases.items() for a in s_]
    arows = alias_rows(ares, rows)
    if arows:
        with open(os.path.join(HERE, 'data', 'sns', 'wikidata_occ_alias.tsv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(['qid', 'name_ja', 'birth', 'kinds', 'x', 'instagram'])
            w.writerows(arows)
    print('別名の行', len(arows))


def main():
    res = ask(Q_OCC % ' '.join(json.dumps(k) + '@en' for k in OCC))
    if not res:
        print('SPARQL が読めないので Wikidata の API の検索で読む', flush=True)
        return main_api()
    occs = collections.defaultdict(set)
    for b in res:
        occs[OCC[b['l']['value']]].add(b['occ']['value'].rsplit('/', 1)[-1])
    for q, k in EXTRA.items():
        occs[k].add(q)
    print('職業の項目', dict(occs), flush=True)
    items, bad = {}, 0
    for kind, qs in occs.items():
        for q in sorted(qs):
            r = ask(Q % q)
            if r is None:
                bad += 1
                continue
            print(kind, q, len(r), flush=True)
            add(r, kind, items)
            time.sleep(2)
    rows = rows_from(items)
    if len(rows) < 100 or bad > 3:
        sys.exit(f'!!! 集まった項目が少ない（{len(rows)}）かつながらない職業が多い（{bad}）ので書き込まない')
    with open(os.path.join(HERE, 'data', 'sns', 'wikidata_occ.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['qid', 'name_ja', 'birth', 'kinds', 'x', 'instagram'])
        w.writerows(rows)
    print('書いた項目', len(rows), 'X', sum(1 for r in rows if r[4]), 'Instagram', sum(1 for r in rows if r[5]))
    ares = []
    for kind, qs in occs.items():
        for q in sorted(qs):
            r = ask(Q_ALIAS % q)
            if r:
                ares += r
            time.sleep(2)
    arows = alias_rows(ares, rows)
    if arows:
        with open(os.path.join(HERE, 'data', 'sns', 'wikidata_occ_alias.tsv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(['qid', 'name_ja', 'birth', 'kinds', 'x', 'instagram'])
            w.writerows(arows)
    print('別名の行', len(arows))


if __name__ == '__main__':
    main()
