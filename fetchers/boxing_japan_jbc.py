#!/usr/bin/env python3
"""日本タイトルマッチ・OPBF 東洋太平洋タイトルマッチを JBC（日本ボクシングコミッション）の公式「試合報告書」の PDF から読む（作業5 2026-12-21）。
読み方は作業2 の fetchers/boxing_shinjinou_jbc.py の read_pdf をそのまま使う（R の欄だけ 2桁〔10・12〕も読めるよう左に広げる）。

  python3 fetchers/boxing_japan_jbc.py parse <フォルダ> [<フォルダ>…]
      … textdump.yml で取った報告書の PDF（jbc.or.jp/result/ の各興行。2024年1月から）を読み、data/boxing_japan/jbc.tsv を作る。
        見出しの「日本〇〇級タイトルマッチ」「ＯＰＢＦ東洋太平洋〇〇級王座決定戦」など（ユース・WBO アジアパシフィックだけのものは読まない）
        ごとに、その興行でその階級の試合のうち R の数がいちばん多い試合（1つに決まるときだけ）をタイトルマッチとする。
        urls.tsv（ファイル名→URL）か、同じフォルダの *.log（textdump のログ。URLS: の行）から出典の URL を引く。
  python3 fetchers/boxing_japan_jbc.py monthly <フォルダ> [<フォルダ>…]
      … 月ごとの報告書（YYMM.pdf。2006年7月〜2023年12月、textdump の run は HANDOVER.md）から、日本王座・OPBF・世界戦の試合を読み、jbc.tsv の
        読んだ日の行を作り直す（ほかの日の行は残す）。見出しにタイトルマッチのある興行と、いまの表（bouts.tsv）に同じ日・同じ選手の試合があるもの。
        名前は、表に同じ試合があれば表の書き方にする（報告書の外国人の名前の書き方が表と違っても当たるように）。表と合わない試合・日付の違う試合・
        タイトルマッチでない試合（契約体重・R の数）を最後に出す（作業5 2026-12-21 8回目）。
  python3 fetchers/boxing_japan_jbc.py fetch <フォルダ>
      … jbc.or.jp/result/ の最近4週間の興行の報告書を取る。毎週の boxing_wiki.yml が fetch → monthly → boxing_japan.py parse の順に動かし、
        新しい日本王座・OPBF の試合（見出しから1つに決まるもの）を new_rows() で表に足す。
  boxing_japan.py parse は最後に apply() で jbc.tsv を当てる：同じ日・同じ階級・両方の選手の名前が同じ試合の、会場と所属（gym1・gym2）が空なら埋める
  （勝敗・日付は変えない。勝敗の食い違いは表に出すだけ）。勝敗が合う試合は、決まり手・R・時間を報告書にそろえる。
"""
import csv, glob, os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_shinjinou_jbc as J   # noqa: E402

ROOT = J.ROOT
OUT = os.path.join(ROOT, 'data', 'boxing_japan', 'jbc.tsv')
COLS = ['kind', 'date', 'venue', 'fighter1', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'gym1', 'gym2', 'url']


def wn(s):
    return (s or '').replace('・', '').replace('ウエ', 'ウェ')


WN = '|'.join(sorted({wn(v) for v in J.WCLS.values()}, key=len, reverse=True))
TT = re.compile(r'(女子)?((?:日本|OPBF東洋太平洋|WBOアジアパシフィック)+)(女子)?(暫定)?(' + WN + r')級(暫定)?(タイトルマッチ|王座決定戦|王座統一戦)')
W2 = {wn(v): v for v in J.WCLS.values()}


def titles(hs):
    h = wn(unicodedata.normalize('NFKC', hs).replace(' ', '').replace('\u3000', ''))
    out = []
    for m in TT.finditer(h):
        if 'ユース' in h[max(0, m.start() - 4):m.start()]:
            continue
        for kind in [k for k, n in (('japan', '日本'), ('opbf', 'OPBF')) if n in m[2]]:
            out.append({'kind': kind, 'w': m[5], 'fem': bool(m[1] or m[3]), 'interim': bool(m[4] or m[6]), 'type': m[7]})
    return out


def clean_gym(g):
    """報告書の所属の欄（ランキングの文字が混ざることがある）。混ざっていないものだけ。"""
    g = re.sub(r'[\s※]+', '', g or '')
    if not g or re.search(r'級|位|チャンピオン|王者|OPBF|WBO|WBA|WBC|IBF', g):
        return ''
    g = unicodedata.normalize('NFKC', g).replace('･', '・')   # 全角の英字・数字（ＢＭＢ→BMB）。2行に分かれて字の順が崩れるものは今までの書き方に（作業5 2026-12-21 8回目）
    return {'KW&': 'K&W', 'J関門APAN': '関門JAPAN', '竹原慎&二畑山隆則': '竹原慎二&畑山隆則', '又': '勝又', '輝': '勝輝', 'ワタNCナベ': 'ワタナベ', 'USA': 'アメリカ'}.get(g, g)


def clean_name(n):
    n = J.clean_name(n or '')
    if re.search(r'級|位|チャンピオン|OPBF|WBO|WBA|WBC|IBF', n):
        return ''
    return n


def url_map(srcs):
    um = {}
    for s in srcs:
        u = os.path.join(s, 'urls.tsv')
        if os.path.exists(u):
            for ln in open(u, encoding='utf-8'):
                p = ln.rstrip('\n').split('\t')
                if len(p) == 2:
                    um[p[0]] = p[1]
        for lg in glob.glob(os.path.join(s, '*.log')) + glob.glob(os.path.join(os.path.dirname(s.rstrip('/')), '*.log')):
            for ln in open(lg, encoding='utf-8', errors='replace'):
                m = re.search(r'URLS: (.*)$', ln)
                if m:
                    for x in m[1].split():
                        um[re.sub(r'[^A-Za-z0-9]+', '_', x)[-120:]] = re.sub(r'\?[nm]=\d+$', '', x)
                    break
    return um


def parse(srcs):
    _c = J.col
    J.col = lambda sp, y, x0, x1, a=0, b=99: _c(sp, y, 40 if (x0, x1) == (44, 60) else x0, x1, a, b)
    um = url_map(srcs)
    rows, seen, bad = [], set(), 0
    for s in srcs:
        for f in sorted(glob.glob(os.path.join(s, '*.pdf'))):
            try:
                date, venue, head, bouts = J.read_pdf(f)
            except Exception as e:   # noqa: BLE001
                print('?? 読めない', f, e)
                continue
            if not date or (date, venue) in seen:
                continue
            seen.add((date, venue))
            base = os.path.basename(f)[:-4]
            url = um.get(base) or um.get(base + '.pdf') or 'https://jbc.or.jp/result/'
            hn = wn(unicodedata.normalize('NFKC', ' '.join(head)).replace(' ', ''))
            for t in titles(' '.join(head)):
                world = bool(re.search(r'世界(?:女子)?(?:暫定)?' + t['w'] + '級', hn))   # 同じ階級の世界戦がある興行は、どちらの試合か R の数では決まらない
                cand = [b for b in bouts if wn(J.WCLS.get(b['cls'], '')) == t['w'] and re.fullmatch(r'\d{1,2}', b['rnds'] or '')]
                if not cand:
                    print('?? 試合が見つからない', date, venue, t)
                    bad += 1
                    continue
                mx = max(int(b['rnds']) for b in cand)
                top = [b for b in cand if int(b['rnds']) == mx]
                if mx < 6:
                    bad += 1
                    continue
                if world:
                    top = [b for b in cand if int(b['rnds']) >= 8]
                for b in top:
                    o = one(b, t, date, venue, url, len(top) > 1 or world)
                    if o:
                        rows.append(o)
    rows.sort(key=lambda o: (o['date'], o['kind'], o['weight']))
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in rows:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ') for c in COLS) + '\n')
    print('JBC の報告書のタイトルマッチ', len(rows), '（候補が2つ以上で「（候補）」と書いたものを含む）', '読めずに外した', bad)


# ---- 月ごとの報告書（作業5 2026-12-21 8回目） ----
CLS2 = dict(J.WCLS, **{'A': 'アトム', 'L.Mm': 'アトム', 'M.F': 'ミニマム'})
W3 = {wn(v): v for v in CLS2.values()}


def judge4(sp, y):
    """3人のジャッジの点。海外の審判の入る試合はジャッジの欄が1つ左（x=661）から始まる。"""
    res = []
    for jx in (661, 703, 745, 787):
        nums = sorted((x, int(t)) for x, yy, x1, sz, t in sp if y - 14 <= yy <= y + 21 and re.fullmatch(r'\d{2,3}', t) and jx - 3 <= x <= jx + 22)
        if len(nums) == 2:
            res.append((nums[0][1], nums[1][1]))
    return res if len(res) == 3 else []


def longname(sp, y, x0, x1):
    """字の小さい長い名前（外国人など）。ランキングの行は欄の左端から、名前の行はそれより 13 右から始まる。"""
    q = sorted((yy, x, t) for x, yy, xe, sz, t in sp if y - 14 <= yy <= y + 24 and x0 <= x < x1 and sz >= 4)
    ls = []
    for yy, x, t in q:
        if ls and yy - ls[-1][0] <= 1.5:
            ls[-1][1].append((x, t))
        else:
            ls.append([yy, [(x, t)]])
    base = 141 if x0 < 300 else 426
    out = [''.join(t for x, t in sorted(l)) for _, l in ls if abs(min(x for x, _ in l) - base - 13) <= 0.3]   # 名前はいつも欄の左から 13 の所に始まる
    return ''.join(s for s in out if not re.search(r'級|位|チャンピオン|王者|OPBF|\d', s))


def read_month(f):
    """月ごとの PDF 1つ → [(date, venue, head, bouts, url)]。"""
    _c, _j, _u = J.col, J.judge, J.month_url(f)

    def col(sp, y, x0, x1, a=0, b=99):
        r = _c(sp, y, 40 if (x0, x1) == (44, 60) else x0, x1, a, b)
        if (x0, x1) in ((146, 220), (430, 505)) and a == 9.5 and not ''.join(r).strip():
            return [longname(sp, y, x0 - (5 if x0 == 146 else 0), x1)]
        return r
    _s = J.spans

    def spans(page):   # タイトルマッチの多い興行の見出しは字が小さい（9 未満）ので、読めるように大きさを 9 にする
        sp = _s(page)
        hd = [q for q in sp if 200 <= q[0] < 650 and 35 <= q[1] < 115 and q[3] < 9 and re.search('タイトル|決定戦|統一戦|級|印', q[4])]
        if hd and not any(200 <= q[0] < 650 and 35 <= q[1] < 115 and q[3] >= 9 for q in sp):
            sp = [q[:3] + (9,) + q[4:] if q in hd else q for q in sp]
        return sp
    J.col, J.judge, J.spans = col, judge4, spans
    try:
        return [(d, v, h, b, _u) for d, v, h, b in J.events(f) if d and b]
    finally:
        J.col, J.judge, J.spans = _c, _j, _s


def heads2(head):
    """見出し → [(団体の種類の一覧, 階級, 女子か, 種類, 暫定か, 世界の団体)]。ユース・挑戦者決定戦は読まない。"""
    h = wn(unicodedata.normalize('NFKC', ''.join(head)).replace(' ', '').replace('\u3000', '')).replace('ライトミニマム', 'アトム').replace('ミニフライ', 'ミニマム')
    out, p = [], 0
    for m in re.finditer(r'(タイトルマッチ|王座決定戦|王座統一戦)', h):
        c = re.split(r'挑戦者決定戦|[○●◎△]印[=＝]?', h[p:m.start()])[-1]
        p = m.end()
        ws = re.findall('(' + '|'.join(sorted(W3, key=len, reverse=True)) + ')級', c)
        if not ws or 'ユース' in c:
            continue
        ks = [k for k, x in (('japan', r'(?<![東西中部])日本'), ('opbf', 'OPBF|東洋太平洋'), ('world', '世界')) if re.search(x, c)]
        out.append((ks, ws[-1], '女子' in c, m[1], '暫定' in c, re.findall('WBA|WBC|IBF|WBO(?!女子ア|ア)', c) if 'world' in ks else []))
    return out


def tables():
    R = lambda *p: J.read_tsv(os.path.join(ROOT, 'data', *p))
    ev = {e['sb_id']: e for e in R('boxing', 'events.tsv')}
    T = {'japan': R('boxing_japan', 'bouts.tsv'), 'opbf': R('boxing_opbf', 'bouts.tsv'), 'world': R('boxing', 'bouts.tsv')}
    for r in T['world']:
        r['date'] = ev[r['sb_id']]['date']
    return T


def monthly(srcs):
    import difflib
    T = tables()
    names = {J.nk(r['wrong']): J.nk(r['right']) for r in J.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'names.tsv'))}
    for r in J.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')) + [{'name': '太尊康輝', 'to': '帝尊康輝'}]:   # リングネーム・書き方の違う同じ人
        names.setdefault(J.nk(r['name']), J.nk(r['to']))
    key = lambda n: names.get(J.nk(n), J.nk(n))
    sim = lambda a, b: 1 if a and a == b else difflib.SequenceMatcher(None, a, b).ratio()
    rows, days, months, hit, msgs = [], set(), set(), set(), []
    um = url_map(srcs)
    fs = {os.path.basename(f): f for s in srcs for f in glob.glob(os.path.join(s, '*.pdf'))}
    got = set()
    for f in sorted(fs.values()):
        base = os.path.basename(f)[:-4]
        for date, venue, head, bouts, url in read_month(f):
            k0 = (date, venue, len(bouts), bouts[0]['n1'], bouts[-1]['n1'])   # 同じ日・同じ会場に昼と夜の2興行がある日がある
            if k0 in got:   # 同じ報告書を別の住所で2回取ったもの
                continue
            got.add(k0)
            url = url or um.get(base) or um.get(base + '.pdf') or 'https://jbc.or.jp/result/'
            days.add(date)
            months.add(date[:7])
            hs = heads2(head)
            for b in bouts:
                b['w'] = CLS2.get(b['cls'], '')
                b['R'] = int(b['rnds']) if re.fullmatch(r'\d{1,2}', b['rnds'] or '') else 0
                b['k'] = (key(clean_name(b['n1'])), key(clean_name(b['n2'])))
            took = set()
            for kind in T:
                for r in T[kind]:
                    if r['date'] != date:
                        continue
                    k = (key(r['fighter1']), key(r['fighter2']))
                    best = max(((max(sim(k[0], b['k'][0]) + sim(k[1], b['k'][1]), sim(k[0], b['k'][1]) + sim(k[1], b['k'][0])), i) for i, b in enumerate(bouts)), default=(0, 0))
                    b = bouts[best[1]]
                    if best[0] < 1 and not (best[0] >= .8 and b['w'] and wn(b['w']) + '級' == wn(r['weight']) and b['R'] >= 6):
                        continue
                    sw = sim(k[0], b['k'][1]) + sim(k[1], b['k'][0]) > sim(k[0], b['k'][0]) + sim(k[1], b['k'][1])
                    q = dict(b, n1=r['fighter2' if sw else 'fighter1'], n2=r['fighter1' if sw else 'fighter2'])
                    took.add((kind, best[1]))
                    hit.add(id(r))
                    if not b['w'] and re.fullmatch(r'[\d.]+kg', b['cls']) or b['R'] < (6 if '女子' in r['title'] or b['R'] == 6 and b['w'] else 10) and '女子' not in r['title']:
                        msgs.append(f"タイトルマッチでないかもしれない {kind} {date} {r['fighter1']} {r['fighter2']} {b['cls']} {b['R']}R {r['title']}")
                    elif b['w'] and wn(b['w']) + '級' != wn(r['weight']):
                        msgs.append(f"階級が違う {kind} {date} {r['fighter1']} {r['fighter2']} {b['w']}級 {r['title']}")
                    o = one(q, {'kind': 'japan' if kind == 'world' else kind, 'w': '', 'fem': False, 'interim': False, 'type': ''}, date, venue, url, False)
                    if o:
                        rows.append(dict(o, kind=kind, title=r['title'], weight=r['weight'], fighter1=q['n1'], fighter2=q['n2']))
            for ks, w, fem, typ, interim, orgs in hs:   # 見出しにあって表に無いタイトルマッチ
                for kind in ks:
                    cand = [(i, b) for i, b in enumerate(bouts) if wn(b['w']) == w and b['R'] >= 6]
                    if any((kind, i) in took for i, b in cand) or not cand:
                        continue
                    mx = max(b['R'] for _, b in cand)
                    for i, b in cand:
                        if b['R'] == mx:
                            msgs.append(f"表に無い {kind} {date} {venue} {clean_name(b['n1'])} {clean_name(b['n2'])} {b['R']}R {''.join(orgs)} {w}級{'女子' if fem else ''}{typ}")
                            o = one(b, {'kind': 'japan' if kind == 'world' else kind, 'w': '', 'fem': fem, 'interim': interim, 'type': typ}, date, venue, url, True)
                            if o:
                                o['title'] = {'japan': '日本', 'opbf': 'OPBF東洋太平洋', 'world': '・'.join(orgs)}[kind] + ('女子' if fem else '') + ('世界' if kind == 'world' else '') + W3[w] + '級' + ('暫定' if interim else '') + typ + ('（新）' if sum(q['R'] == mx for _, q in cand) == 1 and mx >= (6 if fem else 10) and o['winner'] and o['method'] and o['fighter1'] and o['fighter2'] and kind != 'world' else '（候補）')
                                rows.append(dict(o, kind=kind, weight=W3[w] + '級'))
    for kind in T:
        for r in T[kind]:
            if r['date'][:7] in months and id(r) not in hit:
                msgs.append(f"報告書に無い（海外・日付の違い・報告書の抜け） {kind} {r['date']} {r.get('venue', '')} {r['fighter1']} {r['fighter2']} {r['title']}")
    # 前の回に「（新）」で足した試合は、次の回には表（bouts.tsv）にあるので見出しの読みでなく表の行として読まれ、印が消えて
    # 次の parse で表から落ちていた（2026-12-23 柴田尊文 vs 小林孝彦。作業5 2026-12-30 35回目）。前の回の印を残す
    old = {(r['kind'], r['date'], frozenset((J.nk(r['fighter1']), J.nk(r['fighter2'])))) for r in J.read_tsv(OUT) if r['title'].endswith('（新）')}
    for r in rows:
        if (r['kind'], r['date'], frozenset((J.nk(r['fighter1']), J.nk(r['fighter2'])))) in old and not re.search(r'（(?:新|候補)）$', r['title']):
            r['title'] += '（新）'
    keep = [r for r in J.read_tsv(OUT) if r['date'] not in days]
    rows = sorted(keep + rows, key=lambda o: (o['date'], o['kind'], o['weight'], o['fighter1']))
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in rows:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ') for c in COLS) + '\n')
    print('\n'.join(sorted(msgs)))
    print('jbc.tsv', len(rows), '試合（前からの分', len(keep), '）')


def fetch(out, days=28):
    """JBC の「試合結果」（jbc.or.jp/result/）の最近の興行の報告書の PDF を <out> に取る（毎週の boxing_wiki.yml。作業5 2026-12-21 8回目）。断られたら（403・429）そこでやめ、取れた分だけにする。"""
    import datetime, time, urllib.error, urllib.parse, urllib.request
    os.makedirs(out, exist_ok=True)
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()

    def get(u):
        time.sleep(4)
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (japan-mma-record.github.io)'}), timeout=60) as r:
            return r.read()
    n, um = 0, open(os.path.join(out, 'urls.tsv'), 'w', encoding='utf-8')
    try:
        for pg in ('', 'page/2/', 'page/3/'):
            links = dict.fromkeys(re.findall(r'href="(https://jbc\.or\.jp/20[^"]+)"', get('https://jbc.or.jp/result/' + pg).decode('utf-8', 'replace')))
            old = 0
            for u in links:
                m = re.search(r'/(\d{4})年(\d+)月(\d+)日', urllib.parse.unquote(u))
                if not m:
                    continue
                d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
                if d < since:
                    old += 1
                    continue
                b = get(u)
                if not b.startswith(b'%PDF'):   # ページに PDF へのリンクだけがある興行
                    q = [x for x in re.findall(r'"(https://jbc\.or\.jp/wp_jbc/wp-content/uploads/20[^"]+\.pdf)', b.decode('utf-8', 'replace')) if re.search('kekka|resul|resal', x, re.I)]
                    if not q:
                        print('報告書の PDF が無い', u)
                        continue
                    b = get(q[0])
                n += 1
                fn = f'{d}_{n:03d}'
                open(os.path.join(out, fn + '.pdf'), 'wb').write(b)
                um.write(fn + '\t' + u + '\n')
            if old:
                break
    except (urllib.error.URLError, OSError) as e:
        print('JBC のページが読めないので、取れた分だけにする', e)
    um.close()
    print('JBC の報告書', n, '興行（', since, 'から）')


def new_rows(out, kind, country):
    """jbc.tsv の「（新）」の試合（見出しのタイトルマッチで、まだ記事の戦績表にも手の表にも無いもの。その階級でいちばん R の多い試合が1つだけのとき）を足す。
    OPBF はどちらかが日本のジムの試合だけ。記事に載れば、同じ日の同じ選手の試合があるので足さない。作業5 2026-12-21 8回目"""
    n = 0
    if not os.path.exists(OUT):
        return out
    spell = {J.nk(o['fighter' + i]): o['fighter' + i] for o in out for i in '12'}
    for r in J.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')):
        if J.nk(r['to']) in spell:
            spell.setdefault(J.nk(r['name']), spell[J.nk(r['to'])])
    import datetime
    day = lambda s: datetime.date.fromisoformat(s)
    for j in J.read_tsv(OUT):
        if j['kind'] != kind or not j['title'].endswith('（新）') or j['date'] < '2026-12-21':
            continue
        f = [spell.get(J.nk(j['fighter' + i]), j['fighter' + i]) for i in '12']
        if any(abs((day(o['date']) - day(j['date'])).days) <= 3 and {J.nk(o['fighter1']), J.nk(o['fighter2'])} & {J.nk(x) for x in f} for o in out if len(o['date']) == 10):
            continue
        if kind == 'opbf' and not any(j['gym' + i] and j['gym' + i] not in country and '/' not in j['gym' + i] for i in '12'):
            continue
        w = f[0] if j['winner'] == '1' else f[1] if j['winner'] == '2' else ''
        out.append({c: '' for c in out[0]} | {c: j[c] for c in COLS if c in out[0]} | {'fighter1': f[0], 'fighter2': f[1], 'title': j['title'][:-3], 'tnote': f'{w}が王座獲得' if w and '決定戦' in j['title'] else ''})
        print('報告書の新しいタイトルマッチを足した', j['date'], f, j['title'])
        n += 1
    print(kind, '報告書から足した', n)
    return out


def one(b, t, date, venue, url, maybe):
    """報告書の1試合 → jbc.tsv の1行。maybe：同じ興行に同じ階級の試合がほかにもあり、どれがタイトルマッチか R の数では決まらない
    （title に「（候補）」。apply は bouts.tsv に同じ日・階級・両方の名前の試合があるときだけ使うので、タイトルマッチでない試合は当たらない）。"""
    txt = ' '.join(b['r1'] + b['r2'])
    if b['w1'] and b['w2']:
        return None
    if b['w1'] or b['w2']:
        win = '1' if b['w1'] else '2'
        mt = J.method_of(b['r1'] if win == '1' else b['r2'], win, b['scores'])
    elif re.search(r'引分|引き分け|ドロー|判定|TD', txt) and len(b['scores']) == 3:
        win = 'draw'
        mt = J.method_of(['判定'], 'draw', b['scores'])
        td = re.search(r'TD(?:前半|後半)?\s*(\d+)R\s*(\d+)\'(\d+)', txt)
        if td and mt:   # 負傷判定の引き分け（作業5 2026-12-21 8回目）
            mt = (mt[0].replace('（判定', '（負傷判定') if '（' in mt[0] else '引き分け（負傷判定）', td[1], f'{int(td[2])}:{td[3]}')
    elif re.search(r'無効|ノーコンテスト', txt):
        win, mt = 'nc', ('ノーコンテスト', '', '')
    else:
        win, mt = '', None
    if mt and mt[0].startswith(('判定', '負傷判定', '引き分け')) and not mt[1]:
        mr = re.search(r'TD\s*(\d+)R', txt)
        mt = (mt[0], mr[1] if mr else b['rnds'], '')
    if not mt and re.search(r'TD\s*\d+R', txt) and len(b['scores']) == 3 and win in ('1', '2'):
        mr = re.search(r'TD\s*(\d+)R', txt)
        r_ = sum(x > y for x, y in b['scores']); l_ = sum(y > x for x, y in b['scores'])
        w_, l2 = (r_, l_) if win == '1' else (l_, r_)
        mt = (f'負傷判定{w_}-{l2}', mr[1], '') if w_ > l2 else None
    if mt and mt[0] in ('TKO', 'KO') and mt[2] in ('3:00', '2:00') and '終了' in txt:   # 「TKO 9R3'00" 終了」＝9R終了時の棄権（作業5 2026-12-21 8回目）
        mt = (f'{mt[0]}（{mt[1]}R終了）', mt[1], '')
    if mt and mt[0].startswith('判定') and re.search(r'TD\s*\d+R', txt):   # 「TD 9R 終了 続行不能」（時間の無い負傷判定）
        mt = ('負傷' + mt[0], re.search(r'TD\s*(\d+)R', txt)[1], '')
    w = W2.get(t['w'], '')
    title = ('OPBF東洋太平洋' if t['kind'] == 'opbf' else '日本') + ('女子' if t['fem'] else '') + w + '級' + ('暫定' if t['interim'] else '') + t['type']
    return {'kind': t['kind'], 'date': date, 'venue': J.ven_of(venue), 'fighter1': clean_name(b['n1']), 'fighter2': clean_name(b['n2']),
            'winner': win, 'method': mt[0] if mt else '', 'round': mt[1] if mt else '', 'time': mt[2] if mt else '',
            'weight': w + '級', 'title': title + ('（候補）' if maybe else ''), 'gym1': _gym_not_name(clean_gym(b['g1']), b['n1']), 'gym2': _gym_not_name(clean_gym(b['g2']), b['n2']), 'url': url}



def _gym_not_name(g, n):
    """所属の欄の文字がその選手の名前と同じとき（2026-08-22・12-13 の廣本江瑠香の報告書の表の読み違い）は所属に入れない（作業5 2026-12-25）"""
    k = lambda x: re.sub(r'[\s　・]', '', x or '')
    return '' if g and k(g) == k(clean_name(n)) else g


BADVEN = re.compile(r'の[^・]*(?:の|で)|かつ|ぶり|は、|にて|当初|となる|行われ|防衛|初の')


def better_venue(v, j):
    """記事から読んだ会場 v と JBC の報告書の会場 j。v が空・文の切れ端・市や県の名前だけ・まったく別の会場のときは j（前の都道府県は残す）。作業5 2026-12-21 8回目"""
    if not j or not v:
        return v or j
    n = lambda s: unicodedata.normalize('NFKC', s).replace('・', '').replace(' ', '')
    bi = lambda s: {n(s)[i:i + 2] for i in range(len(n(s)) - 1)} - {'東京', '大阪', '神奈', '奈川', '愛知', '兵庫', '埼玉', '京都', '福岡', 'ホー', 'ール', '体育', '育館', 'アリ', 'リー', 'ーナ', '会館', '総合', '市立', '県立', '府立', '第1', '第2'}
    if BADVEN.search(v):
        return j
    if not re.search(r'(?:市|町|村|区|県)$', v) and bi(v) & bi(j):
        return v
    town = re.search(r'(?:市|町|村|区|県)$', v) or not re.search(r'ホール|館|アリーナ|ドーム|センター|会場|プラザ|めっせ|メッセ|ハウス|タウン|ホテル|パーク|スタジアム', v)
    if not town and re.search('島津アリーナ|IMP', n(j) + n(v)):
        return v
    pref = re.match(r'([^・]{2,4})(?:・|$)', v)
    return pref[1] + '・' + j if pref and town and '・' not in j and not j.startswith(pref[1]) and re.fullmatch('北海道|東京|大阪|京都|神奈川|埼玉|千葉|茨城|栃木|群馬|山梨|長野|新潟|富山|石川|福井|静岡|愛知|岐阜|三重|滋賀|兵庫|奈良|和歌山|鳥取|島根|岡山|広島|山口|徳島|香川|愛媛|高知|福岡|佐賀|長崎|熊本|大分|宮崎|鹿児島|沖縄|青森|岩手|宮城|秋田|山形|福島', pref[1]) else j


def world_venue(date, n1, n2, v, _c={}):
    """世界戦の会場（boxing_wiki.py が最後に呼ぶ）。"""
    if not _c:
        _c.update({(j['date'], frozenset((J.nk(j['fighter1']), J.nk(j['fighter2'])))): j['venue'] for j in J.read_tsv(OUT) if j['kind'] == 'world'})
        _c['x'] = ''
    return better_venue(v, _c.get((date, frozenset((J.nk(n1), J.nk(n2)))), ''))


def apply(out, kind):
    """bouts.tsv の行（out）に jbc.tsv を当てる。同じ日・同じ階級・両方の名前が同じ試合の空の会場・所属だけを埋める。"""
    if not os.path.exists(OUT):
        return out
    jb = [r for r in J.read_tsv(OUT) if r['kind'] == kind]
    ven = gy = mt = 0
    sec = lambda s: int(s.split(':')[0]) * 60 + int(s.split(':')[1]) if re.fullmatch(r'\d+:\d\d', s or '') else None
    for j in jb:
        k = {J.nk(j['fighter1']), J.nk(j['fighter2'])}
        if '' in k:
            continue
        for o in out:
            if o['date'] != j['date'] or wn(o['weight']) != wn(j['weight']) or {J.nk(o['fighter1']), J.nk(o['fighter2'])} != k:
                continue
            sw = J.nk(o['fighter1']) != J.nk(j['fighter1'])
            wj = {'1': '2', '2': '1'}.get(j['winner'], j['winner']) if sw else j['winner']
            if j['winner'] and o['winner'] != wj:
                print('!! 勝敗が JBC の報告書と違う', o['date'], o['fighter1'], o['fighter2'], o['winner'], wj)
            elif o['round'] and j['round'] and o['time'] and re.match('T?KO', o['method']) and re.match('T?KO', j['method']) and \
                    (o['time'] == j['time'] and o['round'] != j['round'] or o['round'] == j['round'] and sec(o['time']) == (sec(j['time']) or 0) + 180):
                # 時間が同じで R だけ違う・分だけ抜けている（10R3:03→10R0:03）のは報告書の書き間違い（2021-06-10 鈴木雅弘は報道も最終10R。作業5 2026-12-21 8回目）
                print('JBC の報告書の書き間違いとみて今のまま', o['date'], o['fighter1'], o['fighter2'], (o['round'], o['time']), (j['round'], j['time']))
            elif j['winner'] and j['method'] and (j['round'] or not re.match(r'T?KO', j['method'])) and \
                    (o['method'], o['round'], o['time']) != (j['method'], j['round'], j['time']) and \
                    not (o['method'].startswith('引き分け') and j['method'].startswith('引き分け') and not re.search(r'[1-9]', j['method'])) and \
                    not (o['time'] and not j['time'] and o['method'] == j['method'] and o['round'] == j['round']):   # 報告書に時間の無い負傷判定などは今の時間を残す
                # 決まり手・R・時間は公式の報告書のほうにそろえる（KO と TKO、判定の内訳 3-0 と 2-0、時間の違いなど）
                print('決まり手・R・時間を JBC の報告書にそろえた', o['date'], o['fighter1'], o['fighter2'], (o['method'], o['round'], o['time']), '→', (j['method'], j['round'], j['time']))
                o['method'], o['round'], o['time'] = j['method'], j['round'], j['time']
                mt += 1
            bv = better_venue(o['venue'], j['venue'])
            if bv != o['venue']:
                if o['venue'] and kind != 'world':
                    print('会場を JBC の報告書にそろえた', o['date'], o['fighter1'], o['venue'], '→', bv)
                o['venue'] = bv
                ven += 1
            for i, ji in (('1', '2' if sw else '1'), ('2', '1' if sw else '2')):
                if not o['gym' + i] and j['gym' + ji]:
                    o['gym' + i] = j['gym' + ji]
                    gy += 1
    print(kind, 'JBC の報告書から 会場', ven, '所属', gy, '決まり手・R・時間', mt)
    return out


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2:])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'monthly':
        monthly(sys.argv[2:])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'fetch':
        fetch(sys.argv[2])
    else:
        print(__doc__)
