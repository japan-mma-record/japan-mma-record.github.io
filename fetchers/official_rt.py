"""MMA の団体の公式の結果ページ（毎日の取り込みと同じ読み方）で、サイトの試合の R・時間の空きを埋める行を作る（作業5 2026-12-23）。
data/core に手で入れた昔の大会は、毎日の取り込み（fetchers/deep.py・shooto.py など）が読まないので、公式のページに R・時間が
書いてあっても空のままのことがある。取り込みの parse でページを読み、同じ大会・同じ2人の試合の空の R・時間だけを埋める。

使い方（python3 build.py のあと。ページは textdump.yml〔links=html〕で取って、ログの BEGIN〜END を base64 -d | tar xz したフォルダ）:
  python3 fetchers/official_rt.py <フォルダ>…        → data/fixes_official.tsv に足す（同じ試合・同じ欄の行はもう足さない）
  python3 fetchers/official_rt.py urls               → 空きのある MMA の大会の公式の結果ページの URL を出す（textdump に渡す）
決まり（推測しない）：
- 読むのは、その大会の出典に挙げてある公式の結果ページだけ。ページの試合と、サイトの試合の2人の名前（空白・中黒を除き NFKC）が両方合うものだけ。
- 勝者が食い違う（左右を入れ替えても合わない）試合、サイトに R があってページの R と違う試合は入れない。
- 判定で時間が無いときは common.dec_fill（ページの見出しのルールの「5分2R」などが1つだけ・延長なしのとき）。
- 中止・不戦・ノーコンテストの試合は入れない。
- 取り込みの parse で読めない形のページ（RIZIN甲子園のトライアウトの表など）は、ページ全体に試合時間の書き方が「試合時間：5分1R…」のように
  1種類だけで「延長」の字が無く、2人の名前が両方ページにあり、サイトの試合が判定のときだけ、本戦の最終ラウンドと終了時間を入れる（rule_only）。
"""
import os, sys, re, csv, json, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import text_lines, dec_fill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'fixes_official.tsv')
COLS = ['event_id', 'match_no', 'field', 'value', 'source']

# 公式の結果ページの住所 → (取り込みのモジュール, parse に文字の行を渡すか)
SITES = [('deep2001.com', 'deep', True), ('shooto-mma.com/result', 'shooto', False), ('grachan.jp', 'grachan', True),
         ('jp.rizinff.com', 'rizin', False), ('fighting-nexus.net/event.php', 'nexus', True), ('pancrase.co.jp/data/result', 'pancrase', True)]


def site_of(url):
    return next(((m, t) for d, m, t in SITES if d in url), None)


def fname(u):
    return re.sub(r'[^A-Za-z0-9]+', '_', u)[-120:]


def nm(s):
    s = unicodedata.normalize('NFKC', s or '')
    return re.sub(r'[\s・･.\-‐－=＝"“”]', '', s).lower()


def blanks():
    B = json.load(open(os.path.join(ROOT, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    E = {e[0]: e for e in json.load(open(os.path.join(ROOT, '_site', 'data', 'events.json'), encoding='utf-8'))}
    out = {}
    for eid, bs in B.items():
        e = E.get(eid)
        if not e:
            continue
        urls = [u for u in e[5] if site_of(u)]
        if not urls:
            continue
        for x in bs:
            if 'MMA' not in (x[11] or 'MMA'):
                continue
            if x[7] and x[8]:
                continue
            if re.search(r'中止|不戦|ノーコンテスト|無効|勝敗なし', x[6] or ''):
                continue
            out.setdefault(eid, (urls, []))[1].append(x)
    return out


def read_page(folder, url):
    for ext in ('.html', '.txt'):
        p = os.path.join(folder, fname(url) + ext)
        if os.path.exists(p):
            return open(p, encoding='utf-8', errors='replace').read()
    return None


def parse_page(url, page):
    import importlib
    mod, lines = site_of(url)
    m = importlib.import_module(mod)
    kw = {'mma_only_event': True} if mod == 'nexus' else {}   # サイトにもう MMA の試合として入っているので、ページのルールの見分けは要らない
    res = m.parse(text_lines(page) if lines else page, url, **kw)
    return (res[1] if isinstance(res, tuple) else res) or []


def rule_only(page):
    """ページ全体の試合時間が1種類だけで延長が無いとき (R数, 秒)"""
    t = unicodedata.normalize('NFKC', '\n'.join(text_lines(page)))
    if re.search(r'延長|エキストラ|EX\s*R', t):
        return None
    rs = set(re.findall(r'(\d+)分\s*[×x]?\s*(\d)\s*(?:R|ラウンド)', t))
    if len(rs) != 1:
        return None
    mi, n = rs.pop()
    return n, int(mi) * 60


def winner_ok(x, b, swap):
    w, pw = str(x[5]), str(b.get('winner') or '')
    if not pw or not w:
        return True
    if swap and pw in ('1', '2'):
        pw = '2' if pw == '1' else '1'
    return w == pw


def run(folders):
    have = {(r['event_id'], r['match_no'], r['field']) for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')} if os.path.exists(OUT) else set()
    rows = []
    for eid, (urls, bs) in blanks().items():
        for url in urls:
            page = next((p for p in (read_page(f, url) for f in folders) if p), None)
            if not page:
                continue
            try:
                pb = parse_page(url, page)
            except Exception as e:
                print('読めない', url, e, file=sys.stderr)
                continue
            for x in bs:
                a, c = nm(x[2]), nm(x[4])
                hit = [(b, False) for b in pb if nm(b.get('fighter1')) == a and nm(b.get('fighter2')) == c] + \
                      [(b, True) for b in pb if nm(b.get('fighter1')) == c and nm(b.get('fighter2')) == a]
                if len(hit) != 1:
                    ro = rule_only(page) if not pb or not hit else None
                    t0 = nm('\n'.join(text_lines(page)))
                    if ro and '判定' in (x[6] or '') and '延長' not in (x[6] or '') and a in t0 and c in t0 and (not x[7] or str(x[7]) == ro[0]):
                        key = 'name:' + x[2] + ' ' + x[4]
                        for fld, v, cur in (('round', ro[0], x[7]), ('time', f'{ro[1] // 60}:{ro[1] % 60:02d}', x[8])):
                            if not cur and (eid, key, fld) not in have:
                                rows.append({'event_id': eid, 'match_no': key, 'field': fld, 'value': v, 'source': url})
                                have.add((eid, key, fld))
                    continue
                b, swap = hit[0]
                if not winner_ok(x, b, swap):
                    continue
                b = dec_fill(dict(b, round=str(b.get('round') or ''), time=str(b.get('time') or '')))
                r, t = str(b.get('round') or ''), str(b.get('time') or '')
                if x[7] and r and str(x[7]) != r:
                    continue
                if x[8] and t and str(x[8]) != t:
                    continue
                key = 'name:' + x[2] + ' ' + x[4]
                for fld, v, cur in (('round', r, x[7]), ('time', t, x[8])):
                    if v and not cur and (eid, key, fld) not in have:
                        rows.append({'event_id': eid, 'match_no': key, 'field': fld, 'value': v, 'source': url})
                        have.add((eid, key, fld))
            break
    new = not os.path.exists(OUT)
    with open(OUT, 'a', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=COLS, delimiter='\t', lineterminator='\n')
        if new:
            w.writeheader()
        w.writerows(rows)
    print(f'足した行: {len(rows)}（試合 {len({(r["event_id"], r["match_no"]) for r in rows})}）')
    return rows


if __name__ == '__main__':
    if sys.argv[1:2] == ['urls']:
        print(' '.join(sorted({u for urls, _ in blanks().values() for u in urls})))
    else:
        run(sys.argv[1:])
