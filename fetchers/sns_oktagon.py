"""OKTAGON MMA（チェコ・スロバキア・ドイツ・イギリスの団体）の公式の選手ページから、選手本人の SNS（Instagram・X）を集める（作業9 2026-12-25）。

公式の選手ページ（oktagonmma.com/en/fighters/…）のページの中のデータに、選手ごとの "links":{"sherdog":…,"tapology":…,"instagram":…} がある
（団体自身のアカウントはページの下の方の別の場所にあり、ここには入らない）。
選手の一覧はサイトマップ（sitemap-fighters.xml）から取る。
このサイトの選手ページとは、海外の記録サイトの選手番号（links の sherdog の URL の最後の数字）と
data/sherdog/fighter_map.tsv で結ぶ（名前の書き方の違いに左右されない。1つの番号に選手ページが2つ以上結ばれているときは載せない。
結ばれていない番号〔あちらにしかない大会だけの選手〕は fighter_id を空にして書き、build.py がその大会での名前から選手番号を出す）。
使い方: python3 fetchers/sns_oktagon.py  → data/sns/oktagon.tsv（fighter_id, sd_id, x, instagram, page_url）
前の回に読んだページは data/sns/oktagon_done.tsv に残し、読み直さない（--fresh で全部読み直す）。
GitHub Actions（.github/workflows/sns.yml の only に okt）で動かす。build.py は wikidata_sherdog.tsv と同じように使う（無い方だけ足す）。
"""
import collections, csv, html, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'sns')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
BUDGET = float(os.environ.get('BUDGET_MIN', '50')) * 60
T0 = time.time()


def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                return 429
            if e.code < 500:
                return None
        except Exception:
            pass
        time.sleep(5)
    return None


def num(u):
    m = re.search(r'/fighter/[^/?#]*?-(\d+)/?(?:[?#].*)?$', u or '')
    return m.group(1) if m else ''


def parse(t):
    """選手ページの HTML → (名前, 海外の記録サイトの番号, X, Instagram)（fetchers/test_all.py で確かめる）"""
    t = t or ''
    name = ''
    m = re.search(r'"firstName":"([^"]*)","lastName":"([^"]*)"', t)
    if m:
        name = (json.loads('"%s"' % m.group(1)) + ' ' + json.loads('"%s"' % m.group(2))).strip()
    links = {}
    for m in re.finditer(r'"links":(\{[^{}]*\})', t):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(d, dict) and (d.get('sherdog') or d.get('instagram') or d.get('tapology')):
            links = d
            break
    ig = x = ''
    a = re.match(r'https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:\?.*)?$', links.get('instagram') or '')
    if a and not a.group(1).lower().startswith('oktagon') and a.group(1).lower() not in ('p', 'reel', 'reels', 'explore', 'stories'):
        ig = a.group(1)
    for k in ('twitter', 'x'):
        b = re.match(r'https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?.*)?$', links.get(k) or '')
        if b and not b.group(1).lower().startswith('oktagon') and b.group(1).lower() not in ('intent', 'share', 'home'):
            x = b.group(1)
    return name, num(links.get('sherdog') or ''), x, ig


def main():
    fresh = '--fresh' in sys.argv
    done_p = os.path.join(D, 'oktagon_done.tsv')
    done = {}
    if os.path.exists(done_p) and not fresh:
        done = {r['url']: r for r in csv.DictReader(open(done_p, encoding='utf-8'), delimiter='\t')}
    sm = get('https://oktagonmma.com/sitemap-fighters.xml')
    if not isinstance(sm, str):
        sys.exit('!!! サイトマップが読めない')
    urls = list(dict.fromkeys(html.unescape(u) for u in re.findall(r'<loc>([^<]+/fighters/[^<]+)</loc>', sm)))
    # 同じ選手の言語違いのページ（/cs/・/de/ など）は英語のページだけにする
    en = [u for u in urls if '/en/fighters/' in u]
    urls = en or urls
    print('選手ページ', len(urls), '前に読んだもの', len(done), flush=True)
    n = 0
    for u in urls:
        if time.time() - T0 > BUDGET:
            print('時間切れ（続きは次の回）', flush=True)
            break
        if u in done:
            continue
        t = get(u)
        n += 1
        time.sleep(1.5)
        if t == 429:
            print('429 なのでやめる', flush=True)
            break
        if not isinstance(t, str):
            continue
        name, sd, x, ig = parse(t)
        done[u] = {'url': u, 'name': name, 'sd_id': sd, 'x': x, 'instagram': ig}
        if n % 100 == 0:
            print('読んだページ', n, flush=True)
    with open(done_p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['url', 'name', 'sd_id', 'x', 'instagram'])
        for u in sorted(done):
            r = done[u]
            w.writerow([u, r['name'], r['sd_id'], r['x'], r['instagram']])
    fmap = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        k = num(r.get('url'))
        if k and r.get('fighter_id'):
            fmap[k].add(r['fighter_id'])
    hc = collections.Counter(h.lower() for r in done.values() for h in (r['x'], r['instagram']) if h)
    rows = []
    for u, r in sorted(done.items()):
        fs = fmap.get(r['sd_id']) or set()
        if len(fs) > 1 or not r['sd_id'] or not (r['x'] or r['instagram']):
            continue
        x = r['x'] if r['x'] and hc[r['x'].lower()] == 1 else ''
        ig = r['instagram'] if r['instagram'] and hc[r['instagram'].lower()] == 1 else ''
        if x or ig:
            rows.append([next(iter(fs)) if fs else '', r['sd_id'], x, ig, u])   # 選手番号が空なら build.py がその大会での名前から出す
    with open(os.path.join(D, 'oktagon.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram', 'page_url'])
        w.writerows(rows)
    print('読んだページ', n, '選手', len(done), 'SNS あり', sum(1 for r in done.values() if r['x'] or r['instagram']), 'このサイトの選手に結んだ', len(rows))


if __name__ == '__main__':
    main()
