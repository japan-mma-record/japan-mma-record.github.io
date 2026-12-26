"""AgentMMA（海外の MMA の選手データのサイト）の選手ページから、選手本人の SNS（X・Instagram）を集める（作業9 2026-12-26）。

選手ページ（agentmma.com/fighters/<番号>-<名前>）のページの中のデータ（schema.org の Person）の "sameAs" に、
本人の X・Instagram と、海外の記録サイトの選手ページの URL（/fighter/<名前>-<番号>）が並んでいる。
このサイトの選手ページとは、その海外の記録サイトの選手番号と data/sherdog/fighter_map.tsv で結ぶ
（名前の書き方の違いに左右されない。1つの番号に選手ページが2つ以上結ばれているときは載せない）。
- サイトの全部の選手を読むと多すぎるので、選手の一覧（サイトマップ）のうち、住所の名前の部分が
  fighter_map.tsv に結ばれた海外の記録サイトの選手の名前と同じものだけを読む（ほかの選手は読まない）。
- AgentMMA 自身のアカウント（agentmma）は外す。2人以上の選手に出るアカウントは載せない。
- 2026-12-26 の時点で、サイトは 1回に 2〜3ページ読むと 429（取りすぎ）を返す。断られたらその回はやめ、読み直さない（次の回に続きから）。
使い方: python3 fetchers/sns_agentmma.py  → data/sns/agentmma.tsv（fighter_id, sd_id, x, instagram, page_url）
前の回に読んだページは data/sns/agentmma_done.tsv に残し、読み直さない（--fresh で全部読み直す）。
GitHub Actions（.github/workflows/sns.yml の only に agm）で動かす。build.py は OKTAGON・PFL・KSW と同じように使う（無い方だけ足す）。
"""
import collections, csv, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'sns')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
BUDGET = float(os.environ.get('BUDGET_MIN', '50')) * 60
DELAY = float(os.environ.get('AGM_DELAY', '4'))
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


def slug(s):
    """名前 → 比べるための形（アクセント・記号を除いた英小文字をハイフンでつなぐ）"""
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return '-'.join(re.findall(r'[a-z0-9]+', s))


def parse(t):
    """選手ページの HTML → (名前, 海外の記録サイトの番号, X, Instagram)（fetchers/test_all.py で確かめる）"""
    t = (t or '').replace('\\"', '"').replace('\\/', '/')
    name = sd = x = ig = ''
    for m in re.finditer(r'"sameAs":\[([^\]]*)\]', t):
        urls = re.findall(r'"(https?://[^"]+)"', m.group(1))
        if not any('/fighter/' in u for u in urls):
            continue   # サイト自身（Organization）の sameAs は飛ばす
        for u in urls:
            if '/fighter/' in u and not sd and 'sherdog' in u:
                sd = num(u)
            a = re.match(r'https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:\?.*)?$', u)
            if a and not ig and a.group(1).lower() not in ('agentmma', 'p', 'reel', 'reels', 'explore', 'stories'):
                ig = a.group(1)
            b = re.match(r'https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:\?.*)?$', u)
            if b and not x and b.group(1).lower() not in ('agentmma', 'intent', 'share', 'home'):
                x = b.group(1)
        ns = re.findall(r'"@type":"Person","name":"([^"]{1,80})"', t[max(0, m.start() - 1500):m.start()])
        if ns:
            name = html.unescape(ns[-1])
        break
    if not name:
        n = re.search(r'<title>([^<|]+?) Record:', t)
        name = html.unescape(n.group(1)).strip() if n else ''
    return name, sd, x, ig


def main():
    fresh = '--fresh' in sys.argv
    done_p = os.path.join(D, 'agentmma_done.tsv')
    done = {}
    if os.path.exists(done_p) and not fresh:
        done = {r['url']: r for r in csv.DictReader(open(done_p, encoding='utf-8'), delimiter='\t')}
    # 結ばれた海外の記録サイトの選手の名前（住所の名前の部分）
    fmap = collections.defaultdict(set)
    want = set()
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sherdog', 'fighter_map.tsv'), encoding='utf-8'), delimiter='\t'):
        k = num(r.get('url'))
        if k and r.get('fighter_id'):
            fmap[k].add(r['fighter_id'])
            m = re.match(r'/fighter/(.+)-\d+$', r.get('url') or '')
            if m:
                want.add(slug(m.group(1)))
    # 先に読む一覧（data/sns/agentmma_want.txt）にまだ読んでいない住所があれば、サイトマップ（30MB。読むと断られやすい）は読まない
    pp = os.path.join(D, 'agentmma_want.txt')
    first = [l.strip() for l in open(pp, encoding='utf-8') if l.strip().startswith('http')] if os.path.exists(pp) else []
    first = [u for u in dict.fromkeys(first) if u not in done]
    sm = '' if first else get('https://agentmma.com/fighters/sitemap.xml')
    if not isinstance(sm, str):
        sys.exit('!!! サイトマップが読めない')
    locs = [html.unescape(u) for u in re.findall(r'<loc>([^<]+)</loc>', sm)]
    if sm:
        time.sleep(30)   # サイトマップ（30MB）のすぐあとは断られやすい
    subs = [u for u in locs if u.endswith('.xml') or 'sitemap' in u.split('/')[-1] or '/sitemap/' in u]
    pages = [u for u in locs if re.search(r'agentmma\.com/fighters/\d+-', u)]
    for s in subs:   # サイトマップが分かれているとき
        if time.time() - T0 > BUDGET:
            break
        t = get(s)
        time.sleep(1)
        if isinstance(t, str):
            pages += [html.unescape(u) for u in re.findall(r'<loc>([^<]+)</loc>', t) if re.search(r'agentmma\.com/fighters/\d+-', u)]
    pages = list(dict.fromkeys(pages))
    cand = [u for u in pages if slug(re.sub(r'^.*/fighters/\d+-', '', u)) in want]
    # 先に読むもの（このサイトで SNS の無い選手の分。data/sns/agentmma_want.txt に1行1つの住所。作業9 が作る）
    cand = list(dict.fromkeys(first + cand))
    print('選手ページ', len(pages), 'うち名前が合うもの', len(cand), '前に読んだもの', len(done), flush=True)
    n = 0
    for u in cand:
        if time.time() - T0 > BUDGET:
            print('時間切れ（続きは次の回）', flush=True)
            break
        if u in done:
            continue
        t = get(u)
        n += 1
        time.sleep(DELAY)
        if t == 429:   # 断られたらその回はやめる（2026-12-26 の試しでは、1回に 2〜3ページで 429 になり、2分おきに10分待っても解けなかった）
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
    hc = collections.Counter(h.lower() for r in done.values() for h in {r['x'], r['instagram']} if h)
    rows = []
    for u, r in sorted(done.items()):
        fs = fmap.get(r['sd_id']) or set()
        if len(fs) != 1 or not (r['x'] or r['instagram']):
            continue
        x = r['x'] if r['x'] and hc[r['x'].lower()] == 1 else ''
        ig = r['instagram'] if r['instagram'] and hc[r['instagram'].lower()] == 1 else ''
        if x or ig:
            rows.append([next(iter(fs)), r['sd_id'], x, ig, u])
    with open(os.path.join(D, 'agentmma.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'sd_id', 'x', 'instagram', 'page_url'])
        w.writerows(rows)
    print('読んだページ', n, '選手', len(done), 'SNS あり', sum(1 for r in done.values() if r['x'] or r['instagram']), 'このサイトの選手に結んだ', len(rows))


if __name__ == '__main__':
    main()
