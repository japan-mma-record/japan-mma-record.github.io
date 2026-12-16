"""K-1 アマチュア公式のトーナメント表の PDF（2021年から）から、K-1甲子園・K-1カレッジの試合を読む（113回目。手で一度だけ動かす）。

2021年からの大会のページ（https://img.k-1.co.jp/ama/event/番号）には、結果が PDF（/lib/uploads/amadata/番号/pdf_res1….pdf など）でだけ載っている。
PDF はトーナメント表で、勝った選手の側の線が太い（決まり手・R・時間は無い）。線は細い四角（rect）で描かれているので、
  ・縦の線の1つながり＝1試合。上の端と下の端が2人（前の試合の勝者か、選手の行）、途中から右へ出る線がその試合の勝者の行き先。
  ・縦の線の上半分と下半分のうち、太い方が勝者。両方同じ太さなら勝者を決めない。
  ・選手の行の「欠場」、行が灰色（ほかの選手に替わった）などで相手がいない試合は入れない。
  ・何回戦かは、決勝から数えて 決勝・準決勝・準々決勝・それより前は「1回戦」など。
K-1チャレンジ・キッズなどの表は入れない（見出しに K-1甲子園 か K-1カレッジ があるものだけ）。

使い方: python3 fetchers/k1koshien_pdf.py <PDFのフォルダ（番号_res1.pdf）> <大会ページのフォルダ（番号.html）>
  data/k1ama_bracket/events.tsv・bouts.tsv（K-1甲子園）と data/k1ama_college/（K-1カレッジ）に書く。
"""
import collections
import csv
import glob
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k1koshien as K   # noqa: E402

ROOT = K.ROOT
# 2021年7月11日の -65kg 決勝：PDF は 栗田賢吾 対 鈴木和人（読みは「スズキ アイト」）、BOUTREVIEW は 栗田賢吾 対 佐藤翔太 で相手が食い違うので、入っている BOUTREVIEW の方だけにする
SKIP = {('78', '110')}
N = lambda s: unicodedata.normalize('NFKC', s or '').strip()


def split_name(tok):
    """「大久保 世璃 オオクボ セリ」→ 大久保世璃（後ろのカナの読みを外す）"""
    if len(tok) % 2 == 0:
        a, b = tok[:len(tok) // 2], tok[len(tok) // 2:]
        if all(re.fullmatch(r'[ァ-ヶー・]+', x) for x in b):
            return a
    i = len(tok)
    while i > 1 and re.fullmatch(r'[ァ-ヶー・]+', tok[i - 1]):
        i -= 1
    return tok[:i] if i < len(tok) else []


def rows_of(page):
    W = page.extract_words(x_tolerance=1.5, y_tolerance=2, extra_attrs=['non_stroking_color'])
    cy = lambda w: (w['top'] + w['bottom']) / 2
    by = []
    for c in W:   # 選手の行は身長（「162cm」）の字、見出しは「◆」の字を目印に、同じ高さの字を集める（右のトーナメント表の番号と混ざらないように）
        t = N(c['text'])
        if re.fullmatch(r'1[4-9]\d(?:\.\d)?(?:cm)?', t) and c['x0'] > page.width * .3 or '◆' in t:
            by.append([cy(c), [w for w in W if abs(cy(w) - cy(c)) < 2.2 and w['x0'] < (c['x1'] + page.width * (.12 if '◆' not in t else .3))]])
    by.sort(key=lambda z: z[0])
    fs, heads = [], []
    for y, ws in by:
        ws.sort(key=lambda w: w['x0'])
        T = [N(w['text']) for w in ws]
        s = ' '.join(T)
        if '◆' in s:
            heads.append((y, re.sub(r'\s+', ' ', re.sub(r'^.*◆\s*', '', s))))
            continue
        i = next((i for i, t in enumerate(T) if re.fullmatch(r'1[4-9]\d(?:\.\d)?(?:cm)?', t) and i >= 3), None)
        if i is None or not re.fullmatch(r'[\d.]+', T[0]):
            continue
        # 学校・ジムの前までが名前とカナ。カナの読みの終わりまでを取る
        body = T[1:i]
        k = max((j for j, t in enumerate(body) if re.fullmatch(r'[ァ-ヶー・]+', t) and j < 8), default=None)
        best = None
        for j in range(2, min(len(body), 8) + 1):
            if re.fullmatch(r'[ァ-ヶー・]+', body[j - 1]):
                n = split_name(body[:j])
                if n and (best is None or (j == best[1] + 1 and len(body[:j]) % 2 == 0)):
                    best = (n, j)
        if not best or k is None:
            continue
        rest = ' '.join(body[best[1]:])
        x1 = max(w['x1'] for w in ws if not re.fullmatch(r'[\d.]+', N(w['text'])) or w['x0'] < page.width * .6)
        fs.append({'y': y, 'name': ''.join(best[0]), 'school': rest, 'out': bool(re.search(r'欠場|棄権|失格', s)), 'raw': s, 'x1': x1})
    nums = [(float((w['x0'] + w['x1']) / 2), (w['top'] + w['bottom']) / 2, N(w['text'])) for w in W if re.fullmatch(r'[\d.]+', N(w['text']))]
    marks = [((w['x0'] + w['x1']) / 2, (w['top'] + w['bottom']) / 2, N(w['text'])) for w in W if re.search(r'欠場|棄権|不戦|失格', N(w['text']))]
    return fs, heads, nums, marks


def parse(path, n=0, rows=None):
    import pdfplumber
    page = pdfplumber.open(path).pages[n] if isinstance(path, str) else path   # fetchers/k1_ama.py（キッズ・チャレンジなど）はページと、行の読み方（rows）を渡す
    fs, heads, nums, marks = (rows or rows_of)(page)
    H, V = [], []
    for r in page.rects:
        w, h = r['width'], r['height']
        if min(w, h) > 2.2 or max(w, h) < 2:
            continue
        (H if w > h else V).append((r['x0'], r['top'], r['x1'], r['bottom'], min(w, h)))
    if not fs or not V or not any((v[0] + v[2]) / 2 > max(f['x1'] for f in fs) - 3 for v in V):
        return [], fs, 0
    left = max(f['x1'] for f in fs) - 3
    V = [v for v in V if (v[0] + v[2]) / 2 > left]
    H = [h for h in H if h[2] > left]
    thin = min(x[4] for x in V + H)
    thick = lambda t: t > thin * 1.7
    cols = []
    for v in sorted(V):
        x = (v[0] + v[2]) / 2
        c = next((c for c in cols if abs(c[0] - x) < 2.5), None)
        if c:
            c[1].append(v)
        else:
            cols.append([x, [v]])
    B = []
    for x, vs in cols:
        vs.sort(key=lambda v: v[1])
        runs = []
        for v in vs:
            if runs and v[1] <= runs[-1][-1][3] + 2.2:
                runs[-1].append(v)
            else:
                runs.append([v])
        for r in runs:
            y0, y1 = r[0][1], max(v[3] for v in r)
            outs = [h for h in H if abs(h[0] - x) < 3 and y0 + 1.5 < (h[1] + h[3]) / 2 < y1 - 1.5]
            if not outs:
                continue
            yo = sum((h[1] + h[3]) / 2 for h in outs) / len(outs)
            top = sum((min(v[3], yo) - v[1]) for v in r if thick(v[4]) and v[1] < yo)
            bot = sum((v[3] - max(v[1], yo)) for v in r if thick(v[4]) and v[3] > yo)
            f0, f1 = top / max(yo - y0, .1), bot / max(y1 - yo, .1)
            win = '1' if f0 > .6 > .4 > f1 else '2' if f1 > .6 > .4 > f0 else ''
            # 左から入る2本の横の線の太さでも決める（縦の線と食い違えば決めない）
            hk = [any(thick(h[4]) for h in H if abs(h[2] - x) < 2.5 and h[0] < x - 8 and abs((h[1] + h[3]) / 2 - y) < 2.2) for y in (y0, y1)]
            hw = '1' if hk == [True, False] else '2' if hk == [False, True] else ''
            win = win if win and win == hw else '' if win and hw else win or hw
            B.append({'x': x, 'y0': y0, 'y1': y1, 'yo': yo, 'win': win})

    def src(x, y):
        """(x, y) に左から入ってくる線をたどって、前の試合か選手の行を返す"""
        cur = x
        for _ in range(40):
            b = next((b for b in B if b['x'] < x - 4 and abs(b['x'] - cur) < 3 and abs(b['yo'] - y) < 2.5), None)
            if b:
                return b
            h = [h for h in H if abs((h[1] + h[3]) / 2 - y) < 2 and h[0] < cur - 1 and h[2] > cur - 2.5]
            if not h:
                break
            cur = min(z[0] for z in h)
        f = min(fs, key=lambda f: abs(f['y'] - y))
        return f if abs(f['y'] - y) < 6.5 and cur < left + 25 else None

    def who(n):
        if n is None or 'name' in n:
            return n
        a, b = who(n['a']), who(n['b'])
        return a if n['win'] == '1' else b if n['win'] == '2' else None
    for b in sorted(B, key=lambda b: b['x']):
        b['a'], b['b'] = src(b['x'], b['y0']), src(b['x'], b['y1'])
        for s in (b['a'], b['b']):
            if s is not None and 'name' not in s:
                s['up'] = b
    miss = set()   # 「欠場」の字は、その試合の縦の線のすぐ右、勝者の線の上に書いてある
    for mx, my, _ in marks:
        c = [(abs(b['yo'] - my) + (mx - b['x']) / 10, id(b)) for b in B if -2 < mx - b['x'] < 16 and abs(b['yo'] - my) < 7]
        if c:
            miss.add(min(c)[1])
    out = []
    for b in B:
        d, u = 0, b
        while u.get('up'):
            u, d = u['up'], d + 1
        lv = 1
        q = [(b, 1)]
        while q:
            z, l = q.pop()
            lv = max(lv, l)
            q += [(s, l + 1) for s in (z['a'], z['b']) if s is not None and 'name' not in s]
        rd = f'{lv}回戦' if d > 2 or u['x'] < max(z['x'] for z in B) - 4 and lv == 1 and d == 0 else ['決勝', '準決勝', '準々決勝'][d]
        head = max((h for h in heads if h[0] < b['y0'] + 8), default=(0, ''))[1]
        no = min((n for n in nums if b['x'] - 45 < n[0] < b['x'] + 1 and b['y0'] - 1 < n[1] < b['y1'] + 1), key=lambda n: abs(n[1] - b['yo']), default=(0, 0, ''))[2]
        a, c = who(b['a']), who(b['b'])
        out.append({'no': no, 'head': head, 'round': rd, 'a': a, 'b': c, 'win': b['win'], 'mark': id(b) in miss})
    return out, fs, len(B)


def main(pdfs, pages):
    res = {'k1ama_bracket': ([], []), 'k1ama_college': ([], [])}
    for p in sorted(glob.glob(os.path.join(pdfs, '*.pdf')), key=lambda p: (int(os.path.basename(p).split('_')[0]), p)):
        eid = os.path.basename(p).split('_')[0]
        out, fs, nb = parse(p)
        out = [b for b in out if re.search(r'甲子園|カレッジ', b['head'])]
        if not out:
            continue
        e, _ = K.parse(open(os.path.join(pages, eid + '.html'), encoding='utf-8', errors='replace').read(), eid)
        E, R = res['k1ama_college' if 'カレッジ' in e['name'] else 'k1ama_bracket']
        out = [b for b in out if (eid, b['no']) not in SKIP]
        bad = [b for b in out if not b['a'] or not b['b'] or not b['win']]
        skip = [b for b in out if b not in bad and b['mark']]
        ok = [b for b in out if b not in bad and b not in skip]
        print('##', eid, e['date'], e['name'], e['venue'], '選手', len(fs), '試合', len(ok), '読めない', len(bad), '欠場など', len(skip))
        for b in bad + skip:
            print('   !!', b['no'], b['head'], b['round'], b['a'] and b['a']['name'], b['b'] and b['b']['name'], b['win'])
        E.append(e)
        for i, b in enumerate(sorted(ok, key=lambda b: float(b['no'] or 999)), 1):
            g = [x['school'] if re.search(r'ジム|道場|GYM|Gym|塾|館', x['school']) and not re.search(r'高校|大学|学院|学校|\d年', x['school']) else '' for x in (b['a'], b['b'])]
            R.append({'sb_id': eid, 'match_no': str(i), 'label': '', 'title': f"{b['head'].replace('トーナメント', '').strip()} トーナメント {b['round']}", 'fighter1': b['a']['name'], 'gym1': g[0],
                      'fighter2': b['b']['name'], 'gym2': g[1], 'winner': b['win'], 'method': '', 'round': '', 'time': '', 'video': ''})
    # K-1カレッジの2016〜2020年は、大会のページの本文に1試合ずつの結果がある（fetchers/k1koshien.py と同じ読み方）
    E, R = res['k1ama_college']
    for eid in ('9', '3', '42', '55', '69'):
        e, b = K.parse(open(os.path.join(pages, eid + '.html'), encoding='utf-8', errors='replace').read(), eid, 'K-1カレッジ')
        print('##', eid, e['date'], e['name'], e['venue'], '試合', len(b))
        E.append(e)
        R += b
    for E, R in res.values():
        E.sort(key=lambda e: e['date'])
        for r in R:
            r['title'] = re.sub(r'K[gG]|㎏', 'kg', r['title'])
    for k, (E, R) in res.items():
        d = os.path.join(ROOT, 'data', k)
        os.makedirs(d, exist_ok=True)
        for fn, flds, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], E), ('bouts.tsv', K.F, R)):
            with open(os.path.join(d, fn), 'w', encoding='utf-8', newline='') as fp:
                w = csv.DictWriter(fp, flds, delimiter='\t', lineterminator='\n', extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
        print(k, len(E), '大会', len(R), '試合', collections.Counter(len(r['fighter1']) for r in R).most_common(8))


if __name__ == '__main__':
    main(*sys.argv[1:3])
