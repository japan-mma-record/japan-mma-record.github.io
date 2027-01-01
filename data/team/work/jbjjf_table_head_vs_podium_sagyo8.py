#!/usr/bin/env python3
"""JBJJF のトーナメント表の区分の頭の「優勝」「準優勝」と、サイトの入賞の1位・2位をくらべる（作業8 2027-01-02）。
使い方（ビルドのあと）: python3 data/team/work/jbjjf_table_head_vs_podium_sagyo8.py <CSV の入ったフォルダ>（textdump.yml の出力の形）
出力: data/team/work/jbjjf_table_head_vs_podium_sagyo8.tsv（kind=swap：1位と2位が入れ替わっている／diff：名前が違う）
"""
import collections, csv, glob, io, json, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SITE = os.path.join(ROOT, '_site')
FOLD = str.maketrans('髙﨑嵜濵濱邉邊齋齊斎澤會廣國德惠眞條奧栁槇藪ニ兠籐桒佛櫻寶寳澁杦', '高崎崎浜浜辺辺斉斉斉沢会広国徳恵真条奥柳槙薮二兜藤桑仏桜宝宝渋杉')


def k(n):
    n = re.sub(r'[\s　※・･]|失格|欠場|棄権', '', unicodedata.normalize('NFKC', n or '')).lower().translate(FOLD)
    return ''.join(sorted(n)) if n.isascii() else n


def jn(s):
    """「山田太郎 Taro Yamada」の日本語の部分（英字だけならそのまま）"""
    s = re.sub(r'^[※\s]+|失格|欠場|棄権', '', unicodedata.normalize('NFKC', s or '')).strip()
    m = re.match(r'^(.*?[^\x00-\x7f])\s+[A-Za-z][A-Za-z .\'-]*$', s)
    return m.group(1) if m else s


def dk(w):
    w = unicodedata.normalize('NFKC', (w or '').split('・')[0])
    w = re.sub(r'[（(][^）)]*[）)]|\s', '', w)
    return w.replace('オレンジ帯', '橙帯')


ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
sid_e = collections.defaultdict(set)
for e in ev.values():
    if e[2] != 'jbjjf':
        continue
    for s in e[5]:
        m = re.search(r'2PACX-[A-Za-z0-9_-]+', s)
        if m:
            sid_e[m.group(0)].add(e[0])
out = []
for f in sorted(glob.glob(os.path.join(sys.argv[1], '*'))):
    t = open(f, encoding='utf-8', errors='replace').read()
    if '\n' not in t:
        continue
    url, body = t.split('\n', 1)
    m = re.search(r'2PACX-[A-Za-z0-9_-]+', url)
    if not m or 'output=csv' not in url:
        continue
    pod = collections.defaultdict(dict)
    for e in sid_e.get(m.group(0), ()):
        p = os.path.join(SITE, 'pd', e + '.json')
        if os.path.exists(p):
            for r in json.load(open(p, encoding='utf-8')):
                if str(r[1]) in ('1', '2'):
                    pod[(e, dk(r[0]))].setdefault(str(r[1]), []).append(r[2])
    div = None
    head = {}
    rows = list(csv.reader(io.StringIO(body)))
    blocks = []
    for r in rows:
        if len(r) > 5 and re.fullmatch(r'\d+\s*人', (r[5] or '').strip() or 'x') and r[0].strip():
            div = r[0].strip()
            head = {'div': div, 'n': r[5].strip()}
            blocks.append(head)
        elif head and len(r) > 1 and r[0].strip() in ('優勝', '準優勝') and r[1].strip() and r[0].strip() not in head:
            head[r[0].strip()] = jn(r[1])
    for h in blocks:
        if '優勝' not in h or '準優勝' not in h or 'ブロック' in h['div']:
            continue
        for (e, d), pl in pod.items():
            if d != dk(h['div']):
                continue
            p1, p2 = pl.get('1', []), pl.get('2', [])
            if len(p1) != 1 or len(p2) != 1:
                continue
            a, b = k(h['優勝']), k(h['準優勝'])
            x, y = k(p1[0]), k(p2[0])
            if (a, b) == (x, y):
                continue
            kind = 'swap' if (a, b) == (y, x) else 'diff'
            out.append([kind, e, ev[e][1], ev[e][3], h['div'], h['n'], h['優勝'], h['準優勝'], p1[0], p2[0], url])
op = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jbjjf_table_head_vs_podium_sagyo8.tsv')
with open(op, 'w', encoding='utf-8') as fp:
    fp.write('kind\tevent_id\tdate\tevent\tdivision\tn\ttable_1st\ttable_2nd\tsite_1st\tsite_2nd\tsource\n')
    for r in sorted(out):
        fp.write('\t'.join(str(x).replace('\t', ' ') for x in r) + '\n')
print(len(out), collections.Counter(r[0] for r in out))
