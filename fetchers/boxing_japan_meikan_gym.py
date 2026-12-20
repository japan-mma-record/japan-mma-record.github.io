#!/usr/bin/env python3
"""日本タイトルマッチ・OPBF の所属の空きを、ボクシング選手名鑑の全戦績の「相手の欄の括弧（その日の所属）」から埋める（作業5 2026-12-21）。
作業6 の fetchers/boxing_meikan_gym.py の find()・own()（①同じ日の行 ②前後2年以内の前と後の行の括弧が同じ ③選手ページの移籍の流れを
ほかの選手の括弧が全部支える）をそのまま使う。

  python3 fetchers/boxing_japan_meikan_gym.py <RSS のフォルダ> [...]
      … data/boxing_japan/bouts.tsv・data/boxing_opbf/bouts.tsv の所属が空の選手を埋め、data/boxing_japan/gyms_meikan.tsv
        （kind, date, fighter, gym, source, note）に足す。boxing_japan.py parse は、ほかの出典で所属が決まらないときにこの表を使う
        （毎週の取り込みでも消えない）。
"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_meikan_gym as MG   # noqa: E402
import boxing_japan_meikan as M   # noqa: E402

ROOT = MG.ROOT
GP = os.path.join(ROOT, 'data', 'boxing_japan', 'gyms_meikan.tsv')
F = ['kind', 'date', 'fighter', 'gym', 'source', 'note']


def run(folders):
    obs = MG.observations(folders)
    pages = MG.own_pages(folders)
    al, _ = MG.aliases(obs)
    for k in obs:
        obs[k] = [(d, al.get(g, g), u) for d, g, u in obs[k]]
    old = list(csv.DictReader(open(GP, encoding='utf-8'), delimiter='\t')) if os.path.exists(GP) else []
    have = {(r['kind'], r['date'], M.nk(r['fighter'])) for r in old}
    add = []
    for kind, t in (('japan', 'boxing_japan'), ('opbf', 'boxing_opbf')):
        p = os.path.join(ROOT, 'data', t, 'bouts.tsv')
        rows = list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
        n = 0
        for r in rows:
            for i in '12':
                f = r['fighter' + i]
                if r.get('gym' + i) or not f or (kind, r['date'], M.nk(f)) in have:
                    continue
                x = MG.find(obs, f, r['date']) or MG.own(pages, obs, f, r['date'])
                if not x:
                    continue
                r['gym' + i] = x[0]
                n += 1
                have.add((kind, r['date'], M.nk(f)))
                add.append({'kind': kind, 'date': r['date'], 'fighter': f, 'gym': x[0], 'source': x[1], 'note': x[2] + '。作業5'})
        with open(p, 'w', encoding='utf-8', newline='') as fo:
            w = csv.DictWriter(fo, fieldnames=list(rows[0].keys()), delimiter='\t', lineterminator='\n')
            w.writeheader(); w.writerows(rows)
        emp = sum((not r['gym1']) + (not r['gym2']) for r in rows)
        print(f'{kind} +{n}（空 {emp}/{2 * len(rows)}）', file=sys.stderr)
    with open(GP, 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, fieldnames=F, delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(old + add)
    for a in add:
        print(a['kind'], a['date'], a['fighter'], a['gym'], a['note'][:40], file=sys.stderr)


if __name__ == '__main__':
    run(sys.argv[1:])
