#!/usr/bin/env python3
"""日本人選手のプロボクシング世界タイトルマッチ（WBA・WBC・IBF・WBO）を、日本語版 Wikipedia の選手の記事の戦績表から取り込む（作業J、2026-12-17 から）。
GitHub の自動実行（.github/workflows/boxing_wiki.yml）で毎週動く。Python の標準機能だけで動く。

  python3 fetchers/boxing_wiki.py fetch <フォルダ>   … 記事の元の文章を <フォルダ>/pages.json に集める（ネットが要る）
  python3 fetchers/boxing_wiki.py parse <フォルダ>   … pages.json を読んで data/boxing/events.tsv・bouts.tsv を作る
"""
import csv, datetime, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = 'https://ja.wikipedia.org/w/api.php'
UA = 'JapanMMARecordBot/1.0 (https://japan-mma-record.github.io/; record archive)'
CATS = ['Category:日本のボクサー', 'Category:日本の男子ボクサー', 'Category:日本の女子ボクサー', 'Category:日本のプロボクサー', 'Category:日本のボクシング世界王者', 'Category:在日朝鮮人のボクサー', 'Category:在日韓国・朝鮮人のボクサー']
LISTS = ['日本のボクシング世界王者一覧', '日本のボクサー', '日本のボクシング史', '世界ボクシング協会世界王者一覧', '世界ボクシング評議会世界王者一覧', '国際ボクシング連盟世界王者一覧',
         '世界ボクシング機構世界王者一覧', 'ボクシング世界王座に挑戦した日本人選手一覧', '女子ボクシング世界王者一覧']


ENLISTS = [f'List of {o} {f}world champions' for o in ('WBA', 'WBC', 'IBF', 'WBO') for f in ('', 'female ')] + ['List of world flyweight boxing champions', 'List of world bantamweight boxing champions', 'List of current female world boxing champions']


def api(lang='ja', **q):
    q.update(format='json', action='query', maxlag='5')
    u = API.replace('//ja.', f'//{lang}.') + '?' + urllib.parse.urlencode(q)
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90) as r:
                j = json.load(r)
            if 'error' not in j:
                return j
            print('API', j['error'].get('code'))
        except Exception as e:
            print('ERR', e)
        time.sleep(10 * (i + 1))
    raise SystemExit('!!! Wikipedia が読めない')


def members(cat):
    pages, subs, c = [], [], {}
    while True:
        j = api(list='categorymembers', cmtitle=cat, cmlimit='500', cmnamespace='0|14', **c)
        for m in j['query']['categorymembers']:
            (subs if m['ns'] == 14 else pages).append(m['title'])
        if 'continue' not in j:
            return pages, subs
        c = j['continue']
        time.sleep(1)


def texts(titles, lang='ja', redir=None):
    out = {}
    titles = sorted(set(titles))
    for i in range(0, len(titles), 50):
        c = {}
        while True:
            j = api(lang, prop='revisions', rvprop='content', rvslots='main', redirects='1', titles='|'.join(titles[i:i + 50]), **c)
            for r in (j['query'].get('redirects') or []) + (j['query'].get('normalized') or []):
                if redir is not None:
                    redir[r['from']] = r['to']
            for p in j['query'].get('pages', {}).values():
                if p.get('revisions'):
                    out[p['title']] = p['revisions'][0]['slots']['main']['*']
            if 'continue' not in j:
                break
            c = j['continue']
        time.sleep(1)
    return out


def enlinks(titles):
    out, titles = {}, sorted(set(titles))
    for i in range(0, len(titles), 50):
        j = api(prop='langlinks', lllang='en', lllimit='500', redirects='1', titles='|'.join(titles[i:i + 50]))
        for p in j['query'].get('pages', {}).values():
            for l in p.get('langlinks') or []:
                out[p['title']] = l['*']
        time.sleep(1)
    return out


def links(x):
    return {m.split('#')[0].strip() for m in re.findall(r'\[\[([^\]|:]+)', x or '')} - {''}


def fetch(out):
    seen, todo, titles = set(), [(c, 0) for c in CATS], set()
    while todo:
        c, d = todo.pop(0)
        if c in seen:
            continue
        seen.add(c)
        ps, subs = members(c)
        print(c, len(ps), subs)
        titles |= set(ps)
        if d < 3:
            todo += [(s, d + 1) for s in subs if re.search('ボク|王者', s)]
    pages = texts(LISTS)
    for t in LISTS[:1] + LISTS[7:]:   # 一覧の記事からリンクされている選手（日本のジム所属の外国籍の選手など）
        titles |= {m.split('#')[0].strip() for m in re.findall(r'\[\[([^\]|:]+)', pages.get(t, '')) if not re.search(r'級|協会|評議会|連盟|機構|一覧|^\d', m)}
    titles.discard('')
    pages.update(texts(titles))
    # 世界王者（4団体の歴代王者の一覧）と、選手の記事の戦績表からリンクされている相手の記事（日本の選手の記事に無い試合を、相手の記事から見つけるため）
    opp = set()
    for t in LISTS[3:7] + LISTS[8:]:
        opp |= links(pages.get(t))
    for x in list(pages.values()):
        for l in re.findall(r'\{\{[Ff]ightstatscont.*', x):
            if re.search('世界|WB[ACO]|IBF', l):
                opp |= links(l)
    opp = {t for t in opp if t not in pages and not re.search(r'級$|協会|評議会|連盟|機構|一覧|^\d', t)}
    ja2 = {t: x for t, x in texts(opp).items() if re.search('ボクサー|ボクシング', x)}
    print('相手の記事', len(ja2))
    ll = enlinks(list(pages) + list(ja2))
    en = set(ll.values())
    for x in texts(ENLISTS, 'en').values():
        en |= links(x)
    redir = {}
    ent = {}
    for t, x in texts(en, 'en', redir).items():
        if 'box' not in x.lower():
            continue
        m = re.search(r'^==+[^=\n]*(?:[Bb]oxing record|[Rr]ecord)[^=\n]*==+$', x, re.M)
        ent[t] = x[m.start():] if m and t not in ll.values() else x
    print('英語版', len(ent))
    os.makedirs(out, exist_ok=True)
    json.dump({'ja2': ja2, 'll': ll, 'en': ent, 'redir': redir}, open(os.path.join(out, 'more.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(pages, open(os.path.join(out, 'pages.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('記事', len(pages))


# ---------------------------------------------------------------- 読み取り
DIVS = 'ライトミニマム ミニフライ ミニマム ストロー アトム ライトフライ ジュニアフライ スーパーフライ ジュニアバンタム フライ スーパーバンタム ジュニアフェザー バンタム スーパーフェザー ジュニアライト フェザー スーパーライト ジュニアウェルター ライトウェルター ライトヘビー ライト スーパーウェルター ジュニアミドル ウェルター スーパーミドル ミドル クルーザー スーパーヘビー ヘビー'.split()
SAME = {'ジュニアフライ': 'ライトフライ', 'ジュニアバンタム': 'スーパーフライ', 'ジュニアフェザー': 'スーパーバンタム', 'ジュニアライト': 'スーパーフェザー', 'ジュニアウェルター': 'スーパーライト',
        'ライトウェルター': 'スーパーライト', 'ジュニアミドル': 'スーパーウェルター', 'ストロー': 'ミニマム', 'ミニフライ': 'ミニマム', 'ライトミニマム': 'アトム'}   # 日本での今の呼び方にそろえる（ライトミニマム＝アトム）
DV = '(?:' + '|'.join(sorted(DIVS, key=len, reverse=True)) + ')'
ORGS = ('WBA', 'WBC', 'IBF', 'WBO')
O = '(?:WBA|WBC|IBF|WBO)'
EXP = re.compile(r'((?:(?:' + O + r'|IBO|OPBF|日本|WBU|WIBA|WIBF|IFBA|IBA|IBC|IBU|リングマガジン)(?:スーパー|暫定)?[・、／/&＆ ]*)*)(女子)?(世界)?(女子)?[・ ]?(' + DV
                 + r')級?(?![^ ]*(?:シルバー|ゴールド|ダイヤモンド|インター|挑戦者決定|位決定|アジア))([^ ]*)')
CIR = {c: str(i) for i, c in enumerate('①②③④⑤⑥⑦⑧⑨⑩', 1)}


def plain(s):
    s = re.sub(r'<!--.*?-->', '', s or '', flags=re.S)
    s = re.sub(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{\s*(?:R|Refnest|efn|注釈|要出典|Sfn)\b[^{}]*(?:\{\{[^{}]*\}\}[^{}]*)*\}\}', '', s, flags=re.I)
    s = re.sub(r'\{\{仮リンク\|([^|}]*)\|[^}]*\}\}', r'\1', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r"'''?", '', s)
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'</?(?:small|span|nowiki|sup)[^>]*>', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def tpl(x):
    """戦績表の1行（{{Fightstatscont|番号|日付|勝敗|時間|内容|相手|国籍|備考}}）"""
    for m in re.finditer(r'\{\{\s*[Ff]ightstatscont\s*\|', x):
        i, d, cur, out = m.end(), 1, '', []
        while i < len(x) and d:
            c = x[i:i + 2]
            if c in ('{{', '[['):
                d += 1; cur += c; i += 2
            elif c in ('}}', ']]'):
                d -= 1; i += 2
                if d: cur += c
            elif x[i] == '|' and d == 1:
                out.append(cur); cur = ''; i += 1
            else:
                cur += x[i]; i += 1
        out.append(cur)
        yield out + [''] * (8 - len(out))


def jdate(s):
    m = re.search(r'(\d{4})\s*[年.月]\s*(?:12年)?(\d{1,2})\s*[月.]\s*(\d{1,2})', plain(s))
    return '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else ''


def titled(note):
    """備考の欄から世界タイトルマッチを読む（アジア・ユース・シルバーなどの地域の王座や挑戦者決定戦は入れない）"""
    res = None
    for s in re.split(r'[ 　/／](?![^（]*）)', note):
        if re.search(r'挑戦者決定戦|位決定戦|ユース|シルバー|ゴールド|ダイヤモンド王座決定', s):
            continue
        for m in EXP.finditer(s):
            pre, orgs, w = m[1] or '', re.findall(O, m[1] or ''), bool(m[2] or m[4])
            if re.search('アジア|オセアニア|インター|パン', s[:m.start()][-14:]) or not (m[3] or (w and orgs)):
                continue
            if not orgs and (re.search(r'IBO|WBU|WI|IFBA|IBA|IBC|IBU|OPBF|日本', pre) or re.search(r'[A-Z]{3,}', s[:m.start(5)])):
                continue
            if res is None:
                res = {'orgs': [], 'w': w, 'div': m[5], 'tail': '', 'interim': '暫定' in pre + m[6] and 'スーパー' not in pre}
            res['orgs'] += [o for o in orgs if o not in res['orgs']]
            res['tail'] += m[6]
    return res


def bouts_of(page, x):
    """選手の記事の戦績表から世界タイトルマッチを読む。「WBA防衛3」のような行は、その前に取った王座の階級で読む"""
    belts, out = {}, []
    for a in tpl(x):
        note, wl = plain('|'.join(a[7:])).strip('| ').replace('女性世界', '女子世界').replace('女子暫定・世界', '女子世界').replace('防衛①', '防衛1'), a[2]
        r = '1' if re.search(r'Yes2|☆|○', wl) and not re.search('No2|★', wl) else '2' if re.search(r'No2|★|●', wl) else 'draw' if re.search(r'△|分|[Dd]raw', wl) else ''
        if not r and re.search('NC|無効', plain(a[4])):
            r = 'nc'
        T, defs, fall = titled(note), {}, set()
        for m in re.finditer(r'((?:' + O + r'[・、]?)+)(女子)?(世界)?(王座)?防衛(\d+|[①-⑩]|失敗)', note):
            if not re.search(r'(アジア|シルバー|ユース)$', note[:m.start()]):
                for o in re.findall(O, m[1]):
                    defs[o] = CIR.get(m[5], m[5])
        m = re.search(r'世界王座(初防衛|防衛(\d+))', note)
        if m:
            defs.update({o: m[2] or '1' for o in belts})
        for m in re.finditer(r'((?:' + O + r'[・、]?)+)(世界)?(暫定)?(王座)?陥落', note):
            fall |= set(re.findall(O, m[1]))
        if T is None:
            held = [o for o in ORGS if o in belts and (o in defs or o in fall)]
            if not held:
                continue
            b = belts[held[0]]
            T = {'orgs': held, 'w': b['w'], 'div': b['div'], 'tail': 'タイトルマッチ', 'interim': b['interim']}
        mm = re.search(r'防衛(\d+|[①-⑩])', T['tail'] + note)
        if mm and not defs:
            defs = {o: CIR.get(mm[1], mm[1]) for o in T['orgs'] or ['']}
        lost = bool(re.search('陥落|防衛失敗', note))
        own = {o for o in T['orgs'] or [''] if o in belts and (belts[o]['div'] == T['div'] and (defs or lost or not re.search('決定戦|獲得|挑戦', note)))}
        lk = re.search(r'\[\[([^\]|#]+)', a[5])
        rt = plain(a[3])
        m = re.match(r'(\d+)\s*R\s*(?:(\d+)\s*[:：]\s*(\d+))?\s*(終了)?', rt)
        out.append({'page': page, 'date': jdate(a[1]), 'res': r, 'method': plain(a[4]), 'round': m[1] if m else '', 'time': f'{int(m[2])}:{int(m[3]):02d}' if m and m[2] else '', 'end': bool(m and m[4]) or rt.endswith('終了'),
                    'opp': re.sub(r'\s*[（(].*', '', plain(a[5])).strip(' 　'), 'olink': lk[1].strip() if lk else '', 'ojp': bool(re.search('JPN|日本', a[6])),
                    'T': T, 'defs': defs, 'lost': lost, 'own': sorted(own), 'note': note})
        if r == '1':
            for o in T['orgs'] or ['']:
                belts[o] = {'div': T['div'], 'w': T['w'], 'interim': T['interim'] and '正規' not in note}
        elif r == '2' and (lost or own):
            for o in (fall or T['orgs'] or ['']):
                belts.pop(o, None)
    return out


# ---- 英語版の戦績表（会場と、時間・判定の内訳の補い）
MON = {m: i for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}


def enclean(s):
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    for _ in range(4):
        s = re.sub(r'\{\{\s*(small|nowrap|abbr|sort|nobr|center|smaller)\s*\|([^{}]*)\}\}', lambda m: m[2].split('|')[0] if m[1].lower() == 'abbr' else re.sub(r'^.*\|(?![^\[]*\]\])', '', m[2]), s, flags=re.I)
        s = re.sub(r'\{\{(?:ill|interlanguage link)\|([^|{}]*)[^{}]*\}\}', r'[[\1]]', s, flags=re.I)
        s = re.sub(r'\{\{dts\|([^{}]*)\}\}', lambda m: m[1].replace('|', ' '), s, flags=re.I)
    s = re.sub(r'\{\{[^{}]*\}\}\s*\|?', '', s)
    s = re.sub(r'</?[a-z][^>]*>', '', re.sub(r'<br\s*/?>', ' ', s)).replace("''", '').replace('&nbsp;', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def delink(s):
    return re.sub(r'[\[\]{}]', '', re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s))


def endate(s):
    s = delink(s)
    m = re.search(r'(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?,?\s+(\d{4})', s)
    if m and m[2].lower() in MON:
        return '%s-%02d-%02d' % (m[3], MON[m[2].lower()], int(m[1]))
    m = re.search(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', s)
    if m:
        return '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3]))
    m = re.search(r'([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})', s)
    return '%s-%02d-%02d' % (m[3], MON[m[1].lower()], int(m[2])) if m and m[1].lower() in MON else ''


def entable(x):
    out = []
    for tb in re.split(r'^\{\|', x, flags=re.M)[1:]:
        if 'Opponent' not in tb[:1500]:
            continue
        hdr = None
        for r in re.split(r'^\|-.*$', tb, flags=re.M):
            if hdr is None:
                if 'Opponent' in r and '!' in r:
                    hdr = [enclean(c).split('|')[-1].strip("! '").lower() for c in re.split(r'\n!|!!', r) if c.strip()]
                continue
            r = re.sub(r'^\|\}.*', '', r, flags=re.M | re.S)
            cs = [enclean(re.sub(r'^\s*(?:(?:style|align|width|class|rowspan|colspan|data-sort-value|bgcolor|nowrap|valign)\s*=?\s*(?:"[^"]*"|\'[^\']*\'|“[^”]*”|[\w%:;#-]*)\s*)+\|(?!\|)', '', c))
                  for c in re.split(r'\n\|(?!\})|\|\|', '\n' + r.strip('\n'))[1:]]
            if len(cs) < 6:
                continue
            g = lambda *k: next((v for q in k for h, v in zip(hdr, cs) if h.startswith(q)), '')
            d = endate(g('date')) or next((endate(c) for c in cs if endate(c)), '')
            rt = g('round', 'rd')
            m, t = re.match(r'(\d+)', rt), re.search(r'(\d+):(\d\d)', rt + ' ' + g('time'))
            if d:
                out.append({'date': d, 'res': g('res'), 'opp': g('opponent'), 'type': g('type', 'method'), 'round': m[1] if m else '', 'time': f'{t[1]}:{t[2]}' if t else '', 'loc': delink(g('loc', 'venue')).strip(), 'note': g('note')})
    return out


# 日本の会場（英語版の書き方 → このサイトの書き方）
JPV = [(r'Korakuen Baseball', '東京・後楽園球場'), (r'Korakuen', '東京・後楽園ホール'), (r'Ariake Arena', '東京・有明アリーナ'), (r'Ariake Colos|Ariake Colis', '東京・有明コロシアム'),
       (r'Differ', '東京・ディファ有明'), (r'Budokan, Tokyo|Nippon Budokan|Nihon Budokan', '東京・日本武道館'), (r'Ota.?City General|EBARA', '東京・大田区総合体育館'), (r'Tokyo Dome', '東京・東京ドーム'), (r'Toyota Arena', '東京・TOYOTA ARENA TOKYO'),
       (r'Nihon University', '東京・日本大学講堂'), (r'Metropolitan Gym', '東京・東京体育館'), (r'Big Sight', '東京・東京ビッグサイト'), (r'International Forum', '東京・東京国際フォーラム'), (r'Yoyogi First', '東京・国立代々木競技場第一体育館'), (r'Yoyogi #2', '東京・国立代々木競技場第二体育館'),
       (r'Yoyogi National', '東京・国立代々木競技場'), (r'Shinagawa Sports Land', '東京・品川スポーツランド'), (r'Pacifico', '神奈川・パシフィコ横浜'), (r'Yokohama Buntai', '神奈川・横浜BUNTAI'), (r'(Cultural Gymnasium|Bunka Gym), Yokohama|Yokohama Cultural', '神奈川・横浜文化体育館'), (r'Yokohama International Swimming', '神奈川・横浜国際プール'),
       (r'Yokohama Arena|Arena, Yokohama', '神奈川・横浜アリーナ'), (r'Super Arena', '埼玉・さいたまスーパーアリーナ'), (r'EDION|Edion|Bodymaker', '大阪・大阪府立体育会館'), (r'Prefectural Gymnasium, Osaka|Osaka Prefectural', '大阪・大阪府立体育会館'), (r'(Osaka-?\s?[Jj][oō]|J[oō]) Hall', '大阪・大阪城ホール'),
       (r'(Municipal )?Central Gym(nasium)?, Osaka|Osaka Municipal Central', '大阪・大阪市中央体育館'), (r'Azalea', '大阪・アゼリア大正'), (r'Intex', '大阪・インテックス大阪'), (r'ATC Hall', '大阪・ATCホール'), (r'World Memorial', '兵庫・ワールド記念ホール'), (r'Central Gym, Kobe', '兵庫・神戸市立中央体育館'), (r'Portopia', '兵庫・神戸ポートピアホテル'),
       (r'KBS Hall', '京都・KBSホール'), (r'Shima[dz]+u Arena', '京都・島津アリーナ京都'), (r'Aichi Prefectural Gym|Prefectural Gymnasium, Nagoya', '愛知・愛知県体育館'), (r'Sky Expo', '愛知・愛知県国際展示場'), (r'IG Arena', '愛知・IGアリーナ'), (r'Rainbow Hall|Gaishi', '愛知・日本ガイシホール（名古屋市総合体育館）'),
       (r'Kyocera Dome', '大阪・京セラドーム大阪'), (r'Teva', '愛知・武田テバオーシャンアリーナ'), (r'Xebio', '宮城・ゼビオアリーナ仙台'), (r'Miyagi Sports Center', '宮城・宮城県スポーツセンター'), (r'Marine Messe', '福岡・マリンメッセ福岡'), (r'Kyuden', '福岡・福岡市九電記念体育館'), (r'International Center, Fukuoka', '福岡・福岡国際センター'),
       (r'Memorial Center, Gifu', '岐阜・岐阜メモリアルセンター'), (r'Kinki University', '大阪・近畿大学記念会館'), (r'Yomiuri Bunka', '大阪・読売文化ホール')]
JPC = {'Tokyo': '東京', 'Osaka': '大阪', 'Yokohama': '神奈川・横浜市', 'Nagoya': '愛知・名古屋市', 'Kobe': '兵庫・神戸市', 'Kyoto': '京都', 'Fukuoka': '福岡', 'Sapporo': '北海道・札幌市', 'Sendai': '宮城・仙台市', 'Saitama': '埼玉', 'Hiroshima': '広島', 'Kitakyushu': '福岡・北九州市', 'Toyama': '富山', 'Kanazawa': '石川・金沢市',
       'Shizuoka': '静岡', 'Hamamatsu': '静岡・浜松市', 'Nara': '奈良', 'Kashihara': '奈良・橿原市', 'Kagoshima': '鹿児島', 'Kumamoto': '熊本', 'Miyazaki': '宮崎', 'Aomori': '青森', 'Hachinohe': '青森・八戸市', 'Akita': '秋田', 'Wakayama': '和歌山', 'Okinawa': '沖縄', 'Naha': '沖縄・那覇市', 'Ginowan': '沖縄・宜野湾市', 'Gifu': '岐阜',
       'Kawasaki': '神奈川・川崎市', 'Tsu': '三重・津市', 'Yokkaichi': '三重・四日市市', 'Sakai': '大阪・堺市', 'Toyonaka': '大阪・豊中市', 'Moriguchi': '大阪・守口市', 'Sanda': '兵庫・三田市', 'Takasago': '兵庫・高砂市', 'Itami': '兵庫・伊丹市', 'Mito': '茨城・水戸市', 'Hitachinaka': '茨城・ひたちなか市', 'Utsunomiya': '栃木・宇都宮市', 'Kofu': '山梨・甲府市',
       'Nirasaki': '山梨・韮崎市', 'Chiba': '千葉', 'Beppu': '大分・別府市', 'Matsuyama': '愛媛・松山市', 'Takamatsu': '香川・高松市', 'Okayama': '岡山', 'Kurashiki': '岡山・倉敷市', 'Kawagoe': '埼玉・川越市', 'Kasukabe': '埼玉・春日部市', 'Sōka': '埼玉・草加市', 'Iwaki': '福島・いわき市', 'Kōriyama': '福島・郡山市', 'Otsu': '滋賀・大津市',
       'Chikuma': '長野・千曲市', 'Komaki': '愛知・小牧市', 'Tokoname': '愛知・常滑市', 'Zama': '神奈川・座間市', 'Kimotsuki': '鹿児島・肝付町', 'Higashiōsaka': '大阪・東大阪市', 'Miyagi': '宮城', 'Aichi': '愛知', 'Kanagawa': '神奈川', 'Gushikawa': '沖縄・具志川市', 'Fuji': '静岡・富士市', 'Ashikita': '熊本・芦北町'}
CTRY = {'U.S.': 'アメリカ', 'US': 'アメリカ', 'U.S': 'アメリカ', 'USA': 'アメリカ', 'United States': 'アメリカ', 'Thailand': 'タイ', 'South Korea': '韓国', 'Korea': '韓国', 'Mexico': 'メキシコ', 'Philippines': 'フィリピン', 'China': '中国', 'Hong Kong': '香港', 'Macau': 'マカオ', 'Macao': 'マカオ', 'Panama': 'パナマ', 'Venezuela': 'ベネズエラ',
        'Argentina': 'アルゼンチン', 'Brazil': 'ブラジル', 'England': 'イギリス', 'UK': 'イギリス', 'U.K.': 'イギリス', 'United Kingdom': 'イギリス', 'Scotland': 'イギリス', 'Northern Ireland': 'イギリス', 'Wales': 'イギリス', 'France': 'フランス', 'Germany': 'ドイツ', 'West Germany': '西ドイツ', 'Italy': 'イタリア', 'Spain': 'スペイン', 'Ukraine': 'ウクライナ',
        'Russia': 'ロシア', 'Denmark': 'デンマーク', 'Australia': 'オーストラリア', 'South Africa': '南アフリカ', 'Puerto Rico': 'プエルトリコ', 'Costa Rica': 'コスタリカ', 'Colombia': 'コロンビア', 'Nicaragua': 'ニカラグア', 'Indonesia': 'インドネシア', 'Singapore': 'シンガポール', 'Canada': 'カナダ', 'Saudi Arabia': 'サウジアラビア',
        'Guadeloupe': 'グアドループ', 'Cambodia': 'カンボジア', 'Kyrgyzstan': 'キルギス', 'Kazakhstan': 'カザフスタン', 'Vietnam': 'ベトナム', 'Taiwan': '台湾', 'Mongolia': 'モンゴル', 'Ecuador': 'エクアドル', 'Belarus': 'ベラルーシ', 'Hungary': 'ハンガリー', 'Poland': 'ポーランド', 'Monaco': 'モナコ', 'Uruguay': 'ウルグアイ', 'Dominican Republic': 'ドミニカ共和国'}
NOTVEN = re.compile(r'^(?:現地|敵地|同年|自身|これ|そこ|日本|東京|大阪|タイ|韓国|メキシコ|\d)$')
FAC = r'(?:体育館|体育会館|ホール|アリーナ|ドーム|スタジアム|国技館|球場|センター|会館|講堂|武道館|ホテル|カジノ|ガーデン|コロシアム|コロッセオ|フォーラム|プール|体育場|競技場|展示場|KITTE|BUNTAI|パレス|リゾート|ベガス|サイト|公園|広場|闘牛場|プラザ|メッセ|コンプレックス|パーク|シアター|ワン|大正|Sky|ARENA TOKYO)'


KNOWN = {v for _, v in JPV} | {'東京・蔵前国技館', '東京・両国国技館'}

# 国の名前を書かない英語版の会場の都市 → 国（CTRY の英語名。作業5 2026-12-30 35回目）
CITYC = {'Dubai': 'United Arab Emirates', 'Abu Dhabi': 'United Arab Emirates', 'Las Vegas': 'United States', 'Windhoek': 'Namibia', 'Chaguanas': 'Trinidad and Tobago',
         'Antofagasta': 'Chile', 'Colombo': 'Sri Lanka'}
for _k, _v in (('United Arab Emirates', 'アラブ首長国連邦'), ('UAE', 'アラブ首長国連邦'), ('Namibia', 'ナミビア'), ('Trinidad and Tobago', 'トリニダード・トバゴ'), ('Chile', 'チリ'), ('Sri Lanka', 'スリランカ')):
    CTRY.setdefault(_k, _v)


def jploc(loc, date=''):
    if 'Kokugikan' in loc:   # 国技館は1984年まで蔵前、1985年1月から両国（英語版は昔の試合も両国と書いていることがある）
        return '東京・両国国技館' if date >= '1985' else '東京・蔵前国技館'
    if date >= '2024' and re.search('Yokohama (Cultural|Bunka)|(Cultural|Bunka) Gym', loc):
        return '神奈川・横浜BUNTAI'   # 2024年に建て替わった
    for p, v in JPV:
        if re.search(p, loc):
            return v
    city = next((JPC[c.split()[0]] if c.split() and c.split()[0] in JPC else '' for c in reversed([c.strip() for c in loc.split(',')][:-1] or [loc]) if c.split() and c.split()[0] in JPC), '')
    return city


def enloc(loc, date=''):
    """英語版の会場を「国・会場, 都市」にする。日本の会場は上の表で日本語にする（分からなければ都市だけ）"""
    loc = re.sub(r'^small\||\s+', ' ', loc).strip(' ,')
    if re.search(r'\btitle\b', loc):   # 表の列がずれている行
        return ''
    if 'Japan' in loc or re.search('Tokyo|Osaka|Yokohama', loc) and not re.search('U\\.S|USA', loc):
        return jploc(loc, date)
    ps = [p.strip() for p in loc.split(',') if p.strip()]
    # 国の名前の無い書き方（「City Gymnasium, Moriguchi」「Coca-Cola Arena, Dubai」「…, Seoul South Korea」）。作業5 2026-12-30 35回目
    if not any(p in CTRY for p in ps) and len(ps) > 1 and ps[-1].split()[0] in JPC and not re.search(r'[A-Z]{2}|Las Vegas', ps[-1]):
        return jploc(loc + ', Japan', date) or loc
    if ps and not any(p in CTRY for p in ps):
        m = re.match(r'(.+?)\s+(' + '|'.join(re.escape(k) for k in sorted(CTRY, key=len, reverse=True) if ' ' in k or len(k) > 4) + r')$', ps[-1])
        if m:
            ps[-1:] = [m[1], m[2]]
        elif ps[-1] in CITYC:
            ps.append(CITYC[ps[-1]])
    c = next((CTRY[p] for p in ps if p in ('Hong Kong', 'Macau', 'Macao')), '') or next((CTRY[p] for p in reversed(ps) if p in CTRY), '')   # 「…, Hong Kong, China」は香港（作業5 2026-12-30）
    ps = [p for p in ps if p not in CTRY]
    return (c + '・' if c else '') + ', '.join(ps[:2] if len(ps) > 1 else ps)


def prose_index(pages):
    """記事の本文の「〇月〇日」のある文を、年月日ごとに集める（会場と興行名を読むため）"""
    I = {}
    for t, x in pages.items():
        x = re.sub(r'(?m)^\s*\{\{[Ff]ightstatscont.*$|^\[\[Category.*$', '', x)
        x = '\n'.join(plain(l) for l in x.split('\n'))
        y = 0
        for k in re.finditer(r'(\d{4})年|(翌年)|(?<!\d)(\d{1,2})月\s?(\d{1,2})日', x):
            if k[1]:
                y = int(k[1])
            elif k[2]:
                y += 1 if y else 0
            elif y:
                b = min([q for q in (x.find('。', k.end()), x.find('\n', k.end())) if q > 0] or [len(x)])
                I.setdefault((t, '%d-%02d-%02d' % (y, int(k[3]), int(k[4]))), []).append(x[k.end():min(b, k.end() + 260)])
                nx = re.split(r'[。\n]', x[b + 1:b + 120])[0] if x[b:b + 1] == '。' else ''   # 「1994年5月4日、17戦目で世界初挑戦。横浜文化体育館で…」のように、会場が次の文にあるもの
                if nx and not re.search(r'\d+月|\d年', nx):
                    I[t, '%d-%02d-%02d' % (y, int(k[3]), int(k[4]))].append(nx)
    return I


def prose_venue(ss):
    for s in ss:
        s = s[:110]
        m = re.match(r'^(?:に|、|の|\s|（[^）]*）)*([^、。（）「」『』]{0,28}?' + FAC + r'(?:第[一二123]競技場|第[一二]体育館|[・\w]{0,8}ホール)?)(?:（[^）]*）)?(?:の[^、。]{1,12})?(?:で|にて|において|に於いて|に)(?!勝|敗)', s)
        if m and len(m[1]) >= 4 and not re.search(r'王者|王座|対戦|挑戦|選手|ジム|戦で|級|無敗|現地', m[1]):
            v = re.sub(r'^.*(?:同じ|として|試合を|戦を|となった|地元・|ぶりに|初めて|\d+勝後に|^- ?)', '', m[1])
            v = v.replace('日大講堂', '日本大学講堂')
            v = re.sub(r'^.*代々木(?:競技場)?第([一二])体育館$', r'東京・国立代々木競技場第\1体育館', v)
            v = re.sub(r'^(?:敵地|地元|故郷|日本|初の海外となる)(?:・|の|、)?', '', v)
            v = re.sub(r'^(?:東京都|大阪府)?(?:[一-龥]{1,4}[区市]の)', '', v)
            return re.sub(r'^(?:に|は|、)+', '', v).strip()
    return ''


def prose_show(ss):
    for s in ss:
        m = re.search(r'(?:行われた|開催された|行われる|開催の)(?:興行)?(?:の)?[「『]([^」』]{4,50})[」』]', s[:150])
        if m and not re.search('対|vs|戦$|王座', m[1]):
            return re.sub(r'\s*Supported by.*|^.{1,12}(?<!Video )Presents ', '', m[1])
    return ''


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE))


nk = lambda s: re.sub(r'[\s・･　＝=]|[（(].*', '', s or '')


def days(a, b):
    return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)


def is_jp(t, x, champs):
    return bool(re.search(r'\[\[Category:日本の(?:男子|女子)?(?:プロ)?ボクサー', x)) or t in champs


def mname(m, win, n):
    """決まり手の書き方。判定の数字は勝者を先にする"""
    s = re.sub(r'[\s　]', '', m)
    d = re.search(r'(\d)[-－–](\d)', s)
    sc = f'{max(d[1], d[2])}-{min(d[1], d[2])}' if d else ''
    if win == 'draw':
        return '引き分け' + (f'（負傷判定{sc}）' if '負傷' in s else f'（判定{sc}）' if sc else '')
    if win == 'nc':
        return 'ノーコンテスト'
    if '負傷' in s:
        return '負傷判定' + sc
    if '判定' in s or sc:
        if n and n.get('type'):
            e = {'UD': '3-0', 'SD': '2-1', 'MD': '2-0'}.get(n['type'].strip(), '')
            sc = sc or e
        return '判定' + sc
    return {'棄権': 'TKO（棄権）', 'RTD': 'TKO（棄権）', '反則': '反則', '失格': '反則', 'DQ': '反則'}.get(s, s if s not in ('-', '') else '')


NPT = [0]   # 本文から KO の時間を入れた数


def parse(src):
    P = json.load(open(os.path.join(src, 'pages.json'), encoding='utf-8'))
    M = json.load(open(os.path.join(src, 'more.json'), encoding='utf-8'))
    D = os.path.join(ROOT, 'data', 'boxing')
    today = datetime.date.today().isoformat()
    champs = set()
    NPT[0] = 0
    L = P.get('日本のボクシング世界王者一覧', '')
    for row in re.split(r'\n\|-', L[:L.find('== 脚注')]):
        m = re.search(r'^\| *\d+\s*\n\| *\[\[([^\]|#]+)', row, re.M)   # 「非」（非公認）の人はここでは足さない
        if m:
            champs.add(m[1].strip())
    if len(champs) < 100:
        raise SystemExit('!!! 日本の世界王者の一覧が読めないので書き込まない')
    alias0 = {r['name']: r['to'] for r in read_tsv(os.path.join(D, 'names.tsv'))}
    datefix = {(r['page'], r['date']): r['right'] for r in read_tsv(os.path.join(D, 'date_fixes.tsv'))}
    skip = {(r['page'], r['date']) for r in read_tsv(os.path.join(D, 'skip.tsv'))}
    allp = dict(M['ja2']); allp.update(P)
    rows = []
    jpn = {nk(t) for t, x in allp.items() if is_jp(t, x, champs)}
    for t, x in allp.items():
        jp = is_jp(t, x, champs)
        for r in bouts_of(t, x):
            r['date'] = datefix.get((t, r['date']), r['date'])
            ojp = r['olink'] in allp and is_jp(r['olink'], allp[r['olink']], champs) or r['ojp'] or nk(r['opp']) in jpn
            if not (jp or ojp) or not r['date'] or r['date'] > today or not r['res'] or (t, r['date']) in skip:
                if jp and not r['date']:
                    print('日付が読めない', t, r['note'])
                continue
            if any(re.search(r'\[\[Category:[^\]|]*女子ボクサー', allp.get(q, '')) for q in (t, r['olink'])):   # 「WBA世界〇〇級」とだけ書かれた女子の試合
                r['T'] = dict(r['T'], w=True)
            r.update(jp=jp, ojp=ojp)
            r['opp'] = alias0.get(r['opp'], r['opp'])
            rows.append(r)
    alias = {r['name']: r['to'] for r in read_tsv(os.path.join(D, 'names.tsv'))}   # 同じ相手の書き方をそろえる（記事の名前に）
    nm = lambda t: alias.get(re.sub(r'\s*[（(].*', '', t), re.sub(r'\s*[（(].*', '', t))
    man = read_tsv(os.path.join(D, 'manual.tsv'))
    # 英語版の戦績表
    ET = {}
    for t, x in M['en'].items():
        for r in entable(x):
            ET.setdefault(t, []).append(r)
    byname = {}
    for t in allp:
        byname.setdefault(nk(t), t)

    def enrow(pages, date):
        for k in (0, 1, 2):
            for t in pages:
                t = t if t in allp else byname.get(nk(t or ''), '')
                e = M['ll'].get(t) if t else None
                for r in ET.get(M['redir'].get(e, e), []) if e else []:
                    if days(r['date'], date) == k:
                        return r
    I = prose_index(allp)
    B = {}   # 1試合に1つ
    rows.sort(key=lambda r: (not r['jp'], r['date'], r['page']))
    for r in rows:
        a, b = nm(r['page']), nm(r['olink']) or r['opp']
        if re.search(r'^[^一-龥ぁ-ん]*$', r['opp']) and r['olink'] not in allp:
            b = r['opp']
        hit = next((v for v in B.values() if days(v['date'], r['date']) <= 3 and ({nk(a), nk(b)} & {nk(v['a']), nk(v['b'])}) and
                    (nk(a) == nk(v['b']) or nk(b) == nk(v['a']) or {nk(a), nk(b)} == {nk(v['a']), nk(v['b'])})), None)
        if hit:
            hit['rows'].append(r)
            if nk(a) == nk(hit['b']):
                hit['bjp'] = hit['bjp'] or r['jp']
                hit['b'], hit['bpage'] = a, r['page']
            continue
        B[len(B)] = {'date': r['date'], 'a': a, 'b': b, 'apage': r['page'], 'bpage': r['olink'], 'ajp': r['jp'], 'bjp': r['ojp'], 'rows': [r]}
    out = []
    for v in B.values():
        r = v['rows'][0]
        win = r['res']
        for q in v['rows'][1:]:
            w = q['res'] if nk(nm(q['page'])) == nk(v['a']) else {'1': '2', '2': '1'}.get(q['res'], q['res'])
            if w != win:
                print('!! 勝敗の食い違い', v['date'], v['a'], v['b'], win, w)
            for k in ('round', 'time'):
                if not r[k] and q[k] and (k == 'round' or q['round'] == r['round']):
                    r[k] = q[k]
            if not re.search(r'\d', r['method']) and re.search(r'\d', q['method']):
                r['method'] = q['method']
            if not r['T']['orgs'] and q['T']['orgs']:
                r['T']['orgs'] = q['T']['orgs']
        n = enrow([v['apage'], v['bpage'] or v['b']], v['date'])
        if n and n['time'] and not r['time'] and not r['end'] and (not r['round'] or r['round'] == n['round']) and not re.search('判定', r['method']):
            r['time'], r['round'] = n['time'], r['round'] or n['round']
        if n and not r['round']:
            r['round'] = n['round']
        T = r['T']
        orgs = [o for o in ORGS if any(o in q['T']['orgs'] for q in v['rows'])]
        notes = ' '.join(q['note'] for q in v['rows'])
        div = SAME.get(T['div'], T['div']) + '級'
        kind = '王座統一戦' if '統一戦' in notes else '王座決定戦' if re.search('(?<!挑戦者)決定戦', re.sub(r'(アジア太平洋|アジアパシフィック|東洋太平洋|OPBF|日本)\S*決定戦', '', T['tail'] + ' ' + r['note'])) else 'タイトルマッチ'
        interim = '暫定' if T['interim'] else ''
        title = '・'.join(orgs) + ('女子' if T['w'] else '') + '世界' + div + interim + kind
        # 王座の動き（歴代王者のページ用）：団体:獲得／団体:防衛3
        ch, wr = [], next((q for q in v['rows'] if (q['res'] == '1')), None)
        if win in ('1', '2'):
            wn = v['a'] if win == '1' else v['b']
            for o in orgs or ['']:
                if wr and (o in wr['defs'] or o in wr['own']):
                    ch.append(f'{o}:防衛' + (wr['defs'].get(o) or ''))
                elif wr:
                    ch.append(f'{o}:獲得')
                else:
                    ch.append(f'{o}:獲得' if r['lost'] or kind == '王座決定戦' else f'{o}:防衛')
        tn = ''
        if win in ('1', '2') and (wr or r['lost'] or kind == '王座決定戦'):
            df = [c.split('防衛')[1] for c in ch if '防衛' in c and re.search(r'\d$', c)]
            if all('獲得' in c for c in ch):
                tn = f'{wn}が王座獲得'
            elif len(set(df)) == 1 and len(df) == len(ch):
                tn = f'{wn}が' + ('初防衛' if df[0] == '1' else f'{df[0]}度目の防衛')
            else:
                tn = f'{wn}が' + '・'.join(c.replace(':', 'を' if '獲得' in c else 'の').replace('防衛', '') + ('度目の防衛' if re.search(r'\d$', c) else '防衛' if '防衛' in c else '') for c in ch).replace('の1度目の防衛', 'の初防衛')
        elif win == 'draw' and any(q['defs'] for q in v['rows']):
            q = next(q for q in v['rows'] if q['defs'])
            k = sorted(set(q['defs'].values()))
            tn = f"{nm(q['page'])}が" + ('初防衛' if k[0] == '1' else f'{k[0]}度目の防衛') if len(k) == 1 and k[0].isdigit() else ''
        if win == 'draw':
            ch = [f'{o}:防衛{n_}' for q in v['rows'] for o, n_ in q['defs'].items()]
        ss = [s for t in (v['apage'], v['bpage'] or byname.get(nk(v['b']), '')) for s in I.get((t, v['date']), [])]
        pv = prose_venue(ss)
        method = mname(r['method'], win, n)
        if not r['time'] and r['round'] and not r['end'] and re.search('KO', method) and '終了' not in method:
            # KO・TKO の時間を、両方の選手の記事の本文のその日の文（「9回2分15秒TKO」）から。値が1つに決まるときだけ（作業5 2026-12-30 35回目）
            sur = lambda n: (lambda z: z[:2] if re.match(r'^[一-龥々]{3,}$', z) else z)(re.split(r'[・ 　]', n)[-1])
            sp = [q for t, o in ((v['apage'], v['b']), (v['bpage'] or byname.get(nk(v['b']), ''), v['a'])) for q in I.get((t, v['date']), []) if sur(o) in q[:260]]
            ts = {f'{int(x[1])}:{int(x[2] or 0):02d}' for q in sp
                  for x in [re.search(rf"(?<!\d){r['round']}(?:回|R|ラウンド)(?:目)?(?:[にで]?)\s*(\d)分(?:(\d+)秒)?", re.split(r'\d+月\s?\d+日', q[:260])[0])] if x}
            ts = {t for t in ts if t <= '3:00'}
            if len(ts) == 1:
                r['time'] = ts.pop()
                NPT[0] += 1
        if r['end'] and method in ('TKO', 'KO') and r['round']:
            method += f"（{r['round']}R終了）"
        src_ = 'https://ja.wikipedia.org/wiki/' + urllib.parse.quote(v['apage'].replace(' ', '_'))
        rest = v['b'] if v['bpage'] else r['opp']
        out.append({'date': v['date'], 'f1': v['a'], 'f2': rest, 'winner': win, 'method': method, 'round': r['round'], 'time': r['time'], 'weight': div, 'title': title, 'tnote': tn, 'champ': ';'.join(ch),
                    'jp': ('1' if v['ajp'] else '') + ('2' if v['bjp'] else ''), 'venue': pv, 'en': n['loc'] if n else '', 'show': prose_show(ss), 'src': src_})
        out[-1]['enr'] = n
    for m in man:
        k = next((o for o in out if days(o['date'], m['date']) <= 3 and {nk(m['fighter1']), nk(m['fighter2'])} & {nk(o['f1']), nk(o['f2'])}), None)
        if k:
            print('手で足した行は、もう記事の戦績表にある', m['date'], m['fighter1'], m['fighter2'])
            continue
        m['fighter2'] = alias.get(m['fighter2'], m['fighter2'])
        out.append({'date': m['date'], 'f1': m['fighter1'], 'f2': m['fighter2'], 'winner': m['winner'], 'method': m['method'], 'round': m['round'], 'time': m['time'], 'weight': re.search(DV + '級', m['title'])[0], 'title': m['title'], 'tnote': m['tnote'],
                    'champ': m['champ'], 'jp': m['jp'], 'venue': m['venue'], 'en': '', 'show': '', 'src': m['url']})
    import boxing_japan_jbc as JB   # JBC の公式の試合報告書（日本で開かれた 2006年7月〜2023年の世界戦）の決まり手・R・時間（作業5 2026-12-21 8回目）
    for o in out:
        o['fighter1'], o['fighter2'], o['gym1'], o['gym2'], o['_v'] = o['f1'], o['f2'], '-', '-', o['venue']
        o['venue'] = o['venue'] or o['en']
    JB.apply(out, 'world')
    for o in out:
        o['venue'] = o['_v']
    fix = {(r['date'], r['fighter'], r['field']): r['value'] for r in read_tsv(os.path.join(D, 'fixes.tsv'))}   # 手の直し（date, fighter（1人目の選手）, field, value, source）
    for o in out:
        for k in ('date', 'f1', 'f2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'tnote', 'champ', 'show'):
            if (o['date'], o['f1'], k) in fix:
                o[k] = fix[o['date'], o['f1'], k]
    evs = {}
    for o in sorted(out, key=lambda o: (o['date'], o['f1'])):
        e = enloc(o['en'], o['date']) if o['en'] else ''
        known = e in KNOWN and e != '東京・国立代々木競技場'
        o['ven'] = fix.get((o['date'], o['f1'], 'venue')) or JB.world_venue(o['date'], o['f1'], o['f2'], (e if known else '') or o['venue'] or e)   # 会場が県・市の名前だけのときなどは JBC の報告書（作業5 2026-12-21 8回目）
        evs.setdefault(o['date'], []).append(o)
    E, BT = [], []
    vk = lambda s: re.sub(r'[\s・,、]|^(?:東京|大阪|神奈川|愛知|兵庫|埼玉|京都|福岡)[都府県]?', '', s)
    grp_note = []
    for d, os_ in evs.items():
        gs = []
        for o in os_:
            jl = enloc(o['en'], o['date']) if o['en'] else ''
            g = next((g for g in gs if any(vk(o['ven']) and (vk(o['ven']) == vk(p['ven']) or vk(o['ven']) in vk(p['ven']) or vk(p['ven']) and vk(p['ven']) in vk(o['ven'])) or jl and p['en'] and jl == enloc(p['en'], p['date']) for p in g)), None)
            if g is None:
                gs.append([o])
            else:
                g.append(o)
        if len(gs) > 1:
            grp_note.append((d, [[(p['f1'], p['ven']) for p in g] for g in gs]))
        for i, g in enumerate(gs):
            g.sort(key=lambda o: (o['title'].count('・'), '暫定' not in o['title'], '女子' not in o['title'], [x + '級' for x in DIVS].index(o['weight']), o['f1']))
            main = g[-1]
            vs = [o['ven'] for o in g if o['ven']]
            ven = max(vs, key=lambda s: (s.count('・') > 0, vs.count(s), len(s))) if vs else ''
            pre = jploc_pref(ven, [o['en'] for o in g])
            show = next((o['show'] for o in reversed(g) if o['show']), '')
            # 会場名の前後が違う書き方はこのサイトの会場の表（venues.py）でそろう
            E.append({'sb_id': d + (f'-{i + 1}' if i else ''), 'date': d, 'name': show or f"{main['f1']} vs {main['f2']}（{main['title']}）", 'venue': pre, 'url': main['src']})
            for k, o in enumerate(g, 1):
                BT.append({'sb_id': E[-1]['sb_id'], 'match_no': k, 'fighter1': o['f1'], 'fighter2': o['f2'], 'gym1': '', 'gym2': '', **{c: o[c] for c in ('winner', 'method', 'round', 'time', 'weight', 'title', 'tnote', 'champ', 'jp')}, 'url': o['src']})
    for g in grp_note:
        print('同じ日に別の会場', g)
    import boxing_gyms   # 選手の所属（data/boxing/gyms.tsv。作業6 2026-12-19）
    boxing_gyms.apply(E, BT)
    old = read_tsv(os.path.join(D, 'bouts.tsv'))
    if len(BT) < len(old) * 0.97:
        raise SystemExit(f'!!! 読めた試合が前より大きく少ないので書き込まない（{len(old)} → {len(BT)}）')
    for fn, rs in (('events.tsv', E), ('bouts.tsv', BT)):
        with open(os.path.join(D, fn), 'w', encoding='utf-8', newline='') as fp:
            fp.write('\t'.join(rs[0]) + '\n')
            for r in rs:
                fp.write('\t'.join(str(v).replace('\t', ' ') for v in r.values()) + '\n')
    json.dump(out, open(os.path.join(src, 'out.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('大会', len(E), '試合', len(BT), '会場が空', sum(not e['venue'] for e in E), '本文から KO の時間', NPT[0])


def jploc_pref(ven, ens):
    """本文から読んだ日本の会場に、英語版の都市から都道府県を付ける"""
    ven = re.sub(r'^(?:アメリカ合衆国|米国)(?:の|・)?', 'アメリカ・', ven)
    if not ven or re.match('(?:' + '|'.join(sorted({v.split('・')[0] for v in list(JPC.values()) + list(KNOWN) + list(CTRY.values())}, key=len, reverse=True)) + ')・', ven):
        return ven
    for en in ens:
        v = enloc(en) if en else ''
        if '・' in v or v:
            p = v.split('・')[0]
            if ('Japan' in en or re.search('Tokyo|Yokohama', en)) and not ven.startswith(p) and not re.match('北海道|..[都府県]|...県', ven):
                return p + '・' + ven
            if 'Japan' not in en and p in CTRY.values():
                return p + '・' + re.sub(rf'^{p}(?:・|の|、)?', '', ven)
    return ven



if __name__ == '__main__':
    {'fetch': fetch, 'parse': parse}[sys.argv[1]](sys.argv[2])
