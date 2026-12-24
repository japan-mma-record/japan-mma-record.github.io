"""JBJJF の 2016〜2021年の大会前のトーナメント表（PDF）とエントリーリストから、選手の「漢字 ローマ字」の組を取る（作業3 2026-12-18）

ユーザーの答え（2026-12-17 22:45、data/team/leader_inbox.md）：表を読み取って名前つなぎに使ってよい。公式の取り込みと同じ形で、数秒あけて1枚ずつ。
対象は data/jbjjf_old_bracket/done.tsv の 2016〜2021年の行（t.pdf・t1.pdf…・entry_list2.htm）。
書く所：data/auto/jbjjf/readings.tsv（name_ja, reading, source_url。fetchers/en_links.py が読む）。読んだ表は data/jbjjf_old_bracket/readings_done.tsv に書き、次からは飛ばす。
使い方：python3 fetchers/jbjjf_old_readings.py [件数] [--show] [表の住所 …]（住所を渡すとその表だけ）   （--show は各表の最初の行を画面に出すだけ。書かない）
1回だけの取り込みなので、毎週の予定は付けない（.github/workflows/jbjjf_old_readings.yml を手で動かす）。
"""
import csv, io, os, re, sys, time, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DONE = os.path.join(ROOT, 'data', 'jbjjf_old_bracket', 'done.tsv')
LOG = os.path.join(ROOT, 'data', 'jbjjf_old_bracket', 'readings_done.tsv')
OUT = os.path.join(ROOT, 'data', 'auto', 'jbjjf', 'readings.tsv')
UA = 'Mozilla/5.0 (compatible; japan-mma-record; +https://japan-mma-record.github.io/)'
J = 'ぁ-んァ-ヶ一-鿿々ー﨑𠮷'
PAIR = re.compile(rf"([{J}][{J}・ 　]{{0,12}}[{J}])\s+([A-Z][A-Za-z'\-.]*(?: [A-Z][A-Za-z'\-.]*){{1,3}})(?![A-Za-z])")


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def lines_of(url, raw):
    if url.endswith('.pdf'):
        import pdfplumber
        out = []
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            for pg in pdf.pages:
                out += (pg.extract_text(x_tolerance=2, y_tolerance=2) or '').splitlines()
        return out
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000], re.I)
    cs = (m.group(1).decode() if m else 'utf-8').lower()
    cs = {'shift_jis': 'cp932', 'sjis': 'cp932', 'x-sjis': 'cp932'}.get(cs, cs)
    h = raw.decode(cs, errors='replace')
    h = re.sub(r'(?is)<(script|style).*?</\1>', ' ', h)
    h = re.sub(r'(?i)<(br|/td|/th|/tr|/p|/div|/li)[^>]*>', '\n', h)
    import html
    return html.unescape(re.sub(r'<[^>]+>', ' ', h)).splitlines()


def pairs(lines):
    out = []
    for ln in lines:
        s = unicodedata.normalize('NFKC', ln)
        s = re.sub(r'(?:※|＊|\*|キャンセル|欠場|失格|棄権)', ' ', s)
        for m in PAIR.finditer(s):
            ja = re.sub(r'[\s・]', '', m[1])
            en = re.sub(r'\s+', ' ', m[2]).strip().lower()
            if len(ja) >= 2 and len(en.split()) >= 2 and (ja, en) not in out:
                out.append((ja, en))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    show = '--show' in sys.argv
    extra = [a for a in args if a.startswith('http')]   # 住所を渡すと、その表だけ読む（同じ形の IF-PROJECT・ADCC JAPAN の表など。作業10 2026-12-25）
    args = [a for a in args if not a.startswith('http')]
    lim = int(args[0]) if args else 10 ** 6
    done = set()
    if os.path.exists(LOG):
        done = {r['url'] for r in csv.DictReader(open(LOG, encoding='utf-8'), delimiter='\t')}
    have = set()
    if os.path.exists(OUT):
        have = {(r['name_ja'], r['reading']) for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')}
    todo = []
    for r in csv.DictReader(open(DONE, encoding='utf-8'), delimiter='\t'):
        f = r['file']
        if not re.match(r'20(1[6-9]|2[01])/', f) or not re.search(r'\.pdf$|entry_list2\.htm$', f):
            continue
        u = 'https://www.jbjjf.com/entrylist/' + f
        if u not in done and u not in todo:
            todo.append(u)
    if extra:
        todo = [u for u in extra if u not in done]
    print('残りの表', len(todo), flush=True)
    newlog, newrows = [], []
    for u in todo[:lim]:
        try:
            raw = get(u)
            ls = lines_of(u, raw)
        except Exception as e:
            print('読めない', u, e, flush=True)
            time.sleep(5)
            continue
        ps = pairs(ls)
        if show:
            print('=====', u, len(ls), '行', len(ps), '組')
            for ln in ls[:60]:
                print('  |', ln)
            for p in ps[:30]:
                print('  >', p)
        add = [p for p in ps if p not in have]
        have.update(add)
        newrows += [{'name_ja': a, 'reading': b, 'source_url': u} for a, b in add]
        newlog.append({'url': u, 'lines': len(ls), 'pairs': len(ps), 'new': len(add)})
        print(u, len(ls), '行', len(ps), '組', '新しい', len(add), flush=True)
        time.sleep(4)
    if show:
        return
    if newrows:
        new = not os.path.exists(OUT)
        with open(OUT, 'a', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['name_ja', 'reading', 'source_url'], delimiter='\t', lineterminator='\n')
            if new:
                w.writeheader()
            w.writerows(newrows)
    if newlog:
        new = not os.path.exists(LOG)
        with open(LOG, 'a', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['url', 'lines', 'pairs', 'new'], delimiter='\t', lineterminator='\n')
            if new:
                w.writeheader()
            w.writerows(newlog)
    print('足した組', len(newrows), '読んだ表', len(newlog))


if __name__ == '__main__':
    main()
