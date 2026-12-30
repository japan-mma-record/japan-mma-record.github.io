"""取ったことのある記事から、「名前（所属）」の形でない所属（名前の次の行・「名前／所属」「所属：〇〇」・「所属 名前」など）を読む（作業6 2026-12-21）。

使い方（python3 build.py と python3 fetchers/gym_articles.py fetch のあと）:
  python3 fetchers/gym_adjacent.py [--all] [--no-history] [textdump のフォルダ…] > 候補.tsv
記事に出てくる選手の名前のすぐ後（または、すぐ前）に、gyms.tsv に2回以上ある所属の書き方がそのまま続くものを集める。
サイト（住所のホスト）と間の字の形ごとに、もう所属が入っている試合で答え合わせをして、20人以上・97%以上合う形だけを出す。--all を付けると、ほかの候補も頭に「?」を付けて出す（目で見て決める）。
見るのは、大会の出典に挙げたページと、日付が大会の3日前〜2日後のページだけ。
"""
import sys, os, re, json, collections, datetime
import gym_articles as ga
A = ga.args
REPO = ga.REPO
ALL = '--all' in A


def main(dirs, history):
    import gym_paren as gp
    D = datetime.date.fromisoformat
    S = json.load(open(f'{REPO}/data/site.json'))
    skip = set(S['bjj_promotions']) | set(S['grappling_promotions']) | {p for p in S['standup_promotions'] if p.startswith('boxing')} | {'kyokushin', 'shinkyokushin', 'kyokushinkan', 'breakingdown', 'ganryujima'}
    fold = lambda s: re.sub(r'[ \t\r\f\v・．.\-－‐’\'`]', '', gp.vfold(s).replace('　', ' ')).lower()
    canon = collections.defaultdict(collections.Counter)
    for x in open(f'{REPO}/data/gyms.tsv', encoding='utf-8').read().splitlines()[1:]:
        p = x.split('\t')
        if len(p) > 3 and p[3].strip():
            canon[fold(p[3])][p[3].strip()] += 1
    G = {g for g, c in canon.items() if sum(c.values()) >= 2 and len(g) >= 2 and not ga.NG.search(c.most_common(1)[0][0])
         and not gp.BAD.search(c.most_common(1)[0][0]) and c.most_common(1)[0][0] not in gp.COUNTRIES | gp.PREFS | gp.STYLES and g not in ('フリー', '無所属')}
    ML = max(map(len, G))
    byd, srcs, evs = collections.defaultdict(list), collections.defaultdict(set), {}
    for e in gp.ev:
        if e[2] in skip or len(e[1]) != 10:
            continue
        L = []
        for b in gp.bouts.get(e[0], []):
            if any(c in (b[2] or '') + (b[4] or '') for c in '＆&'):
                continue
            for k, n in ((16, 2), (17, 4)):
                if b[n] and len(fold(b[n])) >= 3:
                    h = (e[0], str(b[0] or ''), gp.nz(b[n])) in gp.have
                    if b[k] or not h:
                        L.append((fold(b[n]), b[k] or '', b[n].strip(), str(b[0] or '')))
        evs[e[0]] = L
        byd[e[1]].append(e[0])
        for u in e[5]:
            srcs[u].add(e[0])
    names = {x[0] for L in evs.values() for x in L}
    hit = collections.defaultdict(list)   # (host, 形) -> [(大会, 番号, 名前, いまの所属, 読んだ所属, 住所)]
    mid = re.compile(r'(?:[（(\[［][ぁ-んァ-ヶー゛a-z/／ ]{2,40}[)）\]］])?(?:選手)?([\n／/|｜,，、:：【\[［〔「＝=○×●△]{0,3})(所属[:：]?\n?|ジム[:：]\n?)?')
    for u, d, how, t in ga.pages(dirs, history):
        if ga.SKIPPAGE.search(u) or u.count('/') < 3:
            continue
        es = set(srcs.get(u, ()))
        try:
            d = D(d)
            if how == 'u':
                for k in range(-2, 4):
                    es.update(byd.get((d + datetime.timedelta(k)).isoformat(), ()))
        except ValueError:
            pass
        if not es:
            continue
        T = re.sub(r'\n+', '\n', fold(t))
        host = u.split('/')[2]
        cnt = collections.Counter(x[0] for i in es for x in {(y[0], i) for y in evs.get(i, ())})
        for i in es:
            for nm, g0, n0, no in evs.get(i, ()):
                if cnt[nm] > 1:
                    continue
                p = T.find(nm)
                while p >= 0:
                    q = p + len(nm)
                    if not (p and re.match('[一-鿿ァ-ヶーa-z]', T[p - 1]) and re.match('[ァ-ヶーa-z]', nm[0])):
                        m = mid.match(T, q)
                        s = m.end()
                        for L in range(min(ML, len(T) - s), 1, -1):
                            if T[s:s + L] in G:
                                if s + L >= len(T) or re.match(r'[\n（(）)／/|｜,，、】\]］〕」○×●△&;:：]|所属|vs', T[s + L:s + L + 2]):
                                    hit[(host, m[1], m[2] or '')].append((i, no, n0, g0, T[s:s + L], u, T[max(0, p - 15):s + L + 15].replace('\n', '⏎')))
                                break
                        for L in range(min(ML, p), 1, -1):
                            for sep in ('', '所属', '所属の', '\n', '】', '/', '）', ')'):
                                if T.endswith(sep, 0, p) and T[p - len(sep) - L:p - len(sep)] in G and (p - len(sep) - L == 0 or not re.match('[一-鿿ァ-ヶーa-z0-9]', T[p - len(sep) - L - 1])):
                                    hit[(host, 'pre' + sep, '')].append((i, no, n0, g0, T[p - len(sep) - L:p - len(sep)], u, T[max(0, p - L - 15):q + 15].replace('\n', '⏎')))
                                    break
                            else:
                                continue
                            break
                    p = T.find(nm, q)
    res = collections.defaultdict(list)
    for k, v in sorted(hit.items(), key=lambda x: -len(x[1])):
        chk = {(x[0], x[1], x[2], x[4]): fold(x[3]) for x in v if x[3]}
        ok = sum(g == k2[3] for k2, g in chk.items())
        new = {(x[0], x[1], x[2]) for x in v if not x[3]}
        if new:
            print(k, 'あり', len(chk), '合う', ok, '新', len(new), file=sys.stderr)
        for x in v:
            if not x[3]:
                res[x[:3]].append((x[4], x[5], x[6], len(chk), ok / max(1, len(chk)), k))
    n = 0
    for k, v in sorted(res.items()):
        good = [x for x in v if x[3] >= 20 and x[4] >= .97]
        if good and len({x[0] for x in good}) == 1:
            x = good[0]
            n += 1
            print('\t'.join((*k, canon[x[0]].most_common(1)[0][0], x[1], x[2])))
        elif ALL:   # 形の答え合わせが足りない候補（目で見て決める）
            for x in v:
                print('\t'.join(('?', *k, canon[x[0]].most_common(1)[0][0], x[1], x[2], repr(x[5]), f'{x[4]:.0%}/{x[3]}')))
    print(n, '人', file=sys.stderr)


if __name__ == '__main__':
    main([x for x in A if x[:2] != '--'], '--no-history' not in A)
