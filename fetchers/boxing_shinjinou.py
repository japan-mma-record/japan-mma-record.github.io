#!/usr/bin/env python3
"""ボクシングの全日本新人王戦（全日本新人王決定戦・西軍代表決定戦・各地区〔東日本・西日本・中日本・西部日本・中部日本〕の新人王戦の決勝と、それより前の回戦）を、
日本語版 Wikipedia の選手の記事の戦績表の備考（「2019年度全日本フェザー級新人王決定戦」「東日本ライト級新人王トーナメント準決勝」など）から読む（作業2 2026-12-20）。
読み方・両方の記事の突き合わせ・会場・所属は fetchers/boxing_japan.py（日本タイトルマッチ）と同じ（boxing_japan.py は直さず、ここで中身を差し替えて使う）。

  python3 fetchers/boxing_shinjinou.py parse <フォルダ>   … <フォルダ>/pages.json・more.json（boxing_wiki.yml の dump）から data/boxing_shinjinou/bouts.tsv を作る

列は data/boxing_japan/bouts.tsv と同じ＋ event（大会名）。備考に地区と回戦の書かれた行だけを読む（「新人王戦」だけ・「新人王敗退」だけの行は回戦が分からないので読まない）。
data/boxing_shinjinou/manual.tsv（同じ列）に手で足した行はそのまま足す。skip.tsv（page, date）は読まない行。
"""
import json, os, re, sys, datetime, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W   # noqa: E402
import boxing_gym as G   # noqa: E402
import boxing_japan as J   # noqa: E402

ROOT = W.ROOT
D = os.path.join(ROOT, 'data', 'boxing_shinjinou')
COLS = J.COLS + ['event']
CFG = {'kind': 'japan'}   # 所属の読み方は日本王座と同じ（海外の選手はジムが無ければ空）
VEN2 = J.VEN2
REG = re.compile(r'(中日本[・/／]西部日本|全日本|東日本|西日本|中日本|西部日本|中部日本)')
STG = [('西軍代表決定戦', r'西軍代表'), ('東西対抗戦', r'東西対抗'), ('対抗戦', r'対抗戦'), ('準々決勝', r'準々決勝'), ('準決勝', r'準決勝'),
       ('決勝', r'(?<!準)(?<!準々)決勝|決定戦|新人王獲得|新人王となる'), ('予選', r'予選|[1-4１-４]回戦')]


def jtitle(note, held):
    """備考の欄から新人王戦の試合を読む。地区と回戦が分からなければ None"""
    if '新人王' not in note or re.search(r'キック|アマチュア|ムエタイ|ユース|B級|A級|C級|日本[^新]{0,8}(王座|タイトル)', note):
        return None
    if re.search(r'元[^ 　]{0,12}新人王|新人王(同士|対決)', note):
        return None
    rg = REG.search(note)
    if not rg:
        return None
    region = rg[1].replace('/', '・').replace('／', '・')
    st = next((s for s, p in STG if re.search(p, note)), '')
    if not st or re.search(r'敗退', note) and st == '決勝' and not re.search(r'決勝|決定戦', note):
        return None
    if st == '西軍代表決定戦':
        region = '全日本'
    if st in ('対抗戦', '東西対抗戦') and region not in ('中日本・西部日本',):
        if region != '全日本':
            return None
    dv = re.search(W.DV + '級', note)
    div = W.SAME.get(dv[0][:-1], dv[0][:-1]) if dv else ''
    y = re.search(r'(19[4-9]\d|20[0-3]\d)年(度)?', note)
    nn = re.search(r'第\s*(\d+)\s*回', note)
    head = (f'{y[1]}年度 ' if y else f'第{nn[1]}回 ' if nn else '')
    if region == '全日本':
        ev = head + '全日本新人王決定戦' + ('（西軍代表決定戦）' if st == '西軍代表決定戦' else '')
        title = '全日本' + (div + '級' if div else '') + '新人王' + ('決定戦' if st == '決勝' else st)
    else:
        ev = head + region + '新人王' + ('対抗戦' if st == '対抗戦' else '')
        title = region + (div + '級' if div else '') + '新人王' + st
    return {'div': div, 'w': False, 'interim': False, 'tail': '', 'region': region, 'stage': st, 'final': st == '決勝', 'title': title, 'event': ev}


J.jtitle = jtitle   # bouts_of が使う読み方を差し替える
bouts_of = J.bouts_of


def index_cn(allp):
    """相手の記事の戦績表で、所属が国籍の欄に書かれた行（「{{JPN}}（新日本カスガ）」「{{JPN}}<br />（真正）」）を読む（作業6 2026-12-20）。
       boxing_gym.index は名前の欄の括弧だけを読むので、その足りない分。所属と読むのは、日本の国旗の相手の欄に出てくる書き方（国名・肩書きを除く）だけ"""
    rows = []
    for t, x in allp.items():
        if not re.search(r'ボクサー|ボクシング', x[:3000] + x[-3000:]):
            continue
        for a in W.tpl(x):
            if len(a) < 7:
                continue
            d = W.jdate(a[1])
            if not d:
                continue
            name, link, par = G.split_cell(a[5])
            c = re.sub(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', a[6], flags=re.S)
            m = re.fullmatch(r'[（(]([^（）()]*)[）)]', W.plain(re.sub(r'\{\{[^{}]*\}\}', '', c)).strip())
            rows.append((d, G.keys(name, link), par, m[1].strip() if m else '', G.country(a[6]), t, name))
    gyms = {g for r in rows if r[4] == '日本' for g in (r[2], r[3]) if g and g not in G.COUNTRY and not G.NOTGYM.search(g)}
    I = {}
    for d, ks, par, cp, cn, t, name in rows:
        g = W.plain(cp)
        if g in gyms:
            for k in ks:
                I.setdefault((d, k), []).append((G.gname(g), t, name))
    return I


def gym_cn(GC, allp, date, names):
    """index_cn から、その日のその選手の所属。出典が食い違えば空。出典の記事の本文に同じ選手が別の括弧で書かれていても空（例：橋本久三 晴美/晴海）"""
    import datetime
    hits = []
    for dd in (0, -1, 1):
        d = (datetime.date.fromisoformat(date) + datetime.timedelta(days=dd)).isoformat()
        for k in G.keys(*names):
            hits += GC.get((d, k), [])
        if hits:
            break
    gs = {g for g, t, n in hits}
    if len(gs) != 1:
        return ''
    g = gs.pop()
    for _, t, n in hits:
        other = {G.gname(W.plain(p)) for p in re.findall(re.escape(n) + r'(?:\]\])?\s*[（(]([^（）()]{1,30})[）)]', allp.get(t, ''))}
        if other - {g}:
            return ''
    return g


def parse(src):
    P = json.load(open(os.path.join(src, 'pages.json'), encoding='utf-8'))
    M = json.load(open(os.path.join(src, 'more.json'), encoding='utf-8'))
    allp = dict(M['ja2']); allp.update(P)
    today = datetime.date.today().isoformat()
    alias = {r['name']: r['to'] for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'names.tsv'))}
    nm = lambda t: alias.get(re.sub(r'\s*[（(].*', '', t), re.sub(r'\s*[（(].*', '', t))
    skip = {(r['page'], r['date']) for r in W.read_tsv(os.path.join(D, 'skip.tsv'))}
    rows = []
    for t, x in allp.items():
        if not re.search(r'ボクサー|ボクシング', x[:3000] + x[-3000:]):
            continue
        for r in bouts_of(t, x):
            if False and not (W.is_jp(t, x, set()) or r['ojp'] or r['olink'] in allp and W.is_jp(r['olink'], allp[r['olink']], set())):
                continue   # OPBF は日本の選手が出た試合だけ
            if False and r['date'] < '2008' and re.search(r'\[\[Category:[^\]|]*女子ボクサー', x):
                continue   # 2008年より前の女子の王座は JBC の日本王座ではない
            if r['date'] and r['date'] <= today and r['res'] and (t, r['date']) not in skip:
                rows.append(r)
    rows.sort(key=lambda r: (r['date'], r['page']))
    B = []
    for r in rows:
        a = nm(r['page'])
        b = nm(r['olink']) if r['olink'] in allp else r['opp']
        # 相手の記事の同じ試合（相手の書き方が違っても、同じ日・同じ階級でこの選手が相手として出ていれば同じ試合。例：クレイジー・キム＝金山俊治）
        hit = next((v for v in B if W.days(v['date'], r['date']) <= 2 and W.nk(a) == W.nk(v['b']) and (W.nk(b) == W.nk(v['a']) or W.nk(r['opp']) == W.nk(v['a']) or v['rows'][0]['T']['div'] == r['T']['div'] and v['rows'][0]['T']['div'])), None)
        if hit:
            hit['rows'].append(r)
            hit['b'] = a   # 記事の名前にそろえる
            continue
        if any(W.days(v['date'], r['date']) <= 2 and W.nk(a) == W.nk(v['a']) and W.nk(b) == W.nk(v['b']) for v in B):
            continue   # 同じ記事に同じ試合が2行（脚注の書き方違いなど）
        B.append({'date': r['date'], 'a': a, 'b': b, 'rows': [r]})
    I = W.prose_index(allp)
    ET = {}   # 英語版の戦績表（会場を読むため。世界戦の取り込みと同じ）
    for t, x in M['en'].items():
        ET[t] = W.entable(x)

    def enrow(pages, date):
        for k in (0, 1):
            for t in pages:
                e = M['ll'].get(t) if t else None
                for q in ET.get(M['redir'].get(e, e), []) if e else []:
                    if W.days(q['date'], date) == k:
                        return q
    byname = {W.nk(t): t for t in allp}
    GI = G.index(allp)   # 所属：相手の記事の戦績表の「名前（ジム）」・国籍の欄、王者一覧の所属（在位の間）。無ければ本人の記事の頭の「〇〇ジム所属」（ジムを移っていない人だけ）
    GR = G.reigns(allp)
    GM = W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'gyms_manual.tsv'))
    print('王者一覧の所属が戦績表と食い違うので使わない人', len(G.reign_bad(GI, GR)))
    _og = {}
    GC = index_cn(allp)   # 相手の記事の戦績表の国籍の欄の「{{JPN}}（ジム）」（作業6 2026-12-20）
    SM = {(m['date'], W.nk(re.sub(r'\s*\(.*', '', m['fighter']))): m['gym'] for m in W.read_tsv(os.path.join(D, 'gyms_manual.tsv'))}

    def gym(name, page, date):
        g = SM.get((date, W.nk(re.sub(r'\s*\(.*', '', name or ''))))   # 記事の本文を読んで手で書いた新人王戦のときの所属（data/boxing_shinjinou/gyms_manual.tsv。作業6 2026-12-20）
        if g == '-':   # 出典どうしで食い違うので空にする（gyms_manual.tsv の所属が「-」。作業6 2026-12-20）
            return ''
        if g:
            return g
        return gym0(name, page, date) or gym_cn(GC, allp, date, [name, page])

    def gym0(name, page, date):
        g = G.gym_of(GI, date, [name, page], CFG['kind'])
        if not g:   # 記事の本文を読んで手で書いた所属の期間（data/boxing_japan/gyms_manual.tsv。作業5 2026-12-19）
            g = next((m['gym'] for m in GM if W.nk(m['name']) in {W.nk(name), W.nk(re.sub(r'\s*\(.*', '', page or ''))} and m['from'] <= date <= m['to']), '')
        if not g or g in G.COUNTRY:   # 王者一覧の「所属」（その王座の在位のとき）
            g = G.reign_gym(GR, date, [name, page]) or g
        if g or not page or page not in allp:
            return g
        if CFG['kind'] == 'opbf' and not W.is_jp(page, allp[page], set()):
            return ''
        if page not in _og:
            _og[page] = G.own_gym(page, allp[page], GI)
        if _og[page]:
            return _og[page]
        tl = G.timeline(page, allp[page], GI)   # ジムを移った人：本文の「〇年〇月、〇〇ジムへ移籍」から、その試合の日のジム
        return G.at(tl, date) if tl else ''
    out, bad = [], 0
    for v in B:
        r = v['rows'][0]
        win = r['res']
        ok = True
        for q in v['rows'][1:]:
            w = {'1': '2', '2': '1'}.get(q['res'], q['res'])
            if w != win:
                print('!! 勝敗の食い違い', v['date'], v['a'], v['b'], win, q['res'])
                ok = False
            for k in ('round', 'time'):
                if not r[k] and q[k] and (k == 'round' or q['round'] == r['round']):
                    r[k] = q[k]
            if not re.search(r'\d', r['method']) and re.search(r'\d', q['method']):
                r['method'] = q['method']
        if not ok:
            bad += 1
            continue
        T = dict(r['T'])
        if not T['div']:   # 片方の記事の備考に階級が無ければ、もう片方の記事の備考の階級
            dq = next((q['T'] for q in v['rows'] if q['T']['div'] and q['T']['region'] == T['region'] and q['T']['stage'] == T['stage']), None)
            if dq:
                T = dict(dq)
        if True:   # 大会名の年は、試合の日から年度（4月〜翌3月）で書く（備考の「第〇回」「〇年」は書き方がまちまちなので使わない）
            T['event'] = re.sub(r'^(\d{4}年度|第\d+回) ', '', T['event'])
            y0, m0 = int(v['date'][:4]), int(v['date'][5:7])
            T['event'] = f"{y0 - 1 if m0 <= 3 else y0}年度 " + T['event']
        title = T['title']
        tn = ''
        if win in ('1', '2') and T['final']:
            wn = v['a'] if win == '1' else v['b']
            tn = f"{wn}が{T['region']}{T['div'] + '級' if T['div'] else ''}新人王"
        method = W.mname(r['method'], win, None)
        if r['end'] and method in ('TKO', 'KO') and r['round']:
            method += f"（{r['round']}R終了）"
        ss = [s for t in (r['page'], byname.get(W.nk(v['b']), '')) for s in I.get((t, v['date']), [])]
        pages = [q['page'] for q in v['rows']]
        n = enrow(pages + [byname.get(W.nk(v['b']), '')], v['date'])
        e = W.enloc(n['loc'], v['date']) if n and n['loc'] else ''
        pv = W.prose_venue(ss)
        ven = (e if e in W.KNOWN else '') or pv or e
        if not ven:   # 文の途中の「〇〇（体育館・ホール…）で」（例「阿部との指名試合を宗像ユリックスで行い」。作業5 2026-12-19）
            ven = next((m[1] for q in ss for m in [VEN2.search(re.split(r'\d+月\s?\d+日|翌', q[:160])[0])] if m and not re.search(r'王者|王座|対戦|挑戦|選手|ジム|同|地元の|母校|の$', m[1])), '')
        ven = W.jploc_pref(ven, [n['loc']] if n and n['loc'] else []) if ven else ''
        out.append({'date': v['date'], 'venue': ven, 'fighter1': v['a'], 'fighter2': v['b'], 'winner': win, 'method': method, 'round': r['round'], 'time': r['time'],
                    'weight': T['div'] + '級' if T['div'] else '', 'title': title, 'tnote': tn, 'event': T['event'], 'url': ' '.join('https://ja.wikipedia.org/wiki/' + urllib.parse.quote(p.replace(' ', '_')) for p in pages),
                    'gym1': gym(v['a'], pages[0], v['date']), 'gym2': gym(v['b'], next((p for p in pages if p != pages[0]), byname.get(W.nk(v['b']), '')), v['date'])})
    man = W.read_tsv(os.path.join(D, 'manual.tsv'))
    mk = W.read_tsv(os.path.join(D, 'meikan.tsv'))   # ボクシング選手名鑑の戦績から読んだ試合（fetchers/boxing_shinjinou_meikan.py。作業2 2026-12-20）
    import boxing_shinjinou_meikan as MK   # 名鑑と記事で名前の字が違う人（ハリケーン風太／中岸風太 など）は記事の書き方にそろえる（merge と同じ。作業7 2026-12-21）
    AL = MK.aliases(mk, [o for o in out])
    for m in mk:
        for n in ('fighter1', 'fighter2'):
            if m[n] in AL:
                m['tnote'] = m['tnote'].replace(m[n], AL[m[n]])
                m[n] = AL[m[n]]
    for o in out:   # 記事の備考に階級が無い試合は、名鑑の同じ試合の階級を使う（作業7 2026-12-21）
        if not o['weight']:
            h = next((m for m in mk if m['date'] == o['date'] and {W.nk(m['fighter1']), W.nk(m['fighter2'])} == {W.nk(o['fighter1']), W.nk(o['fighter2'])} and m['weight'] and m['event'] == o['event']), None)
            if h:
                o['weight'], o['title'], o['tnote'] = h['weight'], h['title'], h['tnote']
    for m in mk:   # 記事の戦績表にある試合（片方の名前が同じ・同じ日±2日・同じ階級）は記事のほうを使う
        if not any(W.days(o['date'], m['date']) <= 2 and {W.nk(m['fighter1']), W.nk(m['fighter2'])} & {W.nk(o['fighter1']), W.nk(o['fighter2'])} and (o['weight'] == m['weight'] or not o['weight'] or not m['weight']) for o in out):
            man.append(m)
    for m in man:
        if any(W.days(o['date'], m['date']) <= 2 and {W.nk(m['fighter1']), W.nk(m['fighter2'])} == {W.nk(o['fighter1']), W.nk(o['fighter2'])} for o in out):
            print('手で足した行は、もう記事の戦績表にある', m['date'], m['fighter1'], m['fighter2'])
            continue
        o = {c: m.get(c, '') or '' for c in COLS}
        for n in '12':
            if not o['gym' + n]:
                o['gym' + n] = gym(o['fighter' + n], byname.get(W.nk(o['fighter' + n]), ''), o['date'])
        out.append(o)
    import boxing_shinjinou_jbc as JB   # JBC の公式の試合報告書から読んだ試合と会場（data/boxing_shinjinou/jbc.tsv。作業2 2026-12-20）
    JB.apply(out, verbose=False)
    import boxing_shinjinou_tk as TK   # 2019〜2021年度の全試合のページ（tk.tsv）と日ごとの会場の表（day_venues.tsv）。作業2 2026-12-21
    TK.apply(out, verbose=False)
    JB.fix_year(out)
    import boxing_cards as BC   # その日の全試合の表（data/boxing/cards.tsv：ボクシングニュースの月の全試合結果など）から空の KO の時間（日本王座・OPBF と同じ。作業5 2026-12-31 43回目）
    BC.times(out)
    # 記事の戦績表の書き間違いの直し（data/boxing_shinjinou/fixes.tsv：date, fighter, field, value, source, note。作業7 2026-12-21）
    for r in W.read_tsv(os.path.join(D, 'fixes.tsv')):
        for o in out:
            if o['date'] == r['date'] and W.nk(r['fighter']) in (W.nk(o['fighter1']), W.nk(o['fighter2'])):
                o[r['field']] = r['value']
    VN = {(r['date'], r['event']): r['venue'] for r in W.read_tsv(os.path.join(D, 'venues.tsv'))}   # 大会（日付・大会名〔年度なし〕）の会場。選手の記事の本文から（作業7 2026-12-21）
    for o in out:
        if not o['venue']:
            o['venue'] = VN.get((o['date'], re.sub(r'^\d{4}年度 ', '', o['event'])), '')
    for o in out:   # 会場の書き方をそろえる（文から読んだ「東京都の後楽園ホール」「この年4戦4勝2KOで後楽園ホール」など）
        v = o['venue'].replace('･', '・')
        v = re.sub(r'^.*?(?:で|と)(?=[^でと]*(?:ホール|体育館|会館|競技場|パーク|ドーム)$)', '', v)
        v = re.sub(r'^(東京|大阪|佐賀|沖縄)(?:都|府|県)?の', r'\1・', v)
        v = re.sub(r'^(うるま市)の', r'\1', v)
        o['venue'] = '東京・後楽園ホール' if v == '後楽園ホール' else '大阪・' + v if v.startswith('大阪府立体育会館') else v
    for o in out:   # 所属として読めてしまった語（「同」＝前の行と同じ、「西日本協会」＝協会の名前）は空にする
        for c in ('gym1', 'gym2'):
            if o[c] in ('同', '西日本協会'):
                o[c] = ''
    for o in out:   # 日本の名前の姓と名のあいだの空白は詰める（「田村 瑞樹」→「田村瑞樹」）
        for c in ('fighter1', 'fighter2'):
            if re.fullmatch(r'[\u3005\u4e00-\u9fff\u3040-\u30ff]+[ \u3000][\u3005\u4e00-\u9fff\u3040-\u30ff]+', o[c]):
                o[c] = re.sub(r'[ \u3000]', '', o[c])
    out.sort(key=lambda o: (o['date'], o['fighter1']))
    old = W.read_tsv(os.path.join(D, 'bouts.tsv'))
    # 前の表に入っていて今回は空になった会場・時間・所属は残す（同じ日に片方の選手の名前が同じなら同じ試合。名前の書き方をそろえた試合でも消えないように。作業7 2026-12-21）
    OI = {}
    for q in old:
        for a, b in (('1', '2'), ('2', '1')):
            OI[(q['date'], W.nk(q['fighter' + a]))] = (q, a, b)
    for o in out:
        for a, b in (('1', '2'), ('2', '1')):
            h = OI.get((o['date'], W.nk(o['fighter' + a])))
            if not h:
                continue
            q, x, y = h
            for c in ('venue', 'time'):
                if not o[c] and q.get(c) and (c != 'time' or q['round'] == o['round']):
                    o[c] = q[c]
            for c, z in (('gym' + a, 'gym' + x), ('gym' + b, 'gym' + y)):
                f = o['fighter' + c[-1]]
                if not o[c] and q.get(z) and q[z] not in ('同', '西日本協会') and SM.get((o['date'], W.nk(f))) != '-':
                    o[c] = q[z]
    print('前の表から住所・票・R・時間を残した', J.keep_old(out, old))
    if len(out) < len(old) * 0.97:
        raise SystemExit(f'!!! 読めた試合が前より大きく少ないので書き込まない（{len(old)} → {len(out)}）')
    os.makedirs(D, exist_ok=True)
    with open(os.path.join(D, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in out:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ').replace('\n', ' ') for c in COLS) + '\n')
    print('新人王戦', len(out), '勝敗の食い違いで外した', bad, '会場が空', sum(not o['venue'] for o in out), '所属が空', sum(not o[c] for o in out for c in ('gym1', 'gym2')), '/', 2 * len(out))




if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2])
    else:
        print(__doc__)
