"""英語版・タイ語版 Wikipedia の選手の記事から、1960〜1999年のキックボクシング・ムエタイの試合で日本に関わる行を集める（作業I の調べもの用・手動）。

GitHub Actions（.github/workflows/enwiki_kick.yml）で動かす。
data/enwiki_kick/rows.tsv（lang, page, ja_title, date, row）：戦績表の行を記事の文字のまま書く。ここからサイトに自動では入れない
（名前がローマ字なので、日本語の表記が確かめられたものだけを data/core/ に手で入れる）。
"""
import csv
import json
import os
import re
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'enwiki_kick')
UA = 'japan-mma-record/1.0 (https://japan-mma-record.github.io/; japan.mma.record@gmail.com)'
JP = re.compile(r'\{\{\s*flag[a-z]*\s*\|\s*JPN?\b|Japan|Tokyo|Osaka|Nagoya|Yokohama|Sapporo|Korakuen|Budokan|Kawasaki|Chiba|Fukuoka|Hiroshima|Sendai|ญี่ปุ่น|โตเกียว|โอซาก', re.I)
MON = {m: i + 1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}


def api(lang, **p):
    p.update(format='json', formatversion='2')
    data = urllib.parse.urlencode(p).encode()
    for i in range(5):
        try:
            req = urllib.request.Request(f'https://{lang}.wikipedia.org/w/api.php', data=data, headers={'User-Agent': UA})
            return json.loads(urllib.request.urlopen(req, timeout=90).read().decode('utf-8'))
        except Exception as e:
            print('やり直し', lang, e)
            time.sleep(5 + i * 10)
    return {}


def cat(lang, c, typ):
    out, cont = [], {}
    while True:
        j = api(lang, action='query', list='categorymembers', cmtitle=c, cmlimit='max', cmtype=typ, **cont)
        out += [x['title'] for x in (j.get('query') or {}).get('categorymembers', [])]
        if 'continue' not in j:
            return out
        cont = {'cmcontinue': j['continue']['cmcontinue']}


def walk(lang, roots, depth):
    seen, cur, pages = set(roots), list(roots), set()
    for d in range(depth + 1):
        nxt = []
        for c in cur:
            pages |= set(cat(lang, c, 'page'))
            if d < depth:
                nxt += [x for x in cat(lang, c, 'subcat') if x not in seen]
                seen |= set(nxt)
        cur = nxt
    return pages


def search(lang, q):
    out, off = [], 0
    while off < 9500:
        j = api(lang, action='query', list='search', srsearch=q, srnamespace=0, srlimit='max', srprop='', sroffset=off)
        out += [x['title'] for x in (j.get('query') or {}).get('search', [])]
        if 'continue' not in j:
            break
        off = j['continue']['sroffset']
    return out


LANGS = ['fr', 'de', 'nl', 'es', 'it', 'pt', 'ru', 'uk', 'pl', 'ko', 'zh', 'sv', 'no', 'da', 'fi', 'tr', 'cs', 'hr', 'sr', 'id', 'vi', 'ar', 'fa', 'ro', 'hu', 'el', 'bg']
JPX = re.compile(r'Japon|Japón|Jap[aã]o|Giappone|Japonia|Japonya|Japonsko|Jepang|Nhật|Япон|Токио|Токіо|Осака|Tokio|Tóquio|日本|東京|东京|大阪|일본|도쿄|오사카|اليابان|ژاپن', re.I)


def other():
    """英語・タイ語・日本語の他の言葉の記事（ログに出すだけ。保存しない）。英語版の記事につながる選手と、その言葉のキックの記事を見る。"""
    en = sorted(x for x in walk('en', ['Category:Kickboxers', 'Category:Muay Thai practitioners', 'Category:Japanese kickboxers', 'Category:Karateka'], 3) if ':' not in x)
    P = {}
    for i in range(0, len(en), 50):
        cont = {}
        while True:
            j = api('en', action='query', prop='langlinks', lllimit='max', titles='|'.join(en[i:i + 50]), redirects=1, **cont)
            for pg in (j.get('query') or {}).get('pages', []):
                for l in pg.get('langlinks') or []:
                    if l['lang'] in LANGS:
                        P.setdefault(l['lang'], set()).add(l['title'])
            if 'continue' not in j:
                break
            cont = {'llcontinue': j['continue']['llcontinue']}
    for lang in LANGS:
        for q in ('kickboxing Tokyo', 'muay thai Tokyo', 'kick-boxing Tokyo', 'кикбоксинг Токио', '킥복싱 도쿄', '킥복싱 일본', '踢拳 東京', '泰拳 東京', 'kickboxing Tokio'):
            P.setdefault(lang, set()).update(search(lang, q)[:500])
        pages, n = sorted(x for x in P[lang] if ':' not in x), 0
        for i in range(0, len(pages), 25):
            j = api(lang, action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(pages[i:i + 25]), redirects=1)
            for pg in (j.get('query') or {}).get('pages', []):
                if not pg.get('revisions'):
                    continue
                t = pg['revisions'][0]['slots']['main'].get('content', '')
                if not re.search(r'kick.?box|muay|кикбокс|кікбокс|муай|킥복싱|무에타이|踢拳|泰拳|自由搏击|savate', t, re.I):
                    continue
                for r in re.split(r'\n', t) if lang in ('ko', 'zh') else re.split(r'\n\s*\|-|\n\*|\n\n', t):
                    if re.search(r'\b19[6-9]\d\b', r[:900]) and len(r) < 1800 and (JPX.search(r) or JP.search(r)):
                        n += 1
                        print('ROW', lang, pg['title'], re.sub(r'<ref.*?(</ref>|/>)', '', re.sub(r'\s+', ' ', r)).strip()[:420], sep='\t')
        print('==', lang, '記事', len(pages), '行', n, flush=True)


def date(s):
    m = re.search(r'\b(19[6-9]\d)[-/.](\d{1,2})[-/.](\d{1,2})', s)
    if m:
        return f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
    m = re.search(r'\{\{dts\|(?:format=\w+\|)?(19[6-9]\d)\|(\w+)\|(\d{1,2})', s, re.I)
    if m:
        mo = int(m[2]) if m[2].isdigit() else MON.get(m[2][:3].lower(), 0)
        return f'{m[1]}-{mo:02d}-{int(m[3]):02d}'
    m = re.search(r'\b([A-Z][a-z]{2,8})\.? (\d{1,2}),? (19[6-9]\d)', s)
    if m and m[1][:3].lower() in MON:
        return f'{m[3]}-{MON[m[1][:3].lower()]:02d}-{int(m[2]):02d}'
    m = re.search(r'\b(\d{1,2}) ([A-Z][a-z]{2,8})\.?,? (19[6-9]\d)', s)
    if m and m[2][:3].lower() in MON:
        return f'{m[3]}-{MON[m[2][:3].lower()]:02d}-{int(m[1]):02d}'
    m = re.search(r'\b(19[6-9]\d|25[0-4]\d)\b', s)
    return m[1] if m else ''


def run():
    rows = []
    P = {
        'en': walk('en', ['Category:Kickboxers', 'Category:Muay Thai practitioners', 'Category:Japanese kickboxers'], 4)
              | set(search('en', 'insource:"Kickboxing record"')) | set(search('en', 'insource:"Muay Thai record"')),
        'th': walk('th', ['หมวดหมู่:นักมวยไทยชาวไทย', 'หมวดหมู่:นักมวยไทย'], 3),
    }
    for lang, pages in P.items():
        pages = sorted(x for x in pages if ':' not in x)
        print(lang, '記事', len(pages))
        for i in range(0, len(pages), 25):
            j = api(lang, action='query', prop='revisions|langlinks', rvprop='content', rvslots='main', lllang='ja', lllimit='max',
                    titles='|'.join(pages[i:i + 25]), redirects=1)
            for pg in (j.get('query') or {}).get('pages', []):
                if not pg.get('revisions'):
                    continue
                t = pg['revisions'][0]['slots']['main'].get('content', '')
                ja = (pg.get('langlinks') or [{}])[0].get('title', '')
                jpn = bool(re.search(r'Category:Japanese|Category:Sportspeople from (Tokyo|Osaka)', t))
                rows_here = 0
                for r in re.split(r'\n\s*\|-|\{\{Fight', t):
                    d = date(r[:700])
                    if not re.match(r'19[6-9]|25[0-4]', d) or not (jpn or JP.search(r)):
                        continue
                    if len(r) > 1500 or ('||' not in r and r.count('|') < 4):   # 戦績表の行だけ
                        continue
                    rows.append([lang, pg['title'], ja, d, re.sub(r'\s+', ' ', r).strip()[:900]])
                    rows_here += 1
                if ja or rows_here:
                    rows.append([lang, pg['title'], ja, '', ''])
            time.sleep(0.2)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'rows.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['lang', 'page', 'ja_title', 'date', 'row'])
        w.writerows(rows)
    print('行', len(rows))


if __name__ == '__main__':
    other() if os.environ.get('OTHER') else run()
