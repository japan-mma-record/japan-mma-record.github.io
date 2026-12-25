"""KSW（ポーランドの団体）の公式の選手ページから、選手本人の SNS（Instagram・X）を集める（作業9 2026-12-25）。

公式の選手ページ（www.kswmma.com/en/fighter/…）の選手の写真の横の「social-media」の欄に本人のアカウントがある
（KSW 自身のアカウントはページの下の方の別の場所にあり、ここには入らない）。選手の一覧はサイトマップ（sitemap-fighters.xml）から取る。
名前（題名「Łukasz Jurkowski | KSW MMA」）が海外の記録サイトの選手（data/sherdog/fighters.tsv）の英字の名前とちょうど同じで1人だけのものを結び、
その選手番号を書く。このサイトの選手ページへは build.py が data/sherdog/fighter_map.tsv か、あちらにしかない大会での名前で結ぶ
（data/sns/oktagon.tsv と同じ形）。
1回 40分まで。読んだページは data/sns/ksw_done.tsv に残し、次の回は続きから読む。
使い方: python3 fetchers/sns_ksw.py  → data/sns/ksw.tsv（fighter_id, sd_id, x, instagram, page_url）
GitHub Actions（.github/workflows/sns.yml の only に ksw）で動かす。
"""
import collections, csv, html, os, re, sys, time, unicodedata, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'sns')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
BUDGET = float(os.environ.get('BUDGET_MIN', '40')) * 60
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


def key(s):
    s = unicodedata.normalize('NFKD', (s or '').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', s))


def parse(t):
    """選手ページの HTML → (名前, X, Instagram)（fetchers/test_all.py で確かめる）"""
    t = t or ''
    m = re.search(r'<title>([^<|]*)', t)
    name = html.unescape(m.group(1)).strip() if m else ''
    xs, igs = set(), set()
    for blk in re.findall(r'<div class="social-media">(.*?)</div>', t, re.S):
        for u in re.findall(r'href="([^"]+)"', blk):
            a = re.match(r'https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:\?.*)?$', u)
            c = re.match(r'https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?.*)?$', u)
            if a and not a.group(1).lower().startswith('ksw') and a.group(1).lower() not in ('p', 'reel', 'explore'):
                igs.add(a.group(1))
            if c and not c.group(1).lower().startswith('ksw') and c.group(1).lower() not in ('intent', 'share', 'home'):
                xs.add(c.group(1))
    return name, (next(iter(xs)) if len(xs) == 1 else ''), (next(iter(igs)) if len(igs) == 1 else '')


def main():
    done_p = os.path.join(D, 'ksw_done.tsv')
    done = {}
    if os.path.exists(done_p) and '--fresh' not in sys.argv:
        done = {r['url']: r for r in csv.DictReader(open(done_p, encoding='utf-8'), delimiter='\t')}
    sm = get('https://www.kswmma.com/sitemap-fighters.xml')
    if not isinstance(sm, str):
        sys.exit('!!! サイトマップが読めない')
    urls = list(dict.fromkeys(html.unescape(u) for u in re.findall(r'<loc>(https://www\.kswmma\.com/en/fighter/[^<]+)</loc>', sm)))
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
        time.sleep(1.2)
        if t == 429:
            print('429 なのでやめる', flush=True)
            break
        if not isinstance(t, str):
            continue
        name, x, ig = parse(t)
        done[u] = {'url': u, 'name': name, 'x': x, 'instagram': ig}
    with open(done_p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['url', 'name', 'x', 'instagram'])
        for u in sorted(done):
            r = done[u]
            w.writerow([u, r['name'], r['x'], r['instagram']])
    sd = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighters.tsv'), encoding='utf-8'), delimiter='\t'):
        m = re.search(r'-(\d+)$', r.get('url') or '')
        if m and key(r.get('name')):
            sd[key(r['name'])].add(m.group(1))
    fmap = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        m = re.search(r'-(\d+)$', r.get('url') or '')
        if m and r.get('fighter_id'):
            fmap[m.group(1)].add(r['fighter_id'])
    hc = collections.Counter(h.lower() for r in done.values() for h in (r['x'], r['instagram']) if h)
    nk = collections.Counter(key(r['name']) for r in done.values())
    rows = []
    for u, r in sorted(done.items()):
        k = key(r['name'])
        if not (r['x'] or r['instagram']) or nk[k] != 1 or len(k.split()) < 2 or len(sd.get(k) or ()) != 1:
            continue
        sid = next(iter(sd[k]))
        fs = fmap.get(sid) or set()
        if len(fs) > 1:
            continue
        x = r['x'] if r['x'] and hc[r['x'].lower()] == 1 else ''
        ig = r['instagram'] if r['instagram'] and hc[r['instagram'].lower()] == 1 else ''
        if x or ig:
            rows.append([next(iter(fs)) if fs else '', sid, x, ig, u])
    with open(os.path.join(D, 'ksw.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram', 'page_url'])
        w.writerows(rows)
    print('読んだページ', n, '選手', len(done), 'SNS あり', sum(1 for r in done.values() if r['x'] or r['instagram']), '海外の記録サイトの選手に結んだ', len(rows))


if __name__ == '__main__':
    main()
