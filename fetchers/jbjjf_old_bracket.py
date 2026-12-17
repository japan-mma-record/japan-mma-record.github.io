"""JBJJF の2016〜2021年の大会の、大会前に公開されたトーナメント表（PDF）と【公式結果】の入賞者から、試合を入れる（作業G 2026-12-15）

2021年9月以前の【公式結果】の記事には表へのリンクが無いが、公式サイトの https://www.jbjjf.com/entrylist/<年>/<大会の略号>/ に
エントリーリスト（entry_list2.htm）とトーナメント表（t.pdf、日ごとに t1.pdf・t2.pdf など）が残っている（略号は all_ch19＝第19回全日本、kyu_ch12＝第12回九州 など。
見つけた略号と大会の対応は data/jbjjf_old_bracket/done.tsv）。表は大会の前のもので勝ち上がりは書かれていない。
決まり（fetchers/bt_bracket.py・kok_bracket.py と同じ）：
- 表のつながりと公式の順位の両方から勝ち負けがはっきり決まる試合だけ（決勝＝優勝と準優勝、準決勝＝決勝に出た選手と3位の選手、3人の区分の1・2回戦）。
- 順位に名前の無い選手の試合は、欠場だったかもしれないので入れない。同じ所属どうしも入れない（試合をせずに順位を決めることがある）。
- 表が2ページにまたがる区分、表と順位の名前・つながりが合わない区分は、区分ごと入れない。決まり手は出典に無いので空。
大会は PDF の選手と入賞者（data/podium.tsv の jbjjf）の名前が区分ごとに合う大会に決める（略号の名前では決めない）。
使い方：python3 fetchers/jbjjf_old_bracket.py <PDF のフォルダ> [--save] [--show] [--pro 団体キー,団体キー]   PDF の名前は「<年>__<略号>__<ファイル名>.pdf」（表の PDF が無い大会は「…__entry_list2.htm」を置くと、参加2人の区分の決勝だけ入れる）
  （_site を作ったあとに動かす。大会番号を _site/data/events.json から取るため）
"""
import collections, csv, difflib, glob, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'jbjjf_old_bracket')
nk = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or '')).strip()
TR = str.maketrans('髙﨑齋齊邊邉濵濱澤廣國櫻眞', '高崎斎斉辺辺浜浜沢広国桜真')


def nkey(s):
    return re.sub(r"[\s・･=＝.\-ー'`’,]", '', nk(s).translate(TR)).lower()


def rom(s):
    s = ''.join(c for c in unicodedata.normalize('NFD', nk(s)) if not unicodedata.combining(c)).lower()
    return ' '.join(sorted(re.findall('[a-z]+', s)))


def gkey(s):
    return re.sub('(ブラジリアン)?柔術(アカデミー|クラブ)?$|アカデミー$|道場$|bjj$|jiujitsu$', '', nkey(s))


def dkey(s):
    """区分の名前をそろえる（「アダルト 黒帯 フェザー級（-70kg）」と「アダルト黒帯フェザー級」を同じにする）"""
    s = re.sub(r'\(.*?\)', '', nk(s)).replace('ぺ', 'ペ').replace('アブソリュート', 'アブソルート')   # 2007年の表と結果の書き方のゆれ
    s = re.sub(r'^ADCC\s+(?=[-+]\d)', '', s)   # 2017年の表の「ADCC -65.9kg級」（結果の記事は「-65.9kg級」）
    s = re.sub(r'^(男子)', '', s.replace('無差別級', 'オープンクラス').replace('オープンクラス級', 'オープンクラス').replace('アブソルート級', 'オープンクラス'))
    return re.sub(r'[\s/・|]', '', s)


def charts(pdf):
    """[(区分, 人数, [(y, 名前, 所属)], 敗者の枠の位置か None, 勝ち上がりの木か None)]"""
    import pdfplumber
    out = []
    for pg in pdfplumber.open(pdf).pages:
        W = [dict(w, t=nk(w['text'])) for w in pg.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=2)]
        ct = lambda w: (w['top'] + w['bottom']) / 2
        R = pg.rects + pg.lines
        bar = [r for r in R if r['x1'] - r['x0'] > 250 and r['bottom'] - r['top'] > 8]   # 区分の黒い見出し
        bar.sort(key=lambda r: r['top'])
        ttl = lambda h: ' '.join(w['t'] for w in sorted((w for w in W if h['top'] - 2 < ct(w) < h['bottom'] + 2), key=lambda w: w['x0']))
        bar = [h for h in bar if re.search(r'人$', ttl(h)) and '敗者' not in ttl(h)]   # 灰色の「1回戦の敗者」の枠は見出しではない
        for i, h in enumerate(bar):
            m = re.match(r'(.+?(?:級|クラス|無差別|未満|以上))\s*(.*?)\s(\d+)\s*人$', ttl(h))
            if not m:
                continue
            y0, y1 = h['bottom'], (bar[i + 1]['top'] if i + 1 < len(bar) else pg.height)
            x0 = h['x0']
            V = [r for r in R if r['x1'] - r['x0'] < 3.2 and y0 < r['top'] and r['bottom'] < y1 + 2]
            H = [r for r in R if r['bottom'] - r['top'] < 3.2 and r['x1'] - r['x0'] > 8 and y0 < r['top'] and r['bottom'] < y1]
            # 選手の枠：左端から始まる細い横線3本（上・名前と所属の間・下）
            L = [r for r in H if abs(r['x0'] - x0) < 4 and r['x1'] - r['x0'] > 120]
            if not L:
                continue
            xr = collections.Counter(round(r['x1']) for r in L).most_common(1)[0][0]
            names = [w for w in W if y0 < ct(w) < y1 and w['x0'] > x0 - 3 and w['x1'] < xr + 6]
            # 選手の枠の右から出る線（太い横線）の高さ＝名前と所属の間
            ex = []
            for r in sorted((r for r in H if abs(r['x0'] - xr) < 4 and r['bottom'] - r['top'] > .9), key=lambda r: r['top']):
                y = (r['top'] + r['bottom']) / 2
                if not ex or y - ex[-1] > 8:
                    ex.append(y)
            ent, slot = [], None
            for y in ex:
                nm = sorted((w for w in names if y - 17 < ct(w) < y - 1), key=lambda w: w['x0'])
                gy = sorted((w for w in names if y - 1 <= ct(w) < y + 12), key=lambda w: w['x0'])
                n, g = ' '.join(w['t'] for w in nm), ' '.join(w['t'] for w in gy)
                if '敗者' in n + g:
                    slot = len(ent)
                    continue
                ent.append((y, re.sub(r'^[※☆★*]\s*', '', n).strip(), g))
            n = int(m[3])
            tr = None
            if slot is None and len(ent) > 2:
                pool = [(e[0], k) for k, e in enumerate(ent)]
                B = []
                for r in sorted((r for r in V if r['x0'] > xr + 3 and r['x1'] - r['x0'] > .9), key=lambda r: (r['x0'], r['top'])):
                    q = next((b for b in B if abs(b[0] - r['x0']) < 3 and r['top'] <= b[2] + 3 and r['bottom'] >= b[1] - 3), None)
                    if q:
                        q[1], q[2] = min(q[1], r['top']), max(q[2], r['bottom'])
                    else:
                        B.append([r['x0'], r['top'], r['bottom'], r['x1']])
                for x, a, b, x1 in sorted(B):
                    u = [p for p in pool if abs(p[0] - a) < 4]
                    v = [p for p in pool if abs(p[0] - b) < 4]
                    if len(u) != 1 or len(v) != 1 or u == v:
                        continue
                    o = [(r['top'] + r['bottom']) / 2 for r in H if abs(r['x0'] - x1) < 4 and a - 2 < r['top'] < b + 2]
                    y = min(o, key=lambda z: abs(z - (a + b) / 2)) if o else (a + b) / 2
                    pool = [p for p in pool if p not in (u[0], v[0])] + [(y, (u[0][1], v[0][1]))]
                tr = ('T', pool[0][1]) if len(pool) == 1 else None
            out.append((m[1], n, ent, slot, tr))
    return out


def entry(path):
    """エントリーリスト（entry_list2.htm）の「（2名）」の区分だけを charts と同じ形で返す（表の PDF が残っていない大会用。優勝と準優勝がその2人なら決勝がある）"""
    import html
    t = open(path, 'rb').read().decode('cp932', 'replace')
    out = []
    for p in re.split(r'(?i)<TD COLSPAN="2"', t)[1:]:
        m = re.search(r'<B>([^<（]+?)(?:&nbsp;|\s)*（(\d+)名）', p)
        if not m or m[2] != '2':
            continue
        ent = [(i, nk(html.unescape(re.sub(r'(?is)<FONT.*?</FONT>|<[^>]+>', '', a))), nk(html.unescape(re.sub('<[^>]+>', '', b))).strip('()'))
               for i, (a, b) in enumerate(re.findall(r'(?is)<TR><TD[^>]*>(.*?)</TD>\s*<TD[^>]*>(.*?)</TD>', p))]
        out.append((nk(m[1]), 2, ent, None, None))
    return out


def hand(path):
    """ほかの道具や目で読んだ表（[[区分, [名前…], 勝ち上がりの木か null, 「1回戦の敗者」の枠の位置か null], …]。作業M 2026-12-17。文字を取り出せない PDF・昔の HTML の表に使う）"""
    tup = lambda x: tuple(tup(y) for y in x) if isinstance(x, list) else x
    return [(d, len(n), [(i, nk(x), f'？{i}') for i, x in enumerate(n)], slot, ('T', tup(tr)) if tr and slot is None else None) for d, n, tr, slot in json.load(open(path, encoding='utf-8'))]


def same(chart, ja, en):
    """表の「橋本知之 Tomoyuki Hashimoto」と入賞者の名前（日本語／ローマ字）が同じか"""
    c = nkey(chart)
    for n in (ja, en):
        k = nkey(n)
        if not k:
            continue
        if c == k or (re.search('[一-龥ぁ-んァ-ヶ]', n) and len(k) >= 2 and c.startswith(k) and not re.match('[一-龥々ぁ-んァ-ヶー]', c[len(k):])):
            return True
        if rom(n) and len(rom(n)) > 4 and rom(n) == rom(re.sub('[一-龥々ぁ-んァ-ヶー]', ' ', chart)):
            return True
    return False


def find(ent, ja, en, team):
    c = [i for i, e in enumerate(ent) if same(e[1], ja, en)]
    if len(c) == 1:
        return c[0]
    if not c and team:   # 1字だけ違う名前。所属が同じで、ほかにいないときだけ
        k = nkey(ja or en)
        c = [i for i, e in enumerate(ent) if gkey(e[2]) == gkey(team) and len(k) >= 3 and difflib.SequenceMatcher(None, nkey(e[1])[:len(k)], k).ratio() >= .6]
        if len(c) == 1:
            return c[0]
    return None


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def main():
    import kok_bracket as K
    show = '--show' in sys.argv
    pro = set(sys.argv[sys.argv.index('--pro') + 1].split(',')) if '--pro' in sys.argv else {'jbjjf'}   # JBJJF と同じ形の表を使うほかの主催（IF-PROJECT の dellariva・gi_amateur など）
    p = os.environ.get('EVENTS_JSON') or os.path.join(ROOT, '_site', 'data', 'events.json')
    ev = [e for e in json.load(open(p, encoding='utf-8')) if e[2] in pro] if os.path.exists(p) else []
    bySrc = collections.defaultdict(list)
    for e in ev:
        for u in e[5]:
            bySrc[(e[1], u.rstrip('/'))].append(e)
    pod = collections.defaultdict(lambda: collections.defaultdict(list))   # 大会 → 区分 → 入賞者
    info = {}
    for r in read(os.path.join(ROOT, 'data', 'podium.tsv')):
        if r['promotion'] in pro:
            k = (r['date'], r['event_name_ja'])
            pod[k][dkey(r['division'])].append(r)
            info[k] = r
    have = collections.defaultdict(set)   # すでにある試合（記事から入れたもの）
    for p in (os.path.join(ROOT, 'data', 'bjj_reports', 'bouts.tsv'),):
        for r in read(p):
            have[r['event_id']].add(frozenset((nkey(r['fighter1']), nkey(r['fighter2']))))
    # 記事の試合が名前の書き方違い（ケネス・トーマス／Kenneth Thomas）で二重にならないように：同じ区分の決勝、同じ区分の準決勝で勝った人が同じもの
    dates = {e[0]: e[1] for e in ev}
    lab0 = {(m['date'], nkey(m['fighter1']), nkey(m['fighter2'])): m['label'] for m in read(os.path.join(ROOT, 'data', 'bjj_reports', 'mats.tsv'))}
    stage = set()
    for r in read(os.path.join(ROOT, 'data', 'bjj_reports', 'bouts.tsv')):
        l = lab0.get((dates.get(r['event_id'], ''), nkey(r['fighter1']), nkey(r['fighter2'])), '')
        if '準決勝' in l:
            stage.add((r['event_id'], dkey(r['weight']), '準決勝', nkey(r['fighter1'] if r['winner'] == '1' else r['fighter2'])))
        elif '決勝' in l and '準' not in l and '3位' not in l:
            stage.add((r['event_id'], dkey(r['weight']), '決勝', ''))
    own = collections.defaultdict(set)   # 前の回にこの道具で入れた試合（同じ2人・同じ区分）
    for r in read(os.path.join(OUT, 'bouts.tsv')):
        own[r['event_id']].add((frozenset((nkey(r['fighter1']), nkey(r['fighter2']))), dkey(r['weight'])))
    done = {r['file'] for r in read(os.path.join(OUT, 'done.tsv'))}
    p = os.path.join(sys.argv[1], 'src.json')   # 公式サイトの entrylist でない所（主催の if-pro.com・adccj.com）の表の住所 {ファイル名: 住所}
    srcs = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    T = collections.Counter()
    res = collections.OrderedDict()
    log = []
    for f in sorted(glob.glob(os.path.join(sys.argv[1], '*.pdf')) + glob.glob(os.path.join(sys.argv[1], '*.htm')) + glob.glob(os.path.join(sys.argv[1], '*__*.json'))):
        base, ext = os.path.splitext(os.path.basename(f))
        y, slug, fn = base.split('__')
        if f'{y}/{slug}/{fn}{ext}' in done:
            continue
        try:
            ch = charts(f) if ext == '.pdf' else hand(f) if ext == '.json' else entry(f)
        except Exception as e:
            print(base, '読めない', e)
            continue
        if 'jbjjf' not in pro:   # IF-PROJECT の2014年の表は「内藤裕希 ないとう ゆうき」と読みが付く
            for c in ch:
                c[2][:] = [(e[0], re.sub(r'^(.*[一-龥々ァ-ヶー]\S*)\s+[ぁ-んー\s]+$', r'\1', e[1])) + tuple(e[2:]) for e in c[2]]
        # 大会を決める：同じ年の大会で、区分と名前の合う入賞者の数
        sc = collections.Counter()
        for k in pod:
            if k[0][:4] != y and not (k[0][:4] == str(int(y) + 1) and k[0][5:7] == '01'):
                continue
            for d, n, ent, slot, tr in ch:
                for r in pod[k].get(dkey(d), ()):
                    if find(ent, r['name_ja'], r['name_en'], '') is not None:
                        sc[k] += 1
        if not sc:
            print(base, '区分', len(ch), '合う大会が無い')
            log.append((base + ext, '', '合う大会が無い', 0))
            continue
        top = sc.most_common(1)[0][0]
        import datetime
        D = lambda s: datetime.date.fromisoformat(s)
        keys = [k for k, v in sc.items() if abs((D(k[0]) - D(top[0])).days) <= 2 and v >= 2]
        st = collections.Counter()
        for d, n, ent, slot, tr in ch:
            if n < 2:
                st['1人'] += 1
                continue
            c = [(sum(find(ent, r['name_ja'], r['name_en'], '') is not None for r in pod[k][dkey(d)]), k) for k in keys if dkey(d) in pod[k]]
            c = [x for x in c if x[0]]
            # 前の日・次の日の別の大会に同じ2人が出ていることがある：全員の名前が合う大会、同じならこの表の選手がいちばん多く合う大会
            c = [(x[0] == len(pod[x[1]][dkey(d)]), x[0], sc[x[1]], x[1]) for x in c]
            if not c:
                st['結果に無い区分'] += 1
                continue
            k = max(c)[3]
            rs = pod[k][dkey(d)]
            if n != len(ent) and not (tr and abs(n - len(ent)) == 1):   # 1人だけ違うのは、表を作ったあとの欠場（木がつながっていれば使う）。大きく違うのは2ページにまたがる表
                st['人数が合わない'] += 1
                if show:
                    print('  人数', base, d, n, [e[1] for e in ent])
                continue
            ix = [find(ent, r['name_ja'], r['name_en'], r['team']) for r in rs]
            if None in ix or len(set(ix)) != len(ix):
                st['名前が合わない'] += 1
                if show:
                    print('  名前', base, d, [e[1:] for e in ent], [(r['place'], r['name_ja'] or r['name_en']) for r in rs])
                continue
            # kok_bracket.solve は名前で探すので、番号を名前の代わりに渡す
            E = [(e[0], f'番{i}号', '') for i, e in enumerate(ent)]
            P = [(int(r['place'] or 9), f'番{i}号', '') for r, i in zip(rs, ix)]
            bs, why = K.solve(E, slot, tr, P)
            if why:
                st[why] += 1
                if show and why != '1人':
                    print('  ', why, base, d, n, [e[1] for e in ent], slot, tr, [(r['place'], i) for r, i in zip(rs, ix)])
                continue
            st['区分'] += 1
            by = {i: r for r, i in zip(rs, ix)}
            for w, l, lab in bs:
                a, b = by[w], by[l]
                if gkey(a['team'] or ent[w][2]) == gkey(b['team'] or ent[l][2]) or gkey(ent[w][2]) == gkey(ent[l][2]):
                    st['同門'] += 1
                    continue
                res.setdefault(k, []).append((a, b, lab, srcs.get(base) or f'https://www.jbjjf.com/entrylist/{y}/{slug}/{fn}{ext}'))
                st['試合'] += 1
        T.update(st)
        print(base, '→', [(k[0], k[1][:22], sc[k]) for k in keys][:5], dict(st))
        log.append((base + ext, ' '.join(sorted({k[0] for k in keys})), '・'.join(k[1] for k in keys), st['試合']))
    print('合計', dict(T), '大会', len(res))
    if '--save' not in sys.argv:
        return
    os.makedirs(OUT, exist_ok=True)
    files = {n: [] for n in ('events', 'bouts', 'gyms', 'mats')}
    old = collections.defaultdict(lambda: 1000)   # 記事から入れた試合（data/bjj_reports）と番号が重ならないように 1001 から
    for r in read(os.path.join(OUT, 'bouts.tsv')):
        old[r['event_id']] = max(old[r['event_id']], int(r['match_no']))
    olde = {r['event_id'] for r in read(os.path.join(OUT, 'events.tsv'))}
    for k, bs in res.items():
        r0 = info[k]
        e = [x for x in bySrc[(k[0], r0['source_url'].split(' ')[0].rstrip('/'))]] or [x for x in ev if x[1] == k[0] and nkey(x[3]) == nkey(k[1])]
        if len(e) > 1:
            e = [x for x in e if nkey(x[3]) == nkey(k[1])] or e[:1]
        if not e:
            print('大会が見つからない', k)
            continue
        e = e[0]
        seen = set(have[e[0]])
        n = old[e[0]]
        for a, b, lab, src in bs:
            x, z = a['name_ja'] or a['name_en'], b['name_ja'] or b['name_en']
            p = frozenset((nkey(x), nkey(z)))
            if (p, dkey(a['division'])) in own[e[0]] or (p, dkey(a['division']), lab) in seen or p in seen or len(p) < 2:
                continue
            if (e[0], dkey(a['division']), lab, nkey(x) if lab == '準決勝' else '') in stage:
                continue
            seen.add((p, dkey(a['division']), lab))
            n += 1
            files['bouts'].append(dict(event_id=e[0], match_no=n, fighter1=x, fighter2=z, winner=1, weight=a['division'], rule='グラップリング' if re.search('グラップリング|grappling|adcc', e[3], re.I) and '帯' not in a['division'] else '柔術'))
            files['mats'].append(dict(date=e[1], fighter1=x, fighter2=z, division=a['division'], label=lab))
            for nm, q in ((x, a), (z, b)):
                if q['team']:
                    files['gyms'].append(dict(event_id=e[0], match_no=n, name=nm, gym=q['team'], source=q['source_url'].split(' ')[0]))
        if e[0] not in olde:
            files['events'].append(dict(event_id=e[0], promotion=e[2], date=e[1], name=e[3], venue=r0['venue'] or e[4], sources=' '.join(dict.fromkeys([r0['source_url'].split(' ')[0]] + [s for _, _, _, s in bs]))))
    for n, rows in files.items():
        cols = open(os.path.join(ROOT, 'data', 'bjj_reports', n + '.tsv'), encoding='utf-8').readline().rstrip('\n').split('\t')
        p = os.path.join(OUT, n + '.tsv')
        new = not os.path.exists(p)
        with open(p, 'a', encoding='utf-8', newline='') as h:
            w = csv.DictWriter(h, cols, delimiter='\t', lineterminator='\n', restval='', extrasaction='ignore')
            if new:
                w.writeheader()
            w.writerows(rows)
        print(n, len(rows))
    p = os.path.join(OUT, 'done.tsv')
    new = not os.path.exists(p)
    with open(p, 'a', encoding='utf-8') as h:
        if new:
            h.write('file\tdate\tevents\tbouts\n')
        for base, d, nm, c in log:
            y, slug, fn = base.split('__')
            h.write(f'{y}/{slug}/{fn}\t{d}\t{nm}\t{c}\n')


if __name__ == '__main__':
    main()
