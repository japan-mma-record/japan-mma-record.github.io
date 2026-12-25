"""2つの選手ページを1つにまとめるための data/bout_ids.tsv の行を作る（作業4 2026-12-25。build のあとに実行。_site を読むだけ）。

  python3 fetchers/page_merge_rows.py show 元ID 先ID [元ID 先ID ...]   … 両方のページの試合（日付・団体・相手・階級・所属）を並べて見る
  python3 fetchers/page_merge_rows.py rows 組のファイル                  … 組のファイル（元ID<TAB>先ID<TAB>出典・理由）から、元のページの試合を
                                                                         先のページへ移す bout_ids の行を標準出力に出す（もう書いてある行は出さない）
名前が data/split_person.tsv にある選手は、source に「split_person」を付ける（付けないと分け方に戻される）。
"""
import json, os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
EV = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
by = {}
for k, bs in B.items():
    for b in bs:
        for i, n, o, g, og in ((1, 2, 4, 16, 17), (3, 4, 2, 17, 16)):
            if b[i]:
                by.setdefault(b[i], []).append((EV.get(k, [k, '?', '?'])[1], k, b[0], b[n], b[o], b[9], b[11], b[g] if len(b) > g else '', b))
split = {l.split('\t')[0] for l in open('data/split_person.tsv', encoding='utf-8')}

def show(i):
    print(f'--- {i} {F.get(i, ["?"])[0]}  {F.get(i)}')
    for r in sorted(by.get(i, [])):
        print('  ', r[0], EV.get(r[1], ['', '', '?'])[2], r[1], r[2], r[3], 'vs', r[4], '|', r[5], '|', r[6], '|', r[7])

def brief(i):
    rs = sorted(by.get(i, []))
    import collections
    g = collections.Counter(r[7] for r in rs if r[7]).most_common(3)
    ru = collections.Counter(r[6] or 'MMA' for r in rs).most_common(3)
    w = collections.Counter(r[5] for r in rs if r[5]).most_common(3)
    pr = collections.Counter(EV.get(r[1], ['', '', '?'])[2] for r in rs).most_common(3)
    d = f'{rs[0][0]}〜{rs[-1][0]}' if rs else '試合なし'
    nm = collections.Counter(r[3] for r in rs).most_common(3)
    return f'{i} {F.get(i, ["?"])[0]} [{len(rs)}] {d} 名{nm} 所{g} ル{ru} 級{w} 団{pr}'

if sys.argv[1] == 'show':
    a = sys.argv[2:]
    for x, y in zip(a[::2], a[1::2]):
        print('=' * 20); show(x); show(y)
elif sys.argv[1] == 'rows':
    have = set()
    for l in open('data/bout_ids.tsv', encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) > 3: have.add((c[0], c[1], c[2]))
    for l in open(sys.argv[2], encoding='utf-8'):
        if not l.strip() or l.startswith('#'): continue
        c = l.rstrip('\n').split('\t')
        x, y, note = c[:3]
        mode = c[3] if len(c) > 3 else ''   # rename＝名前も先のページの表記に直す（外国人の書き方違い）。空＝試合の名前はそのまま
        gre = c[4] if len(c) > 4 else ''    # 所属の正規表現（合う試合だけ移す）
        to = F[y][0] if mode == 'rename' else ''
        for r in by.get(x, []):
            name = r[3]
            if (r[1], str(r[2]), name) in have: continue
            if gre and not re.search(gre, r[7] or ''): continue
            src = note + ('（split_person）' if name in split or F[y][0] in split else '')
            print('\t'.join([r[1], str(r[2]), name, y, to, src]))
elif sys.argv[1] == 'brief':
    a = sys.argv[2:]
    for x, y in zip(a[::2], a[1::2]):
        print('==', brief(x)); print('  ', brief(y))
