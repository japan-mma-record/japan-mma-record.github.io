"""パラエストラの公式ブログの試合結果の記事（漢字の名前）と、公式の入賞（ローマ字の名前）を照らして、同じ人をつなぐ表を足す（作業G 2026-12-16）。

ASJJF・SJJJF・IBJJF などの公式の結果はローマ字だけなので、入賞も試合もローマ字の選手ページに付く。パラエストラの公式ブログ
（blog.livedoor.jp/paraestra_news の「試合結果/BJJ」）は、同じ大会の自分たちの入賞者を、区分・順位・漢字の名前・支部つきで載せている。

つなぐ決まり（全部そろったときだけ）：
  同じ団体の同じ日（前後1日）の大会で、順位と帯が同じ・所属がパラエストラの系列・まだ日本語名の無い入賞者のうち、
  漢字の読みがローマ字の姓・名の両方に合う人が1人だけ。名の読みが珍しくて合わないときは、階級も同じで、姓がふつうの読みで合い、名の1字目の読みが合う人だけ。
  同じローマ字がもう別の日本語名につながっている・同じ読みのパラエストラの選手がほかにいるときは、決められないので書かない。
書く所：data/auto/paraestra_names/links.tsv（name_en, team, name_ja, note）。fetchers/en_links.py（毎週の matchlog.yml）が data/en_links_manual.tsv と同じように読む。
出来上がったサイトの入賞者は、公開中のサイト（/data/events.json と /pd/<大会>.json）か、手元の _site から読む。
使い方: pip install pykakasi && python3 fetchers/paraestra_names.py [--pages 2] [--dump ldblog_dump.py の出力] [--dry]
自動：paraestra_news.yml（毎週水・土）。
"""
import collections
import csv
import glob
import json
import os
import re
import sys
import unicodedata
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
import paraestra_news as pn   # noqa: E402
from divja import div_ja   # noqa: E402
from en_links import _kana1, composes, name_key, rn, rom, tsv   # noqa: E402

ROOT = os.path.dirname(here)
OUT = os.path.join(ROOT, 'data', 'auto', 'paraestra_names', 'links.tsv')
SITE = 'https://japan-mma-record.github.io'
CAT = 'http://blog.livedoor.jp/paraestra_news/archives/cat_50026490.html'
TEAM = 'parae?stra|パラエストラ|パレストラ'
JP = re.compile('[一-鿿ぁ-んァ-ヶ々]')
KJ = re.compile('[一-鿿]')
ORG = (('JBJJF', 'jbjjf'), ('SJJJF', 'sjjjf'), ('IBJJF', 'ibjjf'), ('SJJIF', 'sjjif'), ('JJFJ', 'jjfj'), ('ASJJF|DUMAU|ドゥマウ', 'asjjf'))


def load(path):
    p = os.path.join(ROOT, '_site', path)
    if os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(f'{SITE}/{path}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))
    except Exception:   # 入賞者の無い大会
        return []


def entries(body):
    """記事の本文 → [(区分, 順位, 名前のまま, 名前, 所属)]。順位の無い行は前の行と同じ順位（もう1人の3位）"""
    out, div, cur = [], '', ''
    for s in body.split('\n'):
        if re.match('[■◎●]', s):
            div, cur = s[1:].strip(), ''
            continue
        m = re.match(r'(優勝|準優勝|[3３]\s*位)[\s　]+(.*)', s)
        if m:
            cur, s = {'優': '1', '準': '2'}.get(m[1][0], '3'), m[2]
        elif not cur:
            continue
        p = pn.person(s)
        if p and KJ.search(p[0]) and not re.search('[A-Za-z]', p[0]):
            out.append((div, cur, re.match(r'[^（(]+', s)[0].strip(), p[0], p[1]))
    return out


def days(body):
    """［日時］の日付（前後1日を足したもの）"""
    m = re.search(r'(20\d\d)年\s*(\d+)月\s*(\d+)日(?:[^〜～\n]*[〜～]\s*(?:\d+月)?(\d+)日)?', body)
    if not m:
        return []
    a, b = int(m[3]), int(m[4] or m[3])
    return [f'{m[1]}-{int(m[2]):02d}-{x:02d}' for x in range(max(1, a - 1), min(31, max(a, b) + 1) + 1)]


def dkey(d):
    d = div_ja(unicodedata.normalize('NFKC', d or '')) or d
    b, w = re.search('([白灰黄橙緑青紫茶黒])帯', d), re.search(r'(\S+(?:級|クラス))$', d)
    return b[1] if b else '', w[1] if w else ''


def reads(raw, en):
    """漢字の名前（空白つきのまま）とローマ字 → 2（姓も名も読みが合う）・1（姓はふつうの読み、名は1字目の読みが合う）・0"""
    T = re.findall(r"[A-Za-z']+", unicodedata.normalize('NFKD', en).encode('ascii', 'ignore').decode())
    if len(T) < 2 or min(map(len, T)) < 2:
        return 0
    q = re.split(r'[\s　]+', raw.strip())
    j = ''.join(q)
    best = 0
    for fam, giv in ([(q[0], q[1])] if len(q) == 2 else [(j[:i], j[i:]) for i in range(1, len(j))]):
        for a, b in ((T[0], ''.join(T[1:])), (T[-1], ''.join(T[:-1]))):
            a, b = rn(a), rn(b)
            plain = rn(rom(fam)) == a
            if not plain and not composes(fam, a):
                continue
            if rn(rom(giv)) == b or composes(giv, b):
                return 2
            if plain and any(len(x) >= 2 and b.startswith(rn(x)) for x in _kana1(giv[0])):
                best = 1
    return best


def match(arts):
    """[(番号, 題名, 本文)] → {(ローマ字, 日本語名): [(記事の番号, 日付, 確かさ)]}"""
    byd = collections.defaultdict(list)
    for e in load('data/events.json'):
        byd[e[1]].append(e)
    pd, out = {}, collections.OrderedDict()
    for no, title, body in arts:
        org = next((o for r, o in ORG if re.search(r, title + body[:600], re.I)), None)
        D = days(body)
        E = [e for d in D for e in byd.get(d, []) if org and (e[2] == org or {e[2], org} <= {'asjjf', 'sjjjf'})]
        for e in E:
            if e[0] not in pd:
                pd[e[0]] = load(f'pd/{e[0]}.json')
        rows = [r for e in E for r in pd[e[0]]]
        have = {pn.key(r[2]) for r in rows}
        for div, place, raw, name, _g in entries(body):
            if pn.key(name) in have or len(name) < 3:
                continue
            k = dkey(div)
            c = {r[2]: reads(raw, r[2]) for r in rows if r[1] == place and not JP.search(r[2]) and re.search(TEAM, r[3] or '', re.I) and dkey(r[0])[0] == k[0]}
            same = {r[2] for r in rows if r[1] == place and k[1] and dkey(r[0]) == k}
            hit = {n for n, v in c.items() if v == 2} or {n for n, v in c.items() if v == 1 and n in same}
            if len(hit) == 1:
                out.setdefault((hit.pop(), name), []).append((no, D[min(1, len(D) - 1)]))
    return out


def known():
    """今までにつないだローマ字 → 日本語名、読み → パラエストラの選手の日本語名"""
    en, rd = collections.defaultdict(set), collections.defaultdict(set)
    for f in ('en_links_manual.tsv', 'en_links.tsv', 'auto/btb_links/links.tsv', 'auto/paraestra_names/links.tsv'):
        for r in tsv(f):
            en[name_key(r['name_en'])].add(r['name_ja'])
    for f in [os.path.join(ROOT, 'data', 'podium.tsv')] + glob.glob(os.path.join(ROOT, 'data', 'auto', '*', 'podium.tsv')):
        for r in csv.DictReader(open(f, encoding='utf-8'), delimiter='\t'):
            if KJ.search(r.get('name_ja') or '') and re.search(TEAM, r.get('team') or '', re.I):
                rd[r['name_ja']] = None
    idx = collections.defaultdict(set)
    for n in rd:
        idx[rn(rom(n))].add(n)
    return en, idx


def main():
    a = sys.argv
    if '--dump' in a:
        text = open(a[a.index('--dump') + 1], encoding='utf-8', errors='replace').read()
        arts = [(h[0], h[2], b) for h, b in ((x.split('\n', 1)[0].split('\t'), x.split('\n', 1)[-1]) for x in re.split(r'(?m)^=== ', text)[1:]) if len(h) > 2]
    else:
        from ldblog_dump import body, get
        from ldblog_titles import titles
        L = [x for p in range(1, int(a[a.index('--pages') + 1] if '--pages' in a else 2) + 1) for x in titles(get(f'{CAT}?p={p}'))]
        print('記事', len(L))
        arts = [(x[0], x[2], '\n'.join(body(get(CAT.rsplit('/', 1)[0] + f'/{x[0]}.html')))) for x in L if any(re.search(r, x[2], re.I) for r, _ in ORG)]
    m = match(arts)
    en, idx = known()
    by = collections.defaultdict(set)
    for n, j in m:
        by[name_key(n)].add(j)
    rows = []
    for (n, j), v in m.items():
        k, T = name_key(n), [rn(x) for x in re.findall(r"[A-Za-z']+", n)]
        if len(by[k]) > 1 or en.get(k) or any(pn.key(x) != pn.key(j) for s in (''.join(T), ''.join(T[::-1])) for x in idx.get(s, ())):
            continue
        rows.append((n, TEAM, j, f'パラエストラの公式ブログ（http://blog.livedoor.jp/paraestra_news/archives/{v[0][0]}.html）で、同じ大会（{v[0][1]}）の同じ順位・同じ帯に載り、読みが合う（自動）'))
        en[k].add(j)
    print('つないだ', len(rows), '決められない', len(m) - len(rows))
    for r in rows:
        print('  ', r[0], '→', r[2])
    if rows and '--dry' not in a:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        new = not os.path.exists(OUT)
        with open(OUT, 'a', encoding='utf-8') as f:
            f.write(('name_en\tteam\tname_ja\tnote\n' if new else '') + ''.join('\t'.join(r) + '\n' for r in rows))


if __name__ == '__main__':
    main()
