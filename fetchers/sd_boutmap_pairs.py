"""海外の記録サイトの試合ごとの選手番号（data/sherdog/bout_map.tsv）で、1人の番号の試合がこのサイトの2つ以上の選手ページに分かれているもの（split）と、
1つのページに2つ以上の番号がまざっているもの（mix）を出す（作業4 2026-12-26。要 pykakasi。試合番号がずれて別の試合に当たるのを、名前のローマ字の近さ 0.6 以上で外す。調べもの用。自動では直さない。build のあとに実行）。

  python3 fetchers/sd_boutmap_pairs.py split > 候補.tsv   … 番号・ページと名前と試合数（多い順）・分かれた方の試合
  python3 fetchers/sd_boutmap_pairs.py mix   > 候補.tsv   … ページ・番号と試合数・少ない方の試合
あちらの番号が2人をまぜていることもある（階級が大きく離れる・同じ時期に別の所属）。split_person.tsv で分けた名前は理由を読んでから決める。
同じ大会に両方のページがいる組（split）は出さない。
"""
import collections, csv, difflib, json, os, re, sys
import pykakasi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
EV = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
split = {l.split('\t')[0] for l in open('data/split_person.tsv', encoding='utf-8')}
mode = sys.argv[1] if len(sys.argv) > 1 else 'split'

kk = pykakasi.kakasi()
_rc = {}
def rom(x):
    if x not in _rc:
        r = ''.join(y['hepburn'] for y in kk.convert(re.sub(r'[（(].*?[）)]', '', x or '')))
        _rc[x] = re.sub('[^a-z]', '', r.lower())
    return _rc[x]
def ok(url, nm):   # 試合番号のずれで別の試合に当たっていないか：あちらの住所の名前とこちらの名前のローマ字が近いときだけ
    u = re.sub(r'-\d+$', '', url.split('/')[-1]).lower().split('-')
    a = rom(nm)
    return max(difflib.SequenceMatcher(None, ''.join(u), a).ratio(), difflib.SequenceMatcher(None, ''.join(reversed(u)), a).ratio()) >= 0.6
idx = {}
for k, bs in B.items():
    for b in bs:
        idx[(k, str(b[0]))] = None if (k, str(b[0])) in idx or not b[0] else b   # 同じ大会に同じ番号の試合が2つ以上・番号0の試合は番号だけで決まらないので使わない（作業5 2027-01-01）
u2p = collections.defaultdict(lambda: collections.defaultdict(list))
p2u = collections.defaultdict(lambda: collections.defaultdict(list))
for r in csv.DictReader(open('data/sherdog/bout_map.tsv', encoding='utf-8'), delimiter='\t'):
    b = idx.get((r['event_id'], r['match_no']))
    if not b:
        continue
    a, c = r['f1_url'], r['f2_url']
    if r.get('flip'):
        a, c = c, a
    for url, pid, nm in ((a, b[1], b[2]), (c, b[3], b[4])):
        if url and pid and ok(url, nm):
            d = EV.get(r['event_id'], ['', ''])[1]
            u2p[url][pid].append((d, r['event_id'], r['match_no'], nm))
            p2u[pid][url].append((d, r['event_id'], r['match_no'], nm))

if mode == 'split':
    for url, ps in sorted(u2p.items(), key=lambda x: -len(x[1])):
        if len(ps) < 2:
            continue
        order = sorted(ps, key=lambda p: -len(ps[p]))
        main = order[0]
        mev = {x[1] for x in ps[main]}
        for p in order[1:]:
            if {x[1] for x in ps[p]} & mev:
                continue
            nm = F.get(p, ['?'])[0]
            print('\t'.join([url, main, F.get(main, ['?'])[0], str(len(ps[main])), p, nm, str(len(ps[p])), 'SPLIT' if nm in split else '',
                             ' ; '.join(f'{x[0]} {x[1]} {x[2]} [{x[3]}]' for x in sorted(ps[p]))]))
else:
    for pid, us in sorted(p2u.items(), key=lambda x: -len(x[1])):
        if len(us) < 2:
            continue
        order = sorted(us, key=lambda u: -len(us[u]))
        print('\t'.join([pid, F.get(pid, ['?'])[0]] + [f'{u}({len(us[u])}：{min(x[0] for x in us[u])}〜{max(x[0] for x in us[u])})' for u in order]))
