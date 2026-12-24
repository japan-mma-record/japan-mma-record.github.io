"""海外の記録サイトの選手番号を手がかりに、同じ人が2つの選手ページに分かれている候補を出す（作業4 2026-12-25。調べもの用。自動では直さない）。

build のあとに実行する（_site と data/sherdog・data/records を読むだけ）。
  python3 fetchers/sherdog_page_pairs.py map  … data/sherdog/fighter_map.tsv で同じ海外の選手番号に付いているページが2つ以上あるもの
  python3 fetchers/sherdog_page_pairs.py rec  … data/records/bouts.tsv（f… の通算戦績）の試合が、同じ日・同じ相手（名前が同じかローマ字が同じ）で別のページに入っているもの。
                                               数の多い順。2試合以上のものを中心に目で見る（1試合だけのものは、同じ大会の別の試合を拾った間違いが多い）
出た組を目で見て、data/bout_ids.tsv に試合ごとに書く（split_person.tsv に名前がある選手は source に「split_person」と書く。書かないと分け方に戻される）。
海外の記録サイトの番号が2人を混ぜていることがある（階級が大きく離れる・同じ時期に別の所属）。split_person.tsv で別の人とした組は、その理由も読んでから決める。
"""
import csv, collections, json, os, re, sys
import pykakasi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
mode = sys.argv[1] if len(sys.argv) > 1 else 'map'

if mode == 'map':
    m = collections.defaultdict(list)
    for r in csv.DictReader(open('data/sherdog/fighter_map.tsv', encoding='utf-8'), delimiter='\t'):
        if r['fighter_id'] in F:
            m[r['url']].append(r['fighter_id'])
    for u, ids in sorted(m.items()):
        if len(set(ids)) > 1:
            print(u, ' || '.join(f'{i} {F[i][0]}（{F[i][4] if len(F[i]) > 4 else "?"}件）' for i in dict.fromkeys(ids)))
else:
    kk = pykakasi.kakasi()
    memo = {}

    def rom(s):
        if s not in memo:
            memo[s] = re.sub('[^a-z]', '', ''.join(x['hepburn'] for x in kk.convert(s)).lower())
        return memo[s]

    def nn(s):
        return re.sub(r'[\s　・.\-"“”]', '', s or '').lower()
    byd = collections.defaultdict(list)
    for k, bs in B.items():
        for b in bs:
            byd[ev[k][1]].append((k, b))
    cand = collections.defaultdict(list)
    for r in csv.DictReader(open('data/records/bouts.tsv', encoding='utf-8'), delimiter='\t'):
        fid, op = r['fighter_id'], r['opponent']
        if fid not in F:
            continue
        day = byd.get(r['date'], [])
        if any(b[1] == fid or b[3] == fid for k, b in day):
            continue
        for k, b in day:
            for me, o in ((1, 3), (3, 1)):
                on = b[o + 1] or ''
                if b[me] and b[me] != fid and (nn(on) == nn(op) or (len(on) > 1 and rom(on) == re.sub('[^a-z]', '', op.lower()))):
                    cand[(b[me], fid)].append((r['date'], k, b[0]))
    for (s, f), l in sorted(cand.items(), key=lambda x: -len(x[1])):
        print(len(l), s, F.get(s, ['?'])[0], '->', f, F[f][0], l[:4], sep='\t')
