#!/usr/bin/env python3
"""ボクシングの日本王座・OPBF・世界戦の空の KO の時間を、英語版 Wikipedia の選手の記事の戦績表から探す（作業5 2026-12-22）。

  python3 fetchers/boxing_en_time.py <boxing_wiki.yml の dump のフォルダ（pages.json・more.json）> [<wiki_titles.yml lang=en の JSON>…] [--th <titlehistories の textdump のフォルダ>]

当て方：表の試合（日付・R・勝者）と、英語版の戦績表の行が「同じ日・同じ R・KO/TKO（RTD・DQ を除く）・勝ち負けが同じ向き」で、
相手の欄のリンクがあればそれも相手の記事と同じものだけ。時間が1つに決まったものを data/team/work/boxing_en_time.tsv に出す
（目で見て、日本王座・OPBF は data/boxing_japan/times.tsv、世界戦は data/boxing/fixes.tsv の field=time に写す）。
記事の名前：日本語版の記事 → 英語版（more.json の ll）、person.tsv の別の名前も。--th を付けると、titlehistories.com の歴代王者の表の
ローマ字の名前を、王座が動いた日のこの表の勝者（同じ階級・同じ日）で日本語の名前に結びつけ、wiki_titles で取った英語版の記事にも当てる。
"""
import sys, os, re, json, csv, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import boxing_wiki as W

DIV = {'min': 'ミニマム', 'lfl': 'ライトフライ', 'fl': 'フライ', 'sfl': 'スーパーフライ', 'b': 'バンタム', 'sb': 'スーパーバンタム', 'f': 'フェザー', 'sf': 'スーパーフェザー',
       'l': 'ライト', 'sl': 'スーパーライト', 'wl': 'ウェルター', 'swl': 'スーパーウェルター', 'm': 'ミドル', 'sm': 'スーパーミドル', 'lh': 'ライトヘビー', 'h': 'ヘビー'}


def rd(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))


def main(a):
    th = a[a.index('--th') + 1] if '--th' in a else None
    a = [x for i, x in enumerate(a) if x != '--th' and (i == 0 or a[i - 1] != '--th')]
    M = json.load(open(os.path.join(a[0], 'more.json'), encoding='utf-8'))
    red = dict(M['redir'])
    canon = lambda t: red.get((t[:1].upper() + t[1:]).replace('_', ' ').strip(), (t[:1].upper() + t[1:]).replace('_', ' ').strip()) if t else t
    T = {canon(t): W.entable(x) for t, x in M['en'].items()}
    for f in a[1:]:
        J = json.load(open(f, encoding='utf-8'))
        red.update(J.get('redirects', {}))
        for t, x in J['pages'].items():
            T.setdefault(canon(t), W.entable(x))
    ll = {j: canon(e) for j, e in M['ll'].items()}
    alias = collections.defaultdict(set)
    for r in rd(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')):
        alias[r['name']].add(r['to']); alias[r['to']].add(r['name'])
    tabs = {k: rd(os.path.join(ROOT, 'data', f'boxing_{k}', 'bouts.tsv')) for k in ('japan', 'opbf', 'shinjinou')}   # 新人王戦（data/boxing_shinjinou/fixes.tsv の field=time に写す。作業5 43回目）
    extra = collections.defaultdict(set)   # 日本語の名前 → 英語版の記事（titlehistories のローマ字から）
    if th:
        import unicodedata
        strip = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
        for f in glob.glob(os.path.join(th, '*')):
            m = re.search(r'_(jbc|opbf)_([a-z]+)_html', f)
            if not m or m[2] not in DIV:
                continue
            kind = 'japan' if m[1] == 'jbc' else 'opbf'
            L = [l.strip() for l in open(f, encoding='utf-8') if l.strip()]
            for i, l in enumerate(L):
                mm = re.match(r'(.+?)\t(\d{4}-\d{2}-\d{2})\t', l)
                n, d = (mm[1], mm[2]) if mm else ((L[i - 1], l) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', l) and i else (None, None))
                if not n:
                    continue
                n = re.sub(r'\s*\[\d+\]|\s*\(.*?\)|#|<', '', n).strip()
                ws = [r['fighter' + r['winner']] for r in tabs[kind] if r['date'] == d and r['weight'] == DIV[m[2]] + '級' and r['winner'] in ('1', '2')]
                if len(ws) != 1:
                    continue
                p = n.split()
                vs = {n} | ({p[1] + ' ' + p[0], strip(p[1] + ' ' + p[0])} if len(p) == 2 else set())
                extra[ws[0]] |= {canon(v) for v in vs if canon(v) in T}
    def ens(n):
        out = set()
        for k in {n} | alias[n]:
            for kk in (k, k + ' (ボクサー)'):
                if kk in ll:
                    out.add(ll[kk])
            out |= extra.get(k, set())
        return out
    link = lambda o: canon(re.search(r'\[\[([^\]|#]+)', o)[1]) if re.search(r'\[\[([^\]|#]+)', o) else ''
    miss = [(k, r['date'], r['fighter1'], r['fighter2'], r['round'], r['winner'], r['method']) for k in tabs for r in tabs[k] if not r['time']]
    miss += [('world', r['sb_id'][:10], r['fighter1'], r['fighter2'], r['round'], r['winner'], r['method']) for r in rd(os.path.join(ROOT, 'data', 'boxing', 'bouts.tsv')) if not r['time']]
    out = []
    for kind, date, f1, f2, rnd, win, meth in miss:
        if 'KO' not in meth or '終了' in meth:
            continue
        E1, E2 = ens(f1), ens(f2)
        got = collections.defaultdict(set)
        for me, Es, Os in (('1', E1, E2), ('2', E2, E1)):
            for e in Es:
                for r in T.get(e, []):
                    ol = link(r['opp'])
                    if r['date'] != date or r['round'] != rnd or (Os and ol and ol not in Os) or not r['time']:
                        continue
                    if not re.search('KO', r['type']) or re.search('RTD|DQ|retire', r['type'], re.I):
                        continue
                    if not r['res'].lower().startswith('win' if win == me else 'loss'):
                        continue
                    got[r['time']].add(e)
        if len(got) == 1:
            t, es = next(iter(got.items()))
            out.append({'kind': kind, 'date': date, 'fighter': f1, 'time': t, 'source': ' '.join('https://en.wikipedia.org/wiki/' + e.replace(' ', '_') for e in sorted(es))})
    p = os.path.join(ROOT, 'data', 'team', 'work', 'boxing_en_time.tsv')
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['kind', 'date', 'fighter', 'time', 'source'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(out)
    print('時間の候補', len(out), collections.Counter(o['kind'] for o in out), '→', p)


if __name__ == '__main__':
    main(sys.argv[1:])
