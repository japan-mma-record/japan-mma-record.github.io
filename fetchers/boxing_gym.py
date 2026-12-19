#!/usr/bin/env python3
"""ボクシングの試合の所属（列 gym1・gym2）を、日本語版 Wikipedia の選手の記事の戦績表から読む（作業5 2026-12-19。ユーザーの指示 2026-12-19 15:10）。

決まり（leader_inbox.md の 15:10 の行）：
  - 日本人・日本のジム所属の選手は、その試合のときのジム名（「ボクシングジム」は付けない形）。
  - 世界戦・OPBF の海外のジムの選手は国名（日本語）。
  - 推測で入れない（分からなければ空）。

出典は「相手の記事の戦績表の、その試合の行」だけ。日本の記事の戦績表は相手の欄に「名前（ジム）」と、その試合のときのジムを書く
（例：井上尚弥の記事の 2013-08-25 の行「[[柴田明雄]]（[[ワタナベボクシングジム|ワタナベ]]）」）。国籍の欄（{{PHI}} など）は相手の国。
選手の記事の頭の「〇〇ジム所属」は今の所属なので、昔の試合には使わない。

  index(allp)                 … {(日付, 名前のキー): [(ジム, 国, 出典の記事)]} を作る
  gym_of(I, date, names, kind) … その日のその選手の所属（ジム、または国名）。出典が食い違えば空
  python3 fetchers/boxing_gym.py check <フォルダ>  … pages.json・more.json から bouts.tsv の所属の埋まり方を数える
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_wiki as W   # noqa: E402

FLAG = {
    'JPN': '日本', 'JAP': '日本', 'USA': 'アメリカ', 'MEX': 'メキシコ', 'PHI': 'フィリピン', 'PHL': 'フィリピン', 'THA': 'タイ', 'GBR': 'イギリス', 'UK': 'イギリス',
    'ENG': 'イングランド', 'WAL': 'ウェールズ', 'NIR': '北アイルランド', 'KOR': '韓国', 'PRK': '北朝鮮', 'ARG': 'アルゼンチン', 'VEN': 'ベネズエラ', 'AUS': 'オーストラリア',
    'COL': 'コロンビア', 'PUR': 'プエルトリコ', 'PRI': 'プエルトリコ', 'IDN': 'インドネシア', 'INA': 'インドネシア', 'DOM': 'ドミニカ共和国', 'PAN': 'パナマ', 'RUS': 'ロシア',
    'NIC': 'ニカラグア', 'NCA': 'ニカラグア', 'ZAF': '南アフリカ', 'RSA': '南アフリカ', 'FRA': 'フランス', 'GER': 'ドイツ', 'DEU': 'ドイツ', 'FRG': '西ドイツ', 'UKR': 'ウクライナ',
    'BRA': 'ブラジル', 'CAN': 'カナダ', 'CHN': '中国', 'PRC': '中国', 'GHA': 'ガーナ', 'CUB': 'キューバ', 'POL': 'ポーランド', 'HUN': 'ハンガリー', 'ITA': 'イタリア',
    'NZL': 'ニュージーランド', 'NZ': 'ニュージーランド', 'IRL': 'アイルランド', 'IRE': 'アイルランド', 'SPA': 'スペイン', 'ESP': 'スペイン', 'UGA': 'ウガンダ', 'CZE': 'チェコ',
    'NAM': 'ナミビア', 'UZB': 'ウズベキスタン', 'LAT': 'ラトビア', 'LVA': 'ラトビア', 'BEL': 'ベルギー', 'GEO': 'ジョージア', 'JAM': 'ジャマイカ', 'TAN': 'タンザニア', 'TZA': 'タンザニア',
    'KAZ': 'カザフスタン', 'CRO': 'クロアチア', 'HRV': 'クロアチア', 'CRI': 'コスタリカ', 'CRC': 'コスタリカ', 'ECU': 'エクアドル', 'BLR': 'ベラルーシ', 'ROU': 'ルーマニア', 'ROM': 'ルーマニア',
    'IND': 'インド', 'TUR': 'トルコ', 'ARM': 'アルメニア', 'KEN': 'ケニア', 'PER': 'ペルー', 'NGA': 'ナイジェリア', 'NGR': 'ナイジェリア', 'BUL': 'ブルガリア', 'BGR': 'ブルガリア',
    'ALB': 'アルバニア', 'SRB': 'セルビア', 'LIT': 'リトアニア', 'LTU': 'リトアニア', 'CHI': 'チリ', 'CHL': 'チリ', 'FJI': 'フィジー', 'FIJ': 'フィジー', 'SWE': 'スウェーデン',
    'COD': 'コンゴ民主共和国', 'COG': 'コンゴ共和国', 'DEN': 'デンマーク', 'DNK': 'デンマーク', 'MNG': 'モンゴル', 'MGL': 'モンゴル', 'GUY': 'ガイアナ', 'BHS': 'バハマ', 'BAH': 'バハマ',
    'URY': 'ウルグアイ', 'URU': 'ウルグアイ', 'CMR': 'カメルーン', 'SVK': 'スロバキア', 'TTO': 'トリニダード・トバゴ', 'TRI': 'トリニダード・トバゴ', 'SYR': 'シリア', 'FIN': 'フィンランド',
    'TJK': 'タジキスタン', 'BEN': 'ベナン', 'NLD': 'オランダ', 'NED': 'オランダ', 'GRE': 'ギリシャ', 'GRC': 'ギリシャ', 'MWI': 'マラウイ', 'MAW': 'マラウイ', 'ZAM': 'ザンビア', 'ZMB': 'ザンビア',
    'ZIM': 'ジンバブエ', 'ZWE': 'ジンバブエ', 'KGZ': 'キルギス', 'GTM': 'グアテマラ', 'GUA': 'グアテマラ', 'EGY': 'エジプト', 'EST': 'エストニア', 'AZE': 'アゼルバイジャン',
    'BIH': 'ボスニア・ヘルツェゴビナ', 'IRN': 'イラン', 'IRI': 'イラン', 'BOL': 'ボリビア', 'HND': 'ホンジュラス', 'HON': 'ホンジュラス', 'VNM': 'ベトナム', 'VIE': 'ベトナム',
    'TWN': '台湾', 'TPE': '台湾', 'HKG': '香港', 'MDA': 'モルドバ', 'DZA': 'アルジェリア', 'ALG': 'アルジェリア', 'AGO': 'アンゴラ', 'PRY': 'パラグアイ', 'PAR': 'パラグアイ',
    'TGA': 'トンガ', 'TON': 'トンガ', 'SVN': 'スロベニア', 'SLO': 'スロベニア', 'ISR': 'イスラエル', 'AUT': 'オーストリア', 'PRT': 'ポルトガル', 'MNE': 'モンテネグロ', 'BRB': 'バルバドス',
    'PAK': 'パキスタン', 'LAO': 'ラオス', 'HAI': 'ハイチ', 'HTI': 'ハイチ', 'SEN': 'セネガル', 'NOR': 'ノルウェー', 'AFG': 'アフガニスタン', 'WSM': 'サモア', 'SAM': 'サモア',
    'BFA': 'ブルキナファソ', 'GAB': 'ガボン', 'KOS': 'コソボ', 'CAM': 'カンボジア', 'VIR': 'アメリカ領ヴァージン諸島', 'CYP': 'キプロス', 'MMR': 'ミャンマー', 'SLV': 'エルサルバドル',
    'LBY': 'リビア', 'TUN': 'チュニジア', 'LKA': 'スリランカ', 'ARE': 'アラブ首長国連邦', 'DMA': 'ドミニカ国', 'NIG': 'ニジェール', 'BLZ': 'ベリーズ', 'CAY': 'ケイマン諸島',
    'MUS': 'モーリシャス', 'BAN': 'バングラデシュ', 'BUR': 'ミャンマー', 'CIV': 'コートジボワール', 'MAR': 'モロッコ', 'PNG': 'パプアニューギニア', 'SUI': 'スイス', 'NEP': 'ネパール',
    'NPL': 'ネパール', 'MYS': 'マレーシア', 'MAS': 'マレーシア', 'SGP': 'シンガポール', 'SIN': 'シンガポール', 'MAC': 'マカオ', 'GUM': 'グアム',
}
COUNTRY = set(FLAG.values()) | {'フィリピン共和国', '大韓民国', '中華民国', 'ソ連', 'ソビエト連邦'}
# 括弧の中が所属でないもの（国名・本名・肩書き など）
NOTGYM = re.compile(r'^(?:不明|本名|元|現|旧|通称|後の|のちの|リングネーム|当時|改名|同|WB[ACO]|IBF|OPBF|日本|東洋)|王者|王座|級|位$|ボクサー|格闘家|芸人|審判|[0-9０-９]+戦|^-$|^－$')


def gname(g):
    """ジムの名前の形をそろえる（「ボクシングジム」「ジム」を付けない）"""
    g = re.sub(r'\s*(?:ボクシング(?:ジム|クラブ)|BOXING GYM|ジム)$', '', (g or '').strip()).strip(' ・')
    return g


def country(cell):
    """国籍の欄（{{PHI}}、まれに「アメリカ」と字で）から国名"""
    f = re.findall(r'\{\{\s*(?:flagicon\s*\|\s*)?([A-Za-z]{2,3})\s*(?:\|[^{}]*)?\}\}', cell or '')
    if f:
        return FLAG.get(f[0].upper(), '')
    p = W.plain(cell)
    return p if p in COUNTRY else ''


def split_cell(cell):
    """相手の欄を（名前, リンク先, 括弧の中）に分ける。括弧は名前のあとの最後のもの（リンクの「(ボクサー)」は数えない）"""
    c = re.sub(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', cell or '', flags=re.S)
    lk = re.match(r'\s*(?:\{\{[^{}]*\}\}\s*)?\[\[([^\]|#]+)', c)
    p = W.plain(c)
    m = re.match(r'^(.*?)\s*[（(]([^（）()]*)[）)]\s*$', p)
    name, par = (m[1], m[2].strip()) if m else (p, '')
    return name.strip(' 　'), (lk[1].strip() if lk else ''), par


def keys(*names):
    out = set()
    for s in names:
        if s:
            out.add(W.nk(s))
            out.add(W.nk(re.sub(r'\s*\([^)]*\)$', '', s)))   # 「佐藤修 (ボクサー)」
    out.discard('')
    return out


def index(allp):
    I = {}
    rows = []
    for t, x in allp.items():
        if not re.search(r'ボクサー|ボクシング', x[:3000] + x[-3000:]):
            continue
        for a in W.tpl(x):
            d = W.jdate(a[1])
            if not d:
                continue
            name, link, par = split_cell(a[5])
            rows.append((d, keys(name, link), par, country(a[6]), t))
    # 所属と読める括弧：日本の国旗の相手に書かれたもの（国名・肩書きは除く）。海外の国旗の相手でも、同じ書き方が日本の選手の所属として出ていれば日本のジム
    gyms = {r[2] for r in rows if r[3] == '日本' and r[2] and r[2] not in COUNTRY and not NOTGYM.search(r[2])}
    for d, ks, par, cn, t in rows:
        g = W.plain(par)
        g = gname(g) if g in gyms else ''
        for k in ks:
            I.setdefault((d, k), []).append((g, cn, t))
    return I


def gym_of(I, date, names, kind):
    """kind：'japan'（日本王座・新人王。海外の選手もジムだけ）・'opbf'・'world'（海外のジムの選手は国名）"""
    import datetime
    hits = []
    for dd in (0, -1, 1):
        d = (datetime.date.fromisoformat(date) + datetime.timedelta(days=dd)).isoformat()
        for k in keys(*names):
            hits += I.get((d, k), [])
        if hits:
            break
    gs = {g for g, c, t in hits if g}
    if len(gs) == 1:
        return gs.pop()
    if gs:
        return ''   # 出典が食い違う
    if kind in ('opbf', 'world'):
        cs = {c for g, c, t in hits if c}
        if len(cs) == 1 and '日本' not in cs:
            return cs.pop()
    return ''


def _jd(s, end=False):
    """「2015年9月1日」→ 日付。end なら「1980年9月」「2025」も、その月・年の終わりとして読む"""
    import calendar
    m = re.search(r'(\d{4})\s*年?\s*(?:(\d{1,2})\s*月\s*(?:(\d{1,2})\s*日)?)?', s or '')
    if not m:
        return ''
    if m[3]:
        return '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3]))
    if not end:
        return ''
    mo = int(m[2]) if m[2] else 12
    return '%s-%02d-%02d' % (m[1], mo, calendar.monthrange(int(m[1]), mo)[1])


def reigns(allp):
    """「ボクシング日本王者一覧」「日本のボクシング地域王者一覧」の表（名前・所属・在位期間）から {名前のキー: [(始め, 終わり, ジム)]}。
       所属に「→」のある人（ジムを移った人）・「フリー」・「不明」は使わない。終わりが「現在」なら今日まで、「不明」なら王座を取った日だけ"""
    import datetime
    today = datetime.date.today().isoformat()
    R = {}
    for t in ('ボクシング日本王者一覧', '日本のボクシング地域王者一覧'):
        x = allp.get(t, '')
        for tb in re.findall(r'\{\|.*?\n\|\}', x, flags=re.S):
            head = re.findall(r'^!.*?\|([^|\n]*)$', tb, flags=re.M)
            head = [W.plain(h) for h in head]
            try:
                cn, cg, cp = head.index('名前'), next(i for i, h in enumerate(head) if h.startswith('所属')), head.index('在位期間')
            except (ValueError, StopIteration):
                continue
            for row in tb.split('\n|-')[1:]:
                cells = [c[1:].strip() for c in re.split(r'\n(?=\|)', '\n' + row.strip()) if c.startswith('|') and not c.startswith('|}')]
                if len(cells) <= max(cn, cg, cp):
                    continue
                g = W.plain(re.sub(r'\{\{\s*Efn2?\b.*?\}\}', '', cells[cg], flags=re.S | re.I))
                if not g or '→' in g or re.search(r'^(?:フリー|不明|-)$', g):
                    continue
                nm = re.sub(r'\{\{\s*Efn2?\b.*?\}\}', '', cells[cn], flags=re.S | re.I)
                nm = re.sub(r'[（(]\d+期目[）)]', '', nm)
                names = [W.plain(re.sub(r'[（(].*', '', nm))] + [W.plain(z) for z in re.findall(r'[（(]([^（）()]*)[）)]', nm)]
                for per in re.split(r'<br\s*/?>', cells[cp]):
                    a, _, b = W.plain(per).partition(' - ')
                    st = _jd(a)
                    if not st:
                        continue
                    en = today if '現在' in b else _jd(b, end=True) or st
                    for k in keys(*names):
                        R.setdefault(k, []).append((st, en, gname(g)))
    return R


def reign_bad(I, R):
    """王者一覧の所属が、相手の記事の戦績表（その試合のときの所属）と食い違う人。一覧が今の所属を書いているおそれがあるので、その人には一覧を使わない"""
    _same = lambda a, b: _lk(a).startswith(_lk(b)) or _lk(b).startswith(_lk(a)) or _lk(a.replace('﨑', '崎')) == _lk(b.replace('﨑', '崎'))
    bad = set()
    for (d, k), L in I.items():
        if k in R:
            r = reign_gym(R, d, [k])
            if r and any(g and not _same(g, r) for g, c, t in L):
                bad.add(k)
    R['_bad'] = bad
    return bad


def reign_gym(R, date, names):
    import datetime
    d0 = datetime.date.fromisoformat(date)
    gs = set()
    if keys(*names) & R.get('_bad', set()):
        return ''
    for k in keys(*names):
        for st, en, g in R.get(k, []):
            if datetime.date.fromisoformat(st) - datetime.timedelta(days=1) <= d0 <= datetime.date.fromisoformat(en) + datetime.timedelta(days=1):
                gs.add(g)
    return gs.pop() if len(gs) == 1 else ''


_GT = r'([一-鿿々〆ァ-ヶーｦ-ﾟA-Za-z0-9&＆・.\-ａ-ｚＡ-Ｚ０-９]{1,24}?(?:ボクシング(?:ジム|クラブ|スクール(?:ジム)?)|ジム|拳闘会|拳闘倶楽部|拳闘協会|BS|BC))'
_TL = {}


def timeline(page, x, I):
    """ジムを移った選手の記事の本文から、所属の移り変わり [(この日から, ジム)] を読む（作業5 2026-12-19）。
       「2005年3月、〇〇ジムへ移籍」のように、移籍の文の全部に年と月とジムがあるときだけ。初めのジムは「〇〇ジムからプロデビュー」「〇〇ジム所属でプロデビュー」「〇〇ジムに入門」。
       相手の記事の戦績表に書かれたこの選手の所属と1つでも食い違えば、使わない"""
    if page in _TL:
        return _TL[page]
    _TL[page] = None
    body = re.sub(r'\{\{\s*Boxing statsbox.*?\n\}\}', '', x, count=1, flags=re.S | re.I)
    body = re.sub(r'\n==\s*(?:脚注|出典|関連項目|外部リンク|参考文献|獲得タイトル|戦績)\s*==.*', '', body, flags=re.S)
    sens = []
    for line in body.split('\n'):
        if line.strip().startswith('='):
            continue   # 見出し（「=== 三迫ジム移籍 ===」）は読まない
        for sen in line.split('。'):
            sens.append(re.sub(r'[（(][^（）()]*[）)]', '', W.plain(sen)))
    first, moves, year = '', [], ''
    for sen in sens:
        if re.search(r'移籍|転籍', sen):
            m = re.search(_GT + r'(?:へ|に|への)(?:移籍|転籍)', sen)
            if not m and re.search(r'(?:移籍|転籍)(?:初戦|後|第|して初|2戦目|3戦目)', sen) and not re.search(r'(?:移籍|転籍)(?!初戦|後|第|して初|2戦目|3戦目)', sen):
                continue   # 「移籍初戦」「移籍後」だけの文
            if not m or m[1].startswith('同') or len(re.findall(r'移籍|転籍', sen)) > 1:
                return None   # 移籍のジムが読めない（ほかの人の移籍の話かもしれない）
            ds = re.findall(r'(?:(\d{4})年)?(\d{1,2})月', sen[:m.start()])
            if not ds:
                return None
            y = ds[-1][0] or year   # 年の無い「7月15日付で」は、前の文の年
            if not y:
                return None
            moves.append(('%s-%02d' % (y, int(ds[-1][1])), gname(m[1])))
        elif not moves and not first:
            m = re.search(_GT + r'(?:に入門|へ入門|からプロデビュー|所属でプロデビュー|からデビュー|へ所属し|に所属し|所属として)', sen)
            if m:
                first = gname(m[1])
        ys = re.findall(r'(\d{4})年', sen)
        if ys:
            year = ys[-1]
    if not moves or [a for a, b in moves] != sorted(a for a, b in moves):
        return None
    tl = ([('0000-00', first)] if first else []) + moves
    if id(I) not in _BYD:
        _BYD.clear()
        _BYD[id(I)] = {}
        for (d, k), L in I.items():
            for h, c, t in L:
                if h:
                    _BYD[id(I)].setdefault(k, []).append((d, h))
    _same = lambda a, b: _lk(a).startswith(_lk(b)) or _lk(b).startswith(_lk(a))
    for k in keys(page):
        for d, h in _BYD[id(I)].get(k, []):
            g = at(tl, d)
            if g and not _same(g, h):
                return None
    _TL[page] = tl
    return tl


def at(tl, d):
    """所属の移り変わりから、その日のジム。移籍の月の試合は分からないので空"""
    g = ''
    for ym, gg in tl:
        if d[:7] == ym:
            return ''
        if d[:7] > ym:
            g = gg
    return g


_BYD = {}

_BYK = {}
_lk = lambda s: re.sub(r'ボクシング|ジム|スクール|クラブ|スポーツ|BS|BC|[\s・.　]', '', s or '')


def own_gym(page, x, I):
    """選手の記事の頭（最初の見出しより前）の「〇〇ボクシングジム所属」。使うのは次の全部が合うときだけ：
       記事に「移籍」「転籍」の語が無い（ジムを移っていない）・頭に所属が1つだけ・相手の記事の戦績表に書かれたこの選手の所属が、どれもこれと同じ。
       相手の記事の戦績表に同じ書き方があれば、その短い書き方（例：ワタナベ）を使う"""
    if re.search(r'移籍|転籍|(?:ジム|拳|会|クラブ)(?:を|に|へ)移', x):
        return ''
    body = re.sub(r'\{\{\s*Boxing statsbox.*?\n\}\}', '', x, count=1, flags=re.S | re.I)
    lead = re.sub(r'[（(][^（）()]*[）)]', '', W.plain(body.split('\n==')[0]))   # 「協栄ボクシングジム（現・神奈川渥美ボクシングジム）所属」の括弧は除く
    if re.search(r'経て|のち|後に|後半|前半|当初|移り|Category', lead):
        return ''
    g = re.findall(r'(?:^|[。、は\s])([一-鿿々〆ァ-ヶーｦ-ﾟA-Za-z0-9&＆・.\-ａ-ｚＡ-Ｚ０-９]{1,24}?(?:ボクシング(?:ジム|クラブ|スクール(?:ジム)?)|ジム|拳闘会|拳闘倶楽部|拳闘協会|拳|BS|BC))(?:に)?所属(?!プロ|選手(?!として)|ボクサー|する)', lead)
    g = {re.sub(r'^(?:現役時代は|現在は|当時は)', '', s) for s in g}
    if not g:   # 頭に無ければ、本文の「〇〇ジムに入門」「〇〇ジムからプロデビュー」「〇〇ジム所属」（記事の中で1つのジムだけのとき）
        txt = re.sub(r'[（(][^（）()]*[）)]', '', W.plain(re.sub(r'\n==\s*(?:脚注|出典|関連項目|外部リンク|参考文献)\s*==.*', '', body, flags=re.S)))
        g = re.findall(r'(?:^|[。、は\s])([一-鿿々〆ァ-ヶーｦ-ﾟA-Za-z0-9&＆・.\-ａ-ｚＡ-Ｚ０-９]{1,24}?(?:ボクシング(?:ジム|クラブ|スクール(?:ジム)?)|ジム|拳闘会|拳闘倶楽部|拳闘協会|BS|BC))(?:に入門|へ入門|に入会|からプロデビュー|からデビュー|に所属|所属(?!プロ|選手(?!として)|ボクサー|する))', txt)
        g = {re.sub(r'^(?:現役時代は|現在は|当時は)', '', s) for s in g}
        if len({_lk(s) for s in g}) == 1:
            g = {sorted(g, key=len)[0]}
    if len(g) != 1:
        return ''
    g = g.pop()
    if id(I) not in _BYK:
        _BYK.clear()
        _BYK[id(I)] = {}
        for (d, k), L in I.items():
            _BYK[id(I)].setdefault(k, set()).update(h for h, c, t in L if h)
    seen = set().union(*[_BYK[id(I)].get(k, set()) for k in keys(page)])
    if any(not (_lk(h) and (_lk(g).startswith(_lk(h)) or _lk(h).startswith(_lk(g)))) for h in seen):
        return ''
    short = sorted(seen, key=len)
    return short[0] if short else gname(g)


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'check':
        P = json.load(open(os.path.join(sys.argv[2], 'pages.json'), encoding='utf-8'))
        M = json.load(open(os.path.join(sys.argv[2], 'more.json'), encoding='utf-8'))
        allp = dict(M['ja2']); allp.update(P)
        I = index(allp)
        for sub, kind in (('boxing_japan', 'japan'), ('boxing_opbf', 'opbf')):
            B = W.read_tsv(os.path.join(W.ROOT, 'data', sub, 'bouts.tsv'))
            n = sum(bool(gym_of(I, b['date'], [b['fighter' + s]], kind)) for b in B for s in '12')
            print(sub, len(B), '試合', n, '/', 2 * len(B), '人')
            if sub == 'boxing':
                break
        og = {t: own_gym(t, x, I) for t, x in allp.items()}
        print('記事の頭の所属が使える選手', sum(bool(v) for v in og.values()))
        for t in list(og)[:3000:60]:
            print(' ', t, og[t])
    else:
        print(__doc__)
