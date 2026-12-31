"""会場の書き方をそろえる（作業B 15回目・2026-12-16）。

同じ会場が「東京・後楽園ホール」「後楽園ホール」「東京都・後楽園ホール」「東京 後楽園ホール」「後楽園ホール(NIGHT TIME)」のように何通りにも書かれていたのを、
「都道府県・会場名」の1通りにする。build.py が大会の一覧を並べたあと（日付を日本時間に直したあと）に unify() を1回だけ呼ぶ。もとの表（data/）は変えない。

決まり（推測しない）：
- 都道府県は、このサイトのほかの大会で同じ会場に書かれているものだけを付ける。2つ以上の都道府県に同じ名前の会場があるとき、
  「市民体育館」「総合体育館」のようにどこにでもある名前のときは付けない。
- 会場名が都道府県の名前で始まるもの（大阪府立体育会館・愛知県武道館・東京武道館）には付けない。
- 会場名の字は、いちばん多く使われている書き方にする（空白・「・」・かぎ・大文字小文字・第2＝第二・ANNEX＝アネックス の違いだけをまとめる）。
- 名前が違うが同じ会場（新宿フェイス＝新宿FACE など）は data/venue_aliases.tsv（name, to, note）に書く。
"""
import collections
import re
import unicodedata

PREF = ('北海道 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈川 新潟 富山 石川 福井 山梨 長野 岐阜 静岡 愛知 三重 滋賀 京都 大阪 兵庫 奈良 和歌山 '
        '鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄').split()
_P = '|'.join(PREF)
_CITY = r'(?:[^\s・/／()（）]{1,6}?[市区町村郡]){0,2}'
HEAD = re.compile(rf'^({_P})[都府県]?[・\s]?({_CITY})\s*[\s・/／]\s*(.+)$')
HEAD0 = re.compile(rf'^({_P})[都府県]?({_CITY})\s*[\s・/／]\s*(.+)$')
TAIL = re.compile(rf'^(.+?)\s*[（(]\s*({_P})?[都府県]?[\s・/／]?({_CITY})\s*[）)]$')
CITYPREF = {'大阪市': '大阪', '堺市': '大阪', '泉大津市': '大阪', '豊中市': '大阪', '名古屋市': '愛知', '横浜市': '神奈川', '川崎市': '神奈川', '札幌市': '北海道', '仙台市': '宮城',
            '神戸市': '兵庫', '京都市': '京都', '広島市': '広島', '福岡市': '福岡', '北九州市': '福岡', '新潟市': '新潟', '浜松市': '静岡', '静岡市': '静岡', '岡山市': '岡山', '倉敷市': '岡山',
            '熊本市': '熊本', '鹿児島市': '鹿児島', '千葉市': '千葉', 'さいたま市': '埼玉'}
HEADC = re.compile(rf'^({"|".join(CITYPREF)})\s*[\s・/／]\s*(.+)$')
TIME = re.compile(r'\s*[（(]\s*(?:DAY|NIGHT|昼|夜)\s*(?:TIME|の部)?\s*[）)]\s*$', re.I)
GENERIC = re.compile(r'(?:[東西南北中港]区|中央区|市民|町民|村民|区民|県民|市立|町立|県立|総合|中央|文化|スポーツ|運動|産業|公園|会館|センター|ホール|体育館|武道場|武道館|アリーナ|プラザ|柔道場|道場|サブ|メイン|大|小|公民館|某所|市内|都内|県内|第?\d|特設|会場|非公開|無観客|[・\s()（）])+')


def key(v):
    v = unicodedata.normalize('NFKC', v or '').lower().replace('annex', 'アネックス')
    v = re.sub(r'第([一二三四])', lambda m: '第' + str('一二三四'.index(m[1]) + 1), v)
    return re.sub(r'[\s・,、\-‐’‘\'`"“”]', '', v)


def split(v):
    """会場の文字 → (都道府県, 市区町村, 会場名)。書かれていないものは ''"""
    v = TIME.sub('', re.sub(r'[\s　]+', ' ', (v or '').strip()))
    m = HEAD.match(v) or HEAD0.match(v)
    if m:
        c = HEADC.match(m[3]) if not m[2] else None
        return (m[1], c[1], c[2].strip()) if c and CITYPREF[c[1]] == m[1] else (m[1], m[2], m[3].strip())
    m = HEADC.match(v)
    if m:
        return CITYPREF[m[1]], m[1], m[2].strip()
    m = TAIL.match(v)
    if m and (m[2] or m[3] in CITYPREF):
        return m[2] or CITYPREF[m[3]], m[3], m[1].strip()
    return '', '', v


def full(p):
    return p + ('' if p == '北海道' else '都' if p == '東京' else '府' if p in ('大阪', '京都') else '県')


def unify(ev, aliases=()):
    """大会の一覧（dict のリスト）の venue をそろえる。変えた大会の数を返す"""
    al = {key(a): b for a, b in aliases if a and b}
    n = 0
    for e in ev:   # 末尾に残った区切り（「青森県八戸市・」「…武道場/」。出典の書きかけ・取り込みの切れ）を外す（作業5 2026-12-26）
        v0 = e.get('venue') or ''
        v1 = re.sub(r'[\s・/／,、:：]+$', '', v0)
        if v1 != v0:
            e['venue'] = v1
            n += 1
    raw = {}
    for e in ev:
        v = (e.get('venue') or '').strip()
        if v and v not in raw:
            p, c, r = split(al.get(key(v), v))
            if key(r) in al:
                p2, c2, r = split(al[key(r)])
                p, c = p2 or p, c2 or c
            raw[v] = (p, c, r)
    prefs, city, names = (collections.defaultdict(collections.Counter) for _ in range(3))
    for e in ev:
        v = (e.get('venue') or '').strip()
        if v:
            p, c, r = raw[v]
            names[key(r)][r] += 1
            if p:
                prefs[key(r)][p] += 1
                city[key(r)][c] += 1
    for e in ev:
        v = (e.get('venue') or '').strip()
        if not v:
            continue
        p, c, r = raw[v]
        k = key(r)
        gen = bool(GENERIC.fullmatch(r)) or len(k) < 3
        if gen and p:
            continue   # 「愛知県半田市・市民体育館」のように、市の名前が無いとどこか分からないものは元のまま
        nm, cnt = max(names[k].items(), key=lambda t: (t[1], len(t[0]), t[0]))
        if not p and len(prefs[k]) == 1 and not gen:
            p = next(iter(prefs[k]))
        if not p:
            new = nm if cnt > names[k][r] else r
        elif nm.startswith(p):
            new = nm
        else:
            # 市の名前は、同じ会場の都道府県つきの書き方の3割以上に書かれているときだけ残す（有名な会場に1度だけ「江東区」と書かれたものは外す）
            cs = [x for x in city[k].most_common() if x[0]]
            c = cs[0][0] if cs and len(prefs[k]) == 1 and cs[0][1] >= 0.3 * sum(city[k].values()) else '' if len(prefs[k]) == 1 else c
            new = (full(p) + c if c and c not in nm and c.rstrip('市区町村郡') not in nm else p) + '・' + nm
        if new != v:
            e['venue'] = new
            n += 1
    # data/venue_aliases.tsv の name が、上でそろえたあとの書き方（サイトに出た書き方）で書かれた行と、
    # 「中央区総合スポーツセンター」のように市区の名前が無いと分からない会場（上で元のまま残る）の行は、そのまま to にする
    # （「大阪府大阪市・阿倍野区民センター大ホール」「東京・中央区立総合スポーツセンター」が直らなかった。作業7 の気づき・作業5 43回目）
    for e in ev:
        v = (e.get('venue') or '').strip()
        t = al.get(key(v)) if v else None
        if t and t != v:
            e['venue'] = t
            n += 1
    return n
