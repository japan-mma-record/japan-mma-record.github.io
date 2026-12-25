"""リングネーム（下の名前だけ・「名前・ジム名」）のページと、本名（姓＋名）のページに分かれている総合・キックの選手の候補を出す（作業4 2026-12-25。調べもの用。自動では直さない）。

build のあとに実行する（_site を読むだけ。要 pykakasi）。
  python3 fetchers/page_ringname_pairs.py       … 短い名前（竜誠・朝陽・PKセンチャイ の「朝陽」）が、長い名前（芦澤竜誠・品川朝陽）の終わりと同じ（字か読み）で、
                                                 同じ所属（page_variants.py の norm）に出ていて、同じ日に両方の名前で出ていない・時期の間が3年以内の組
  python3 fetchers/page_ringname_pairs.py prom  … 所属が重ならなくても、同じ団体で1年以内の組（片方の所属が空のもの。別の人が多いので目でよく見る）
出た行は、Wikipedia・公式・記事で同じ人と確かめられたものだけを data/bout_ids.tsv に試合ごとに書く（短い名前の試合を長い名前のページへ）。
同じジムに同じ下の名前の別の選手（きょうだい・同じ名前の後輩）がいることがあるので、階級・時期の流れも見る。
"""
import json, collections, re, sys, os
import pykakasi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
from page_variants import norm
kk = pykakasi.kakasi()
def rd(s):
    r = ''.join(x['hira'] for x in kk.convert(s)).replace(' ', '').replace('　', '').replace('・', '')
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in r)
F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
rec = collections.defaultdict(list)
for k, bs in json.load(open('_site/data/bouts.json', encoding='utf-8')).items():
    e = ev.get(k)
    if not e: continue
    for b in bs:
        if re.search('柔術|グラップ|空手|ボクシング|アマチュア（立ち技）', str(b[11] or '')) or '帯' in str(b[9]): continue
        for n, g in ((1, 16), (3, 17)):
            if b[n]: rec[b[n]].append((e[1], k, e[2], norm(b[g] if len(b) > g else ''), b[9] or ''))
done = {l.split('\t')[0] for l in open('data/split_person.tsv', encoding='utf-8')}
JP = re.compile(r'^[ぁ-んァ-ヶー一-龥々]+$')
mode = sys.argv[1] if len(sys.argv) > 1 else 'gym'
short, long_ = {}, {}
for i, rs in rec.items():
    if i not in F: continue
    n = re.sub(r'[\s　]', '', F[i][0])
    base = n.split('・')[0] if '・' in n else n
    if not JP.match(base): continue
    if 1 <= len(base) <= 3 and (len(base) >= 2 or re.match('[一-龥]', base)):
        short[i] = base
    if 3 <= len(n) <= 6 and JP.match(n):
        long_[i] = n
# 長い名前の終わり（字）と読み
endk = collections.defaultdict(set); endr = collections.defaultdict(set)
for i, n in long_.items():
    for L in (1, 2, 3):
        if len(n) - L >= 1: endk[n[-L:]].add(i)
    r = rd(n)
    for L in range(2, 7):
        if len(r) - L >= 2: endr[r[-L:]].add(i)
out = []
for s, base in short.items():
    cands = set(endk.get(base, ())) | set(endr.get(rd(base), ()) if len(rd(base)) >= 2 else ())
    for l in cands:
        if l == s or F[l][0] in done or F[s][0] in done: continue
        ds = {q[0] for q in rec[s]}; dl = {q[0] for q in rec[l]}
        if ds & dl: continue
        gs = {q[3] for q in rec[s] if q[3]}; gl = {q[3] for q in rec[l] if q[3]}
        ps = {q[2] for q in rec[s]}; pl = {q[2] for q in rec[l]}
        if mode == 'prom':
            if gs & gl or not (ps & pl): continue
            lim = 1
        else:
            if not (gs & gl): continue
            lim = 3
        gap = min(abs(int(a[:4]) - int(b[:4])) for a in ds for b in dl)
        if gap > lim: continue
        out.append((len(rec[s]) + len(rec[l]), F[s][0], s, len(rec[s]), min(ds), max(ds), '/'.join(sorted(gs))[:25], '/'.join(sorted({q[4] for q in rec[s]}))[:25],
                    F[l][0], l, len(rec[l]), min(dl), max(dl), '/'.join(sorted(gl))[:25], '/'.join(sorted({q[4] for q in rec[l]}))[:25]))
for r in sorted(out, reverse=True):
    print(*r[1:], sep=' | ')
