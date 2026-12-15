"""判定以外で終わった試合（KO・TKO・一本など）で R・時間が空のものに、大会の出典の結果ページ（BOUTREVIEW の結果記事・eFight の結果ページ。
probe-web ブランチの履歴に保存したもの）から、その試合の R と時間を入れる訂正の行（data/fixes.tsv の形）を作る（調べもの用の手動の道具。作業B・2026-12-14）。

使い方（リポジトリのいちばん上で、python3 build.py のあと）:
  git fetch origin probe-web probe-web-b
  python3 fetchers/rt_fill_pages.py > /tmp/new_fixes.tsv     # 中身を見てから data/fixes.tsv の終わりに足す

決まり（推測しない）：
- 結果ページの中で、その試合の2人の名前が「第N試合」「決勝」などの見出しをはさまずに近く（200字以内）に並んでいて、2人の名前のあいだ（または
  2人目の名前のすぐ後ろ、次の選手の印（○×など）・次の見出しまで）に「1R 1分25秒」「2R1'25"」「1R 0:45」の形の R と時間が1つだけ書かれているときだけ入れる。
- ページの中でその2人の組が2か所以上に出てきて、R・時間が食い違うときは入れない。同じ2人がその大会で2回戦っているときも入れない。
- 決まり手が判定・ドロー・時間切れ・エキシビション・中止・ポイントの試合、「延長1R」と書かれた試合、「1R2R18秒」のような書き間違いは入れない。すでに R が入っていて、ページの R と違うときも入れない。
- すでに data/fixes.tsv に同じ試合の round・time の行があるものは出さない。
"""
import csv, html, json, os, re, sys, unicodedata, collections, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def probemap(branches=('origin/probe-web', 'origin/probe-web-b', 'origin/probe-web2', 'origin/probe-web3', 'origin/probe-web-d')):
    m = {}
    for br in branches:
        out = subprocess.run(['git', 'log', '--format=C %H', '-p', br, '--', 'probe/index.txt'], capture_output=True).stdout.decode('utf-8', 'ignore')
        c = None
        for l in out.split('\n'):
            if l.startswith('C '):
                c = l[2:].strip(); continue
            mm = re.match(r'^\+(\d+) (\d+) \d+ (\S+)', l)
            if mm and mm.group(2) == '200' and mm.group(3) not in m:
                m[mm.group(3)] = (c, mm.group(1))
    return m


def page_text(raw):
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000])
    for enc in ([m.group(1).decode()] if m else []) + ['utf-8', 'cp932', 'euc-jp']:
        try:
            s = raw.decode(enc); break
        except Exception:
            pass
    else:   # 読めない字が少しだけ混ざったページ（nmf.jugem.jp など）は、書かれている文字コードのまま読む
        try:
            s = raw.decode(m.group(1).decode() if m else 'utf-8', 'replace')
        except LookupError:
            s = raw.decode('utf-8', 'replace')
    s = re.sub(r'(?is)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', s)
    s = re.sub(r'(?i)<br\s*/?>|</p>|</tr>|</div>|</li>|</h\d>|</td>', '\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'[ \t　\xa0]+', ' ', s)
    return ' | '.join(l.strip() for l in s.split('\n') if l.strip())


def nz(s):
    return re.sub(r'[\s・=]', '', unicodedata.normalize('NFKC', s or ''))


RT = re.compile(r'(?<![\d.])(\d{1,2})\s*R\s*[,、]?\s*(?:(\d{1,2})\s*(?:分|:|\'|’|′)\s*(\d{1,2})\s*(?:秒|"|”|″)?|(\d{1,2})\s*秒)')
HEAD = re.compile(r'第\s*[\d一二三四五六七八九十]+\s*試合|メインイベント|セミファイナル|決勝|準決勝|▼|◆|■|【')
CUT = re.compile(r'[○●×◯✕△▲〇◎▼◆■【]|第\s*[\d一二三四五六七八九十]+\s*試合|VS|vs|メインイベント|セミファイナル|決勝')
BAD = re.compile(r'判定|ドロー|時間切れ|エキシ|中止|無効|没収|引き分け|両者|ポイント')


def find_rt(T, a, b):
    """T（空白を詰めた本文）で a と b が近くにある所ごとに、R と時間を探す。"""
    res = set()
    for i in [m.start() for m in re.finditer(re.escape(a), T)]:
        for j in [m.start() for m in re.finditer(re.escape(b), T)]:
            if abs(i - j) > 200:
                continue
            lo, hi = min(i, j), max(i, j)
            first_end = lo + (len(a) if lo == i else len(b))
            mid = T[first_end:hi]
            if HEAD.search(mid):
                continue
            second_end = hi + (len(b) if hi == j else len(a))
            after = T[second_end:second_end + 80]
            h = CUT.search(after)   # 2人目の名前の後ろは、次の選手の印（○×など）・次の見出しの前まで
            after = after[:h.start()] if h else after
            seg = mid + ' ' + after
            ms = RT.findall(seg)
            if len(ms) != 1 or re.search(r'延長\s*(第\s*)?\d?\s*R|\dR\s*\dR', seg):   # 「延長1R2'13"」は通しのラウンド数と違う・「TKO1R2R18秒」のような書き間違いも入れない
                res.add(None); continue
            r, mi, se, so = ms[0]
            if so:
                mi, se = '0', so
            if int(r) < 1 or int(r) > 12 or int(se) > 59 or int(mi) > 20:
                res.add(None); continue
            res.add((str(int(r)), '%d:%02d' % (int(mi), int(se))))
    return res

ALL = '--all' in sys.argv   # --all：BOUTREVIEW・eFight 以外の出典のページ（GBR の速報・公式の結果ページなど）も読む


def main():
    pm = probemap()
    E = json.load(open('_site/data/events.json', encoding='utf-8'))
    B = json.load(open('_site/data/bouts.json', encoding='utf-8'))
    have = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open('data/fixes.tsv', encoding='utf-8'), delimiter='\t')}
    out = []
    cache = {}
    for e in E:
        if e[0].startswith(('j', 'm')):
            continue
        us = [u for u in e[5] if isinstance(u, str) and u.startswith('http') and 'wikipedia' not in u and (ALL or 'boutreview.com/3/reports' in u or 'efight.jp/result' in u)]
        us = [u for u in us if u in pm]
        if not us:
            continue
        bl = B.get(e[0], [])
        pairs = collections.Counter(frozenset((nz(b[2]), nz(b[4]))) for b in bl)
        todo = [b for b in bl if b[11] != '柔術' and str(b[5]) in ('1', '2') and (not b[7] or not b[8])
                and not BAD.search(b[6] or '')]
        if not todo:
            continue
        texts = []
        for u in us:
            if u not in cache:
                c, n = pm[u]
                raw = subprocess.run(['git', 'show', f'{c}:probe/out/{n}.html'], capture_output=True).stdout
                cache[u] = re.sub(r'\s', '', page_text(raw))
            texts.append((u, cache[u]))
        for b in todo:
            a, c = nz(b[2]), nz(b[4])
            if len(a) < 2 or len(c) < 2 or pairs[frozenset((a, c))] > 1:
                continue
            found = {}
            for u, T in texts:
                r = find_rt(T, a, c)
                if r:
                    found[u] = r
            vals = set().union(*found.values()) if found else set()
            if len(vals) != 1 or None in vals:
                continue
            rr, tt = vals.pop()
            if b[7] and str(b[7]) != rr:
                continue
            if b[8] and b[8] != tt:
                continue
            mno = str(b[0]) if sum(1 for x in bl if str(x[0]) == str(b[0])) == 1 else f'name:{b[2]} {b[4]}'
            if ' ' in b[2] + b[4] and mno.startswith('name:'):
                continue
            src = next(iter(found))
            if not b[7] and (e[0], mno, 'round') not in have:
                out.append((e[0], mno, 'round', rr, src))
            if not b[8] and (e[0], mno, 'time') not in have:
                out.append((e[0], mno, 'time', tt, src))
    w = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    for r in out:
        w.writerow(r)


if __name__ == '__main__':
    main()
