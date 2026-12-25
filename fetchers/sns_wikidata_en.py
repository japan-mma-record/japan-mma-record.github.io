"""海外の選手の本人の SNS（X・Instagram）を、Wikidata の英語の名前と生年月日で引く（作業9 2026-12-25 9回目）。

fetchers/sns_wikidata_sherdog.py は、Wikidata の項目に海外の記録サイトの選手番号（P2818）があるときだけ結ぶ。
番号の無い項目（Bellator・LFA・Cage Warriors・ACA・Brave CF などの選手に多い）を拾うため、
- 職業（P106）が格闘技（fetchers/sns_wikidata_occ.py の OCC と同じ）で、P2818 が無く、英語のラベルと生年月日（P569）と、
  X（P2002）か Instagram（P2003）を持つ項目を集め、
- 海外の記録サイトの選手（data/sherdog/fighters.tsv の名前と生年月日）と、英字の名前（記号・大文字小文字・アクセントを除いて）と
  生年月日の両方が同じで、どちらの側も1人だけに決まるものだけを結ぶ。
- その選手番号にこのサイトの選手ページが1つだけ結ばれているとき（data/sherdog/fighter_map.tsv）だけ書く。
- 同じサービスでアカウントが2つ以上ある項目、2つ以上の項目に出るアカウントは載せない。
使い方: python3 fetchers/sns_wikidata_en.py  → data/sns/wikidata_en.tsv（fighter_id, sd_id, x, instagram, qid）
GitHub Actions（.github/workflows/sns.yml の only に wden）で毎月動かす。build.py は wikidata_sherdog.tsv の次に使う（無い方だけ足す）。
"""
import collections, csv, json, os, re, sys, time, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sns_wikidata_occ as occ   # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = '''SELECT ?item ?en ?birth ?x ?ig WHERE {
  ?item wdt:P106 wd:%s ; rdfs:label ?en ; wdt:P569 ?birth .
  FILTER(LANG(?en) = "en")
  FILTER NOT EXISTS { ?item wdt:P2818 ?sd . }
  OPTIONAL { ?item wdt:P2002 ?x . }
  OPTIONAL { ?item wdt:P2003 ?ig . }
  FILTER(BOUND(?x) || BOUND(?ig))
}'''


def key(name):
    s = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)


def num(s):
    m = re.search(r'(\d+)\s*/?\s*$', s or '')
    return m.group(1) if m else ''


def collect(res, items):
    for b in res:
        q = b['item']['value'].rsplit('/', 1)[-1]
        v = items.setdefault(q, {'en': set(), 'birth': set(), 'x': set(), 'ig': set()})
        v['en'].add(b['en']['value'].strip())
        if re.match(r'\d{4}-\d\d-\d\d', b['birth']['value']):
            v['birth'].add(b['birth']['value'][:10])
        if 'x' in b:
            v['x'].add(b['x']['value'].lstrip('@'))
        if 'ig' in b:
            v['ig'].add(b['ig']['value'].lstrip('@'))


def match(items, sd_people, fmap):
    """items: qid → {'en','birth','x','ig'}。sd_people: [(sd_url, name, birth)]。fmap: 番号 → 選手ページの集合。
    fighter_id, sd_id, x, instagram, qid の行（fetchers/test_all.py で確かめる）。"""
    cx = collections.Counter(a.lower() for v in items.values() for a in v['x'])
    ci = collections.Counter(a.lower() for v in items.values() for a in v['ig'])
    wd = collections.defaultdict(list)
    for q, v in items.items():
        if len(v['en']) != 1 or len(v['birth']) != 1:
            continue
        k = key(next(iter(v['en'])))
        if len(k) >= 6:
            wd[(k, next(iter(v['birth'])))].append(q)
    sd = collections.defaultdict(list)
    for u, name, birth in sd_people:
        if birth and re.fullmatch(r'\d{4}-\d\d-\d\d', birth):
            sd[(key(name), birth)].append(u)
    out = []
    for k, qs in wd.items():
        us = sd.get(k) or []
        if len(qs) != 1 or len(us) != 1:
            continue
        n = num(us[0])
        fs = fmap.get(n) or set()
        if len(fs) != 1:
            continue
        v = items[qs[0]]
        x = next(iter(v['x'])) if len(v['x']) == 1 else ''
        ig = next(iter(v['ig'])) if len(v['ig']) == 1 else ''
        x = x if x and cx[x.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_]{1,15}', x) else ''
        ig = ig if ig and ci[ig.lower()] == 1 and re.fullmatch(r'[A-Za-z0-9_.]{1,30}', ig) else ''
        if x or ig:
            out.append([next(iter(fs)), n, x, ig, qs[0]])
    out.sort(key=lambda r: int(r[1]))
    return out


def main():
    fmap = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        n = num(r.get('url'))
        if n and r.get('fighter_id'):
            fmap[n].add(r['fighter_id'])
    sd_people = [(r['url'], r['name'], r.get('birth') or '') for r in csv.DictReader(
        open(os.path.join(HERE, 'data', 'sherdog', 'fighters.tsv'), encoding='utf-8'), delimiter='\t')]
    print('海外の記録サイトの選手', len(sd_people), '生年月日あり', sum(1 for p in sd_people if p[2]), flush=True)
    res = occ.ask(occ.Q_OCC % ' '.join(json.dumps(k) + '@en' for k in occ.OCC))
    if not res:
        sys.exit('!!! Wikidata につながらなかったので書き込まない')
    qs = {b['occ']['value'].rsplit('/', 1)[-1] for b in res} | set(occ.EXTRA)
    print('職業の項目', len(qs), flush=True)
    items, bad = {}, 0
    for q in sorted(qs):
        r = occ.ask(Q % q)
        if r is None:
            bad += 1
            continue
        print(q, len(r), flush=True)
        collect(r, items)
        time.sleep(2)
    rows = match(items, sd_people, fmap)
    if len(rows) < 20 or bad > 3:
        sys.exit(f'!!! 結べた選手が少ない（{len(rows)}）かつながらない職業が多い（{bad}）ので書き込まない')
    with open(os.path.join(HERE, 'data', 'sns', 'wikidata_en.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram', 'qid'])
        w.writerows(rows)
    print('項目', len(items), '書いた選手', len(rows), 'X', sum(1 for r in rows if r[2]), 'Instagram', sum(1 for r in rows if r[3]))


if __name__ == '__main__':
    main()
