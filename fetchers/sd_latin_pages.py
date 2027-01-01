"""海外の記録サイトにしか無い大会（大会番号 sd…）から作られた英字の名前の選手ページが、同じ選手のカタカナのページと分かれている候補を出す
（作業4 2026-12-25。調べもの用。自動では直さない。build のあとに実行する）。

英字のページの sd… の大会の試合を data/sherdog/fights.tsv で引いて、あちらの選手 URL を出し、
同じ URL がほかのページ（data/sherdog/bout_map.tsv で結ばれた試合・fighter_map.tsv）に付いていれば、その組を出す。
出力：英字ID<TAB>先ID<TAB>英字の名前<TAB>先の名前<TAB>あちらの URL<TAB>先のページで同じ URL に結ばれた試合の数
  python3 fetchers/sd_latin_pages.py > 組.tsv  → 目で見て、fetchers/page_merge_rows.py rows で bout_ids の行にする。
"""
import collections, csv, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
rd = lambda p: csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')
sdf = {}
for r in rd('data/sherdog/fights.tsv'):
    m = re.search(r'-(\d+)$', r['event_url'])
    if m:
        sdf.setdefault('sd' + m.group(1), []).append(r)
url_pages = collections.defaultdict(collections.Counter)
for r in rd('data/sherdog/bout_map.tsv'):
    _c = [b for b in B.get(r['event_id'], []) if str(b[0]) == r['match_no']]
    for b in (_c if len(_c) == 1 and r['match_no'] not in ('', '0') else []):   # 同じ番号の試合が2つ以上（オープニングファイト・番号の無い試合）の結びは使わない（作業5 2027-01-01）
        if True:
            a, c = (r['f1_url'], r['f2_url']) if not r.get('flip') else (r['f2_url'], r['f1_url'])
            if b[1]: url_pages[a][b[1]] += 1
            if b[3]: url_pages[c][b[3]] += 1
for r in rd('data/sherdog/fighter_map.tsv'):
    if r['fighter_id'] in F:
        url_pages[r['url']][r['fighter_id']] += 1
low = lambda s: re.sub(r'[^a-z]', '', s.lower())
seen = set()
for k, bs in B.items():
    if not k.startswith('sd'):
        continue
    for b in bs:
        for i, n in ((1, 2), (3, 4)):
            fid, nm = b[i], b[n]
            if not fid or not re.fullmatch(r"[A-Za-z .'\-À-ÿ]+", nm or ''):
                continue
            for r in sdf.get(k, []):
                for u, un in ((r['f1_url'], r['f1_name']), (r['f2_url'], r['f2_name'])):
                    if low(un) != low(nm):
                        continue
                    cc = url_pages.get(u, collections.Counter())
                    top = cc.most_common(1)[0][1] if cc else 0
                    for pid, cnt in cc.items():
                        if cnt < 2 or cnt < top: continue   # 相手の選手を拾った間違いを除く（いちばん多く結ばれたページだけ）
                        if pid != fid and pid in F and (fid, pid) not in seen:
                            seen.add((fid, pid))
                            print('\t'.join([fid, pid, nm, F[pid][0], u, str(cnt)]))
