#!/usr/bin/env python3
"""ボクシングの日本タイトルマッチ（JBC 公認の日本王座。決定戦・暫定・女子を含む）を、日本語版 Wikipedia の選手の記事の戦績表から読む（作業4 2026-12-19）。
記事の集め方は世界戦の取り込み（fetchers/boxing_wiki.py の fetch）と同じものを使う（boxing_wiki.py は直さない）。

  python3 fetchers/boxing_japan.py parse <フォルダ>   … <フォルダ>/pages.json・more.json（boxing_wiki.py fetch が作るもの）から data/boxing_japan/bouts.tsv を作る

data/boxing_japan/bouts.tsv の列：date, venue, fighter1, fighter2, winner（1・2・draw・nc）, method, round, time, weight, title, tnote, url
  - 1試合に1行。両方の選手の記事に載っている試合は1つにまとめ、勝敗が食い違うものは入れない（skip.tsv・manual.tsv で手で直す）。
  - 大会は build.py が作る：同じ日・同じ会場の世界戦の大会（bx＋日付）があればそこに、無ければ bj＋日付。
  - data/boxing_japan/manual.tsv（同じ列）に手で足した行は、そのまま足す。skip.tsv（page, date）は読まない行。
"""
import json, os, re, sys, datetime, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W   # noqa: E402
import boxing_gym as G   # noqa: E402   所属（gym1・gym2。作業5 2026-12-19）

ROOT = W.ROOT
D = os.path.join(ROOT, 'data', 'boxing_japan')
COLS = ['date', 'venue', 'fighter1', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'tnote', 'url', 'gym1', 'gym2']
# 「日本スーパーフライ級タイトルマッチ」「OPBF・日本フェザー級王座決定戦」「日本・東洋太平洋ライト級王座統一戦」「日本女子ミニマム級王座獲得」
JT = re.compile(r'(?<![全西東])日本(?:[・／/&＆]?(?:OPBF|東洋太平洋|WBOアジアパシフィック|WBO-?AP))*[・ ]?(女子)?(暫定)?(' + W.DV + r')級(?!(?:[^ 　]*)(?:挑戦者決定|最強挑戦者|ユース|新人王|トーナメント))(暫定)?([^ 　/／]*)')
JDEF = re.compile(r'日本(?:[^ 　]{0,12}?)(?:王座)?(初防衛|防衛\s*(\d+|[①-⑩])|防衛失敗|王座陥落|王座返上)')
# OPBF（東洋太平洋）の王座（暫定・シルバー・女子を含む。日本の選手が出た試合だけ）：python3 fetchers/boxing_japan.py parse_opbf <フォルダ> → data/boxing_opbf/bouts.tsv
OT = re.compile(r'(?:OPBF|東洋太平洋)(?:[・／/&＆ ]?(?:日本|WBOアジアパシフィック|WBO-?AP|東洋太平洋))*[・ ]?(女子)?(暫定)?(シルバー)?(' + W.DV + r')級(?!(?:[^ 　]*)(?:挑戦者決定|最強挑戦者|ユース|トーナメント))(暫定|シルバー)?([^ 　/／]*)')
ODEF = re.compile(r'(?:OPBF|東洋太平洋)(?:[^ 　]{0,12}?)(?:王座)?(初防衛|防衛\s*(\d+|[①-⑩])|防衛失敗|王座陥落|王座返上)')
CFG = {'kind': 'japan'}
CITYONLY = re.compile(r'東京|大阪|愛知|福岡|沖縄|熊本|岡山|岐阜|韓国・(?:ソウル|釜山|大邱)|[^・]+・[^・]*[市町村]')   # 都市の名前だけの会場（作業5 2026-12-22）
VEN2 = re.compile(r'(?:^|[、。\s「」を])([^\s、。「」『』（）()をにはがの]{2,20}?(?:ホール|体育館|アリーナ(?:大阪|立川立飛)?|国技館|競技場|ユリックス|ドーム|会館|コロシアム|コロセウム|球場|スケート場|公会堂|講堂|会場|プラザ|センター))(?:（[^）]*）)?(?:第[一二12]競技場)?(?:で|にて|において)(?!勝|敗)')


def tpl2(x):
    """W.tpl の行に、テンプレートの閉じ（}}）のあとの同じ行の文（例：「}}日本スーパーフライ級暫定王座決定戦」「}}日本王座防衛5」）を備考として足す（作業5 2026-12-19）"""
    ends = [m.start() for m in re.finditer(r'\{\{\s*[Ff]ightstatscont\s*\|', x)]
    for k, a in enumerate(W.tpl(x)):
        i, d = ends[k] + 2, 1
        while i < len(x) and d:
            if x[i:i + 2] in ('{{', '[['):
                d += 1; i += 2
            elif x[i:i + 2] in ('}}', ']]'):
                d -= 1; i += 2
            else:
                i += 1
        tail = x[i:x.find('\n', i) if x.find('\n', i) >= 0 else len(x)].strip()
        if tail and not tail.startswith('{{'):
            a = a + [''] * (8 - len(a))
            a[7] = (a[7] + ' ' + tail).strip()
        yield a


def note_of(a):
    return W.plain('|'.join(a[7:])).strip('| ').replace('防衛①', '防衛1')


def jtitle(note, held):
    """備考の欄から日本王座の試合を読む。無ければ None"""
    if CFG['kind'] == 'opbf':
        m = OT.search(note)
        if m and not re.search(r'(ユース|アジア|日本)$', note[:m.start()]):
            return {'div': W.SAME.get(m[4], m[4]), 'w': bool(m[1]), 'interim': bool(m[2] or m[5] == '暫定'), 'silver': bool(m[3] or m[5] == 'シルバー'), 'tail': m[6] or ''}
        d = ODEF.search(note)
        return dict(held, tail=d[0]) if d and held else None
    if re.search(r'日本ユース|挑戦者決定戦|最強挑戦者決定|新人王|A級トーナメント|B級', note) and not re.search(r'日本(?:女子)?(?:暫定)?' + W.DV + r'級(?:暫定)?(?:王座|タイトル)', note.replace('日本ユース', '')):
        return None
    m = JT.search(note)
    if m and re.search(r'ユース$', note[:m.start()]):
        m = None
    if m:
        div = W.SAME.get(m[3], m[3])
        return {'div': div, 'w': bool(m[1]), 'interim': bool(m[2] or m[4]), 'tail': m[5] or ''}
    d = JDEF.search(note)
    if d and held:
        return dict(held, tail=d[0])
    return None


def bouts_of(page, x):
    held, out = None, []
    for a in tpl2(x):
        note, wl = note_of(a), a[2]
        r = '1' if re.search(r'Yes2|☆|○', wl) and not re.search('No2|★', wl) else '2' if re.search(r'No2|★|●', wl) else 'draw' if re.search(r'△|分|[Dd]raw', wl) else ''
        if not r and re.search('NC|無効', W.plain(a[4])):
            r = 'nc'
        T = jtitle(note, held)
        if not T or CFG['kind'] == 'japan' and T['w'] and W.jdate(a[1]) < '2008':   # 女子の日本王座は JBC が女子を公認した2008年から（それより前は日本女子ボクシング協会の王座）
            continue
        rt = W.plain(a[3])
        m = re.match(r'(\d+)\s*R\s*(?:(\d+)\s*[:：]\s*(\d+))?\s*(終了)?', rt)
        lk = re.match(r'\s*(?:\{\{[^{}]*\}\}\s*)?\[\[([^\]|#]+)', a[5])   # 名前の前のリンクだけ（「名前（[[ジム]]）」のジムは取らない）
        dm = (ODEF if CFG['kind'] == 'opbf' else JDEF).search(note)
        other = r'OPBF|東洋太平洋|WB[ACO]|IBF' if CFG['kind'] == 'japan' else r'日本|WB[ACO]|IBF'   # ほかの王座も書かれた行は、この王座の「防衛〇」だけを読む
        dm = re.search(r'防衛\s*(\d+|[①-⑩])', dm[0]) if dm else None if re.search(other, note) else re.search(r'防衛\s*(\d+|[①-⑩])', note)
        out.append({'page': page, 'date': W.jdate(a[1]), 'res': r, 'method': W.plain(a[4]), 'round': m[1] if m else '', 'time': f'{int(m[2])}:{int(m[3]):02d}' if m and m[2] else '',
                    'end': bool(m and m[4]) or rt.endswith('終了'), 'opp': re.sub(r'\s*[（(].*', '', W.plain(a[5])).strip(' 　'), 'olink': lk[1].strip() if lk else '',
                    'T': T, 'note': note, 'ojp': bool(re.search('JPN|日本', a[6])), 'def': W.CIR.get(dm[1], dm[1]) if dm else ('1' if '初防衛' in note else ''), 'gain': bool(re.search(r'王座獲得|獲得', note)), 'lost': bool(re.search('陥落|防衛失敗', note))})
        if r == '1':
            held = {k: T[k] for k in ('div', 'w', 'interim', 'silver') if k in T}
            if '統一' in note:   # 暫定王者が統一戦に勝てば正規王者（そのあとの防衛戦は暫定でない。作業5 2026-12-19）
                held['interim'] = False
        elif r == '2' and out[-1]['lost']:
            held = None
        if re.search(r'(?:日本|OPBF|東洋太平洋)[^ 　]{0,12}王座返上' if CFG['kind'] == 'opbf' else r'日本[^ 　]{0,12}王座返上', note):
            held = None
    return out


_PER = []


def person(name, date):
    """リングネーム・書き方の違う同じ人（data/boxing/person.tsv：name, to, from, until, source, note。作業5 2026-12-21 7回目）。その日の、まとめた先の名前（比べる形）。"""
    if not _PER:
        _PER.append({})
        for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing', 'person.tsv')):
            _PER[0].setdefault(W.nk(r['name']), []).append(r)
    for r in _PER[0].get(W.nk(name), []):
        if r['from'] <= date and (not r['until'] or date <= r['until']):
            return W.nk(r['to'])
    return W.nk(name)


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
            if CFG['kind'] == 'opbf' and not (W.is_jp(t, x, set()) or r['ojp'] or r['olink'] in allp and W.is_jp(r['olink'], allp[r['olink']], set())):
                continue   # OPBF は日本の選手が出た試合だけ
            if CFG['kind'] == 'japan' and r['date'] < '2008' and re.search(r'\[\[Category:[^\]|]*女子ボクサー', x):
                continue   # 2008年より前の女子の王座は JBC の日本王座ではない
            if r['date'] and r['date'] <= today and r['res'] and (t, r['date']) not in skip:
                rows.append(r)
    rows.sort(key=lambda r: (r['date'], r['page']))
    B = []
    for r in rows:
        a = nm(r['page'])
        b = nm(r['olink']) if r['olink'] in allp else r['opp']
        # 相手の記事の同じ試合（相手の書き方が違っても、同じ日・同じ階級でこの選手が相手として出ていれば同じ試合。例：クレイジー・キム＝金山俊治）
        hit = next((v for v in B if W.days(v['date'], r['date']) <= 2 and W.nk(a) == W.nk(v['b']) and (W.nk(b) == W.nk(v['a']) or W.nk(r['opp']) == W.nk(v['a']) or v['rows'][0]['T']['div'] == r['T']['div'])), None)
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
    import boxing_shinjinou as S   # 相手の記事の戦績表の国籍の欄の「{{JPN}}（ジム）」（作業6 の道具。作業5 2026-12-20）
    GC = S.index_cn(allp)

    # 選手名鑑の全戦績の相手の欄の括弧から埋めた所属（fetchers/boxing_japan_meikan_gym.py。作業5 2026-12-21）。ほかで決まらないときだけ
    GMK = {(m['kind'], m['date'], W.nk(m['fighter'])): m['gym'] for m in (W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'gyms_meikan.tsv'))
                                                                           if os.path.exists(os.path.join(ROOT, 'data', 'boxing_japan', 'gyms_meikan.tsv')) else [])}

    def gym(name, page, date):
        return gym0(name, page, date) or S.gym_cn(GC, allp, date, [name, page]) or GMK.get((CFG['kind'], date, W.nk(name)), '')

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
        T = r['T']
        notes = ' '.join(q['note'] for q in v['rows'])
        kind = '王座統一戦' if '統一戦' in notes else '王座決定戦' if re.search(r'(?<!挑戦者)決定戦', notes) else 'タイトルマッチ'
        title = ('OPBF東洋太平洋' if CFG['kind'] == 'opbf' else '日本') + ('女子' if T['w'] else '') + T['div'] + '級' + ('暫定' if T['interim'] else '') + ('シルバー' if T.get('silver') else '') + kind
        tn = ''
        if win in ('1', '2'):
            wr = next((q for q in v['rows'] if q['res'] == '1'), None)
            lr = next((q for q in v['rows'] if q['res'] == '2'), None)
            wn = v['a'] if win == '1' else v['b']
            if wr and wr['def']:
                tn = f'{wn}が' + ('初防衛' if wr['def'] == '1' else f"{wr['def']}度目の防衛")
            elif kind == '王座決定戦' or (wr and wr['gain']) or (lr and lr['lost']):
                tn = f'{wn}が王座獲得'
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
                    'weight': T['div'] + '級', 'title': title, 'tnote': tn, 'url': ' '.join('https://ja.wikipedia.org/wiki/' + urllib.parse.quote(p.replace(' ', '_')) for p in pages),
                    'gym1': gym(v['a'], pages[0], v['date']), 'gym2': gym(v['b'], next((p for p in pages if p != pages[0]), byname.get(W.nk(v['b']), '')), v['date'])})
    # 記事の戦績表の日付・R などの書き間違いの直し（data/boxing_japan/fixes.tsv：kind, date, fighter, field, value, source。作業5 2026-12-21 7回目）。手で足す行と比べる前に直す
    used = set()
    FX = [x for x in W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'fixes.tsv')) if x['kind'] == CFG['kind']]
    for o in out:
        for i, x in enumerate([x for x in FX if x['date'] == o['date'] and W.nk(x['fighter']) in (W.nk(o['fighter1']), W.nk(o['fighter2']))]):
            o.setdefault('_fx', []).append(x)
        for x in o.pop('_fx', []):
            o[x['field']] = x['value']
            used.add(id(x))
    for x in FX:
        if id(x) not in used:
            print('当たらなかった直し（記事が直ったなら消してよい）', x['date'], x['fighter'], x['field'])
    man = W.read_tsv(os.path.join(D, 'manual.tsv'))
    nman, mans = [0, 0], []
    PAGE = {}
    for t in allp:
        PAGE.setdefault(W.nk(re.sub(r'\s*\(.*', '', t)), t)
    for m in man:
        hit = [o for o in out if W.days(o['date'], m['date']) <= 2 and {person(m['fighter1'], m['date']), person(m['fighter2'], m['date'])} == {person(o['fighter1'], o['date']), person(o['fighter2'], o['date'])}]
        if hit:
            print('手で足した行は、もう記事の戦績表にある', m['date'], m['fighter1'], m['fighter2'])
            # 記事の戦績表の行に無い細かさ（「判定」だけの行の票の数・空の会場・R・時間）は手の行から入れる。勝者が同じ向きで合うときだけ
            # （1988-05-19 大和武士 vs 金並英男 の「判定3-0」が記事に載ったとき「判定」になっていた。作業5 2026-12-30 35回目）
            o = hit[0]
            sw = person(m['fighter1'], m['date']) != person(o['fighter1'], o['date'])
            mw = {'1': '2', '2': '1'}.get(m.get('winner'), m.get('winner')) if sw else m.get('winner')
            if mw == o['winner'] and o['date'] == m['date']:
                if m.get('method') and o['method'] and not re.search(r'\d', o['method']) and re.search(r'\d', m['method']) and m['method'].startswith(o['method']):
                    o['method'] = m['method']
                for c in ('venue', 'round', 'time'):
                    if not o[c] and m.get(c) and (c == 'venue' or o['method'] == m.get('method')):
                        o[c] = m[c]
            continue
        o = {c: m.get(c, '') or '' for c in COLS}
        for n in '12':
            if not o['gym' + n]:
                o['gym' + n] = gym(o['fighter' + n], byname.get(W.nk(o['fighter' + n]), ''), o['date'])
        out.append(o)
        mans.append(o)
    # 報告書・本人の記事でノンタイトル戦と分かった試合（data/boxing_japan/nontitle.tsv：kind, date, fighter1, fighter2, source）は入れない（作業5 2026-12-21 8回目）
    NT = {(r['date'], frozenset((W.nk(r['fighter1']), W.nk(r['fighter2'])))) for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'nontitle.tsv')) if r['kind'] == CFG['kind']}
    out = [o for o in out if (o['date'], frozenset((W.nk(o['fighter1']), W.nk(o['fighter2'])))) not in NT]
    # 女子の試合の表題に「女子」が無いもの（備考に「OPBF東洋太平洋〇〇級」とだけ書いた記事）に「女子」を入れる。どちらかの選手の記事の分類が女子ボクサーのとき（作業5 2026-12-21 8回目）
    FEM = {W.nk(re.sub(r'\s*[（(].*', '', t)) for t, x in allp.items() if re.search(r'\[\[Category:[^\]|]*女子ボクサー', x)}
    nf = 0
    for o in out:
        if '女子' not in o['title'] and {W.nk(o['fighter1']), W.nk(o['fighter2'])} & FEM:
            o['title'] = re.sub(r'^(日本|OPBF東洋太平洋)', r'\1女子', o['title'])
            nf += 1
    print('表題に「女子」を入れた', nf)
    # 名前の字の直し（data/boxing_japan/names.tsv：wrong, right, source。記事の題と公式〔JBC の報告書・本人の SNS〕の字が違う人。作業5 2026-12-21）
    NR = W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'names.tsv'))
    NF = {W.nk(r['wrong']): r['right'] for r in NR}
    for o in out:
        for c in ('fighter1', 'fighter2'):
            if W.nk(o[c]) in NF:
                o[c] = NF[W.nk(o[c])]
        for r in NR:
            if o['tnote'].startswith(r['wrong'] + 'が'):   # 名前の一部だけが同じ人（スラフ／ビアチェスラフ・ヤノフスキー）を直さない（作業7 2026-12-21）
                o['tnote'] = r['right'] + o['tnote'][len(r['wrong']):]
    # 会場（data/boxing_japan/venues.tsv：kind, date, fighter, venue, source, note。選手の記事の本文・後楽園ホールの公式の格闘史から。作業7 2026-12-21）
    for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'venues.tsv')):
        if r['kind'] == CFG['kind']:
            h = [o for o in out if o['date'] == r['date'] and W.nk(r['fighter']) in (W.nk(o['fighter1']), W.nk(o['fighter2']))]
            if not h:
                print('会場の行に合う試合が無い', r['date'], r['fighter'])
            for o in h:
                if not o['venue'] or CITYONLY.fullmatch(o['venue']) and r['venue'].split('・')[0] == o['venue'].split('・')[0]:   # 都市の名前だけの会場は、同じ都道府県（国）の会場名の分かる行で置き換える（作業5 2026-12-22）
                    o['venue'] = r['venue']
    # JBC の公式の試合報告書（2024年から。data/boxing_japan/jbc.tsv、fetchers/boxing_japan_jbc.py）：空の会場・所属を埋め、決まり手・R・時間をそろえる（作業5 2026-12-21）
    import boxing_japan_jbc as JB
    JB.new_rows(out, CFG['kind'], G.COUNTRY)
    JB.apply(out, CFG['kind'])
    mid = {id(o) for o in mans}
    for o in out:   # 時間は全部の行、会場は手で足した行だけ（作業5 2026-12-30 35回目）
        if id(o) not in mid and (o['time'] or not o['round'] or not re.search('KO', o['method']) or '終了' in o['method']):
            continue
        # 手で足した行（名鑑など）の空の会場・時間を、選手の記事の本文のその日の文から（作業5 2026-12-21 7回目）。相手の名前（名字）が同じ文にあるときだけ
        ss = []
        for a, b in (('1', '2'), ('2', '1')):
            pg = PAGE.get(W.nk(o['fighter' + a])) or PAGE.get(person(o['fighter' + a], o['date']))
            opp = re.split(r'[・ 　]', o['fighter' + b])[-1]
            opp = opp[:2] if re.match(r'^[一-龥々]{3,}$', opp) else opp
            ss += [q for q in I.get((pg, o['date']), []) if pg and opp in re.split(r'\d+月\s?\d+日', q[:220])[0 if not re.match(r'\s*(?:\d{4}年)?\d+月', q) else 1]]
        if ss and not o['venue'] and id(o) in mid:
            v = re.sub(r'^.*(?:選ばれ|連勝で|[都道府県市区]の)', '', W.prose_venue(ss))
            v = {'大学講堂': ''}.get(v, v)   # 「日本大学講堂」の頭が切れたもの
            if v:
                o['venue'] = W.jploc_pref(v, [])
                nman[0] += 1
        if ss and not o['time'] and o['round'] and re.search('KO', o['method']) and '終了' not in o['method']:
            ts = {f'{int(x[1])}:{int(x[2] or 0):02d}' for q in ss for x in [re.search(rf"(?<!\d){o['round']}(?:回|R|ラウンド)(?:目)?(?:[にで]?)\s*(\d)分(?:(\d+)秒)?", re.split(r'\d+月\s?\d+日', q[:260])[0 if not re.match(r'\s*(?:\d{4}年)?\d+月', q) else 1])] if x}
            if len(ts) == 1:
                o['time'] = ts.pop()
                nman[1] += 1
    print('手で足した行に記事の本文から 会場', nman[0], '時間', nman[1])
    import boxing_cards as BC   # その日の全部の試合の表（data/boxing/cards.tsv・JBC の興行の一覧）から空の会場（作業7 2026-12-21）
    BC.fill(out)
    BC.times(out)
    # KO の時間（data/boxing_japan/times.tsv：kind, date, fighter, time, source, note。空の KO・TKO だけに入れる。作業5 2026-12-22）
    nt = 0
    for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'times.tsv')):
        for o in out:
            if r['kind'] == CFG['kind'] and o['date'] == r['date'] and W.nk(r['fighter']) in (W.nk(o['fighter1']), W.nk(o['fighter2'])) and 'KO' in o['method'] and not o['time']:
                o['time'] = r['time']
                nt += 1
    print('KO の時間の表から', nt)
    # 会場名の分からない王座戦に、歴代王者の表（titlehistories.com）の都市だけを入れる（data/boxing_japan/cities.tsv：kind, date, fighter, city, source, note。
    # 「東京」「兵庫・姫路市」「韓国・ソウル」のように都市だけと分かる形。会場名が後で分かれば、そちらが先に入るのでこの行は使われない。作業5 2026-12-22）
    CT = {(r['date'], W.nk(r['fighter'])): r['city'] for r in W.read_tsv(os.path.join(ROOT, 'data', 'boxing_japan', 'cities.tsv')) if r['kind'] == CFG['kind']}
    nc = 0
    for o in out:
        ct = CT.get((o['date'], W.nk(o['fighter1']))) or CT.get((o['date'], W.nk(o['fighter2'])))
        if ct and not o['venue']:
            o['venue'] = ct
            nc += 1
    print('歴代王者の表から都市だけを入れた', nc)
    for o in out:   # 名鑑の「所属ジム不明」は所属ではない（空にする。作業5 2026-12-26）
        for c in ('gym1', 'gym2'):
            if re.fullmatch(r'(?:所属)?(?:ジム)?不明', o[c] or ''):
                o[c] = ''
    out.sort(key=lambda o: (o['date'], o['fighter1']))
    old = W.read_tsv(os.path.join(D, 'bouts.tsv'))
    print('前の表から住所・票・R・時間を残した', keep_old(out, old))
    if len(out) < len(old) * 0.97:
        raise SystemExit(f'!!! 読めた試合が前より大きく少ないので書き込まない（{len(old)} → {len(out)}）')
    os.makedirs(D, exist_ok=True)
    with open(os.path.join(D, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in out:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ').replace('\n', ' ') for c in COLS) + '\n')
    print(CFG['kind'], 'タイトルマッチ', len(out), '勝敗の食い違いで外した', bad, '会場が空', sum(not o['venue'] for o in out), '所属が空', sum(not o[c] for o in out for c in ('gym1', 'gym2')), '/', 2 * len(out))


def keep_old(out, old):
    """前の表の同じ試合（同じ日・同じ2人）に手で足してあった出典の住所・決まり手の票・R・KO の時間・詳しい会場・備考を残す。
    自動の取り込みは記事から作り直すので、作業員が表に書き足した名鑑の住所（新人王 106行）や「判定3-0」の票が
    毎回消えていた（1月1日 9:20 の boxing_wiki。作業5 2027-01-01 51回目）。新しい値が空か、前の値の頭と同じ短い形のときだけ残す。"""
    OI = {}
    for q in old:
        OI.setdefault((q['date'], frozenset((W.nk(q['fighter1']), W.nk(q['fighter2'])))), q)
    n = 0
    for o in out:
        q = OI.get((o['date'], frozenset((W.nk(o['fighter1']), W.nk(o['fighter2'])))))
        if not q or q.get('winner') is None:
            continue
        same_side = W.nk(q['fighter1']) == W.nk(o['fighter1'])
        qw = q['winner'] if same_side or q['winner'] not in ('1', '2') else {'1': '2', '2': '1'}[q['winner']]
        if str(qw) != str(o['winner']):
            continue
        ch = False
        us = (o.get('url') or '').split()
        extra = [u for u in (q.get('url') or '').split() if u not in us]
        if extra:
            o['url'] = ' '.join(us + extra)
            ch = True
        qm, om = q.get('method') or '', o.get('method') or ''
        if qm != om and (not om or (qm.startswith(om) and re.fullmatch(r'[-0-9０-９ 　()（）]+', qm[len(om):]))):
            o['method'] = qm
            ch = True
        if not o.get('round') and q.get('round') and (not om or qm.startswith(om)):
            o['round'] = q['round']
            ch = True
        if not o.get('time') and q.get('time') and str(q.get('round')) == str(o.get('round')) and 'KO' in (o.get('method') or ''):
            o['time'] = q['time']
            ch = True
        # 会場：前の方が詳しい（今回の「富山」が前の「富山・富山市体育館」の頭）か今回が空なら前のまま。備考（「…が12度目の防衛」）も今回が空なら前のまま（所属は取り込みがわざと空にすることがあるので戻さない）
        ov, qv = o.get('venue') or '', q.get('venue') or ''
        if qv and qv != ov and (not ov or (qv.startswith(ov) and qv[len(ov):len(ov) + 1] in '・（(')):
            o['venue'] = qv
            ch = True
        if not o.get('tnote') and q.get('tnote'):
            o['tnote'] = q['tnote']
            ch = True
        n += ch
    return n


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] in ('parse', 'parse_opbf'):
        if sys.argv[1] == 'parse_opbf':
            CFG['kind'] = 'opbf'
            D = os.path.join(ROOT, 'data', 'boxing_opbf')
        parse(sys.argv[2])
    else:
        print(__doc__)
