"""海外の大会（ONE・UFC・Road to UFC・LFA・PFL など）で、このサイトでは姓と名が逆（「夢斗水野」）や空白・引用符の違い（「雑賀 ヤン坊 達也」）で
入っている日本の選手の所属を、日本の結果記事の「水野夢斗（日本／所属）」から読む。

使い方: python3 build.py のあと、python3 fetchers/gym_rotate.py [--dates FILE] DIR [DIR...] > 足す候補.tsv
  DIR は probe-web ブランチの probe/ と同じ形（index.txt と out/N.html）。--dates FILE は URL<TAB>YYYYMMDD。
決まり:
  ・漢字の入った選手名で、その試合に所属が無いものだけ。名前を2つに切って前後を入れかえたもの（「夢斗水野」→「水野夢斗」）、
    空白・引用符を取ったものを「名前（所属）」の形で探す（gym_paren.py と同じ読み方。〇×・vs の直後か行の頭のときだけ）。
  ・ページの日付（URL の日付、--dates、出典の大会）が大会と同じ日か1日後で、その選手がその大会の1試合だけに出ているとき。
  ・名前そのまま（このサイトと同じ書き方）は読まない（gym_paren.py で読む）。
  ・見つかった所属と名前の書き方がすべてのページで1つに決まるときだけ。所属は gym_paren.py と同じ決まりで整える（国名は外す）。
"""
import os, re, sys, collections, datetime
sys.argv, _args = sys.argv[:1], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gym_paren as G


def variants(name):
    n = re.sub(r'[\s“”"″\'’・]', '', name)
    out = {n}
    for i in range(1, len(n)):
        out.add(n[i:] + n[:i])
    return [v for v in out if len(v) >= 2]


def main(args):
    while args and args[0] == '--dates':
        for line in open(args[1], encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) == 2:
                G.URLDATE[p[0]] = p[1]
        args = args[2:]
    G.NEAR = 1
    # 対象: 漢字の名前で所属の無い試合
    want = collections.defaultdict(list)   # eid -> [(bout, side, name)]
    for eid, bs in G.bouts.items():
        cnt = collections.Counter()
        for x in bs:
            cnt[x[2]] += 1
            cnt[x[4]] += 1
        for x in bs:
            for side, nm, g in ((0, x[2], x[16]), (1, x[4], x[17])):
                if g or not re.search(r'[一-龥]', nm) or cnt[nm] != 1:
                    continue
                if (eid, str(x[0]), re.sub(r'\s', '', nm)) in G.have:
                    continue
                want[eid].append((x, side, nm))
    found = collections.defaultdict(set)
    found_v = collections.defaultdict(set)
    src = {}
    for d in args:
        for line in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
            p = line.split()
            if len(p) < 4 or p[1] != '200':
                continue
            url = p[3]
            path = os.path.join(d, 'out', p[0] + '.html')
            if not os.path.exists(path):
                continue
            eids = [e for e in G.events_for(url) if e in want]
            if not eids:
                continue
            text = G.page_text(path)
            for eid in eids:
                for x, side, nm in want[eid]:
                    for v in variants(nm):
                        if v == nm or v not in text:   # 名前そのままは gym_paren.py で読む（ここでは書き方の違うものだけ）
                            continue
                        for g in G.paren_map(text, v):
                            gg = G.clean_gym(g)
                            if gg and not G.is_reading(nm, gg):
                                k = (eid, str(x[0]) if x[0] else '', nm)
                                found[k].add(gg)
                                found_v[k].add(v)
                                src.setdefault(k, (url, v, g))
    for k, gs in sorted(found.items()):
        if len(gs) == 1 and len(found_v[k]) == 1:
            url, v, g = src[k]
            print('\t'.join([k[0], k[1], k[2], next(iter(gs)), url, f'# ページでは {v}（{g}）']))


if __name__ == '__main__':
    main(_args)
