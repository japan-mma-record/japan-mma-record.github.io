#!/usr/bin/env python3
"""日本タイトルマッチ・OPBF 東洋太平洋タイトルマッチを JBC（日本ボクシングコミッション）の公式「試合報告書」の PDF から読む（作業5 2026-12-21）。
読み方は作業2 の fetchers/boxing_shinjinou_jbc.py の read_pdf をそのまま使う（R の欄だけ 2桁〔10・12〕も読めるよう左に広げる）。

  python3 fetchers/boxing_japan_jbc.py parse <フォルダ> [<フォルダ>…]
      … textdump.yml で取った報告書の PDF（jbc.or.jp/result/ の各興行。2024年1月から）を読み、data/boxing_japan/jbc.tsv を作る。
        見出しの「日本〇〇級タイトルマッチ」「ＯＰＢＦ東洋太平洋〇〇級王座決定戦」など（ユース・WBO アジアパシフィックだけのものは読まない）
        ごとに、その興行でその階級の試合のうち R の数がいちばん多い試合（1つに決まるときだけ）をタイトルマッチとする。
        urls.tsv（ファイル名→URL）か、同じフォルダの *.log（textdump のログ。URLS: の行）から出典の URL を引く。
  boxing_japan.py parse は最後に apply() で jbc.tsv を当てる：同じ日・同じ階級・両方の選手の名前が同じ試合の、会場と所属（gym1・gym2）が空なら埋める
  （勝敗・日付は変えない。勝敗の食い違いは表に出すだけ）。勝敗が合う試合は、決まり手・R・時間を報告書にそろえる。
"""
import csv, glob, os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_shinjinou_jbc as J   # noqa: E402

ROOT = J.ROOT
OUT = os.path.join(ROOT, 'data', 'boxing_japan', 'jbc.tsv')
COLS = ['kind', 'date', 'venue', 'fighter1', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'gym1', 'gym2', 'url']


def wn(s):
    return (s or '').replace('・', '').replace('ウエ', 'ウェ')


WN = '|'.join(sorted({wn(v) for v in J.WCLS.values()}, key=len, reverse=True))
TT = re.compile(r'(女子)?((?:日本|OPBF東洋太平洋|WBOアジアパシフィック)+)(女子)?(暫定)?(' + WN + r')級(暫定)?(タイトルマッチ|王座決定戦|王座統一戦)')
W2 = {wn(v): v for v in J.WCLS.values()}


def titles(hs):
    h = wn(unicodedata.normalize('NFKC', hs).replace(' ', '').replace('\u3000', ''))
    out = []
    for m in TT.finditer(h):
        if 'ユース' in h[max(0, m.start() - 4):m.start()]:
            continue
        for kind in [k for k, n in (('japan', '日本'), ('opbf', 'OPBF')) if n in m[2]]:
            out.append({'kind': kind, 'w': m[5], 'fem': bool(m[1] or m[3]), 'interim': bool(m[4] or m[6]), 'type': m[7]})
    return out


def clean_gym(g):
    """報告書の所属の欄（ランキングの文字が混ざることがある）。混ざっていないものだけ。"""
    g = re.sub(r'[\s※]+', '', g or '')
    if not g or re.search(r'級|位|チャンピオン|王者|OPBF|WBO|WBA|WBC|IBF', g):
        return ''
    return g


def clean_name(n):
    n = J.clean_name(n or '')
    if re.search(r'級|位|チャンピオン|OPBF|WBO|WBA|WBC|IBF', n):
        return ''
    return n


def url_map(srcs):
    um = {}
    for s in srcs:
        u = os.path.join(s, 'urls.tsv')
        if os.path.exists(u):
            for ln in open(u, encoding='utf-8'):
                p = ln.rstrip('\n').split('\t')
                if len(p) == 2:
                    um[p[0]] = p[1]
        for lg in glob.glob(os.path.join(s, '*.log')) + glob.glob(os.path.join(os.path.dirname(s.rstrip('/')), '*.log')):
            for ln in open(lg, encoding='utf-8', errors='replace'):
                m = re.search(r'URLS: (.*)$', ln)
                if m:
                    for x in m[1].split():
                        um[re.sub(r'[^A-Za-z0-9]+', '_', x)[-120:]] = x
                    break
    return um


def parse(srcs):
    _c = J.col
    J.col = lambda sp, y, x0, x1, a=0, b=99: _c(sp, y, 40 if (x0, x1) == (44, 60) else x0, x1, a, b)
    um = url_map(srcs)
    rows, seen, bad = [], set(), 0
    for s in srcs:
        for f in sorted(glob.glob(os.path.join(s, '*.pdf'))):
            try:
                date, venue, head, bouts = J.read_pdf(f)
            except Exception as e:   # noqa: BLE001
                print('?? 読めない', f, e)
                continue
            if not date or (date, venue) in seen:
                continue
            seen.add((date, venue))
            base = os.path.basename(f)[:-4]
            url = um.get(base) or um.get(base + '.pdf') or 'https://jbc.or.jp/result/'
            hn = wn(unicodedata.normalize('NFKC', ' '.join(head)).replace(' ', ''))
            for t in titles(' '.join(head)):
                if re.search(r'世界(?:女子)?(?:暫定)?' + t['w'] + '級', hn):   # 同じ階級の世界戦がある興行は、どちらの試合か R の数では決まらない
                    print('?? 同じ階級の世界戦があるので決めない', date, venue, t)
                    bad += 1
                    continue
                cand = [b for b in bouts if wn(J.WCLS.get(b['cls'], '')) == t['w'] and re.fullmatch(r'\d{1,2}', b['rnds'] or '')]
                if not cand:
                    print('?? 試合が見つからない', date, venue, t)
                    bad += 1
                    continue
                mx = max(int(b['rnds']) for b in cand)
                top = [b for b in cand if int(b['rnds']) == mx]
                if len(top) != 1 or mx < 6:
                    print('?? 1つに決まらない', date, venue, t, [(b['n1'], b['n2'], b['rnds']) for b in top])
                    bad += 1
                    continue
                b = top[0]
                txt = ' '.join(b['r1'] + b['r2'])
                if b['w1'] and b['w2']:
                    bad += 1
                    continue
                if b['w1'] or b['w2']:
                    win = '1' if b['w1'] else '2'
                    mt = J.method_of(b['r1'] if win == '1' else b['r2'], win, b['scores'])
                elif re.search(r'引分|引き分け|ドロー|判定', txt) and len(b['scores']) == 3:
                    win = 'draw'
                    mt = J.method_of(['判定'], 'draw', b['scores'])
                elif re.search(r'無効|ノーコンテスト', txt):
                    win, mt = 'nc', ('ノーコンテスト', '', '')
                else:
                    win, mt = '', None
                if mt and mt[0].startswith(('判定', '負傷判定', '引き分け')) and not mt[1]:
                    mr = re.search(r'TD\s*(\d+)R', txt)
                    mt = (mt[0], mr[1] if mr else b['rnds'], '')
                if not mt and re.search(r'TD\s*\d+R', txt) and len(b['scores']) == 3 and win in ('1', '2'):
                    mr = re.search(r'TD\s*(\d+)R', txt)
                    r_ = sum(x > y for x, y in b['scores']); l_ = sum(y > x for x, y in b['scores'])
                    w_, l2 = (r_, l_) if win == '1' else (l_, r_)
                    mt = (f'負傷判定{w_}-{l2}', mr[1], '') if w_ > l2 else None
                w = W2[t['w']]
                title = ('OPBF東洋太平洋' if t['kind'] == 'opbf' else '日本') + ('女子' if t['fem'] else '') + w + '級' + ('暫定' if t['interim'] else '') + t['type']
                rows.append({'kind': t['kind'], 'date': date, 'venue': J.ven_of(venue), 'fighter1': clean_name(b['n1']), 'fighter2': clean_name(b['n2']),
                             'winner': win, 'method': mt[0] if mt else '', 'round': mt[1] if mt else '', 'time': mt[2] if mt else '',
                             'weight': w + '級', 'title': title, 'gym1': clean_gym(b['g1']), 'gym2': clean_gym(b['g2']), 'url': url})
    rows.sort(key=lambda o: (o['date'], o['kind'], o['weight']))
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in rows:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ') for c in COLS) + '\n')
    print('JBC の報告書のタイトルマッチ', len(rows), '読めずに外した', bad)


def apply(out, kind):
    """bouts.tsv の行（out）に jbc.tsv を当てる。同じ日・同じ階級・両方の名前が同じ試合の空の会場・所属だけを埋める。"""
    if not os.path.exists(OUT):
        return out
    jb = [r for r in J.read_tsv(OUT) if r['kind'] == kind]
    ven = gy = mt = 0
    for j in jb:
        k = {J.nk(j['fighter1']), J.nk(j['fighter2'])}
        if '' in k:
            continue
        for o in out:
            if o['date'] != j['date'] or wn(o['weight']) != wn(j['weight']) or {J.nk(o['fighter1']), J.nk(o['fighter2'])} != k:
                continue
            sw = J.nk(o['fighter1']) != J.nk(j['fighter1'])
            wj = {'1': '2', '2': '1'}.get(j['winner'], j['winner']) if sw else j['winner']
            if j['winner'] and o['winner'] != wj:
                print('!! 勝敗が JBC の報告書と違う', o['date'], o['fighter1'], o['fighter2'], o['winner'], wj)
            elif j['winner'] and j['method'] and (j['round'] or not re.match(r'T?KO', j['method'])) and \
                    (o['method'], o['round'], o['time']) != (j['method'], j['round'], j['time']) and \
                    not (o['method'].startswith('引き分け') and j['method'].startswith('引き分け') and not re.search(r'[1-9]', j['method'])) and \
                    not (o['time'] and not j['time'] and o['method'] == j['method'] and o['round'] == j['round']):   # 報告書に時間の無い負傷判定などは今の時間を残す
                # 決まり手・R・時間は公式の報告書のほうにそろえる（KO と TKO、判定の内訳 3-0 と 2-0、時間の違いなど）
                print('決まり手・R・時間を JBC の報告書にそろえた', o['date'], o['fighter1'], o['fighter2'], (o['method'], o['round'], o['time']), '→', (j['method'], j['round'], j['time']))
                o['method'], o['round'], o['time'] = j['method'], j['round'], j['time']
                mt += 1
            if not o['venue'] and j['venue']:
                o['venue'] = j['venue']
                ven += 1
            for i, ji in (('1', '2' if sw else '1'), ('2', '1' if sw else '2')):
                if not o['gym' + i] and j['gym' + ji]:
                    o['gym' + i] = j['gym' + ji]
                    gy += 1
    print(kind, 'JBC の報告書から 会場', ven, '所属', gy, '決まり手・R・時間', mt)
    return out


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2:])
    else:
        print(__doc__)
