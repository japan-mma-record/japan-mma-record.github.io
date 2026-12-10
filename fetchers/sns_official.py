"""団体公式の選手ページから、選手本人の SNS（X・Instagram）を集める。

対象（選手ごとのページに本人のアカウントのリンクがある団体）:
  - RIZIN（jp.rizinff.com：選手一覧の JSON → 選手ごとのタグのページ）
  - K-1・Krush（www.k-1.co.jp/fighter/番号）
  - ONE Championship（www.onefc.com/jp/athletes/…）
サイト自身のアカウント（多くのページに出るもの）は外し、同じサービスで2つ以上のアカウントが出るページは載せない（どれが本人か決められないため）。
今後の予定（data/upcoming.json）に出る選手を先に取りに行く。
使い方: python3 fetchers/sns_official.py → data/sns/official.tsv（promotion, page_url, name_ja, x, instagram）
GitHub Actions（.github/workflows/sns_official.yml）で毎週動かす。
"""
import collections, csv, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
from fighter_sources import sns   # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}


def get(u, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def title(t):
    m = re.search(r'<title>([^<]*)', t or '')
    return re.sub(r'\s+', ' ', m.group(1)).strip() if m else ''


def upcoming_names():
    try:
        L = json.load(open(os.path.join(HERE, 'data', 'upcoming.json'), encoding='utf-8'))
    except Exception:
        return set()
    out = set()
    for e in L:
        for c in e.get('c', []):
            for n in c[:2]:
                if isinstance(n, str):
                    out.add(re.sub(r'[\s　]', '', n))
    return out


UP = upcoming_names()
first = lambda name: 0 if re.sub(r'[\s　]', '', name or '') in UP else 1


def rizin():
    out = []
    cand = []
    for kind in ('mma', 'kick'):
        t = get(f'https://jp.rizinff.com/json/fighters-{kind}.json')
        if not t:
            continue
        for g in json.loads(t):
            for f in g.get('fighters') or []:
                if f.get('tag') and f.get('name'):
                    cand.append((f['name'], 'https://jp.rizinff.com/_tags/' + urllib.parse.quote(f['tag'])))
    cand = sorted(dict(cand).items(), key=lambda x: first(x[0]))   # 同じ名前は1つに
    print('RIZIN', len(cand), '人', flush=True)
    for name, u in cand:
        t = get(u)
        if t:
            out.append(('rizin', u, name) + tuple(sns(t)))
        time.sleep(0.4)
    return out


def k1():
    out = []
    miss = 0
    for i in range(1, 4000):
        u = f'https://www.k-1.co.jp/fighter/{i}'
        t = get(u, tries=2)
        if not t:
            miss += 1
            if miss > 200:
                break
            continue
        miss = 0
        name = re.sub(r'\s*\|.*$', '', title(t))
        if name and '選手' != name:
            out.append(('k1', u, name) + tuple(sns(t)))
        time.sleep(0.3)
    print('K-1', len(out), '人', flush=True)
    return out


def one():
    urls = []
    for p in range(1, 200):
        t = get('https://www.onefc.com/jp/athletes/' + (f'page/{p}/' if p > 1 else ''))
        if not t:
            break
        new = [u for u in dict.fromkeys(re.findall(r'href="(https://www\.onefc\.com/jp/athletes/[a-z0-9-]+/)"', t)) if u not in urls]
        if not new:
            break
        urls += new
        time.sleep(0.4)
    print('ONE', len(urls), '人', flush=True)
    out = []
    pages = []
    for u in urls:
        t = get(u)
        if not t:
            continue
        name = re.sub(r'\s*-\s*ONE Championship.*$', '', title(t))
        name = re.sub(r'[“"].*?[”"]', '', name).strip()   # 「“ニックネーム”名前」のニックネームを外す
        pages.append((first(name), u, name, t))
        time.sleep(0.4)
    for _f, u, name, t in sorted(pages, key=lambda x: x[0]):
        out.append(('one', u, name) + tuple(sns(t)))
    return out


def main():
    rows = []
    for fn in (rizin, k1, one):
        try:
            rows += fn()
        except Exception as e:
            print('!!!', fn.__name__, e, flush=True)
    if len(rows) < 100:
        sys.exit('!!! 集まった選手ページが少なすぎるので書き込まない')
    # サイト自身のアカウント：団体ごとに、その団体の 5% より多いページに出るもの
    by = collections.defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    res = []
    for pr, L in by.items():
        cnt = collections.Counter(h.lower() for r in L for h in set(r[3]) | set(r[4]))
        lim = max(3, len(L) * 0.05)
        for pr_, u, name, xs, igs in L:
            xs = [h for h in xs if cnt[h.lower()] <= lim]
            igs = [h for h in igs if cnt[h.lower()] <= lim]
            x = xs[0] if len({h.lower() for h in xs}) == 1 else ''
            ig = igs[0] if len({h.lower() for h in igs}) == 1 else ''
            if x or ig:
                res.append([pr_, u, name, x, ig])
    os.makedirs(os.path.join(HERE, 'data', 'sns'), exist_ok=True)
    with open(os.path.join(HERE, 'data', 'sns', 'official.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(res)
    print('SNS のある選手ページ', len(res), {p: sum(1 for r in res if r[0] == p) for p in by})


if __name__ == '__main__':
    main()
