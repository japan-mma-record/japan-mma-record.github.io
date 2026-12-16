"""オープンワンマッチ格闘技大会（大阪・堺。啓道館主催。アマチュアのキック・グローブ空手のワンマッチ。年3〜4回）の公式サイトから全試合を取り込む（作業A 127回目）。

出典：https://onematch.wixsite.com/open （Wix。記事の一覧は blog-posts-sitemap.xml、記事は /open/single-post/…）。第1回（2015年5月17日）から。
書く所：data/mh_onematch/（k1group と同じ形。大会番号は日付。ルールは全部「アマチュア（立ち技）」）
- 「フルコン」（フルコンタクト空手）の試合は入れない。対戦表だけの回（第15〜20回ほか。○×が無い）は入らない。本文に開催日の無い回（第14回）も入れない。
- 形は2つ：「○名前（ジム）14p」「×名前（ジム）」「判定3-0」と、第1回の「○A14p（ジム）ｖｓ☓B2p（ジム）」。名前が消してある（○だけの）試合は入れない。
- 判定の数字と○×が合わない試合は勝者を空にする。

使い方: python3 fetchers/onematch.py            （新しい6記事だけ）
        python3 fetchers/onematch.py --dir フォルダ  （保存した index.txt と 番号.html を読む）
"""
import csv
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_onematch')
BASE = 'https://onematch.wixsite.com/open/'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']


def lines(page):
    t = re.sub(r'(?is)<(script|style|noscript).*?</\1>', '', page)
    t = H.unescape(re.sub(r'<[^>]+>', '', re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h\d)>', '\n', t)))
    t = re.sub('[①-⑳]', '', t).replace('☓', '×').replace('✕', '×').replace('〇', '○').replace('◯', '○').replace('◎', '○')
    t = re.sub('[​-‏﻿]', '', unicodedata.normalize('NFKC', t)).replace('−', '-').replace('ー0', '-0').replace('ー1', '-1').replace('ー2', '-2').replace('ー3', '-3')
    ls = [re.sub(r'\s+', ' ', x).strip() for x in t.split('\n')]
    ls = [x for x in ls if x]
    i = next((i for i, x in enumerate(ls) if x.startswith('読了時間')), None)
    if i is None:
        return '', []
    title = next((x for x in ls[:i] if re.search(r'第?\d+回.*オープンワンマッチ|^第?\d+回', x)), '')
    return title, ls[i + 1:]


def fighter(s):
    m = re.match(r'^(.+?)\s*(?:\d+\s*[pP])?\s*\((.+?)\)\s*(?:\d+\s*[pP])?\s*\d?$', s.strip())
    if not m:
        return None
    return re.sub(r'\s+', '', re.sub(r'\d+[pP]$', '', m[1])), m[2].strip()


def result(x):
    t = x.replace(' ', '')
    m = re.search(r'(\d)R(?:(\d+)分)?(\d+)?秒?(T?KO)', t)
    if m:
        return m[4], m[1], '%d:%02d' % (int(m[2] or 0), int(m[3])) if m[3] else '', None
    m = re.search(r'(T?KO)', t)
    if m:
        return m[1], '', '', None
    m = re.search(r'(延長)?.*?判定\(?(\d)[-対](\d)', t)
    if m:
        return (m[1] or '') + '判定%s-%s' % tuple(sorted((m[2], m[3]), reverse=True)), '', '', (int(m[2]), int(m[3]))
    m = re.search(r'反則|失格|棄権|引き?分け?', t)
    if m:
        return '引き分け' if m[0][0] == '引' else m[0], '', '', None
    return None


def parse(page):
    title, ls = lines(page)
    n = re.search(r'(\d+)回', title)
    body = [x for x in ls if not x.startswith('更新日')]
    d = None
    for x in [title] + body[:10]:
        d = d or re.search(r'(20\d\d)年(\d{1,2})月(\d{1,2})日', x)
    if not n or not d:
        return None
    venue = next(('大阪・堺市立%s体育館' % k for x in [title] + body[:12] for k in ('鴨谷', '初芝', '大浜') if k in x), '')
    ev = {'date': '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3])), 'name': '第%s回 オープンワンマッチ%s' % (n[1], 'グローブ空手道大会' if 'グローブ空手' in title else '空手道大会' if '空手' in title else '格闘技大会'), 'venue': venue}
    blocks = []
    for x in body:
        h = re.match(r'^第?\s*(\d+)\s*試合\s*(.*)$', x)
        if h:
            blocks.append([int(h[1]), h[2], []])
        elif blocks:
            blocks[-1][2].append(x)
    out = []
    for no, head, xs in blocks:
        if 'フルコン' in head:
            continue
        p, res = [], None
        for x in xs[:6]:
            one = re.match(r'^([○×△])\s*(.+?)\s*v\s*s\s*([○×△])\s*(.+)$', x, re.I)
            if one:
                p = [(one[1], fighter(one[2])), (one[3], fighter(one[4]))]
                continue
            m = re.match(r'^([○×△])\s*(.*)$', x)
            if m and len(p) < 2:
                p.append((m[1], fighter(m[2])))
            elif res is None and len(p) == 2:
                res = result(x)
        if len(p) != 2 or not p[0][1] or not p[1][1] or not res or p[0][1][0] == p[1][1][0]:
            continue
        (a, f1), (b, f2) = p
        meth, r, tm, sc = res
        w = 'draw' if a == b == '△' else '1' if a == '○' and b == '×' else '2' if a == '×' and b == '○' else ''
        if sc and w in ('1', '2') and (sc[0] == sc[1] or (sc[0] > sc[1]) != (w == '1')):
            w = ''
        if w == 'draw' and not meth.startswith('引き分け'):
            meth = '引き分け（%s）' % meth
        t = re.search(r'(\d)分(?:(\d\d)秒|(半))?(\d)R', head.replace(' ', ''))
        if t and '判定' in meth and '延長' not in meth:
            r, tm = t[4], '%s:%s' % (t[1], t[2] or ('30' if t[3] else '00'))
        label = re.sub(r'\d分.*$|グローブ面.*$|オーソドックス.*$', '', head).strip()
        out.append(dict(zip(BT, ['', str(no), label, '', f1[0], f1[1], f2[0], f2[1], w, meth, r, tm, '', 'アマチュア（立ち技）'])))
    ev['blocks'] = len(blocks)
    return ev, out


def get(u):
    for k in range(3):
        try:
            q = urllib.request.Request(urllib.parse.quote(u, safe=':/%?=&-_'), headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36'})
            return urllib.request.urlopen(q, timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e
            time.sleep(5)
    print('取れない', u, err)
    return ''


def main(argv):
    pages = []
    if '--dir' in argv:
        d = argv[argv.index('--dir') + 1]
        for l in open(os.path.join(d, 'index.txt')):
            r = l.split()
            if len(r) > 3 and r[1] == '200' and 'onematch.wixsite' in r[3] and 'single-post' in r[3]:
                pages.append((r[3], open(os.path.join(d, r[0] + '.html'), encoding='utf-8', errors='replace').read()))
    else:
        sm = get(BASE + 'blog-posts-sitemap.xml')
        us = re.findall(r'<loc>([^<]+)</loc>\s*<lastmod>([^<]+)', sm)
        for u, _ in sorted(us, key=lambda x: x[1], reverse=True)[:6]:
            pages.append((u, get(u)))
            time.sleep(2)
    E, B = {}, {}
    if os.path.exists(OUT + '/events.tsv'):
        for r in csv.DictReader(open(OUT + '/events.tsv', encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            E[r['sb_id']] = r
        for r in csv.DictReader(open(OUT + '/bouts.tsv', encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            B.setdefault(r['sb_id'], []).append(r)
    for u, t in pages:
        r = parse(t)
        if not r or len(r[1]) < 3:
            print('入れない', u, r and (r[0], len(r[1])))
            continue
        ev, bs = r
        sid = ev['date'].replace('-', '')
        print(ev['date'], ev['name'], ev['venue'], len(bs), '/', ev['blocks'])
        E[sid] = {'sb_id': sid, 'date': ev['date'], 'name': ev['name'], 'venue': ev['venue'], 'url': urllib.parse.quote(u, safe=':/%-_')}
        B[sid] = [dict(b, sb_id=sid) for b in bs]
    os.makedirs(OUT, exist_ok=True)
    for fn, cols, rows in (('events.tsv', EV, [E[s] for s in sorted(E)]), ('bouts.tsv', BT, [b for s in sorted(B) for b in B[s]])):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rows:
                f.write('\t'.join(re.sub(r'[\t\n]', ' ', r.get(c) or '') for c in cols) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
