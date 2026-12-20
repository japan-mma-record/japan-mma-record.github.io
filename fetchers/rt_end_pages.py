"""KO・TKO などで時間が空の試合に、大会の出典の結果ページ（probe-web の履歴）の「TKO 1R終了時」「TKO 2R3分」から時間を入れる訂正の行（data/fixes.tsv の形）を作る（作業6 2026-12-20。手で動かす調べもの用の道具）。

rt_fill_pages.py（「1R 1分25秒」「2R56秒」の形）で拾えない残り。
- 「NR終了（時）」：その試合の見出し（▼第N試合 … 3分3R など。2人の名前の前の、直前の見出しから）に1ラウンドの長さ「M分」が書かれているときだけ、R=N・時間 M:00 にする（リーダーの決まり 2026-12-19 17:50 (b)：ラウンドの長さはその大会の出典に書いてあるものだけ）。
- 「NRM分」（秒が続かない）：R=N・時間 M:00。
- ページの中でその2人の組から読める R・時間が1つだけのとき、すでに入っている R と合うときだけ。同じ2人がその大会で2回戦っているときは入れない。
使い方：python3 build.py のあと python3 fetchers/rt_end_pages.py > /tmp/new.tsv（中身を見てから data/fixes.tsv に足す）
"""
import collections, csv, json, re, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rt_fill_pages as R

END = re.compile(r'(?<![\d.])(\d{1,2})\s*R\s*(?:終了|end)')
MIN = re.compile(r'(?<![\d.])(\d{1,2})\s*R\s*(\d)\s*分(?![\d\s]*秒)(?!\s*\d)')
RULE = re.compile(r'(\d)\s*分\s*[×x]?\s*(\d{1,2})\s*R')


def find(T, a, b):
    res = set()
    for i in [m.start() for m in re.finditer(re.escape(a), T)]:
        for j in [m.start() for m in re.finditer(re.escape(b), T)]:
            if abs(i - j) > 200:
                continue
            lo, hi = min(i, j), max(i, j)
            first_end = lo + (len(a) if lo == i else len(b))
            mid = T[first_end:hi]
            if R.HEAD.search(mid):
                continue
            second_end = hi + (len(b) if hi == j else len(a))
            after = T[second_end:second_end + 80]
            h = R.CUT.search(after)
            after = after[:h.start()] if h else after
            seg = mid + ' ' + after
            if R.RT.search(seg) or re.search(r'延長|\dR\s*\dR', seg):
                res.add(None); continue
            e1, m1 = END.findall(seg), MIN.findall(seg)
            if len(e1) + len(m1) != 1:
                if e1 or m1:
                    res.add(None)
                continue
            if m1:
                res.add((str(int(m1[0][0])), '%d:00' % int(m1[0][1]))); continue
            before = T[max(0, lo - 160):lo]
            hs = list(R.HEAD.finditer(before))
            if not hs:
                res.add(None); continue
            head = before[hs[-1].start():]
            if re.search(r'[○●×◯✕△▲〇◎]', head):
                res.add(None); continue
            ru = RULE.findall(head)
            if len(set(x[0] for x in ru)) != 1:
                res.add(None); continue
            n = int(e1[0])
            if n > int(ru[0][1]):
                res.add(None); continue
            res.add((str(n), '%d:00' % int(ru[0][0])))
    return res


def main():
    pm = R.probemap()
    E = json.load(open('_site/data/events.json', encoding='utf-8'))
    B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    have = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t')}
    out, cache = [], {}
    for e in E:
        if e[0].startswith(('j', 'm')):
            continue
        us = [u for u in e[5] if isinstance(u, str) and u.startswith('http') and 'wikipedia' not in u and 'web.archive.org' not in u and u in pm]
        if not us:
            continue
        bl = B.get(e[0], [])
        pairs = collections.Counter(frozenset((R.nz(b[2]), R.nz(b[4]))) for b in bl)
        todo = [b for b in bl if b[11] != '柔術' and str(b[5]) in ('1', '2') and not b[8] and b[6] and not R.BAD.search(b[6] or '')]
        if not todo:
            continue
        texts = []
        for u in us:
            if u not in cache:
                c, n = pm[u]
                raw = subprocess.run(['git', 'show', f'{c}:probe/out/{n}.html'], capture_output=True).stdout
                cache[u] = re.sub(r'\s', '', R.page_text(raw))
            texts.append((u, cache[u]))
        for b in todo:
            a, c = R.nz(b[2]), R.nz(b[4])
            if len(a) < 2 or len(c) < 2 or pairs[frozenset((a, c))] > 1:
                continue
            found = {}
            for u, T in texts:
                r = find(T, a, c)
                if r:
                    found[u] = r
            vals = set().union(*found.values()) if found else set()
            if len(vals) != 1 or None in vals:
                continue
            rr, tt = vals.pop()
            if b[7] and str(b[7]) != rr:
                continue
            mno = str(b[0]) if sum(1 for x in bl if str(x[0]) == str(b[0])) == 1 else f'name:{b[2]} {b[4]}'
            if ' ' in b[2] + b[4] and mno.startswith('name:'):
                continue
            src = next(iter(found))
            if not b[7] and (e[0], mno, 'round') not in have:
                out.append((e[0], mno, 'round', rr, src))
            if (e[0], mno, 'time') not in have:
                out.append((e[0], mno, 'time', tt, src))
    w = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    for r in out:
        w.writerow(r)


if __name__ == '__main__':
    main()
