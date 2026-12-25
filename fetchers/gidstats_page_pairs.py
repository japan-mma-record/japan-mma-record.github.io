"""記録サイト gidstats の1人の選手ページ（data/sns/gidstats.tsv の fights 列＝試合の日と相手の住所）の試合が、
このサイトの2つ以上の選手ページに分かれているものを出す（作業4 2026-12-26。調べもの用。自動では直さない。build のあとに実行。要 pykakasi）。

  python3 fetchers/gidstats_page_pairs.py > 候補.tsv      … gidstats（data/sns/gidstats.tsv）
  python3 fetchers/gidstats_page_pairs.py sd > 候補.tsv   … 海外の記録サイトの選手ページ（data/sherdog/fighters.tsv の戦績。日本の大会も海外の大会も）
  python3 fetchers/gidstats_page_pairs.py sd mix > 候補.tsv … 逆に、1つのページの試合があちらの2人以上の選手に当たったもの（まざりの候補）
当て方：gidstats の試合の日（前後1日）に、このサイトで「相手の名前のローマ字が gidstats の相手の名前（住所の英字）と近い（0.75 以上）」
試合があり、こちら側の名前のローマ字も gidstats の名前と近い（0.5 以上。リングネームは外れる）ものだけを、その gidstats の選手の試合とみなす。
出力：近さの平均・gidstats の住所・gidstats の名前・まとめ先の候補（いちばん多いページ）・分かれたページ・そのページの名前・当たった試合。
同じ大会に両方のページがいる組・同じ日に両方のページが試合をしている組は出さない。出た組は目で見て、data/bout_ids.tsv に書く（page_merge_rows.py）。
"""
import collections, csv, datetime, difflib, json, os, re, sys
import pykakasi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
csv.field_size_limit(10**9)
kk = pykakasi.kakasi()
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
EV = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}

_rc = {}
def rom(s):
    s = re.sub(r'[（(].*?[）)]|[“”"].*?[“”"]', ' ', s or '')
    if s in _rc:
        return _rc[s]
    if re.search(r'[ぁ-んァ-ヶ一-龥]', s):
        r = ' '.join(x['hepburn'] for x in kk.convert(s.replace('・', ' ').replace('＝', ' ')))
    else:
        r = s
    r = re.sub(r'[^a-z ]', '', r.lower())
    r = ' '.join(r.split())
    _rc[s] = r
    return r

def sim(a, b):
    if not a or not b:
        return 0
    x = a.replace(' ', ''); y = b.replace(' ', '')
    s1 = difflib.SequenceMatcher(None, x, y).ratio()
    s2 = difflib.SequenceMatcher(None, ''.join(sorted(a.split())), ''.join(sorted(b.split()))).ratio()
    s3 = difflib.SequenceMatcher(None, ''.join(reversed(a.split())), y).ratio()
    return max(s1, s2, s3)

def slugname(u):
    m = re.search(r'/fighters/([^/]+?)(?:-\d+)?\.html', u)
    return ' '.join(re.sub(r'[^a-z_ ]', '', m.group(1).lower()).replace('_', ' ').split()) if m else ''

byday = collections.defaultdict(list)
pagesev = collections.defaultdict(set)
pagedays = collections.defaultdict(set)
for k, bs in B.items():
    e = EV.get(k)
    if not e or not e[1]:
        continue
    for b in bs:
        if len(b) > 11 and b[11] in ('柔術', 'グラップリング'):
            continue
        for i, n, o in ((1, 2, 4), (3, 4, 2)):
            if b[i]:
                ro = rom(b[o])
                for t in {w[:3] for w in ro.split() if len(w) >= 2}:
                    byday[(e[1], t)].append((b[i], b[n], b[o], k, b[0], ro))
                pagesev[b[i]].add(k)
                pagedays[b[i]].add(e[1])

G = {}
SRC = sys.argv[1] if len(sys.argv) > 1 else 'gid'
if SRC == 'sd':   # 海外の記録サイトの選手ページ（data/sherdog/fighters.tsv の record 列）を同じ形に直して使う
    for r in csv.DictReader(open('data/sherdog/fighters.tsv', encoding='utf-8'), delimiter='\t'):
        fs = []
        for x in (r.get('record') or '').split('¦'):
            c = x.split('|')
            if len(c) >= 4 and c[0]:
                fs.append(c[0] + ':' + c[2])
                G.setdefault(c[2], {'url': c[2], 'name': c[3], 'fights': ''})
        G[r['url']] = {'url': r['url'], 'name': r['name'], 'fights': ';'.join(fs)}
else:
    for r in csv.DictReader(open('data/sns/gidstats.tsv', encoding='utf-8'), delimiter='\t'):
        G[r['url']] = r

def days(d):
    try:
        x = datetime.date.fromisoformat(d)
    except ValueError:
        return [d]
    return [(x + datetime.timedelta(days=k)).isoformat() for k in (0, -1, 1)]

OPMIN = float(os.environ.get('OPMIN', '0.75'))   # 相手の名前の近さの下限
MEMIN = float(os.environ.get('MEMIN', '0.5'))    # こちら側の名前の近さの下限
out = []
pg = collections.defaultdict(dict)   # このサイトのページ → あちらの選手 → 当たった試合（mix 用）
for u, r in G.items():
    me = ' '.join(re.sub(r'[^a-z ]', '', (r['name'] or slugname(u)).lower()).split())
    if not me or not r.get('fights'):
        continue
    hits = collections.defaultdict(list)
    sims = []
    for f in r['fights'].split(';'):
        if ':' not in f:
            continue
        d, ou = f.split(':', 1)
        op = G.get(ou, {}).get('name') or slugname(ou)
        op = ' '.join(re.sub(r'[^a-z ]', '', op.lower()).split())
        best = None
        seen = set()
        for dd in days(d):
            for t in {w[:3] for w in op.split() if len(w) >= 2}:
              for pid, nm, onm, k, mno, ro in byday.get((dd, t), []):
                if (k, mno, pid) in seen:
                    continue
                seen.add((k, mno, pid))
                so = sim(ro, op)
                if so < OPMIN:
                    continue
                ss = sim(rom(nm), me)
                if ss < MEMIN:
                    continue
                c = (so + ss, pid, nm, k, mno, dd, onm)
                if not best or c > best:
                    best = c
        if best:
            hits[best[1]].append(best)
            sims.append(best[0] / 2)
    for p, hs in hits.items():
        pg[p][u] = hs
    if len(hits) < 2:
        continue
    main = max(hits, key=lambda p: len(hits[p]))
    for p, hs in hits.items():
        if p == main:
            continue
        if pagesev[p] & pagesev[main]:
            continue
        if {h[5] for h in hs} & pagedays[main]:
            continue
        out.append((sum(sims) / len(sims), u, r['name'], main, F.get(main, ['?'])[0], len(hits[main]), p, F.get(p, ['?'])[0], len(hs),
                    ' ; '.join(f'{h[3]} {h[4]} {h[5]} vs {h[6]} [{h[2]}]' for h in hs)))
if 'mix' in sys.argv[1:]:   # 1つのページの試合が、あちらの2人以上の選手に当たったもの（同じ名前の別の人のまざり）
    for p, us in pg.items():
        if len(us) >= 2:
            print('\t'.join([p, F.get(p, ['?'])[0]] + [f'{G[u]["name"]} {u}（' + ' ; '.join(f'{h[3]} {h[4]} {h[5]} vs {h[6]}' for h in hs) + '）' for u, hs in us.items()]))
    sys.exit()
out.sort(reverse=True)
for o in out:
    print(f'{o[0]:.2f}\t' + '\t'.join(str(x) for x in o[1:]))
