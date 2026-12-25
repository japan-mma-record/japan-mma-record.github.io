"""海外の選手の本人の SNS（Instagram・X）を、総合格闘技の記録サイト gidstats.com の選手ページから集める（作業9 2026-12-25）。

gidstats の選手ページには、本人の Instagram などのリンク（ページの ld+json の sameAs）と、全試合（日付・相手の選手ページ）が載っている。
data/sns/manual.tsv で出典として確かめた gidstats の選手ページを出発点に、試合の相手の選手ページをたどって集める。
選手ページとこのサイトの選手の結び付けは build.py がする（確かめた選手から、同じ日の試合の相手をたどり、2人以上の確かめた選手から同じ相手に行き着いたときだけ）。
使い方: python3 fetchers/sns_gidstats.py [ページ数の上限]  → data/sns/gidstats.tsv（url, name, x, instagram, fights〔日付:相手の url を ; でつなぐ〕）
GitHub Actions（.github/workflows/sns.yml の only に gid）で毎月動かす。前の回に読んだページは読み直さない（新しい試合は数か月ごとに --fresh で）。
"""
import csv, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'data', 'sns', 'gidstats.tsv')
MISS = os.path.join(HERE, 'data', 'sns', 'gidstats_miss.txt')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
BASE = 'https://gidstats.com'
BUDGET = float(os.environ.get('GID_BUDGET_MIN') or 55) * 60   # 手で動かす --guess は sns.yml で長くする
# 出場選手を先に読む団体（gidstats の大会一覧の promotion の値 → 大会のページの住所の頭）
PROMOS = {'RIZIN': r'(?:super_)?rizin', 'UFC': r'ufc', 'Bellator': r'bellator', 'Brave CF': r'brave', 'Cage Warriors FC': r'cage_warriors', 'UAE Warriors': r'uae_warriors', 'ARES FC': r'ares',
          '/events/lfa/': r'lfa', '/events/pfl/': r'pfl', '/events/oktagon/': r'oktagon', '/events/ksw/': r'ksw',
          # このサイトでこの半年に試合があるのに SNS の付いていない海外の選手が多い団体（作業9 2026-12-25 8回目。一覧が無ければ 0 件で先へ進む）
          'ACA': r'aca', '/events/aca/': r'aca', 'ONE Championship': r'one', '/events/one/': r'one', 'Black Combat': r'black_combat', '/events/black-combat/': r'black'}


def norm_url(u):
    u = u.split('#')[0].split('?')[0]
    u = re.sub(r'^https?://(www\.)?gidstats\.com(/[a-z]{2})?/fighters/', BASE + '/fighters/', u)
    return u if re.fullmatch(re.escape(BASE) + r'/fighters/[^/]+\.html', u) else ''


def parse(t):
    """選手ページの HTML → (名前, X, Instagram, [(日付 YYYY-MM-DD, 相手の url)])（fetchers/test_all.py で確かめる）"""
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
                if a and a.group(1).lower() not in ('p', 'reel', 'explore', 'gidstats'):
                    igs.add(a.group(1))
                if b and b.group(1).lower() not in ('intent', 'share', 'gidstats', 'home'):
                    xs.add(b.group(1))
    fights = []
    i = (t or '').find('class="history-list"')
    for li in re.split(r'<li class="history-list__item', (t or '')[i:] if i >= 0 else '')[1:]:
        if 'history-list__item--upcoming' in li[:80] or li.startswith(' history-list__item--upcoming'):
            continue
        m = re.search(r'class="pair">.*?<a href="([^"]+)"', li, re.S)
        d = re.search(r'class="date">\s*(\d\d)\.(\d\d)\.(\d{4})', li)
        if m and d:
            u = norm_url(html.unescape(m.group(1)) if m.group(1).startswith('http') else BASE + html.unescape(m.group(1)))
            if u:
                fights.append((f'{d.group(3)}-{d.group(2)}-{d.group(1)}', u))
    x = next(iter(xs)) if len(xs) == 1 else ''
    ig = next(iter(igs)) if len(igs) == 1 else ''
    return name, x, ig, fights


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


def main():
    t_start = time.time()   # 大会の一覧を読む時間も含めて BUDGET に収める（Actions の 65 分で切れて何も書かれなかったため。作業9 2026-12-25）
    limit = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2500
    old = {}
    if os.path.exists(OUT) and '--fresh' not in sys.argv:
        old = {r['url']: r for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')}
    seeds = []
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'sns', 'manual.tsv'), encoding='utf-8'), delimiter='\t'):
        u = norm_url(r.get('source_url') or '')
        if u:
            seeds.append(u)
    # --guess：このサイトで SNS の無い海外の選手の英字の名前から作った住所（data/sns/gidstats_guess.txt。作業9 が作る）だけを読む。
    # 名前が違う人のページに当たっても、build.py は英字の名前が同じで試合の日が2つ以上合うときしか結ばない（作業9 2026-12-25 9回目）
    guess = '--guess' in sys.argv
    if guess:
        gp = os.path.join(HERE, 'data', 'sns', 'gidstats_guess.txt')
        seeds = [norm_url(l.strip()) for l in open(gp, encoding='utf-8') if norm_url(l.strip())] if os.path.exists(gp) else []
        # 前の回に無かった（404 の）住所は data/sns/gidstats_miss.txt に控え、読み直さない（作業9 2026-12-25 10回目。--guess を何回かに分けて続きから読むため）
        misses = set(l.strip() for l in open(MISS, encoding='utf-8')) if os.path.exists(MISS) else set()
        seeds = [u for u in seeds if u not in misses]
        limit = max(limit, len(seeds))
    # 日本の選手が多い団体の大会の出場選手を先に読む（作業9 2026-12-25。RIZIN・UFC など。大会の一覧 → 大会のページ → 選手ページ）
    ev_seeds = []
    for promo in ([] if guess else PROMOS):
        t = get(BASE + (promo if promo.startswith('/') else '/events/?promotion=' + urllib.parse.quote(promo)))
        time.sleep(1.5)
        if not isinstance(t, str):
            continue
        evs = list(dict.fromkeys(m for m in re.findall(r'href="(/events/[a-z0-9_]+-\d[\d-]*/)"', t) if re.match(r'/events/' + PROMOS[promo], m)))
        for e in evs[:30]:
            t2 = get(BASE + e)
            time.sleep(1.5)
            if not isinstance(t2, str):
                continue
            for m in re.findall(r'href="((?:https://gidstats\.com)?/fighters/[^"]+\.html)"', t2):
                u = norm_url(m if m.startswith('http') else BASE + m)
                if u:
                    ev_seeds.append(u)
        print(promo, '大会', len(evs), '選手（重なりを含む）', len(ev_seeds), flush=True)
    queue = list(dict.fromkeys(ev_seeds + seeds + ([] if guess else [u for r in old.values() for u in re.findall(r':(\S+?)(?:;|$)', r.get('fights') or '')])))
    rows = dict(old)
    t0, n = t_start, 0
    seen = set()
    while queue and n < limit and time.time() - t0 < BUDGET:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u)
        if u in rows:
            continue
        t = get(u)
        n += 1
        time.sleep(1.5)
        if t == 429:
            print('429 なのでやめる', flush=True)
            break
        if not t:
            if guess and t is None:
                misses.add(u)
            continue
        name, x, ig, fights = parse(t)
        rows[u] = {'url': u, 'name': name, 'x': x, 'instagram': ig, 'fights': ';'.join(f'{d}:{o}' for d, o in fights)}
        if not guess:
            queue += [o for _d, o in fights if o not in rows and o not in seen]
        if n % 200 == 0:
            print('読んだページ', n, '集めた選手', len(rows), flush=True)
    if len(rows) < 50:
        sys.exit('!!! 集まった選手ページが少なすぎるので書き込まない')
    if guess:
        with open(MISS, 'w', encoding='utf-8') as f:
            f.write(''.join(u + '\n' for u in sorted(misses)))
        print('無かった住所（控え）', len(misses), flush=True)
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['url', 'name', 'x', 'instagram', 'fights'])
        for u in sorted(rows):
            r = rows[u]
            w.writerow([u, r['name'], r['x'], r['instagram'], r['fights']])
    print('読んだページ', n, '選手', len(rows), 'SNS のある選手', sum(1 for r in rows.values() if r['x'] or r['instagram']))


if __name__ == '__main__':
    main()
