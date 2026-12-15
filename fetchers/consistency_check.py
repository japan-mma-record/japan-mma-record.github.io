"""できあがったデータ（_site/data）の食い違いを探す（調べもの用。自動では直さない。117回目・2026-12-15）。

使い方（python3 build.py のあと）:
  python3 fetchers/consistency_check.py            # 全部
  python3 fetchers/consistency_check.py dup        # 1つの大会の中の二重の試合（名前が似ていて、決まり手・R・時間が同じ）
  python3 fetchers/consistency_check.py events     # 同じ2人の試合が10日以内の別の大会にもある（二重の大会・日付の間違い）
  python3 fetchers/consistency_check.py dates      # 大会の日付が海外の記録サイトの選手の戦績の日付と2日以上違う
  python3 fetchers/consistency_check.py winners    # 取り込みの出典どうしで勝者が食い違う（data/*/bouts.tsv）

直し方：二重は data/exclude.tsv、日付は data/event_fixes.tsv（date。海外の大会は現地の日付を書く。もう日本時間なら field に jst）、勝者は出典を読んで data/fixes.tsv。
dates で、ONE の「II・III」の大会（録画の放送日が公式の日付）と、リングス・RED ZONE（当時の記事の日付が正しい）は直さない。1日違いは時差なので出さない。
"""
import collections, csv, datetime, glob, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sdperson

os.chdir(ROOT)
n = lambda s: re.sub(r'[\s・=＝\-ー“”"\'’]', '', unicodedata.normalize('NFKC', str(s or ''))).lower()
tsv = lambda p: csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=3)


def day(s):
    try:
        return datetime.date.fromisoformat((s or '')[:10]).toordinal()
    except ValueError:
        return 0


def main(what):
    ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
    B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    bjj = set(json.load(open('data/site.json', encoding='utf-8')).get('bjj_promotions') or [])
    show = lambda b: f'{b[0]}:{b[2]} vs {b[4]} {b[5:9]}'
    if what in ('', 'dup'):
        print('== 1つの大会の中の二重の試合')
        near = lambda a, b: n(a) == n(b) or sdperson.sim(a, b) >= 0.6 and not re.search('[一-龥]', a + b)
        for k, v in B.items():
            if ev[k][2] in bjj:
                continue
            g = collections.defaultdict(list)
            for b in v:
                if b[8] and not b[8].endswith(':00') and b[8] != '1:30':
                    g[b[7], b[8]].append(b)
            for l in g.values():
                for i, a in enumerate(l):
                    for c in l[i + 1:]:
                        if near(a[2], c[2]) and near(a[4], c[4]) or near(a[2], c[4]) and near(a[4], c[2]):
                            print(' ', ev[k][1], k, ev[k][2], '|', show(a), '|', show(c))
    if what in ('', 'events'):
        print('== 同じ2人の試合が10日以内の別の大会にもある（柔術・プロレス系は除く）')
        d = collections.defaultdict(list)
        for k, v in B.items():
            if ev[k][2] not in bjj and not re.search('uwf|pwfg|wrestling', ev[k][2]):
                for b in v:
                    d[frozenset((n(b[2]), n(b[4])))].append((ev[k][1], k, b))
        seen = collections.Counter()
        for l in d.values():
            l.sort(key=lambda x: x[0])
            for a, c in zip(l, l[1:]):
                if a[1] != c[1] and day(c[0]) - day(a[0]) <= 10:
                    seen[a[1], c[1]] += 1
                    if seen[a[1], c[1]] <= 2:
                        print(' ', a[0], a[1], ev[a[1]][3][:30], '|', c[0], c[1], ev[c[1]][3][:30], '|', show(a[2]))
    if what in ('', 'dates'):
        print('== 大会の日付が海外の記録サイトと2日以上違う（違う日数・その試合数）')
        fm = {}
        for r in tsv('data/sherdog/fighter_map.tsv'):
            fm.setdefault(r['fighter_id'], r['url'])
        rec = {r['url']: [x.split('|') for x in (r['record'] or '').split('¦')] for r in tsv('data/sherdog/fighters.tsv')}
        for k, v in sorted(B.items(), key=lambda x: ev[x[0]][1]):
            c = collections.Counter()
            for b in v:
                u, o = fm.get(b[1]), fm.get(b[3])
                ds = [day(p[0]) - day(ev[k][1]) for p in rec.get(u, []) if len(p) >= 8 and p[2] == o] if u and o else []
                if ds:
                    c[min(ds, key=abs)] += 1
            if c:
                m, q = c.most_common(1)[0]
                if 2 <= abs(m) <= 120 and q >= 2:
                    print(' ', m, q, ev[k][1], k, ev[k][2], ev[k][3][:40], ev[k][4][:20])
    if what in ('', 'winners'):
        print('== 出典どうしで勝者が食い違う（「ドロー」なのに○●の印が付いている出典は引き分けが正しい）')
        D = collections.defaultdict(list)
        for p in glob.glob('data/*/bouts.tsv'):
            d = os.path.dirname(p)
            if not os.path.exists(d + '/events.tsv'):
                continue
            E = {r.get('sb_id') or r.get('event_id'): r for r in tsv(d + '/events.tsv')}
            for r in tsv(p):
                i = r.get('sb_id') or r.get('event_id')
                a, b, w = n(r.get('fighter1')), n(r.get('fighter2')), (r.get('winner') or '').strip()
                if i in E and a and b and w:
                    D[E[i]['date'], frozenset((a, b))].append(({'1': a, '2': b}.get(w, w[0]), d[5:], i, r.get('fighter1'), r.get('fighter2'), w, r.get('method'), E[i].get('url') or ''))
        for k, l in sorted(D.items(), key=lambda x: x[0][0]):
            if len({x[0] for x in l}) > 1 and len({x[1] for x in l}) > 1:
                print(' ', k[0], ' ; '.join(' '.join(map(str, x[1:])) for x in l))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '')
