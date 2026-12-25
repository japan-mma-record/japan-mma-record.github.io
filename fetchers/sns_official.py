"""団体公式の選手ページから、選手本人の SNS（X・Instagram）を集める。

対象（選手ごとのページに本人のアカウントのリンクがある団体）:
  - RIZIN（jp.rizinff.com：選手一覧の JSON → 選手ごとのタグのページ）
  - K-1・Krush（www.k-1.co.jp/fighter/番号）
  - ONE Championship（www.onefc.com/jp/athletes/…）
  - RISE（rise-rc.com/fighter/…。プロフィールの「sns-link」の欄だけ）・シュートボクシング（shootboxing.org/fighter/…。「fight-data」の欄だけ）・
    NJKF（www.njkf.info/fighter/….html。表の「SNS」の行だけ）・KNOCK OUT（knockoutkb.com/fighters/…。「選手SNS」の欄だけ）・
    修斗（shooto-mma.com/fighters/?id=番号。「pf-fighter-sms」の欄だけ。番号の大きい〔新しい〕選手から）（作業9 2026-12-24）
  - Bigbang（bigbang-kick.com の「出場選手解説」のページ。プロフィールの表の「SNS」の行だけ）（作業9 2026-12-25）
  - Fighting NEXUS（fighting-nexus.net/fighter.php?id=…。名前の下の「X / SNS」のボタンの欄〔cta-row〕だけ）（作業9 2026-12-25）
サイト自身のアカウント（多くのページに出るもの）は外し、同じサービスで2つ以上のアカウントが出るページは載せない（どれが本人か決められないため）。
今後の予定（data/upcoming.json）に出る選手を先に取りに行く。
使い方: python3 fetchers/sns_official.py [rizin|k1|one|rise|sb|njkf|knockout|shooto|nexus|bigbang] → data/sns/official_<団体>.tsv（promotion, page_url, name_ja, x, instagram）
団体ごとに35分までで切り上げ、それまでに集めた分を書く（全部を取り切れなかった分は翌週に続きを取る）。
GitHub Actions（.github/workflows/sns_official.yml）で毎週動かす。
"""
import collections, csv, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
from fighter_sources import sns   # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (japan-mma-record; japan.mma.record@gmail.com)'}


T0 = time.time()
BUDGET = 35 * 60


def late():
    return time.time() - T0 > BUDGET


def get(u, tries=2):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return None
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return None


def rizin_sns(t):
    """RIZIN の選手ページは、プロフィールの表の「X：」「Instagram：」の行だけを見る（ほかの選手の記事の埋め込みを拾わないため）"""
    xs, igs = [], []
    for lab in ('X', 'Twitter', 'Instagram'):
        for m in re.finditer(r'<th>\s*' + lab + r'\s*[：:]\s*</th>\s*<td>(.*?)</td>', t or '', re.S):
            a, b = sns(m.group(1))
            if lab == 'Instagram':
                igs += b
            else:
                xs += a
    return list(dict.fromkeys(xs)), list(dict.fromkeys(igs))


def one_sns(t):
    """ONE の選手ページは「フォロー」の欄（social-links）だけを見る（記事に埋め込まれた投稿の持ち主を拾わないため）"""
    i = (t or '').find('class="social-links')
    return sns(t[i:i + 6000]) if i >= 0 else ([], [])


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
        if late():
            break
        t = get(u)
        if t:
            out.append(('rizin', u, name) + tuple(rizin_sns(t)))
        time.sleep(0.4)
    return out


def k1():
    out = []
    miss = 0
    for i in range(2200, 0, -1):   # 番号の大きい（新しい）選手から
        if late():
            break
        u = f'https://www.k-1.co.jp/fighter/{i}'
        t = get(u, tries=1)
        if not t:
            continue
        miss = 0
        name = re.sub(r'\s*\|.*$', '', title(t))
        if name and '選手' != name:
            out.append(('k1', u, name) + tuple(sns(t)))
        time.sleep(0.2)
    print('K-1', len(out), '人', flush=True)
    return out


def one():
    urls = []
    for p in range(1, 200):
        if late():
            break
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
        if late():
            break
        t = get(u)
        if not t:
            continue
        name = re.sub(r'\s*-\s*ONE Championship.*$', '', title(t))
        name = re.sub(r'[“"].*?[”"]', '', name).strip()   # 「“ニックネーム”名前」のニックネームを外す
        pages.append((first(name), u, name, t))
        time.sleep(0.4)
    for _f, u, name, t in sorted(pages, key=lambda x: x[0]):
        out.append(('one', u, name) + tuple(one_sns(t)))
    return out


def sns_q(t):
    """シングルクォートの href も拾う版（RISE・シュートボクシングのページは href='…'）"""
    x = re.findall(r'href=["\']https?://(?:www\.|mobile\.)?(?:twitter|x)\.com/(?:#!/)?@?([A-Za-z0-9_]{1,15})(?:[/?"\'])', t or '')
    ig = re.findall(r'href=["\']https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})(?:[/?"\'])', t or '')
    skip = {'share', 'intent', 'home', 'p', 'reel', 'explore', 'hashtag', 'search'}
    return list(dict.fromkeys(h for h in x if h.lower() not in skip)), list(dict.fromkeys(h for h in ig if h.lower() not in skip))


def _pages(src, list_urls, pat, block, name_of):
    """一覧のページから選手のページの URL を集め、選手ごとにプロフィールの欄（block）だけから SNS を取る"""
    urls = []
    for lu in list_urls:
        if late():
            break
        t = get(lu)
        if t:
            urls += [u for u in dict.fromkeys(re.findall(pat, t)) if u not in urls]
        time.sleep(1)
    print(src, len(urls), '人', flush=True)
    pages = []
    for u in urls:
        if late():
            break
        t = get(u)
        if not t:
            continue
        name = name_of(t)
        if name:
            pages.append((first(name), u, name, block(t)))
        time.sleep(1)
    return [(src, u, name) + tuple(sns_q(b)) for _f, u, name, b in sorted(pages, key=lambda x: x[0])]


def _between(t, start, end, n=4000):
    i = (t or '').find(start)
    if i < 0:
        return ''
    j = t.find(end, i)
    return t[i:j if j > i else i + n]


def rise():
    return _pages('rise', ['https://rise-rc.com/fighter/'],
                  r'href="(https://rise-rc\.com/fighter/(?!fightertitle/)[^/"?#]+/)"',
                  lambda t: _between(t, 'class="sns-link"', '</ul>'),
                  lambda t: re.sub(r'\s*[｜|].*$', '', title(t)).strip())


def sb():
    return _pages('shoot_boxing', ['https://shootboxing.org/fighters/list', 'https://shootboxing.org/fighters/'],
                  r'href="(https://shootboxing\.org/fighter/[^/"?#]+/)"',
                  lambda t: _between(t, 'class="fighter-data"', 'fighter-twi'),
                  lambda t: re.sub(r'<[^>]+>|\s+', ' ', (re.search(r'class="fight-title">(.*?)</h2>', t or '', re.S) or re.search(r'<title>([^<]*?)\s*-\s*SHOOTBOXING', t or '') or [None, ''])[1]).strip())


NJKF_CLASSES = ['m_pin', 'm_atom', 'm_light-fly', 'fly', 'm_super-fly', 'bantam', 'super-bantam', 'm_super-bantam', 'feather', 'super-feather',
                'light', 'super-light', 'welter', 'super-welter', 's1_f_light-fly', 's1_fj_super-fly', 's1_f_bantam']


def njkf():
    return _pages('njkf', ['https://www.njkf.info/njkf_fighter/' + c for c in NJKF_CLASSES],
                  r'href="(https://www\.njkf\.info/fighter/[^/"?#]+\.html)"',
                  lambda t: _between(t, '<strong>SNS</strong>', '</tr>'),
                  lambda t: re.sub(r'\s*-\s*NJKF.*$', '', title(t)).strip())


def knockout():
    return _pages('knockout', ['https://knockoutkb.com/fighters/list?page=%d' % i for i in range(1, 61)],
                  r'href="(https://knockoutkb\.com/fighters/(?!list|champions|prize-ranking)[A-Za-z0-9_-]+)"',
                  lambda t: _between(t, 'class="fd-socials"', '</ul>'),
                  lambda t: re.sub(r'の戦績.*$|\s*[|｜].*$', '', title(t)).strip())


import http.cookiejar  # noqa: E402
_SH = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def shooto():
    out = []
    miss = 0
    start = int(os.environ.get('SHOOTO_FROM') or 4000)   # 前の回で取り切れなかった番号から続けるとき（作業11 2026-12-26。35分で約1,500人しか見られないため）
    for i in range(start, 0, -1):   # 番号の大きい（新しい）選手から
        if late() or miss > 600:
            break
        u = f'https://shooto-mma.com/fighters/?id={i}'
        try:   # 修斗のサイトはクッキーを返す普通のブラウザの形でないと中身が出ない（2026-12-24 の1回目は 0人だった）
            t = _SH.open(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'}), timeout=30).read().decode('utf-8', 'replace')
        except Exception as e:
            t = None
            if i % 200 == 0:
                print('修斗', i, e, flush=True)
        if i % 500 == 0:
            print('修斗', i, (t or '')[:0] + str(len(t or '')), title(t)[:40], flush=True)
        m = re.search(r'<title>\s*『\s*([^|』]+?)\s*(?:\|[^』]*)?』', t or '')
        if not m:
            miss += 1 if out else 0   # 番号の大きい所はサイトのエラー（SQL のエラーの短いページ）が続くことがあるので、1人目が取れるまでは数えない
            continue
        miss = 0
        out.append(('shooto', u, m.group(1).strip()) + tuple(sns_q(_between(t, 'class="pf-fighter-sms"', '</div>'))))
        time.sleep(0.5)
    print('修斗', len(out), '人', flush=True)
    return out


def nexus_name(t):
    m = re.search(r'<h1>(.*?)</h1>', t or '', re.S)
    return re.sub(r'<[^>]+>|\s+', ' ', m.group(1)).strip() if m else ''


def nexus_block(t):
    """NEXUS の選手ページは、名前の下の「X / SNS」のボタンの欄（cta-row）だけを見る（作業9 2026-12-25）"""
    return _between(t, 'class="cta-row"', '</div>')


def nexus():
    ids = []
    for p in range(1, 40):
        if late():
            break
        t = get('https://fighting-nexus.net/fighters.php' + (f'?page={p}' if p > 1 else ''))
        if not t:
            break
        new = [i for i in dict.fromkeys(re.findall(r'href="fighter\.php\?id=([A-Za-z0-9_-]+)"', t)) if i not in ids and not i.startswith('event-')]
        if not new:
            break
        ids += new
        time.sleep(1)
    print('NEXUS', len(ids), '人', flush=True)
    pages = []
    for i in ids:
        if late():
            break
        u = 'https://fighting-nexus.net/fighter.php?id=' + i
        t = get(u)
        if not t:
            continue
        name = nexus_name(t)
        if name:
            pages.append((first(name), u, name, nexus_block(t)))
        time.sleep(1)
    return [('nexus', u, name) + tuple(sns_q(b)) for _f, u, name, b in sorted(pages, key=lambda x: x[0])]


BIGBANG_LISTS = ['https://bigbang-kick.com/fighters/bigbang-championslist/'] + ['https://bigbang-kick.com/fighters/bigbang-fighterslist-%s/' % k for k in ('a', 'ka', 'sa', 'ta', 'na', 'ha', 'ma', 'ya', 'ra', 'wa')]


def bigbang_name(t):
    return re.sub(r'\s*/\s*Bigbang出場選手解説.*$|\s*[|｜].*$', '', title(t)).strip()


def bigbang():
    """Bigbang の選手一覧（あ〜わ行・歴代王者）から選手の解説ページ（「…-bigbang出場選手解説/」・「/atsumu/」など）をたどり、プロフィールの表の「SNS」の行だけを見る（作業9 2026-12-25）"""
    return _pages('bigbang', BIGBANG_LISTS,
                  r'href="(https://bigbang-kick\.com/(?!(?:\d{4}schedule|aboutus|news|result|fighters|feed|comments|category|wp-[a-z]+|\d{4})/)[^"/?#]+/)"',
                  lambda t: _between(t, '<td>SNS</td>', '</tr>'),
                  bigbang_name)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else 'rizin'
    rows = {'rizin': rizin, 'k1': k1, 'one': one, 'rise': rise, 'sb': sb, 'njkf': njkf, 'knockout': knockout, 'shooto': shooto, 'nexus': nexus, 'bigbang': bigbang}[src]()
    if len(rows) < 20:
        sys.exit('!!! 集まった選手ページが少なすぎるので書き込まない')
    # サイト自身のアカウントや、ほかの選手のアカウント：名前の違う2つ以上のページに出るものは外す
    owners = collections.defaultdict(set)
    for r in rows:
        for h in set(r[3]) | set(r[4]):
            owners[h.lower()].add(re.sub(r'[\s　・]', '', r[2]))
    res = []
    for pr_, u, name, xs, igs in rows:
        xs = [h for h in xs if len(owners[h.lower()]) == 1 and h.lower() not in ('x', 'twitter')]
        igs = [h for h in igs if len(owners[h.lower()]) == 1]
        x = xs[0] if len({h.lower() for h in xs}) == 1 else ''
        ig = igs[0] if len({h.lower() for h in igs}) == 1 else ''
        if x or ig:
            res.append([pr_, u, name, x, ig])
    path = os.path.join(HERE, 'data', 'sns', f'official_{src}.tsv')
    old = []
    if os.path.exists(path) and '--fresh' not in sys.argv:   # 今回取り切れなかったページの分は前回のものを残す
        seen = {r[1] for r in res}
        old = [r for r in csv.reader(open(path, encoding='utf-8'), delimiter='\t')][1:]
        old = [r for r in old if r and r[1] not in seen and r[1] not in {x[1] for x in rows}]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'page_url', 'name_ja', 'x', 'instagram'])
        w.writerows(res + old)
    print(src, '見たページ', len(rows), 'SNS のあるページ', len(res) + len(old))


if __name__ == '__main__':
    main()
