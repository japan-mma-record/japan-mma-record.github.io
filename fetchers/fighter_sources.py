"""選手名鑑のサイト（FIGHT BASE：gym.penlab.jp、Mニュース：www.mnews.jp）の全選手のプロフィールと全試合を取り込む。

管理者の指示で「全て網羅」する。サイトの名前は選手ページの出典にだけ出す（書き方は HANDOVER.md）。
使い方: python3 fetchers/fighter_sources.py [penlab|mnews|all]
  → data/penlab/fighters.tsv・bouts.tsv、data/mnews/fighters.tsv・bouts.tsv
GitHub Actions（.github/workflows/fighter_sources.yml）で毎週動かす。
"""
import csv, html, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'Mozilla/5.0 (japan-mma-record archive; https://japan-mma-record.github.io/)'}


def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ''
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    return ''


T = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<br\s*/?>', ' / ', re.sub(r'<(?!br)[^>]+>', '', s or '')))).strip()


# 選手本人の SNS（X・Instagram）。ページの中のリンクから拾う。サイト自身のアカウント（多くのページに出るもの）はあとで外す
SNS_SKIP = {'intent', 'share', 'home', 'search', 'hashtag', 'i', 'explore', 'p', 'reel', 'reels', 'stories', 'tv', 'accounts', 'about', 'privacy', 'tos', 'login', 'signup', 'settings'}


def sns(t):
    x = [h for h in re.findall(r'href="https?://(?:www\.|mobile\.)?(?:twitter|x)\.com/(?:#!/)?@?([A-Za-z0-9_]{1,15})(?:[/?"])', t) if h.lower() not in SNS_SKIP]
    ig = [h for h in re.findall(r'href="https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})(?:[/?"])', t) if h.lower() not in SNS_SKIP]
    return list(dict.fromkeys(x)), list(dict.fromkeys(ig))


def write_sns(path, rows):
    """rows = [(id, [x...], [ig...])]。2%より多いページに出るアカウントはサイト自身のものとして外す"""
    import collections
    cnt = collections.Counter(h.lower() for _i, xs, igs in rows for h in set(xs) | set(igs))
    lim = max(3, len(rows) * 0.02)
    out = []
    for i, xs, igs in rows:
        xs = [h for h in xs if cnt[h.lower()] <= lim]
        igs = [h for h in igs if cnt[h.lower()] <= lim]
        if xs or igs:
            out.append([i, xs[0] if len(xs) == 1 else '', igs[0] if len(igs) == 1 else ''])   # 2つ以上あるときはどれが本人か分からないので載せない
    write(path, ['id', 'x', 'instagram'], [r for r in out if r[1] or r[2]])


def write(path, head, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


# ---------- FIGHT BASE（gym.penlab.jp） ----------
def penlab_urls():
    idx = get('https://gym.penlab.jp/wp-sitemap.xml')
    out = []
    for sm in re.findall(r'<loc>([^<]+wp-sitemap-posts-post-\d+\.xml)</loc>', idx):
        out += re.findall(r'<loc>(https://gym\.penlab\.jp/fighters/\d+/)</loc>', get(sm))
    return sorted(set(out), key=lambda u: int(re.search(r'/(\d+)/$', u).group(1)))


def penlab_parse(url, t):
    pid = re.search(r'/fighters/(\d+)/', url).group(1)
    prof = {}
    m = re.search(r'<th>項目</th>.*?</thead>(.*?)</tbody>', t, re.S)
    if m:
        for k, v in re.findall(r'<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>', m.group(1), re.S):
            prof[T(k)] = T(v)
    f = [pid, prof.get('選手名', ''), prof.get('英語表記', ''), prof.get('国籍', ''), prof.get('生年月日', ''), prof.get('身長', ''),
         prof.get('階級', ''), prof.get('所属', '').split(' / ')[0], prof.get('戦績', ''), url]
    bouts = []
    for sec, body in re.findall(r'<h2[^>]*>(?:<span[^>]*>)?([^<]*)(?:</span>)?</h2>(.*?)(?=<h2|$)', t, re.S):
        if '戦績' not in sec:
            continue
        tb = re.search(r'<th>試合日</th>.*?<tbody>(.*?)</tbody>', body, re.S)
        if not tb:
            continue
        for tr in re.findall(r'<tr>(.*?)</tr>', tb.group(1), re.S):
            td = re.findall(r'<td>(.*?)</td>', tr, re.S)
            if len(td) < 5:
                continue
            opp_id = re.search(r'\?p=(\d+)|/fighters/(\d+)/', td[2])
            oid = (opp_id.group(1) or opp_id.group(2)) if opp_id else ''
            ev = [x.strip() for x in re.split(r'<br\s*/?>', td[3])]
            bouts.append([pid, T(sec), T(td[0]), T(td[1]), T(td[2]), oid, T(ev[0]), T(' / '.join(ev[1:])), T(td[4]), T(td[5]) if len(td) > 5 else ''])
    return f, bouts


def run_penlab():
    urls = penlab_urls()
    print('FIGHT BASE の選手', len(urls))
    fs, bs, ss = [], [], []
    for i, u in enumerate(urls):
        t = get(u)
        if t:
            f, b = penlab_parse(u, t)
            fs.append(f); bs += b
            ss.append((f[0],) + tuple(sns(t)))
        if i % 200 == 0:
            print(i, len(bs), flush=True)
        time.sleep(0.5)
    if len(fs) < 100:
        sys.exit('!!! 選手が少なすぎるので書き込まない')
    write(os.path.join(HERE, 'data', 'penlab', 'fighters.tsv'), ['id', 'name_ja', 'name_en', 'nationality', 'birth', 'height', 'weight_class', 'gym', 'record', 'url'], fs)
    write(os.path.join(HERE, 'data', 'penlab', 'bouts.tsv'), ['id', 'section', 'date', 'result', 'opponent', 'opponent_id', 'event', 'title', 'method', 'round_time'], bs)
    write_sns(os.path.join(HERE, 'data', 'penlab', 'sns.tsv'), ss)
    print('FIGHT BASE', len(fs), '人', len(bs), '試合')


# ---------- Mニュース（www.mnews.jp） ----------
def mnews_urls():
    s = get('https://www.mnews.jp/sitemap-fighters.xml')
    return sorted(set(re.findall(r'<loc>(https://www\.mnews\.jp/fighters/[^<]+)</loc>', s)))


def mnews_parse(url, t):
    slug = url.rsplit('/', 1)[1]
    title = re.search(r'<title>([^<]*)</title>', t)
    name = re.sub(r'の戦績.*$', '', html.unescape(title.group(1))) if title else ''
    desc = re.search(r'<meta name="description" content="[^"（]*（([^）"]*)）', t)
    en = html.unescape(desc.group(1)) if desc else ''
    meta = {k: T(v) for k, v in re.findall(r'<span class="fp-meta-k">([^<]+)</span>\s*(?:<!-- -->)?([^<]*)</span>', t)}
    f = [slug, name, en, meta.get('生年月日', ''), meta.get('出身', ''), meta.get('身長', ''), url]
    bouts = []
    for row in re.findall(r'<div class="hb-row" role="row"(.*?)(?=<div class="hb-row" role="row"|</section>|$)', t, re.S):
        d = re.search(r'datetime="([^"]+)"', row, re.I)
        res = re.search(r'data-result="([^"]+)"', row)
        opp = re.search(r'hb-opp"[^>]*>(.*?)</div>', row, re.S)
        oslug = re.search(r'href="/fighters/([^"]+)"', opp.group(1)) if opp else None
        meth = re.search(r'col-method-main"[^>]*title="([^"]*)"', row)
        ev = re.search(r'hb-event"[^>]*title="([^"]*)"', row)
        evs = re.search(r'href="/results/([^"]+)"', row)
        if not d:
            continue
        bouts.append([slug, d.group(1), res.group(1) if res else '', T(opp.group(1)) if opp else '', oslug.group(1) if oslug else '',
                      html.unescape(ev.group(1)) if ev else '', evs.group(1) if evs else '', html.unescape(meth.group(1)) if meth else ''])
    return f, bouts


def run_mnews():
    urls = mnews_urls()
    print('Mニュース の選手', len(urls))
    fs, bs, ss = [], [], []
    for i, u in enumerate(urls):
        t = get(u)
        if t:
            f, b = mnews_parse(u, t)
            fs.append(f); bs += b
            ss.append((f[0],) + tuple(sns(t)))
        if i % 200 == 0:
            print(i, len(bs), flush=True)
        time.sleep(0.5)
    if len(fs) < 100:
        sys.exit('!!! 選手が少なすぎるので書き込まない')
    write(os.path.join(HERE, 'data', 'mnews', 'fighters.tsv'), ['slug', 'name_ja', 'name_en', 'birth', 'birthplace', 'height', 'url'], fs)
    write(os.path.join(HERE, 'data', 'mnews', 'bouts.tsv'), ['slug', 'date', 'result', 'opponent', 'opponent_slug', 'event', 'event_slug', 'method'], bs)
    write_sns(os.path.join(HERE, 'data', 'mnews', 'sns.tsv'), ss)
    print('Mニュース', len(fs), '人', len(bs), '試合')


if __name__ == '__main__':
    w = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if w in ('penlab', 'all'):
        run_penlab()
    if w in ('mnews', 'all'):
        run_mnews()
