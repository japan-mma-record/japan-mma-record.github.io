#!/usr/bin/env python3
"""日本タイトルマッチ・OPBF の所属の空きを、ボクシング選手名鑑の全戦績の「相手の欄の括弧（その日の所属）」から埋める（作業5 2026-12-21）。
作業6 の fetchers/boxing_meikan_gym.py の find()・own()（①同じ日の行 ②前後2年以内の前と後の行の括弧が同じ ③選手ページの移籍の流れを
ほかの選手の括弧が全部支える）をそのまま使う。

  python3 fetchers/boxing_japan_meikan_gym.py <RSS のフォルダ> [...]
      … data/boxing_japan/bouts.tsv・data/boxing_opbf/bouts.tsv の所属が空の選手を埋め、data/boxing_japan/gyms_meikan.tsv
        （kind, date, fighter, gym, source, note）に足す。boxing_japan.py parse は、ほかの出典で所属が決まらないときにこの表を使う
        （毎週の取り込みでも消えない）。
"""
import csv, html, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_meikan_gym as MG   # noqa: E402
import boxing_japan_meikan as M   # noqa: E402

ROOT = MG.ROOT
GP = os.path.join(ROOT, 'data', 'boxing_japan', 'gyms_meikan.tsv')
F = ['kind', 'date', 'fighter', 'gym', 'source', 'note']


CNMAP = {'比': 'フィリピン', 'フィリピン': 'フィリピン', '韓': '韓国', '韓国': '韓国', 'タイ': 'タイ', 'インドネシア': 'インドネシア', '豪': 'オーストラリア',
         '米': 'アメリカ', '中国': '中国', '台湾': '台湾', 'モンゴル': 'モンゴル', 'メキシコ': 'メキシコ'}


def links(folders):
    """名鑑の相手の欄の名前（リングネームの違う書き方）と、その相手の名鑑のページの名前（リンク先）の組。同じ人と名鑑がリンクで示すもの。
    nk(ページの名前) -> {nk(相手の欄の名前)}（両方向）"""
    owners, fights = {}, []
    for src in folders:
        for url, c in M.items(src):
            if url in owners:
                continue
            me, fs = M.parse_item(url, c)
            if me:
                owners[url] = me
                fights += fs
    out = {}
    for f in fights:
        if f['olink'] and f['olink'] in owners and M.nk(owners[f['olink']]) != M.nk(f['opp']):
            a, b = M.nk(owners[f['olink']]), M.nk(f['opp'])
            out.setdefault(a, set()).add(b)
            out.setdefault(b, set()).add(a)
    return out


def countries(folders):
    """nk(名前) -> [(日付, 国)]：名鑑の戦績の相手の欄の括弧が国（比・韓・タイ など）のもの。"""
    out = {}
    seen = set()
    for src in folders:
        for url, c in M.items(src):
            if url in seen:
                continue
            seen.add(url)
            for p in re.findall(r'<p>(.*?)</p>', c, re.S):
                for ln in re.split(r'<br\s*/?>', p):
                    t = M.html.unescape(re.sub(r'<[^>]+>', '', ln)).replace('\xa0', ' ').strip()
                    m = re.match(r'(\d{4})/(\d{2})/(\d{2})\s*[○●△×]\s*(.*?)\u3000+\s*(\S.*)$', t)
                    if not m:
                        continue
                    mo = re.match(r'(.+?)\s*\(([^()]*)\)\s*$', m[5].strip())
                    if mo and mo[2].strip() in CNMAP:
                        out.setdefault(M.nk(M.jname(mo[1])), []).append((f'{m[1]}-{m[2]}-{m[3]}', CNMAP[mo[2].strip()], url))
    return out


def run(folders):
    obs = MG.observations(folders)
    LK = links(folders)
    CO = countries(folders)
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
                if not x:   # 名鑑のリンクで同じ人と分かる別の書き方（太尊康輝＝帝尊康輝 など）の行
                    xs = [y for y in (MG.find(obs, a, r['date']) for a in sorted(LK.get(M.nk(f), ()))) if y]
                    if xs and len({y[0] for y in xs}) == 1:
                        x = (xs[0][0], xs[0][1], xs[0][2] + '（名鑑のリンクで同じ人と分かる別の書き方の行）')
                if not x and kind == 'opbf':   # 海外の選手：同じ日（前後1日）の名鑑の相手の欄の括弧の国
                    cs = [(c, u) for d, c, u in CO.get(M.nk(f), []) if M.days(d, r['date']) <= 1]
                    if len({c for c, u in cs}) == 1:
                        x = (cs[0][0], cs[0][1], '名鑑の相手の選手の戦績のその日の行の括弧（国）')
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
