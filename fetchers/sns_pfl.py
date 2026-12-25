"""PFL（Professional Fighters League。Bellator を含む）の公式の選手ページから、選手本人の SNS（Instagram・X）を集める（作業9 2026-12-25）。

公式の選手ページ（pflmma.com/wt-fighter/…）のページの中の ld+json の Person の項目に、名前・生年月日・本人のアカウント（sameAs）がある
（PFL 自身のアカウントは Organization の項目にあり、別）。選手の一覧はサイトマップ（pflmma.com/sitemap.xml）から取る（約5,500人）。
海外の記録サイトの選手（data/sherdog/fighters.tsv）と、英字の名前がちょうど同じで1人だけ（生年月日が両方にあれば同じとき）のものだけ結び、
その選手番号（URL の最後の数字）を書く。このサイトの選手ページへは build.py が data/sherdog/fighter_map.tsv か、あちらにしかない大会での名前で結ぶ
（data/sns/oktagon.tsv と同じ形）。
1回 50分まで。読んだページは data/sns/pfl_done.tsv に残し、次の回は続きから読む（海外の記録サイトにいる名前の選手のページを先に読む）。
使い方: python3 fetchers/sns_pfl.py  → data/sns/pfl.tsv（fighter_id, sd_id, x, instagram, page_url）
GitHub Actions（.github/workflows/sns.yml の only に pfl）で動かす。
"""
import collections, csv, datetime, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.request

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


def key(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', s))


def parse(t):
    """選手ページの HTML → (名前, 生年月日 YYYY-MM-DD, X, Instagram)（fetchers/test_all.py で確かめる）"""
    t = t or ''
    m0 = re.search(r'"@type":\s*(?:\[\s*)?"Person"', t)
    if not m0:
        return '', '', '', ''
    i = m0.start()
    seg = t[i:i + 3000]
    seg = seg[:seg.find('"memberOf"')] if '"memberOf"' in seg else seg
    m = re.search(r'"name":\s*"((?:[^"\\]|\\.)*)"', seg)
    name = json.loads('"%s"' % m.group(1)).strip() if m else ''
    b = re.search(r'"birthDate":\s*"(\d{4}-\d\d-\d\d)', seg)
    sa = re.search(r'"sameAs":\s*\[([^\]]*)\]', seg)
    xs, igs = set(), set()
    for u in re.findall(r'"([^"]+)"', sa.group(1) if sa else ''):
        a = re.match(r'https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:\?.*)?$', u)
        c = re.match(r'https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?.*)?$', u)
        if a and a.group(1).lower() not in ('pflmma', 'p', 'reel', 'explore', 'bellatormma'):
            igs.add(a.group(1))
        if c and c.group(1).lower() not in ('pflmma', 'intent', 'share', 'home', 'bellatormma'):
            xs.add(c.group(1))
    return name, (b.group(1) if b else ''), (next(iter(xs)) if len(xs) == 1 else ''), (next(iter(igs)) if len(igs) == 1 else '')


def main():
    done_p = os.path.join(D, 'pfl_done.tsv')
    done = {}
    if os.path.exists(done_p) and '--fresh' not in sys.argv:
        done = {r['url']: r for r in csv.DictReader(open(done_p, encoding='utf-8'), delimiter='\t')}
    sd = collections.defaultdict(list)   # 英字の名前 → [(番号, 生年月日)]
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighters.tsv'), encoding='utf-8'), delimiter='\t'):
        m = re.search(r'-(\d+)$', r.get('url') or '')
        if m and key(r.get('name')):
            sd[key(r['name'])].append((m.group(1), (r.get('birth') or '')[:10]))
    sm = get('https://pflmma.com/sitemap.xml')
    if not isinstance(sm, str):
        sys.exit('!!! サイトマップが読めない')
    urls = list(dict.fromkeys(html.unescape(u) for u in re.findall(r'<loc>(https://pflmma\.com/wt-fighter/[^<]+)</loc>', sm)))
    # 海外の記録サイトにいる名前（住所の名前の部分で比べる）の選手を先に読む
    urls.sort(key=lambda u: 0 if key(u.rsplit('/', 1)[-1].replace('-', ' ')) in sd else 1)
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
        name, birth, x, ig = parse(t)
        done[u] = {'url': u, 'name': name, 'birth': birth, 'x': x, 'instagram': ig}
        if n % 200 == 0:
            print('読んだページ', n, flush=True)
    with open(done_p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['url', 'name', 'birth', 'x', 'instagram'])
        for u in sorted(done):
            r = done[u]
            w.writerow([u, r['name'], r['birth'], r['x'], r['instagram']])
    fmap = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        m = re.search(r'-(\d+)$', r.get('url') or '')
        if m and r.get('fighter_id'):
            fmap[m.group(1)].add(r['fighter_id'])
    hc = collections.Counter(h.lower() for r in done.values() for h in (r['x'], r['instagram']) if h)
    nk = collections.Counter(key(r['name']) for r in done.values())
    rows = []
    for u, r in sorted(done.items()):
        if not (r['x'] or r['instagram']) or nk[key(r['name'])] != 1:
            continue
        c = sd.get(key(r['name'])) or []
        if r['birth']:   # 公式の生年月日は1日ずれていることがある（時差）
            c2 = [x for x in c if x[1] and abs((datetime.date.fromisoformat(x[1]) - datetime.date.fromisoformat(r['birth'])).days) <= 1]
            c = c2 if c2 else [x for x in c if not x[1]]
        if len(c) != 1:
            continue
        sid = c[0][0]
        fs = fmap.get(sid) or set()
        if len(fs) > 1:
            continue
        x = r['x'] if r['x'] and hc[r['x'].lower()] == 1 else ''
        ig = r['instagram'] if r['instagram'] and hc[r['instagram'].lower()] == 1 else ''
        if x or ig:
            rows.append([next(iter(fs)) if fs else '', sid, x, ig, u])
    with open(os.path.join(D, 'pfl.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram', 'page_url'])
        w.writerows(rows)
    print('読んだページ', n, '選手', len(done), 'SNS あり', sum(1 for r in done.values() if r['x'] or r['instagram']), '海外の記録サイトの選手に結んだ', len(rows))


if __name__ == '__main__':
    main()
