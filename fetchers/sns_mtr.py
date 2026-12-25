"""ONE の選手（ムエタイ・キックが多い）の本人の SNS を、ムエタイの記録サイト muaythairecords.com の選手ページから集める（作業9 2026-12-25）。

ONE 公式の選手ページ（日本語版）には本人の SNS がほとんど無い（2,392人のうち約120人）が、muaythairecords の選手ページには
本人の Instagram（ページの ld+json の Person の sameAs）が載っていることが多い。
- ONE 公式の選手ページの住所の最後（例：charlie-guest）と、muaythairecords の選手ページの住所の最後が同じものだけを見る。
- muaythairecords の選手ページに ONE の大会（/events/one-…）の試合が1つ以上あるときだけ使う（同じ名前の別人を避けるため）。
- 日本語の名前は ONE 公式の日本語版の選手ページの題名（data/sns/one_names.tsv に控える。次の回は読み直さない）。
書く所：data/sns/official_mtr.tsv（団体公式と同じ形。promotion=one）。build.py は、その名前の選手がこのサイトに1人だけで、ONE の試合があるときに付ける。
読んだ muaythairecords のページは data/sns/mtr_done.tsv に控え、次の回は読み直さない（--fresh で全部読み直す）。
使い方: python3 fetchers/sns_mtr.py  （GitHub Actions の sns.yml の only に mtr）
"""
import csv, html, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'sns')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
BUDGET = 150 * 60
T0 = time.time()


def get(u):
    for i in range(3):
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


def parse_mtr(t):
    """muaythairecords の選手ページ → (英字の名前, X, Instagram, ONE の大会の数)（fetchers/test_all.py で確かめる）"""
    name, xs, igs = '', set(), set()
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', t or '', re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(d, dict) and d.get('@type') == 'Person':
            name = name or (d.get('name') or '').strip()
            for s in d.get('sameAs') or []:
                a = re.match(r'https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?$', s)
                b = re.match(r'https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?$', s)
                if a and a.group(1).lower() not in ('p', 'reel', 'explore', 'muaythairecords'):
                    igs.add(a.group(1))
                if b and b.group(1).lower() not in ('intent', 'share', 'home', 'muaythairecords'):
                    xs.add(b.group(1))
    one = len(set(re.findall(r'href="https://muaythairecords\.com/events/(one-[a-z0-9-]+)"', t or '')))
    return name, (next(iter(xs)) if len(xs) == 1 else ''), (next(iter(igs)) if len(igs) == 1 else ''), one


def late():
    return time.time() - T0 > BUDGET


def rtsv(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def wtsv(p, head, rows):
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def main():
    fresh = '--fresh' in sys.argv
    names = {r['url']: r['name_ja'] for r in rtsv(os.path.join(D, 'one_names.tsv'))}
    done = {} if fresh else {r['slug']: r for r in rtsv(os.path.join(D, 'mtr_done.tsv'))}
    have = {r['page_url'] for r in rtsv(os.path.join(D, 'official_one.tsv')) if r.get('x') or r.get('instagram')}
    urls = []
    for p in range(1, 200):
        t = get('https://www.onefc.com/jp/athletes/' + (f'page/{p}/' if p > 1 else ''))
        if not isinstance(t, str):
            break
        new = [u for u in dict.fromkeys(re.findall(r'href="(https://www\.onefc\.com/jp/athletes/[a-z0-9-]+/)"', t)) if u not in urls]
        if not new:
            break
        urls += new
        time.sleep(0.4)
    print('ONE の選手', len(urls), flush=True)
    for u in urls:
        if late() or u in names:
            continue
        t = get(u)
        time.sleep(0.4)
        if not isinstance(t, str):
            continue
        m = re.search(r'<title>([^<]*)', t)
        nm = re.sub(r'\s*-\s*ONE Championship.*$', '', re.sub(r'\s+', ' ', html.unescape(m.group(1))).strip()) if m else ''
        nm = re.sub(r'\s+', ' ', re.sub(r'[“"].*?[”"]', ' ', nm)).strip()   # あだ名を外すときは空白を残す（「Akito“…”Nakashima」が AkitoNakashima にならないように。作業9 2026-12-25）
        if nm:
            names[u] = nm
    wtsv(os.path.join(D, 'one_names.tsv'), ['url', 'name_ja'], sorted(names.items()))
    print('日本語の名前', len(names), flush=True)
    n = 0
    for u in urls:
        if late():
            print('時間切れ', flush=True)
            break
        slug = u.rstrip('/').rsplit('/', 1)[-1]
        if slug in done or u in have or u not in names:
            continue
        t = get('https://muaythairecords.com/fighters/' + slug)
        n += 1
        time.sleep(2)
        if t == 429:
            print('429 なのでやめる', flush=True)
            break
        nm, x, ig, one = parse_mtr(t) if isinstance(t, str) else ('', '', '', 0)
        done[slug] = {'slug': slug, 'name_en': nm, 'x': x, 'instagram': ig, 'one': str(one), 'onefc': u}
        if n % 200 == 0:
            print('読んだページ', n, flush=True)
    wtsv(os.path.join(D, 'mtr_done.tsv'), ['slug', 'name_en', 'x', 'instagram', 'one', 'onefc'],
         [[r['slug'], r['name_en'], r['x'], r['instagram'], r['one'], r['onefc']] for r in sorted(done.values(), key=lambda r: r['slug'])])
    rows = []
    for r in sorted(done.values(), key=lambda r: r['slug']):
        if (r['x'] or r['instagram']) and int(r['one'] or 0) >= 1 and names.get(r['onefc']):
            rows.append(['one', 'https://muaythairecords.com/fighters/' + r['slug'], names[r['onefc']], r['x'], r['instagram']])
    wtsv(os.path.join(D, 'official_mtr.tsv'), ['promotion', 'page_url', 'name_ja', 'x', 'instagram'], rows)
    print('読んだページ', n, 'SNS のある選手', len(rows))


if __name__ == '__main__':
    main()
