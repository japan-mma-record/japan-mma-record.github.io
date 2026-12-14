"""DATA MMA（data-mma.com）の選手ページから、選手本人の SNS（X・Instagram）を集める（GitHub Actions で毎週。Claude は使わない）。

- サイトマップから /fighter/… のページを全部たどり、ページの名前（「坂本 岳の戦績…」）と、本人のアカウントのリンクを読む。
- DATA MMA 自身のアカウント（data_mma_）と、2%より多いページに出るアカウントは外す。同じサービスで2つ以上あるページは載せない。
- 前回読んだページは data/sns/datamma_done.txt に残し、次の回は新しいページと、30日より前に読んだページだけを読む。
- 結果は data/sns/official_datamma.tsv（promotion=any, page_url, name_ja, x, instagram）。build.py は、
  名前がちょうど同じ選手がサイトに1人だけ（柔術だけの選手を除く）のときに付ける。
使い方: python3 fetchers/sns_datamma.py
"""
import concurrent.futures as cf, csv, datetime, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
from fighter_sources import sns   # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}
OUT = os.path.join(HERE, 'data', 'sns', 'official_datamma.tsv')
DONE = os.path.join(HERE, 'data', 'sns', 'datamma_done.txt')
T0 = time.time()
BUDGET = float(os.environ.get('BUDGET_MIN', '100')) * 60
SKIP = {'data_mma_'}


def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return None
        except Exception:
            pass
        time.sleep(3)
    return None


def fighter_urls():
    seen, urls, todo = set(), [], ['https://data-mma.com/sitemap.xml']
    while todo:
        sm = todo.pop()
        if sm in seen:
            continue
        seen.add(sm)
        t = get(sm) or ''
        for loc in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', t):
            if loc.endswith('.xml'):
                todo.append(loc)
            elif '/fighter/' in loc:
                urls.append(loc.split('#')[0])
    return list(dict.fromkeys(urls))


def parse(u, t):
    m = re.search(r'<title>\s*(.+?)の戦績', t or '')
    if not m:
        return None
    name = re.sub(r'\s+', '', m.group(1))
    xs, igs = sns(t)
    xs = [h for h in xs if h.lower() not in SKIP]
    igs = [h for h in igs if h.lower() not in SKIP]
    return name, xs, igs


def main():
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                old[r['page_url']] = r
    done = {}
    if os.path.exists(DONE):
        for l in open(DONE, encoding='utf-8'):
            p = l.rstrip('\n').split('\t')
            if len(p) == 2:
                done[p[0]] = p[1]
    today = datetime.date.today()
    urls = fighter_urls()
    print('DATA MMA の選手ページ:', len(urls))
    stale = lambda u: u not in done or (today - datetime.date.fromisoformat(done[u])).days > 30
    todo = [u for u in urls if stale(u)]
    todo.sort(key=lambda u: u in done)   # まだ読んでいないページを先に
    print('今回読むページ:', len(todo))
    raw = {}
    with cf.ThreadPoolExecutor(4) as ex:
        futs = {}
        it = iter(todo)
        for u in it:
            futs[ex.submit(get, u)] = u
            if len(futs) >= 8:
                for f in cf.as_completed(list(futs)):
                    u2 = futs.pop(f)
                    t = f.result()
                    if t is not None:
                        raw[u2] = parse(u2, t)
                        done[u2] = today.isoformat()
                    break
            if time.time() - T0 > BUDGET:
                print('時間切れ。続きは次の回')
                break
        for f in cf.as_completed(list(futs)):
            u2 = futs[f]
            t = f.result()
            if t is not None:
                raw[u2] = parse(u2, t)
                done[u2] = today.isoformat()
    for u, p in raw.items():
        if not p:
            old.pop(u, None)
            continue
        name, xs, igs = p
        old[u] = {'promotion': 'any', 'page_url': u, 'name_ja': name, 'x': ','.join(xs), 'instagram': ','.join(igs)}
    # 多くのページに出るアカウントはサイトやジムのものとして外す。2つ以上あるサービスは空にする
    import collections
    cnt = collections.Counter(h.lower() for r in old.values() for k in ('x', 'instagram') for h in filter(None, r[k].split(',')))
    lim = max(3, len(old) * 0.02)
    rows = []
    for u, r in sorted(old.items()):
        out = {}
        for k in ('x', 'instagram'):
            hs = [h for h in filter(None, r[k].split(',')) if cnt[h.lower()] <= lim and cnt[h.lower()] <= 1]
            out[k] = hs[0] if len(hs) == 1 else ''
        if out['x'] or out['instagram']:
            rows.append(['any', u, r['name_ja'], out['x'], out['instagram']])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(rows)
    with open(DONE, 'w', encoding='utf-8') as f:
        for u, d in sorted(done.items()):
            f.write(f'{u}\t{d}\n')
    print('読んだページ:', len(raw), ' SNS のある選手:', len(rows))


if __name__ == '__main__':
    main()
