"""公式の選手ページ（data/sns/official_*.tsv）・Wikidata・Wikipedia（data/sns/wikidata.tsv・wikipedia.tsv）で、
同じ本人の SNS のアカウントに2つ以上の名前が付いていて、その名前のページがどちらもサイトにある組を出す（作業4 2026-12-25。調べもの用。build のあとに実行）。
（リングネームと本名・表記の違いで2ページに分かれた候補。ジムのアカウント・きょうだい・親子の共有アカウントがあるので、所属・階級・時期を目で見る）
"""
import glob, collections, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
byname = collections.defaultdict(list)
for k, v in F.items():
    byname[re.sub(r'[\s　]', '', v[0])].append(k)
h = collections.defaultdict(set)
for p in glob.glob('data/sns/official_*.tsv') + ['data/sns/wikidata.tsv', 'data/sns/wikipedia.tsv']:
    for l in open(p, encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if p.endswith(('wikidata.tsv', 'wikipedia.tsv')):
            nm = re.sub(r'\s*\(.*\)$', '', c[0]); hs = c[1:3]
        else:
            if len(c) < 5:
                continue
            nm = c[2]; hs = c[3:5]
        nm = re.sub(r'[\s　]', '', nm)
        for x in hs:
            x = x.strip().lower()
            if x and x != '-':
                h[x].add(nm)
for x, ns in sorted(h.items()):
    ns = [n for n in ns if n in byname]
    if len(ns) > 1:
        print(x, [(n, [(i, F[i][4]) for i in byname[n]]) for n in ns])
