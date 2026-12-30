"""取ったことのある全部の記事（probe-web・probe-web-b の履歴 約6万ページと、その中の eFight・BOUTREVIEW の記事の JSON 約5万本、
textdump.yml で取ったフォルダ）から、MMA・キックの空いている所属を埋める行を出す（作業6 2026-12-21）。

使い方（python3 build.py のあと）:
  python3 fetchers/gym_articles.py fetch               # 履歴を /tmp/claude-0/pw に取る（中身は使う分だけ。約1GB・1分）
  python3 fetchers/gym_articles.py out [--no-history] [textdump のフォルダ…] > 足す行.tsv
      textdump は links=html で取り、ログの BEGIN〜END を base64 -d | tar xz したフォルダ（JSON も HTML も読む）。
      そのフォルダに、取った住所を並べた urls.txt を置く（住所と日付をここから読む）
  出た行は目で見てから data/gyms.tsv に足す。

読み方は2つ:
  ① 組：記事に続けて並んだ「名前（所属）」「名前（所属）」の2人が、記事の日付の3日前〜2日後の大会（または記事を出典に挙げた大会）の
     1試合の2人と、名前の似かた（カタカナの書き方違い・髙と高・佑と祐など）で合うとき。海外の大会はこのサイトの名前が
     海外の記録サイトから起こしたカタカナなので、今までの gym_paren.py（名前がぴったり同じ）では入らなかった。
  ② 1人：「名前（所属）」の名前がぴったり同じで、記事の日付が大会の14日前〜3日後、その記事のあと最初の試合がその大会のとき。
     所属の書き方が gyms.tsv に3回以上あるか、その選手のほかの試合の所属と同じか、「国名／所属」の形のものだけ。
入れないもの：フリー、国名、読み、肩書き、選手名鑑・プロフィールのページ、BreakingDown の格闘技歴、巌流島の格闘技の名前、学校名、
  所属が2通り以上に分かれるもの、「AさんとB＆C」のようなタッグの試合。
"""
import sys, os, re, json, html, subprocess, collections, datetime, difflib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PW = '/tmp/claude-0/pw'
args = sys.argv[1:]
LOOSE = '--loose' in args   # ②（1人）でも、所属の書き方が初めてのもの（ジム・道場などの語があるもの）を出す。目で見てから入れる（作業6 2026-12-25）
if LOOSE:
    args.remove('--loose')
AHEAD = 0   # --ahead N：①（組）を、記事の日付の3〜N日後の大会にも当てる（対戦カードの発表の記事。作業6 2026-12-25）
if '--ahead' in args:
    i = args.index('--ahead')
    AHEAD = int(args[i + 1])
    del args[i:i + 2]
sys.argv = sys.argv[:1]
sys.path.insert(0, os.path.join(REPO, 'fetchers'))
SKIPHOST = re.compile(r'search\.yahoo|jbjjf|docs\.google|sherdog|asjjf|ibjjf|drive\.google|hatena\.com|stat\.ameba|combatreg|btbrasil|prowrestling|archive\.org')
SKIPPAGE = re.compile(r'playermeikan|/fighters?/|profile|wikipedia|/athletes/|pcprosupport')


def git(*a, **k):
    return subprocess.run(['git', *a], cwd=PW, capture_output=True, text=True, **k).stdout


def want(oids):
    subprocess.run(['git', '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '-q', '--no-tags', '--no-write-fetch-head',
                    '--filter=blob:none', '--stdin', 'origin'], cwd=PW, input='\n'.join(sorted(oids)), text=True, check=True)


def blobs(oids):
    p = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=PW, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for o in oids:
        p.stdin.write((o + '\n').encode())
        p.stdin.flush()
        h = p.stdout.readline().split()
        if h[1] == b'missing':
            yield b''
            continue
        d = p.stdout.read(int(h[2]))
        p.stdout.read(1)
        yield d


def fetch():
    os.makedirs(PW, exist_ok=True)
    git('init', '-q')
    git('remote', 'add', 'origin', 'https://github.com/japan-mma-record/japan-mma-record.github.io')
    subprocess.run(['git', 'fetch', '-q', '--filter=blob:none', 'origin', '+probe-web:pw', '+probe-web-b:pwb'], cwd=PW, check=True)
    rows = []
    for br in ('pw', 'pwb'):
        for x in git('log', '--format=%H %cs %s', br).splitlines():
            h, d, s = x.split(' ', 2)
            t = git('ls-tree', h, 'probe/index.txt').split() if 'probe results' in s else []
            if len(t) > 2:
                rows.append((d, h, t[2]))
    rows.sort()
    want({r[2] for r in rows})
    urls = {}
    for (d, h, o), t in zip(rows, blobs(r[2] for r in rows)):
        for x in t.decode('utf-8', 'replace').splitlines():
            a = x.split(' ', 3)
            if len(a) == 4 and a[1] == '200' and a[2].isdigit() and int(a[2]) > 500:
                u = a[3].strip()
                if u.count('/') > 1 and not SKIPHOST.search(u.split('/')[2]) and not ('wp-json' in u and 'content' not in u):
                    urls[u] = (h, a[0])
    by = collections.defaultdict(list)
    for u, (h, n) in urls.items():
        by[h].append((n, u))
    out = {}
    for h, v in by.items():
        m = {x.split('\t')[1].rsplit('.', 1)[0]: x.split()[2] for x in git('ls-tree', f'{h}:probe/out').splitlines()}
        out.update({u: m[n] for n, u in v if n in m})
    want(set(out.values()))
    json.dump(out, open(f'{PW}/oids.json', 'w'))
    print(len(out), 'ページ', file=sys.stderr)


def clean(raw):
    raw = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', '', raw)
    raw = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|td|th|h\d|dt|dd)>', '\n', raw)
    t = html.unescape(re.sub(r'<[^>]+>', '', raw)).replace('　', ' ').replace('\xa0', ' ')
    return re.sub(r'[［\[][^］\]\n]{1,40}[］\]](?=[ \t]*[（(])', '', t)


def page_date(u, r, t):
    """記事の日付と、その出どころ（u=住所・公開日、t=本文の最初の日付）"""
    m = re.search(r'/events/event/(\d\d)(\d\d)(\d\d)', u)
    if m:
        return f'20{m[1]}-{m[2]}-{m[3]}', 'u'
    m = re.search(r'result((?:19|20)\d\d)_(\d\d)/(\d\d)(\d\d)_', u) or re.search(r'news/((?:19|20)\d\d)_(\d\d)/(\d\d)(\d\d)', u)
    if m:
        return f'{m[1]}-{m[3]}-{m[4]}', 'u'
    m = re.search(r'(?:article:published_time"\s+content|itemprop="datePublished"\s+(?:datetime|content))="(\d{4}-\d\d-\d\d)', r)
    if m:
        return m[1], 'u'
    m = re.search(r'(?<!\d)(20[0-2]\d)[-/_]?([01]\d)[-/_]?([0-3]\d)(?!\d)', u)
    if m:
        return f'{m[1]}-{m[2]}-{m[3]}', 'u'
    if 'boutreview' in u:
        m = re.search(r'/(\d\d)/(\d\d)(\d\d)/', u) or re.search(r'/(\d\d)(\d\d)(\d\d)[a-z]', u)
        if m:
            return ('20' if int(m[1]) < 50 else '19') + f'{m[1]}-{m[2]}-{m[3]}', 'u'
        m = re.search(r'/(\d{9,10})\.html', u)   # 2001〜2002年のニュースの住所は、上げた時刻の秒数
        if m:
            return datetime.date.fromtimestamp(int(m[1])).isoformat(), 'u'
    m = re.search(r'((?:19|20)\d\d)[年./](\d{1,2})[月./](\d{1,2})日?', t)
    return (f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}', 't') if m else ('', 't')


def pages(dirs, history):
    """(住所, 日付, 日付の出どころ, 本文) を1本ずつ"""
    def raws():
        for d in dirs:
            names = {re.sub(r'[^A-Za-z0-9]+', '_', u)[-120:]: u for u in open(os.path.join(d, 'urls.txt')).read().split()}
            for f in sorted(os.listdir(d)):
                if f == 'urls.txt':
                    continue
                b = open(os.path.join(d, f), 'rb').read()
                u = names.get(f.rsplit('.', 1)[0], '')
                yield u, b
        if history:
            o = json.load(open(f'{PW}/oids.json'))
            yield from zip(o, blobs(o.values()))
    seen = set()
    for u, b in raws():
        if b[:4] in (b'%PDF', b'\x89PNG') or b[:3] == b'\xff\xd8\xff':
            continue
        if b.lstrip()[:1] == b'[':
            try:
                posts = json.loads(b)
            except ValueError:
                continue
            for q in posts:
                if isinstance(q, dict) and 'content' in q and q.get('link') and q['link'] not in seen:
                    seen.add(q['link'])
                    c = q['content']['rendered'] if isinstance(q['content'], dict) else str(q['content'])
                    yield q['link'], (q.get('date') or '')[:10], 'u', clean(c)
            continue
        if not u or u in seen:
            continue
        seen.add(u)
        m = re.search(rb'charset=["\']?([A-Za-z0-9_-]+)', b[:3000])
        enc = m[1].decode().lower() if m else 'cp932'
        enc = {'shift_jis': 'cp932', 'sjis': 'cp932', 'x-sjis': 'cp932', 'shift-jis': 'cp932', 'euc-jp': 'euc_jp'}.get(enc, enc)
        try:
            r = b.decode('utf-8')
        except UnicodeDecodeError:
            r = b.decode('utf-8', 'replace')   # 途中で切れた字があるだけの UTF-8 のページ（miruhon.net など）
            if r.count('\ufffd') > len(r) / 200:
                try:
                    r = b.decode(enc, 'replace')
                except LookupError:
                    r = b.decode('cp932', 'replace')
        t = clean(r)
        yield (u, *page_date(u, r, t), t)


KW = re.compile(r'ジム|道場|GYM|Gym|gym|チーム|TEAM|Team|会|クラブ|アカデミー|塾|館|ACADEMY|Academy|MMA|柔術|センター|CLUB|Club|ファイト|アーツ|FIGHT|Fight|DOJO|Dojo|キック|ボクシング|レスリング|トップ|グレイシー|トレーニング|PLACE|LAB|ジュウジツ|スクール')
NG = re.compile(r'大会|参戦|選手|会社|代表|社長|会長|館長|師範|主宰|協会|連盟|学会|写真|対戦|試合|は|を|から|・$|大学|高校|高等|中学|小学|専門学校|部員|会員|協力|撮影|王座|キャリア|ルール|ファン|開催|体育館|スタジアム$|\d年|年\d|年$|ヶ月|[＝、,，；;]|いずれも|ともに|共に|共同|^ex|^第|^・|元|&amp|^(総合|公民館|無所屬|KT|闘牛.*|体力指数.*|米国 国|トリニダード.*|Super Kombat|MuayThaiSuperFight|Kulun Fight|DEION|HAMMA|ARTHUR MEYER|柔術&.*|.*ゴールデングローブ|SRC・.*|KNOCK OUT .*|DEEP|ZST|K-1|UWF|impact|DREAM|RISE|ZERO1|日本|無し|キャッチレスリング)$')
RANK = re.compile(r'(^|\s)(C|\d{1,2})[（(](C|\d+|NR|-|－)[)）]')   # ランキングの記事


def nk(gp, s):
    s = re.sub(r'\s', '', gp.vfold(s)).upper()
    s = re.sub(r'[“"”\'・ー\-‐.☆★]', '', s)
    for x, y in (('ヴァ', 'バ'), ('ヴィ', 'ビ'), ('ヴェ', 'ベ'), ('ヴォ', 'ボ'), ('ヴ', 'ブ'), ('ティ', 'チ'), ('ディ', 'ジ'), ('ファ', 'ハ'),
                 ('フィ', 'ヒ'), ('フォ', 'ホ'), ('ッ', ''), ('ァ', 'ア'), ('ィ', 'イ'), ('ゥ', 'ウ'), ('ェ', 'エ'), ('ォ', 'オ'), ('ヂ', 'ジ'), ('ヅ', 'ズ')):
        s = s.replace(x, y)
    return s


def same_name(a, b, r, other):
    """a＝サイトの名前、b＝記事の名前（nk で直したもの）、r＝似かた、other＝相手の似かた"""
    if a == b or r >= .93:
        return True
    if re.search('[一-鿿]', a):
        return a in b or b in a or a[0] == b[0] and other >= .8 and (r >= .74 or r >= .6 and a[:2] == b[:2] and other >= .95)
    m = difflib.SequenceMatcher(None, a, b).find_longest_match(0, len(a), 0, len(b)).size
    return r >= .75 and other >= .7 or r >= .6 and other >= .8 and m >= 3


def out(dirs, history):
    import gym_paren as gp
    gp.LONG = 160
    D = datetime.date.fromisoformat
    S = json.load(open(f'{REPO}/data/site.json'))
    skip = set(S['bjj_promotions']) | set(S['grappling_promotions']) | {p for p in S['standup_promotions'] if p.startswith('boxing')} | {'kyokushin', 'shinkyokushin', 'kyokushinkan'}
    known, have = collections.Counter(), set(gp.have)
    for x in open(f'{REPO}/data/gyms.tsv', encoding='utf-8').read().splitlines()[1:]:
        p = x.split('\t')
        if len(p) > 3:
            known[p[3].strip()] += 1
    fold = lambda s: re.sub(r'[\s・．.\-－‐’\'`]', '', gp.vfold(s)).lower()
    canon = collections.defaultdict(collections.Counter)
    for g, n in known.items():
        canon[fold(g)][g] += n
    byd, dates, own, need = collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list)
    srcs = {}
    for e in gp.ev:
        if e[2] in skip or len(e[1]) != 10:
            continue
        for u in e[5]:
            srcs.setdefault(u, set()).add(e[0])
        for b in gp.bouts.get(e[0], []):
            if any(c in (b[2] or '') + (b[4] or '') for c in '＆&'):
                continue
            emp = []
            for k, n in ((16, 2), (17, 4)):
                v = gp.vname(b[n] or '')
                dates[v].add((e[1], e[0]))
                if b[k]:
                    own[v].add(fold(b[k]))
                elif (e[0], str(b[0] or ''), gp.nz(b[n])) not in have:
                    emp.append(n)
                    need[v].append((e, b, n))
            if emp:
                byd[e[1]].append((e, b, nk(gp, b[2] or ''), nk(gp, b[4] or ''), emp))
    evs = collections.defaultdict(list)
    for v in byd.values():
        for c in v:
            evs[c[0][0]].append(c)

    def gym(raw, name, strict=''):
        g = gp.clean_gym(raw)
        if not g or gp.is_reading(name, g):
            return ''
        g = re.sub(r'[/／](CFP|TFC|HF)$', '', g).strip()
        p = re.split(r'[/／]', raw)
        ctry = len(p) > 1 and p[0].strip() in gp.COUNTRIES
        kn = known[g] >= 3 or fold(g) in own[gp.vname(name)] or sum(canon[fold(g)].values()) >= 3
        if NG.search(g) or len(g) < 2 or fold(g) == fold(name) or g.count('/') > 1 or not (kn or ctry or not strict and KW.search(g)):
            return ''
        return canon[fold(g)].most_common(1)[0][0] if canon[fold(g)] and known[g] < 3 else g

    P = re.compile(r'[（(]([^（）()\n]{1,160})[)）]')
    pair, one = collections.defaultdict(list), collections.defaultdict(list)
    for u, d, how, t in pages(dirs, history):
        if SKIPPAGE.search(u):
            continue
        src = srcs.get(u, set())
        try:
            d = D(d)
        except ValueError:
            if not src:
                continue
            d = None
        if how == 't' and not src and 'gonkaku.jp/events' not in u:
            continue
        near = [c for e in src for c in evs.get(e, [])]
        if d:
            near += [c for k in range(-3, 3) for c in byd.get((d + datetime.timedelta(k)).isoformat(), []) if c[0][0] not in src]
            if AHEAD:   # ③ 大会より前の対戦カードの発表の記事（組で合うものだけ）
                near += [c for k in range(3, AHEAD + 1) for c in byd.get((d + datetime.timedelta(k)).isoformat(), []) if c[0][0] not in src]
        vt, it = gp.vfold(t), []
        for m in P.finditer(t):
            s = m.start()
            ctx = re.sub(r'\s+', ' ', t[max(0, s - 45):m.end() + 45])
            # ② 名前がぴったり同じ1人
            pre = re.sub(r'(選手)?[ \t]*[○×〇●△▲◯]?[ \t\n]*$', '', vt[max(0, s - 60):s]).split('\n')[-1]
            pp = re.sub(r'\s', '', pre)
            for n in range(min(28, len(pp)), 2, -1):
                if pp[-n:] in need:
                    q, k, c = pre.rstrip(), len(pre.rstrip()), 0
                    while c < n and k > 0:
                        k -= 1
                        c += not q[k].isspace()
                    if n == len(pp) or not gp.NAMECH.match(pp[-n - 1]) or k > 0 and q[k - 1].isspace() or re.search(r'(?:vs\.?|VS|ｖｓ|ＶＳ|対|選手|王者)$', pp[:-n]):
                        one[pp[-n:]].append((u, d, bool(src), m[1], ctx))
                    break
            if near:
                x = [y.strip() for y in t[max(0, s - 45):s].split('\n')]
                x = x[-1] or (x[-2] if len(x) > 1 else '')
                x = re.split(r'(?:\bvs\.?|VS|ＶＳ|ｖｓ|[○×〇●△▲◯◎]|[)）】、。])', x)[-1].strip()
                x = re.sub(r'^・?(準?\s*優\s*勝)\s*', '', x)
                if 2 <= len(x) <= 30:
                    it.append((s, m.end(), nk(gp, x), m[1]))
        # ① 続けて並んだ2人
        for a, c in zip(it, it[1:]):
            if c[0] - a[1] > 70:
                continue
            best = []
            for e, b, n1, n2, emp in near:
                for sw in (0, 1):
                    p, q = (n2, n1) if sw else (n1, n2)
                    if not p or not q or not set(p) & set(a[2]) or not set(q) & set(c[2]):
                        continue
                    r1 = difflib.SequenceMatcher(None, p, a[2]).ratio()
                    r2 = difflib.SequenceMatcher(None, q, c[2]).ratio() if r1 >= .6 else 0
                    if r2 >= .6 and r1 + r2 >= 1.45 and same_name(p, a[2], r1, r2) and same_name(q, c[2], r2, r1):
                        best.append((r1 + r2, e, b, sw, emp))
            best.sort(key=lambda x: -x[0])
            if not best or len(best) > 1 and best[1][2] is not best[0][2] and best[1][0] > best[0][0] - .1:
                continue
            tot, e, b, sw, emp = best[0]
            for w, n in ((a, 4 if sw else 2), (c, 2 if sw else 4)):
                g = gym(w[3], b[n]) if n in emp and e[2] not in ('breakingdown', 'ganryujima') else ''
                if g:
                    pair[(e[0], str(b[0] or ''), b[n].strip())].append((g, u, e[0] in src))
    res = {}
    for k, v in pair.items():
        c = collections.Counter(fold(x[0]) for x in v).most_common(2)
        if len(c) == 1 or c[0][1] > c[1][1]:
            x = max((x for x in v if fold(x[0]) == c[0][0]), key=lambda x: x[2])
            res[k] = (x[0], x[1], '大会の記事の「名前（所属）対 名前（所属）」')
    for v, l in need.items():
        for e, b, n in l:
            k = (e[0], str(b[0] or ''), b[n].strip())
            if k in res or e[2] in ('breakingdown', 'ganryujima', 'k1_college', 'fighting_agent_war') or len({x[1] for x in dates[v] if x[0] == e[1]}) > 1:
                continue
            if re.fullmatch(r"[A-Za-z.'\- ]+", v) and len(v) < 8:
                continue
            c = collections.defaultdict(list)
            for u, d, _, raw, ctx in one.get(v, []):
                src = e[0] in srcs.get(u, ())
                if not src:
                    if d is None:
                        continue
                    dd = (D(e[1]) - d).days
                    nx = min((x[0] for x in dates[v] if x[0] >= (d - datetime.timedelta(3)).isoformat()), default='')
                    if not -3 <= dd <= 14 or nx != e[1] or RANK.search(ctx) or dd > 3 and re.search(r'result|/reports|gonkaku.jp/events|/event/', u):
                        continue
                g = gym(raw, b[n], '' if LOOSE else 'x')
                if g:
                    c[fold(g)].append((not src, g, u))
            if len(c) == 1:
                x = min(next(iter(c.values())))
                res[k] = (x[1], x[2], '大会の前後の記事の「名前（所属）」')
    for k, (g, u, why) in sorted(res.items()):
        print('\t'.join((*k, g, f'{u}（{why}。作業6）')))
    print(len(res), '人', file=sys.stderr)


if __name__ == '__main__':
    if args[:1] == ['fetch']:
        fetch()
    else:
        a = args[1:]
        out([x for x in a if x != '--no-history'], '--no-history' not in a)
