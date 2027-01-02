"""KOK（キング・オブ・ザ・キッズ。キッズ柔術の大会、king-of-kids.com）のトーナメント表（PDF）と公式結果から、試合を入れる（入賞者は fetchers/kok.py が入れる）（作業G 2026-12-15）

出典：https://king-of-kids.com/result.html の一覧 → 大会のページ（公式結果）と、その中の「トーナメント表・集合時間（PDF）」。
決まり（fetchers/bt_bracket.py と同じ）：
- 表のつながりと公式の順位の両方から勝ち負けがはっきり決まる試合だけを入れる（決勝＝優勝と準優勝、準決勝＝決勝に出た選手と3位の選手）。
  3人の区分は「1試合目の敗者が残りの1人と戦い、勝者どうしが決勝」。3位が1試合目の選手のときは3試合とも決まる。
- 順位に名前の無い選手の試合（1回戦・3位決定戦の相手など）は、欠場だったかもしれないので入れない。同じ所属どうしも入れない。
- 表と順位の名前・つながりが合わない区分は、区分ごと入れない。決まり手は出典に無いので空。
出す所：data/auto/kok_bracket/（events・bouts・gyms・mats・done.tsv）。build.py が読む。
自動：GitHub Actions の kok.yml（毎週火曜と、土・日・祝日の夜。入賞者の取り込み fetchers/kok.py のすぐ後）。pdfplumber が要る。
2026年9月の大会（DEGI KIDS 2026）からは、PDF ではなく大会のページそのものに表（選手の札「ENTRY」を左右の山に並べたもの）が載るので、webcharts() で読む。
  この形では、決勝は左の山と右の山の勝者どうし。3位決定戦は準決勝の敗者どうしなので、3位の選手は準決勝で自分の山から決勝に出た選手に負けている。
2026年12月の大会（キッズフェスティバル2026）からは「トーナメント結果」の公開ページ（tournament/?view=public）に試合ごとの勝者が書かれているので、
  public_event() で全部の試合（初戦・敗者復活戦・準決勝・3位決定戦・決勝）を入れる（同じ所属どうしは入れない。fetchers/kok_public.py。作業8 2027-01-02）。
入賞者（data/podium.tsv か data/auto/kok/podium.tsv）がまだ無い大会は、次の回にまた読む。
使い方：python3 fetchers/kok_bracket.py [--dry]        一覧の、まだ読んでいない大会だけ
        python3 fetchers/kok_bracket.py --files ページ.txt 表.pdf 住所   手元のファイルで試す（書かない）
"""
import collections, csv, datetime, hashlib, html, io, os, re, sys, time, unicodedata, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
import kok_public   # noqa: E402
OUT = os.path.join(ROOT, 'data', 'auto', 'kok_bracket')
TOP = 'https://king-of-kids.com/result.html'


def nk(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or '')).strip()


def fetch(u):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (japan-mma-record)'}), timeout=90).read()


def lines(h):
    h = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', h)
    h = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>|</td>|</th>|</span>', '\n', h)
    return [x for x in (nk(y) for y in html.unescape(re.sub(r'<[^>]+>', '', h)).split('\n')) if x]


DIV = re.compile(r'^[▼■●]*\s*(?:【(?!女子|男子)[^】]*】\s*)*(?:[(（【]?(女子|男子)[)）】]?\s*[|｜]?\s*)?(マイティーマイト|ピーウィー|ジュニア|ティーン|ジュブナイル)\s*(\d?)\s*(男子|女子)?\s*\|\s*■?\s*([^\s|]*帯)\s*\|\s*(.+?級)\s*\((.*?)(?:/\d+分)?\)')


def divname(l, sex=''):
    """「ピーウィー3|白帯|ライト級(-33.20kg/3分)」→ サイトの区分の書き方"""
    m = DIV.match(nk(l))
    if not m:
        return ''
    f = m[1] or m[4] or sex
    return f"{'女子' if f == '女子' else ''}{m[2]}{m[3]}{m[5]} {m[6]}（{m[7]}）"


def jname(s):
    """「鈴木 千咲子 スズキ チサコ」→ 鈴木千咲子（漢字・かなの名前の後ろの読みを外す）。カタカナだけの名前はそのまま「・」でつなぐ"""
    t = nk(s).split(' ')
    if re.search('[一-龥々ぁ-ん]', t[0]) or (len(t) > 1 and re.search('[一-龥々ぁ-ん]', t[1])):
        out = t[:1]
        for x in t[1:]:
            if re.fullmatch('[ァ-ヶー・]+', x) and (len(out) > 1 or (len(t) > len(out) + 1 and len(t) % 2 == 0)):
                break
            out.append(x)
        # 「加藤 真空 カトウ マヒロ」は2語ずつ。「栗原 レオ クリハラ レオ」のような名前もあるので、4語なら前の2語を名前にする
        if len(t) == 4:
            out = t[:2]
        return ''.join(out)
    return '・'.join(t)


def meta(L):
    """大会名・日付・会場"""
    t = next((x for x in L[:8] if re.search('20\\d\\d', x) and not x.startswith('http')), '')
    m = re.search(r'\[(20\d\d)\.(\d+)\.(\d+)\]', t)
    d = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else ''
    name = re.split(r'\s*[\[【|]|\s*公式結果', t)[0].strip('「」 ')
    venue = ''
    for i, x in enumerate(L[:-1]):
        if not d and re.fullmatch('大会日程|開催日|大会開催日|日程|日時', x):
            m = re.search(r'(20\d\d)年\s*(\d+)月\s*(\d+)日', L[i + 1])
            if m:
                d = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3]))
        if not venue and x == '会場':
            venue = re.split(r'[▼⟨]', L[i + 1])[0].strip()
    return name, d, venue


def podium(L):
    """公式結果の行から {(ノーギか, 区分): [(順位, 名前, 所属)]}。2つの書き方（【優 勝】の行／🥇の札）のどちらも読む"""
    out = collections.OrderedDict()
    div = sex = ''
    nogi = 0
    i = 0
    while i < len(L):
        l = L[i]
        if re.match('ノーギ部門', l) and len(l) < 14:
            nogi, sex = 1, ''
        elif re.match('道着部門', l) and len(l) < 14:
            nogi = 0
        elif re.match(r'[▼■]?\s*女\s*子(の部|\s*GIRLS)?$', l) and not (i and L[i - 1] in '🥇🥈🥉'):
            sex = '女子'
        elif re.match(r'[▼■]?\s*男\s*子(の部|\s*BOYS)?$', l) and not (i and L[i - 1] in '🥇🥈🥉'):
            sex = ''
        elif DIV.match(l):
            div = divname(l, sex)
        elif l in '🥇🥈🥉' and div:
            p = '🥇🥈🥉'.index(l) + 1
            c = [x for x in L[i + 1:i + 7]]
            dv = div
            if c and re.fullmatch(r'女\s*子', c[0]) and not dv.startswith('女子'):
                dv = '女子' + dv
            k = next((j for j, x in enumerate(c) if re.fullmatch(r'#\d+', x)), None)
            if k is not None and len(c) > k + 3:
                kana = bool(re.fullmatch('[ァ-ヶー・ ]+', c[k + 2]))
                nm = c[k + 1] if kana and re.search('[一-龥々ぁ-ん]', c[k + 1]) else c[k + 1]
                out.setdefault((nogi, dv), []).append((p, nm.replace(' ', '') if re.search('[一-龥々ぁ-ん]', nm) else nm.replace(' ', '・'), c[k + 3] if kana else c[k + 2]))
        else:
            m = re.match(r'【\s*(優\s*勝|準\s*優\s*勝|三\s*位|3\s*位)\s*】\s*(.+?)\s*\((.*)\)\s*$', l)
            if m and div:
                p = {'優': 1, '準': 2}.get(m[1][0], 3)
                out.setdefault((nogi, div), []).append((p, jname(m[2]), m[3].strip()))
        i += 1
    return out


def charts(pdf):
    """PDF → [(ノーギか, 区分, 選手の一覧[(y, 名前, 所属)], 敗者の枠の位置か None, 勝ち上がりの木か None)]"""
    import pdfplumber
    out = []
    sex = ''
    for pg in pdfplumber.open(pdf).pages:
        W = [dict(w, text=nk(w['text'])) for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=2)]
        ct = lambda w: (w['top'] + w['bottom']) / 2
        R = []
        for r in pg.rects + pg.curves:
            if r['x1'] - r['x0'] > 60 and 20 < r['bottom'] - r['top'] < 45:
                if not any(abs(r['top'] - q['top']) < 3 and abs(r['x0'] - q['x0']) < 3 for q in R):
                    R.append(r)
        # 見出しは同じ高さの文字をつなげて読む
        rows = []
        for w in sorted(W, key=lambda w: (round(ct(w)), w['x0'])):
            if rows and abs(rows[-1][0] - ct(w)) < 3:
                rows[-1][1].append(w)
            else:
                rows.append([ct(w), [w]])
        hd = []
        for y, ws in rows:
            t = ' '.join(w['text'] for w in sorted(ws, key=lambda w: w['x0']) if w['x0'] < pg.width * .75)
            t = re.sub(r'\s*\|\s*', '|', t)
            s = re.sub(r'[▼\s]', '', t)
            if s in ('女子の部', '男子の部'):
                hd.append((y, 'sex', '女子' if s[0] == '女' else ''))
            elif DIV.match(t):
                hd.append((y, 'div', t))
        hd.append((pg.height, 'end', ''))
        for i, (y0, k, t) in enumerate(hd[:-1]):
            if k == 'sex':
                sex = t
                continue
            y1 = hd[i + 1][0]
            B = sorted((r for r in R if y0 < (r['top'] + r['bottom']) / 2 < y1), key=lambda r: r['top'])
            if not B:
                continue
            x0 = min(r['x0'] for r in B)
            left = [r for r in B if abs(r['x0'] - x0) < 6]
            xr = max(r['x1'] for r in left)
            lose = [w for w in W if y0 < ct(w) < y1 and '敗者' in w['text'] and w['x0'] > xr + 20]   # 3位決定戦の枠
            xmax = min([w['x0'] for w in lose] + [pg.width]) - 25
            ent, slot = [], None
            for r in left:
                tx = [w for w in W if r['x0'] - 2 <= w['x0'] and w['x1'] <= r['x1'] + 4 and r['top'] - 1 < ct(w) < r['bottom'] + 1]
                rr = []
                for w in sorted(tx, key=lambda w: (ct(w), w['x0'])):
                    if rr and abs(rr[-1][0] - ct(w)) < 4:
                        rr[-1][1].append(w)
                    else:
                        rr.append([ct(w), [w]])
                txt = [nk(' '.join(w['text'] for w in sorted(q, key=lambda w: w['x0']))) for _, q in rr]
                yy = (r['top'] + r['bottom']) / 2
                if any('敗者' in x for x in txt):
                    slot = len(ent)
                elif txt and re.search('休憩|昼休み|表彰|予定', ''.join(txt).replace(' ', '')):   # 進行の枠
                    continue
                elif txt:
                    ent.append((yy, txt[0], ' '.join(txt[1:])))
            out.append((1 if 'ノーギ' in t else 0, divname(t, sex), ent, slot, vtree(pg, ent, xr, xmax, y0, y1) if slot is None and len(ent) > 2 else None))
    return out


def webcharts(h):
    """大会のページの中の表（「ENTRY」の札）→ charts() と同じ形。木は ('H', 左の山, 右の山)"""
    out = []
    h = re.sub(r'(?s)<!--.*?-->|<script.*?</script>|<style.*?</style>', '', h)
    tx = lambda x: nk(html.unescape(re.sub(r'<[^>]+>', '', x)))
    for b in re.split(r'<div class="fjtitks">', h)[1:]:
        hd, _, rest = b.partition('</div>')
        if 'ENTRY' not in rest:
            continue
        rest = re.split(r'3位決定戦', rest)[0]
        ent, side, slot, sex = [], [], None, []
        for c in re.split(r'(?=<div class="col[17]">)', rest)[1:]:
            lr = 0 if c.startswith('<div class="col1"') else 1
            for q in re.split(r'<div class="t_cell(?:_r)?">', c)[1:]:
                n = re.search(r'(?s)<h1>(.*?)</h1>', q)
                if not n:
                    continue
                if '敗者' in n[1]:
                    slot = len(ent) if slot is None and lr == 1 else 99
                    continue
                k = re.search(r'(?s)<h2>(.*?)</h2>', q)
                g = re.search(r'(?s)<span class="dsdfdsdfd">(.*?)</span>', q)
                ent.append((0, (tx(n[1]) + ' ' + tx(k[1] if k else '')).strip(), tx(g[1]) if g else ''))
                side.append(lr)
                sex.append('女' in tx((re.search(r'(?s)class="jjsijf_\w">(.*?)<', q) or ['', ''])[1]))
        L, R = [i for i, x in enumerate(side) if not x], [i for i, x in enumerate(side) if x]
        num = re.search(r'(\d+)名', tx(rest[:400]))
        if num and int(num[1]) != len(ent):   # 札の数が「○名」と合わない（書き方が変わった）
            slot, L = 99, []
        if len(ent) == 3 and slot is not None:
            slot = 2 if len(L) == 2 and slot in (2, 3) else 99   # 左の2人が1試合目、その敗者が右の1人と戦う
        if not ent:
            continue
        t = tx(re.sub(r'<span.*?</span>', '', hd))
        out.append((1 if 'ノーギ' in t else 0, divname(t, '女子' if sex and all(sex) else ''), ent, slot, ('H', L, R) if L and R and slot is None else None))
    return out


def nkey(s):
    s = nk(s).replace('(cid:8443)', '﨑').translate(str.maketrans('髙﨑齋齊邊邉濵', '高崎斎斉辺辺浜'))
    return re.sub(r'[\s・･=＝.\-ー]', '', s).lower()


def gkey(s):
    s = nkey(s)
    return re.sub('theblackbeltjapan', 'theblackbelt', re.sub('(柔術|柔術アカデミー|道場|bjj)$', '', s))


def same(chart, nm):
    """表の「加藤 真空 カトウ マヒロ」と公式結果の名前が同じか（「加藤マヒロ」のように名前だけ読みで書いた結果もある）"""
    a, b = nkey(chart), nkey(nm)
    if bool(b) and (a == b or nkey(''.join(nk(chart).split(' ')[:2])) == b or (len(b) >= 3 and a.startswith(b))):
        return True
    t = nk(chart).split(' ')
    return len(t) == 4 and nkey(t[0] + t[3]) == b or re.search('[一-龥]', chart) is not None and len(b) >= 5 and re.fullmatch('[ァ-ヶ]+', b) is not None and a.endswith(b)


def vtree(pg, ent, xr, xmax, y0, y1):
    """表の縦の線から勝ち上がりの木を作る（線の上と下の端に、選手の枠か前の試合がある）。作れなければ None"""
    V = []
    for o in pg.lines + pg.rects + pg.curves:
        pts = o.get('pts') or [(o['x0'], o['top']), (o['x1'], o['bottom'])]
        if pts[0] == pts[-1] and len(pts) > 2 and o['x1'] - o['x0'] > 2.5 or (o['x1'] - o['x0'] > 2.5 and o in pg.rects):   # 枠
            continue
        if o['x1'] - o['x0'] < 2.5 and o['bottom'] - o['top'] > 4:
            pts = [(o['x0'], o['top']), (o['x0'], o['bottom'])]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            if abs(a - c) < 2.5 and abs(b - d) > 4 and xr + 3 < a < xmax + 22 and y0 < min(b, d) and max(b, d) < y1:
                V.append([min(a, c), min(b, d), max(b, d)])
    V.sort()
    M = []
    for x, a, b in V:
        q = next((m for m in M if abs(m[0] - x) < 3 and a <= m[2] + 3 and b >= m[1] - 3), None)
        if q:
            q[1], q[2] = min(q[1], a), max(q[2], b)
        else:
            M.append([x, a, b])
    pool = [(e[0], i) for i, e in enumerate(ent)]
    for x, a, b in sorted(M):
        u = [p for p in pool if abs(p[0] - a) < 5]
        v = [p for p in pool if abs(p[0] - b) < 5]
        if len(u) != 1 or len(v) != 1 or u == v:
            return None
        pool = [p for p in pool if p not in (u[0], v[0])] + [((a + b) / 2, (u[0][1], v[0][1]))]
    return ('T', pool[0][1]) if len(pool) == 1 else None


def near(ent, nm, gym):
    """1字だけ違う名前（冨田／富田 など）。所属が同じで、ほかにいないときだけ"""
    import difflib
    c = [i for i, e in enumerate(ent) if gkey(e[2]) == gkey(gym) and len(nkey(nm)) >= 3 and difflib.SequenceMatcher(None, nkey(e[1])[:len(nkey(nm))], nkey(nm)).ratio() >= .6]
    return c if len(c) == 1 else []


def solve(ent, slot, tr, pod):
    """[(勝ち, 負け, 何回戦)] と、入れなかった理由。勝ち・負けは ent の番号"""
    n = len(ent)
    if n < 2:
        return [], '1人'
    pl = {}
    for p, nm, g in pod:
        c = [i for i, e in enumerate(ent) if same(e[1], nm)] or near(ent, nm, g)
        if len(c) != 1 or c[0] in pl:
            return [], '名前が合わない'
        pl[c[0]] = p
    ps = sorted(pl.values())
    if ps[:2] != [1, 2] or ps.count(1) > 1 or ps.count(2) > 1:
        return [], '1・2位がそろわない'
    at = {p: i for i, p in pl.items() if p < 3}
    third = [i for i, p in pl.items() if p == 3]
    if n == 2:
        return ([(at[1], at[2], '決勝')], '') if slot is None else ([], '読めない')
    if slot is not None:
        if n != 3 or slot != 2 or len(third) > 1:
            return [], '読めない'
        out = [(at[1], at[2], '決勝')]
        if third and third[0] < 2:
            l = third[0]
            out = [(1 - l, l, '1回戦'), (2, l, '2回戦')] + out
        return out, ''
    t = tr
    if not t:
        return [], '読めない'
    if t[0] == 'H':   # ページの中の表（webcharts）
        a, b = t[1:]
        if (at[1] in a) == (at[2] in a) or len(third) > 1:
            return [], '表と順位が合わない'
        return [((at[1] if (at[1] in a) == (th in a) else at[2]), th, '準決勝') for th in third] + [(at[1], at[2], '決勝')], ''
    a, b = leaves(t[1][0]), leaves(t[1][1])
    if (at[1] in a) == (at[2] in a):
        return [], '表と順位が合わない'
    out = []
    for th in third:   # 3位は準決勝で、自分の山から決勝に出た選手に負けている
        f = at[1] if (at[1] in a) == (th in a) else at[2]
        half = t[1][0] if th in a else t[1][1]
        if isinstance(half, int):
            return [], '表と順位が合わない'
        u, v = leaves(half[0]), leaves(half[1])
        if (th in u) == (f in u):   # 準決勝より前で当たる位置（準決勝の相手の欠場など）
            return [], '表と順位が合わない'
        out.append((f, th, '準決勝'))
    return out + [(at[1], at[2], '決勝')], ''


def leaves(t):
    return [t] if isinstance(t, int) else leaves(t[0]) + leaves(t[1])


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def event(h, pdf, url):
    """1大会を読む。{ノーギか: (大会名, 日付, 会場, 入賞者の行, 試合)} と数"""
    L = lines(h)
    name, date, venue = meta(L)
    pod = podium(L)
    ds = lambda d: re.sub('（.*', '', d)   # 区分は（体重）の前までで合わせる
    st = collections.Counter()
    done = read(os.path.join(ROOT, 'data', 'podium.tsv')) + read(os.path.join(ROOT, 'data', 'auto', 'kok', 'podium.tsv')) if not hasattr(event, 'pod') else event.pod
    event.pod = done
    out = {}
    mixed = []
    for ng in (0, 1):
        ex = [r for r in done if r['promotion'] == 'kok' and r['source_url'].rstrip('/') == url.rstrip('/') and ('ノーギ' in r['event_name_ja']) == bool(ng)]
        if not ex:   # 入賞者がまだ入っていない
            continue
        nm, dt, vn = ex[0]['event_name_ja'], ex[0]['date'], ex[0]['venue']
        P = collections.OrderedDict()   # サイトの入賞者で合わせる
        for r in ex:
            P.setdefault(r['division'], []).append((int(r['place'] or 9), r['name_ja'] or r['name_en'], r['team']))
        Q = collections.Counter(ds(d) for d in P)
        P = {(ds(d) if Q[ds(d)] == 1 else d): (d, v) for d, v in P.items()}
        bouts = []
        for g, d, ent, slot, tr in webcharts(h) or (charts(pdf) if pdf else []):
            if g != ng:
                continue
            if d not in P and ds(d) not in P:
                st['結果に無い区分' if len(ent) > 1 else '1人'] += 1
                continue
            divname0 = d
            d, pd = P[d] if d in P else P[ds(d)]
            bs, why = solve(ent, slot, tr, pd)
            if why and sum(x[0] == 1 for x in pd) > 1:   # 男子と女子の同じ名前の区分が1つにまとまっている入賞者：優勝から次の優勝の前までを1組にして、名前の合う組を使う
                g2 = []
                for x in pd:
                    if x[0] == 1:
                        g2.append([])
                    if g2:
                        g2[-1].append(x)
                for q in g2:
                    b2, w2 = solve(ent, slot, tr, q)
                    if not w2 or w2 == '読めない':
                        bs, why, pd = b2, w2, q
                        mixed.append((ng, d, divname0, [x[1] for x in q]))
                        d = divname0
                        break
            if why:
                st[why] += 1
                if '--show' in sys.argv and why != '1人':
                    print('  ', why, d, [e[1:] for e in ent], slot, bool(tr), pd)
                continue
            st['区分'] += 1
            for w, l, lab in bs:
                pw, plz = [next((p, a, t) for p, a, t in pd if same(ent[i][1], a) or near(ent, a, t) == [i]) for i in (w, l)]
                if gkey(pw[2]) == gkey(plz[2]):
                    st['同門'] += 1
                    continue
                (a, ta), (b, tb) = pw[1:], plz[1:]
                bouts.append(dict(div=d, lab=lab, a=a, b=b, ta=ta, tb=tb))
        out[ng] = (nm, dt, vn, bouts)
        st['試合'] += len(bouts)
    event.mixed = mixed
    if st['名前が合わない'] > max(3, st['区分']):   # 前の大会の表につながったままのとき（DEGI KIDS 2026 のページの PDF は5月の大会の表）
        out = {g: (*v[:3], []) for g, v in out.items()}
        st['別の大会の表'] = 1
    return out, st


def gk2(s):
    """所属の同じか見る鍵。KOK の公開ページは同じジムを「BJA NOBUSHI」「BJA野武士」「野武士」と書き分けるので1つに（作業8 2027-01-02）"""
    return re.sub('^bja', '', gkey(s).replace('nobushi', '野武士'))


def public_event(page, url):
    """「トーナメント結果」の公開ページ（fetchers/kok_public.py）→ event() と同じ形。勝者が書かれた試合を全部入れる（同じ所属どうしは入れない）。
    大会名・日付・会場は入賞者（kok.py が同じページの表彰者から入れたもの）から取る。入賞者がまだ無ければ読まない（作業8 2027-01-02）"""
    done = read(os.path.join(ROOT, 'data', 'podium.tsv')) + read(os.path.join(ROOT, 'data', 'auto', 'kok', 'podium.tsv'))
    st = collections.Counter()
    out = {}
    secs = kok_public.sections(page)
    for ng in (0, 1):
        ex = [r for r in done if r['promotion'] == 'kok' and r['source_url'].rstrip('/') == url.rstrip('/') and ('ノーギ' in r['event_name_ja']) == bool(ng)]
        if not ex:
            continue
        nm, dt, vn = ex[0]['event_name_ja'], ex[0]['date'], ex[0]['venue']
        bouts = []
        for sec in secs:
            if sec['nogi'] != bool(ng):
                continue
            st['区分'] += 1
            for no, lab, (a, ta), (b, tb) in sec['bouts']:
                if ta and tb and gk2(ta) == gk2(tb):
                    st['同門'] += 1
                    continue
                bouts.append(dict(div=sec['division'], lab=lab, a=a, b=b, ta=ta, tb=tb))
        out[ng] = (nm, dt, vn, bouts)
        st['試合'] += len(bouts)
    return out, st


def add(f, rows):
    if not rows:
        return
    cols = open(os.path.join(ROOT, 'data', 'bjj_reports', f + '.tsv'), encoding='utf-8').readline().rstrip('\n').split('\t')
    p = os.path.join(OUT, f + '.tsv')
    new = not os.path.exists(p)
    with open(p, 'a', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, cols, delimiter='\t', lineterminator='\n', restval='', extrasaction='ignore')
        if new:
            w.writeheader()
        w.writerows(rows)


def save(url, pdfurl, res):
    n = 0
    for ng, (nm, dt, vn, bouts) in res.items():
        eid = 'j' + hashlib.md5(f'kok|{dt}|{nm}'.encode()).hexdigest()[:8]
        if not bouts:
            continue
        add('events', [dict(event_id=eid, promotion='kok', date=dt, name=nm, venue=vn, sources=(pdfurl + ' ' + url).strip())])
        add('bouts', [dict(event_id=eid, match_no=i + 1, fighter1=b['a'], fighter2=b['b'], winner=1, weight=b['div'], rule='グラップリング' if ng else '柔術') for i, b in enumerate(bouts)])
        add('gyms', [dict(event_id=eid, match_no=i + 1, name=x, gym=t, source=url) for i, b in enumerate(bouts) for x, t in ((b['a'], b['ta']), (b['b'], b['tb'])) if t])
        add('mats', [dict(date=dt, fighter1=b['a'], fighter2=b['b'], division=b['div'], label=b['lab']) for b in bouts])
        n += len(bouts)
    p = os.path.join(OUT, 'done.tsv')
    new = not os.path.exists(p)
    with open(p, 'a', encoding='utf-8') as h:
        h.write(('url\tdate\tbouts\n' if new else '') + f"{url}\t{next(iter(res.values()))[1]}\t{n}\n")


def entries(h, url, date):
    """大会のページのエントリーリスト（「漢字 名前<span class="mahodon">カナ</span>…区分」と所属）を data/auto/kok_entries/entrants.tsv に足す。
    fetchers/en_links.py が、読みと所属として ASJJF などのローマ字のキッズをつなぐのに使う（作業10 2026-12-25）"""
    rows = []
    for m in re.finditer(r'<td class="td_white_mono puretan">(.*?)</td>\s*<td class="td_white_mono revicutt">(.*?)</td>', h, re.S):
        a, g = m[1], html.unescape(re.sub('<[^>]+>', '', m[2])).strip()
        nm = html.unescape(re.sub(r'<span.*', '', a, flags=re.S)).strip()
        kn = re.search(r'class="mahodon">(.*?)</span>', a)
        dv = re.findall(r'class="raotoge">(.*?)</span>', a)
        rows.append((date, url.rstrip('/').rsplit('/', 1)[-1], nm, kn[1].strip() if kn else '', dv[-1] if dv else '', g, url))
    # 2026年9月の大会（DEGI KIDS 2026）からの選手の札「ENTRY」：<h1>名前</h1><h2>カナ</h2><span class="dsdfdsdfd">所属</span>
    for m in re.finditer(r'<h1>([^<]+)</h1>\s*<h2>([^<]*)</h2>\s*<span class="dsdfdsdfd">([^<]*)</span>', h):
        r = (date, url.rstrip('/').rsplit('/', 1)[-1], html.unescape(m[1]).strip(), html.unescape(m[2]).strip(), '', html.unescape(m[3]).strip(), url)
        if r not in rows:
            rows.append(r)
    if not rows:
        return 0
    d = os.path.join(ROOT, 'data', 'auto', 'kok_entries')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'entrants.tsv')
    have = {tuple(r.values()) for r in read(p)}
    new = not os.path.exists(p)
    with open(p, 'a', encoding='utf-8') as f:
        if new:
            f.write('date\tevent\tname\tkana\tdivision\tgym\tsource_url\n')
        for r in rows:
            if r not in have:
                f.write('\t'.join(x.replace('\t', ' ') for x in r) + '\n')
    return len(rows)


def main():
    dry = '--dry' in sys.argv
    os.makedirs(OUT, exist_ok=True)
    done = {r['url'] for r in read(os.path.join(OUT, 'done.tsv'))}
    if '--files' in sys.argv:
        i = sys.argv.index('--files')
        pg, pdf, url = sys.argv[i + 1:i + 4]
        jobs = [(url, open(pg, encoding='utf-8').read(), pdf if os.path.exists(pdf) else None, sys.argv[i + 4] if len(sys.argv) > i + 4 and sys.argv[i + 4] != '--save' else '')]
        dry = '--save' not in sys.argv
    else:
        jobs = []
        h = fetch(TOP).decode('utf-8', 'replace')
        seen = []
        for u in re.findall(r'href="(comp/[a-z0-9_]+/)', h):
            u = urllib.parse.urljoin(TOP, u)
            if u in seen or u in done:
                continue
            seen.append(u)
            t = fetch(u).decode('utf-8', 'replace')
            m = re.search(r'href="([^"]*tournament[^"]*\.pdf)"', t)
            pu = urllib.parse.urljoin(u, m[1]) if m else ''
            b = None
            if pu:
                try:
                    b = io.BytesIO(fetch(pu))
                except Exception as e:
                    print('PDF が読めない', pu, e)
                    pu = ''
            jobs.append((u, t, b, pu))
    for u, t, b, pu in jobs:
        pub = ''
        if kok_public.link(t):   # 2026年12月の大会からの「トーナメント結果」の公開ページ（勝者が書いてある）
            try:
                pub = fetch(u.rstrip('/') + '/tournament/?view=public').decode('utf-8', 'replace')
            except Exception as e:
                print('トーナメント結果のページが読めない', u, e)
        if pub:
            res, st = public_event(pub, u)
            pu = u.rstrip('/') + '/tournament/?view=public'
        else:
            res, st = event(t, b, u)
        if not res or any(not v[1] for v in res.values()):
            print(u, '入賞者がまだ入っていないか、日付が読めない', {k: v[:3] for k, v in res.items()})
            continue
        date = next(iter(res.values()))[1]
        print(u, {k: (v[0], v[1], v[2], '試合', len(v[3])) for k, v in res.items()}, dict(st))
        # 表の無い大会は、あとから表が出るかもしれないので14日は待つ
        web = bool(webcharts(t)) or bool(pub)
        if web and not pub:   # ページの PDF は前の大会の表のことがある（DEGI KIDS 2026）
            pu = ''
        if not pu and not web and datetime.date.today() - datetime.date.fromisoformat(date) < datetime.timedelta(14):
            continue
        if not dry:
            save(u, pu, res)
            print('エントリーリスト', entries(t, u, date))


if __name__ == '__main__':
    main()
