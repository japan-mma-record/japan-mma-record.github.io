#!/usr/bin/env python3
"""ボクシングの選手ページの分かれを、ボクシング選手名鑑の全戦績で見つける（作業5 2026-12-22）。

  python3 fetchers/boxing_person_meikan.py <RSS のフォルダ> [<RSS のフォルダ> ...]
      … 名鑑の検索の RSS（run 50564687016〔+50703261982 の 182〜186 ページ目〕・50601149122・50604857658 のログ）を読み、
        サイトのボクシングの全部の表（世界戦・日本王座・OPBF・新人王戦）の試合を、名鑑の1人の選手の戦績に「同じ日（前後1日）・
        同じ相手・勝敗が合う」で当てる。1人の名鑑の選手に、サイトで2つ以上の名前が当たったら、その名前は同じ人
        （リングネーム・本名・字の違い）。候補を data/team/work/boxing_person_new.tsv に書く（目で見て data/boxing/person.tsv に足す）。

決まり（推測で入れない）：
- 当てるのは、名鑑の戦績の相手の名前がサイトの相手の名前と同じ（空白・「・」・旧字の違いだけ）試合だけ。
- まとめる名前ごとに、当たった試合が2つ以上、または1つでも R が同じもの。
- その名前が、名鑑のほかの選手にも当たる（同じ名前の別人）なら入れない。
- まとめる先の名前は、サイトの表で試合の多いほうの書き方。日付の範囲（from, until）は、まとめる名前の当たった試合の最初と最後。
"""
import collections, csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W   # noqa: E402
import boxing_shinjinou_meikan as SM   # noqa: E402
import boxing_japan_meikan as JM   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def nk(s):
    return JM.nk(W.nk(re.sub(r'\s*\(.*', '', s or '')))


def site_rows():
    out = []
    for t in ('boxing', 'boxing_japan', 'boxing_opbf', 'boxing_shinjinou'):
        for r in W.read_tsv(os.path.join(ROOT, 'data', t, 'bouts.tsv')):
            d = (r.get('date') or r.get('sb_id') or '')[:10]
            if not re.match(r'\d{4}-\d{2}-\d{2}$', d):
                continue
            w = r.get('winner') or ''
            for a, b in (('1', '2'), ('2', '1')):
                res = 'draw' if w == 'draw' else 'nc' if w in ('nc', 'NC') else 'win' if w == a else 'loss' if w == b else ''
                out.append({'t': t, 'date': d, 'me': r['fighter' + a], 'opp': r['fighter' + b], 'res': res, 'round': r.get('round') or ''})
    return out


def main(srcs):
    P = SM.career(srcs)
    print('名鑑の人', len(P))
    byday = collections.defaultdict(list)   # (date, nk(opp)) -> [(url, fight)]
    for u, p in P.items():
        for f in p['fights']:
            byday[(f['date'], nk(f['opp']))].append((u, f))
    # 今の person.tsv（もうまとめた名前）
    per = collections.defaultdict(set)
    for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')):
        per[nk(r['name'])].add(nk(r['to']))
    rows = site_rows()
    cnt = collections.Counter(nk(r['me']) for r in rows)
    disp = {}
    for r in rows:
        disp.setdefault(nk(r['me']), r['me'])
    hit = collections.defaultdict(list)   # (url, nk(site name)) -> [(date, table, round ok)]
    for r in rows:
        if not r['res']:
            continue
        cands = []
        for dd in (0, -1, 1):
            import datetime
            d2 = (datetime.date.fromisoformat(r['date']) + datetime.timedelta(days=dd)).isoformat()
            for u, f in byday.get((d2, nk(r['opp'])), []):
                if f['res'] == r['res']:
                    cands.append((u, f))
        us = {u for u, f in cands}
        if len(us) != 1:
            continue
        u, f = cands[0]
        hit[(u, nk(r['me']))].append((r['date'], r['t'], f['round'] == r['round'] and bool(f['round'])))
    # 名前ごとに当たった名鑑の人
    owners = collections.defaultdict(set)
    for (u, n) in hit:
        owners[n].add(u)
    byu = collections.defaultdict(dict)
    for (u, n), e in hit.items():
        if len(e) >= 2 or any(x[2] for x in e):
            byu[u][n] = e
    out = []
    for u, names in byu.items():
        if len(names) < 2:
            continue
        mname = nk(P[u]['name'])
        # まとめる先：サイトで試合の多い名前
        to = max(names, key=lambda n: (cnt[n], n == mname))
        for n, e in names.items():
            if n == to or to in per.get(n, set()) or n in per.get(to, set()):
                continue
            if len(owners[n]) > 1:
                print('外した（ほかの名鑑の人にも当たる）', disp[n], [P[x]['name'] for x in owners[n]])
                continue
            ds = sorted(x[0] for x in e)
            out.append({'name': disp[n], 'to': disp[to], 'from': ds[0], 'until': ds[-1], 'source': u,
                        'note': f"同じ人。ボクシング選手名鑑の「{P[u]['name']}」の戦績に、この名前の試合が同じ日・同じ相手・同じ勝敗で{len(e)}試合載っている（{'・'.join(sorted({x[1] for x in e}))}）。作業5 2026-12-22",
                        'n': len(e), 'cnt_from': cnt[n], 'cnt_to': cnt[to]})
    out.sort(key=lambda r: (r['to'], r['from']))
    p = os.path.join(ROOT, 'data', 'team', 'work', 'boxing_person_new.tsv')
    with open(p, 'w', encoding='utf-8') as fp:
        cols = ['name', 'to', 'from', 'until', 'source', 'note', 'n', 'cnt_from', 'cnt_to']
        fp.write('\t'.join(cols) + '\n')
        for r in out:
            fp.write('\t'.join(str(r[c]) for c in cols) + '\n')
    print('候補', len(out), '→', p)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
    else:
        main(sys.argv[1:])
