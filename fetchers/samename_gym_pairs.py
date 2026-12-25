"""同じ名前（空白・旧字をそろえて同じ）で2つ以上の選手ページに分かれていて、どちらにも同じ所属（書き方をそろえて、片方がもう片方を含む）の試合があるものを出す（作業4 2026-12-25。調べもの用。自動では直さない。build のあとに実行）。

  python3 fetchers/samename_gym_pairs.py > 候補.tsv
出力：名前・ページA（試合数・期間・所属の上位・団体の上位）・ページB（同じ）・重なった所属・同じ大会に両方いるか。
総合の f… のページと柔術・グラップリングの入賞のページに分かれた人（同じジム）が主。きょうだい・親子・同じジムの同じ名前の別の人がいるので、時期・階級・帯を目で見る。
同じ名前のページを分けた data/split_person.tsv の名前は印（SPLIT）を付ける（分けた理由を読んでから決める）。
"""
import json, collections, re, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
EV = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
split = {l.split('\t')[0] for l in open('data/split_person.tsv', encoding='utf-8')}
TR = str.maketrans({'髙': '高', '﨑': '崎', '邊': '辺', '邉': '辺', '澤': '沢', '齋': '斎', '齊': '斉', '濱': '浜', '櫻': '桜', '　': '', ' ': '', '・': ''})
def nn(s):
    return (s or '').translate(TR).lower()
def ng(s):
    s = re.sub(r'[\s・\-\'’"“”().（）/／,，]', '', (s or '').lower())
    for w in ('ブラジリアン柔術', '柔術アカデミー', '柔術', 'アカデミー', 'academy', 'jiujitsu', 'jiu-jitsu', 'bjj', 'gym', 'ジム', '道場', 'team', 'チーム', 'mma', '総合格闘技'):
        s = s.replace(w, '')
    return s
pages = collections.defaultdict(list)
for k, bs in B.items():
    e = EV.get(k)
    if not e:
        continue
    for b in bs:
        for i, g in ((1, 16), (3, 17)):
            if b[i]:
                pages[b[i]].append((e[1], e[2], k, (b[g] if len(b) > g else '') or ''))
byname = collections.defaultdict(list)
for pid in pages:
    if pid in F:
        byname[nn(F[pid][0])].append(pid)
def summ(p):
    rs = sorted(pages[p])
    g = collections.Counter(r[3] for r in rs if r[3]).most_common(3)
    pr = collections.Counter(r[1] for r in rs).most_common(3)
    return f'{p}({len(rs)}・{rs[0][0][:4]}〜{rs[-1][0][:4]}・{"/".join(x for x, _ in g)}・{"/".join(x for x, _ in pr)})'
for n, ps in byname.items():
    if len(ps) < 2 or len(n) < 3:
        continue
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            a, b = ps[i], ps[j]
            ga = {ng(r[3]) for r in pages[a] if len(ng(r[3])) >= 3}
            gb = {ng(r[3]) for r in pages[b] if len(ng(r[3])) >= 3}
            hit = [(x, y) for x in ga for y in gb if x in y or y in x]
            if not hit:
                continue
            same = bool({r[2] for r in pages[a]} & {r[2] for r in pages[b]})
            print(F[a][0], summ(a), summ(b), hit[0][0] + '≒' + hit[0][1], 'SAMEEV' if same else '', 'SPLIT' if F[a][0] in split or F[b][0] in split else '', sep='\t')
