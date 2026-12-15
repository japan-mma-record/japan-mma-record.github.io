"""ASJJF・SJJJF・SJJIF の大会の公式の結果（sjjif.com/public/results/<大会番号>）を読む（作業D 2026-12-15）。

分かったこと（2026-12-15）：
  - asjjf.org の結果ページ（main/eventResults/番号）は2020年以降の大会ではログインが要るが、上の団体 SJJIF の公式サイトの
    https://sjjif.com/public/results/<同じ番号> は誰でも見られ、全区分の入賞者（順位・名前「名 姓」・所属・国）がある。
  - はじめのページには「男性 大人」だけが入っていて、ほか（女性 大人・男性 子供・子供女性）は同じページのリンク
    /public/resultsList/<番号>?gender=…&age=… にある（ページにリンクが無いものは、その区分の入賞者が無い）。
  - 結果の出ていない大会は、大会情報のページ（eventInfo）や ASJJF の大会ページに移る（読まない）。
使い方（GitHub Actions から。シェルからは読めない）：
  python3 fetchers/sjjif_results.py crawl 出力先.tsv 番号…   … 番号の大会を全部読んで書き出す（eid, title, division, place, name, team, country）
"""
import html as H
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE = 'https://sjjif.com'
UA = 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)'


def norm(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', s or ''))).strip()


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                b, u = r.read().decode('utf-8', 'replace'), r.geturl()
            time.sleep(0.4)
            return b, u
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 404, 500):
                return '', str(e.code)
            last = e
        except Exception as e:
            last = e
        time.sleep(5 * (i + 1))
    raise last


def parse(s):
    """結果の一覧の HTML → [(区分, 順位, 名前, 所属, 国)]"""
    out, div = [], ''
    for m in re.finditer(r'(?s)<h5 class="text-info bullet-left-border">(.*?)</h5>|<tr>\s*<td>\s*(\d+)(?:st|nd|rd|th)\s*</td>(.*?)</tr>', s):
        if m.group(1) is not None:
            div = norm(m.group(1))
            continue
        c = {k: norm(v) for k, v in re.findall(r'(?s)<td class="(?:capitalize )?(fighter-name|academy-name|country)">(.*?)</td>', m.group(3))}
        if div and c.get('fighter-name'):
            out.append((div, int(m.group(2)), c['fighter-name'], c.get('academy-name', ''), c.get('country', '')))
    return out


def event(eid):
    """(状態, 大会名, 入賞者)。状態は done・none（結果のページが無い）"""
    s, u = get(f'{BASE}/public/results/{eid}')
    if 'id="listDiv"' not in s or 'resultsList/' not in s:
        t = re.search(r'(?s)<title>(.*?)</title>', s)
        return 'none', norm(t.group(1)) if t else '', []
    i = s.index('id="listDiv"')
    t = re.search(r'(?s)<h1>(.*?)</h1>', s[i:])
    tt = re.search(r'(?s)<title>(.*?)</title>', s)
    title = re.sub(r'^(SJJIF|ASJJF) - ', '', norm(tt.group(1))) if tt else norm(t.group(1) if t else '')
    rows, seen = parse(s[i:]), set()
    links = []
    for x in re.findall(r'href="(/public/resultsList/\d+\?[^"]+)"', s):
        x = H.unescape(x)
        if x not in links:
            links.append(x)
    for x in links:
        if 'gender=MALE&age=ADULT' in x and rows:
            continue   # はじめのページに入っている
        b, _ = get(BASE + x)
        rows += parse(b)
    out = []
    for r in rows:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return 'done', title, out


def crawl(path, ids):
    t0, lim = time.time(), float(os.environ.get('MAX_MIN', '95')) * 60
    with open(path, 'w', encoding='utf-8') as f, open(path + '.done', 'w', encoding='utf-8') as g:
        for e in ids:
            if time.time() - t0 > lim:
                print('時間切れ。残りは', e, 'から')
                break
            try:
                st, title, rows = event(e)
            except Exception as x:
                st, title, rows = 'error', str(x)[:80], []
            g.write(f'{e}\t{st}\t{len(rows)}\t{title}\n')
            g.flush()
            for r in rows:
                f.write('\t'.join([str(e), title] + [str(v) for v in r]) + '\n')


if __name__ == '__main__':
    if sys.argv[1:2] == ['crawl']:
        crawl(sys.argv[2], [int(x) for x in sys.argv[3:]])
