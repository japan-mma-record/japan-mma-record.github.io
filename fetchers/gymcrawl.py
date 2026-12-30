"""柔術ジムの公式サイト・ブログをまとめて見て回り、大会結果・帯昇格・スタッフ紹介などのページを文字にして出す（調べもの用。作業H 11回目 2026-12-16）。

.github/workflows/gymcrawl.yml の中で動かす（手動）。ローマ字だけで載っている選手の漢字の名前を探すため。
出てきた文字は fetchers/gymcrawl_scan.py で、ローマ字の選手と「同じジム・同じ読み」の漢字の名前を探す。
環境変数：SEEDS＝ジムのサイトの住所（空白区切り）、PAGES＝1つのサイトで読むページの数（40）、SECS＝1つのサイトにかける秒数（240）
robots.txt で断っているページは読まない。1つのサイトには1秒以上あけて1件ずつ読む。
出力：ログの BEGIN〜END を base64 -d | tar xz。1つのサイトが1つのファイル（「## 住所」の行のあとに文字）。
"""
import base64, concurrent.futures as cf, gzip, html, io, json, os, re, tarfile, time, urllib.error, urllib.parse as up, urllib.request, urllib.robotparser

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'
PAGES, SECS = int(os.environ.get('PAGES') or 40), int(os.environ.get('SECS') or 240)
KW = re.compile(r'優勝|入賞|[1-3１-３]位|メダル|結果|大会|試合|昇格|昇帯|昇級|授与|黒帯|茶帯|紫帯|青帯|選手|会員|メンバー|スタッフ|インストラクター|指導|講師|代表|紹介|表彰|レポート|活動|戦績|実績'
                r'|member|staff|instructor|coach|teacher|profile|result|tournament|promotion|achiev|belt|about|taikai', re.I)
KW2 = re.compile(r'ブログ|ニュース|お知らせ|新着|キッズ|次のページ|前のページ|過去|アーカイブ|news|blog|topics|info|diary|archive|category|page[/=]?\d|/\d{4}/\d{2}', re.I)
NG = re.compile(r'料金|アクセス|schedule|contact|お問い合わせ|shop|cart|login|privacy|プライバシー|特定商取引|\.(?:jpe?g|png|gif|pdf|zip|mp4|css|js|ico|webp|svg|xml)(?:\?|$)|wp-json|/feed|replytocom|share|mailto:|tel:|javascript:', re.I)
BLOG = re.compile(r'https?://(?:ameblo\.jp/[\w-]+|blog\.livedoor\.jp/[\w-]+|[\w-]+\.(?:blog\.jp|livedoor\.blog|doorblog\.jp|livedoor\.biz|hatenablog\.com|hatenadiary\.(?:com|jp)|blogspot\.com|seesaa\.net|blog\d*\.fc2\.com|exblog\.jp|cocolog-nifty\.com|ti-da\.net|jugem\.jp))')
SELF = re.compile(r'btbrasil|bjj\.livedoor\.biz|paraestra_news')


def get(u, t=25):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Accept-Language': 'ja'}), timeout=t)
    hd = r.headers.get('Content-Type') or ''
    b = r.read(3000000)
    if b[:2] == b'\x1f\x8b':
        b = gzip.decompress(b)
    if 'html' not in hd and 'json' not in hd and 'text' not in hd:
        return r.url, ''
    m = re.search(r'charset=["\']?([\w-]+)', hd) or re.search(r'charset=["\']?([\w-]+)', b[:5000].decode('latin-1'))
    enc = (m.group(1) if m else 'utf-8').lower()
    enc = {'shift_jis': 'cp932', 'x-sjis': 'cp932', 'shift-jis': 'cp932', 'euc-jp': 'euc_jis_2004'}.get(enc, enc)
    try:
        return r.url, b.decode(enc, 'replace')
    except LookupError:
        return r.url, b.decode('utf-8', 'replace')


SNSLINK = os.environ.get('SNSLINK') == '1'   # 1 なら X・Instagram のリンクの住所を「⟨SNS:住所⟩」で文字に残す（選手紹介の SNS 用。作業9 2026-12-30）


def text(t):
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->|<svg.*?</svg>', '', t)
    if SNSLINK:
        t = re.sub(r'(?i)<a\b[^>]*?href=["\']?(https?://(?:www\.)?(?:instagram\.com|twitter\.com|x\.com)/[^"\' >]+)[^>]*>', lambda m: ' ⟨SNS:' + m.group(1) + '⟩ ', t)
    t = re.sub(r'<img[^>]+alt="([^"]{2,80})"[^>]*>', r' \1 ', t)
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>|</td>|</th>', '\n', t)
    return html.unescape(re.sub(r'<[^>]+>', '', t))


def crawl(seed):
    t0, out, seen, ext = time.time(), [], set(), set()
    dup = set()

    def put(u, s):
        ls = [x for x in (re.sub(r'\s+', ' ', x).strip() for x in s.split('\n')) if (re.search(r'[一-龥]', x) or '⟨SNS:' in x) and (x not in dup or '⟨SNS:' in x)]
        dup.update(ls)
        if ls:
            out.append('## ' + u + '\n' + '\n'.join(x[:1500] for x in ls))
    try:
        p = up.urlsplit(seed)
        rb = urllib.robotparser.RobotFileParser()
        try:
            rb.parse(get(f'{p.scheme}://{p.netloc}/robots.txt', 15)[1].split('\n'))
        except Exception:
            rb.parse([])
        ok = lambda u: rb.can_fetch(UA, u)
        n = 0
        base = seed
        m = re.match(r'(https?://ameblo\.jp/[\w-]+)', seed)
        if m:   # アメブロ：題名の一覧から、大会・帯の記事だけ
            base = m[1] + '/'
            todo, last = [], 60
            i = 1
            while i <= last and time.time() - t0 < SECS / 2:
                u = f'{m[1]}/entrylist-{i}.html'
                if not ok(u):
                    break
                _, h = get(u)
                k = re.search(r'"max_page":\s*(\d+)', h)
                last = min(60, int(k[1])) if k else i
                for e, ti in re.findall(r'"entry_id":\s*"?(\d+)"?.*?"entry_title":\s*"((?:[^"\\]|\\.)*)"', h):
                    if KW.search(json.loads('"' + ti + '"') if '\\' in ti else ti):
                        todo.append(f'{m[1]}/entry-{e}.html')
                i += 1
                time.sleep(1)
            for u in list(dict.fromkeys(todo))[:PAGES * 2]:
                if time.time() - t0 > SECS:
                    break
                try:
                    put(u, text(get(u)[1]))
                except Exception:
                    pass
                time.sleep(1)
            return seed, out, ext
        q = [(0, 0, seed)]
        host = None
        wp = False
        while q and n < PAGES and time.time() - t0 < SECS:
            q.sort()
            _, _, u = q.pop(0)
            if u in seen or not ok(u):
                continue
            seen.add(u)
            try:
                ru, h = get(u)
            except Exception as e:
                if n == 0:
                    return seed, [f'ERR {e}'], ext
                time.sleep(1)
                continue
            n += 1
            if host is None:
                host = up.urlsplit(ru).netloc.lower().replace('www.', '')
                base = ru
                if 'wp-content' in h or 'wp-json' in h:
                    wp = True
                blogroot = BLOG.match(ru)
            put(ru, text(h))
            if wp:
                wp = False
                r0 = f'{up.urlsplit(ru).scheme}://{up.urlsplit(ru).netloc}'
                for w in ('優勝', '昇格', '帯', '選手'):
                    a = f'{r0}/wp-json/wp/v2/posts?search={up.quote(w)}&per_page=100&_fields=id,link,title,content'
                    if not ok(a):
                        break
                    try:
                        for x in json.loads(get(a, 60)[1]):
                            if x['link'] not in seen:
                                seen.add(x['link'])
                                put(x['link'], text(x['title']['rendered'] + '<br>' + x['content']['rendered']))
                    except Exception:
                        break
                    time.sleep(1)
            for href, a in re.findall(r'(?is)<a\b[^>]*?href=["\']?([^"\' >]+)[^>]*>(.*?)</a>', h):
                v = up.urldefrag(up.urljoin(ru, html.unescape(href)))[0]
                a = re.sub(r'<[^>]+>', '', re.sub(r'<img[^>]+alt="([^"]*)"[^>]*>', r'\1', a))
                b = BLOG.match(v)
                if b and not SELF.search(v) and not (blogroot and blogroot[0] == b[0]):
                    if not re.match(r'https?://ameblo\.jp/(?:entry|s|hashtag|official|genre)', v):
                        ext.add(b[0] + ('/' if 'ameblo' in v else ''))
                    continue
                if v in seen or NG.search(v) or NG.search(a) or not v.startswith('http') or up.urlsplit(v).netloc.lower().replace('www.', '') != host:
                    continue
                if blogroot and not v.startswith(blogroot[0]):
                    continue
                s = a + ' ' + up.unquote(v.split('/', 3)[-1])
                q.append((1 if KW.search(s) else 2 if KW2.search(s) else 3 + up.urlsplit(v).path.count('/'), len(seen) + len(q), v))
            time.sleep(1)
    except Exception as e:
        out.append(f'ERR {e}')
    return seed, out, ext


def main():
    seeds = list(dict.fromkeys(os.environ['SEEDS'].split()))
    first = set(seeds)
    known = {re.sub(r'^https?://(www\.)?|/$', '', s) for s in seeds}
    buf = io.BytesIO()
    tf = tarfile.open(fileobj=buf, mode='w:gz')
    T = time.time()

    def add(seed, out):
        d = ('# ' + seed + '\n' + '\n'.join(out)).encode('utf-8', 'replace')
        ti = tarfile.TarInfo(re.sub(r'[^A-Za-z0-9]+', '_', seed)[:100] + '.txt')
        ti.size = len(d)
        tf.addfile(ti, io.BytesIO(d))
        print(seed, sum(x.startswith('## ') for x in out), len(d), out[0][:80] if out and out[0].startswith('ERR') else '')
    with cf.ThreadPoolExecutor(32) as ex:
        fs = {ex.submit(crawl, s) for s in seeds}
        while fs:
            done, fs = cf.wait(fs, return_when=cf.FIRST_COMPLETED)
            for f in done:
                s, o, e = f.result()
                add(s, o)
                for x in e if s in first else ():   # ジムのサイトからつながっているブログも見る（ブログの先のブログは見ない。たどると関係の無いブログが何千も入る）
                    k = re.sub(r'^https?://(www\.)?|/$', '', x)
                    if k not in known and time.time() - T < 1500:
                        known.add(k)
                        print('ブログ', s, '→', x)
                        fs.add(ex.submit(crawl, x))
    tf.close()
    s = base64.b64encode(buf.getvalue()).decode()
    print('BEGIN')
    for i in range(0, len(s), 4000):
        print(s[i:i + 4000])
    print('END')


if __name__ == '__main__':
    main()
