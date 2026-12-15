"""全日本学生キックボクシング連盟（学生キック）の公式サイトの試合結果を自動で取り込む（作業E 16回目）。

読む所：https://gakuseikick.net/ の固定ページ（WordPress の JSON：?rest_route=/wp/v2/pages）。1大会1ページ、2013年2月から。
書く所：data/mh_gakusei_kick/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。同じ日の2つのページ（新人戦と準決勝など）は1つの大会にまとめ、2つ目の試合番号に100を足す。
ページの形（大会ごとに少しずつ違う）：
  ＜第1試合＞　フライ級 ／ ○稲村侑真（國學院大学２年）　vs　屋我幸輔（拓殖大学3年）● ／ 判定２－0（20－19、20-19、20-20）
  第1試合 ／ 〇阿部周真 (拓殖1年) ／ X吉永航 (専修2年) ／ 1R KO
  勝った方にだけ印が付く大会、試合の番号が無い（「男子ライト級交流戦　U-2ルール」だけの）大会もある。
入れないもの：不戦勝・スパーリング・結果の出ていないカード（「☆」は団体戦のポイント対象の印で、勝ちの印ではない）・苗字だけの大会（第16回大学対抗戦 2013年2月17日）。
2019年11月23日と2021年11月27日は、時間まで書かれた記事（デジタル鹿砦社通信）から入れてあるので読まない（SKIP）。
「優勢判定」で勝ち上がった試合は、連盟の結果のとおり引き分け。ラウンドは採点から（20点満点なら2R、30点満点なら3R）。
同じ選手の漢字の書き違い（「室館」と「室舘」など）は ALIAS でそろえる（同じ大学・同じ入学年で、ほかのページ・歴代チャンピオンの表記と比べたもの）。

使い方: python3 fetchers/gakusei_kick.py [保存した公式の JSON [保存した eFight の JSON]]
"""
import collections
import datetime
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mondomuyou as M
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_gakusei_kick')
URL = 'https://gakuseikick.net/?rest_route=/wp/v2/pages&per_page=100&page=%d&_fields=id,date,title,content'
EF = 'https://efight.jp/wp-json/wp/v2/posts?search=%E5%AD%A6%E7%94%9F%E3%82%AD%E3%83%83%E3%82%AF&per_page=20&_fields=id,date,link,title,content'
SKIP = {'2019-11-23', '2021-11-27', '2013-02-17'}
WIN, LOSE, DRAW = '◎○◯〇⚪', '×✕X✖●⚫', '△▵'
UNI = {'國學院': '國學院大學', '国学院': '國學院大學', '国士館': '国士舘大学', '連盟・國學院': '國學院大學', '帝京平成': '帝京平成大学'}
# ページの番号 → (直す前, 直した後)。出典の書き落とし（理由も）
PAGEFIX = {
    # 1849：苗字が抜けている。同じ試合の下の行に「下釆（國學院）が決勝進出」、決勝のページに「下采　尚叶（國學院大學3年）」。加藤誠はカッコの書き落とし
    1849: [('　尚叶（', '　下采尚叶（'), ('加藤　誠日本大学1年）', '加藤　誠（日本大学1年）')],
    1025: [('一ノ瀬浩太郎（東洋４年）　vs　今村　諄（拓殖２年）', '○一ノ瀬浩太郎（東洋４年）　vs　×今村　諄（拓殖２年）')],   # 印が抜けている。一ノ瀬が次の準決勝（10月20日）に出た
}
# 大会のページに日付・会場が無いもの（同じ年度の「試合結果」の一覧のページから）
DAY = {1030: ('2019-10-20', ''), 171: ('2013-09-08', '神奈川・國學院大學たまプラーザキャンパス')}
ALIAS = {   # (書かれた名前, 大学): そろえた名前
    ('室館洸介', '明治大学'): '室舘洸介', ('堀越慧太', '東海大学'): '堀越彗太', ('村山勇太', '拓殖大学'): '村山裕太', ('宮崎隆太郎', '創価大学'): '宮嵜隆太郎', ('小林準己', '東海大学'): '小林隼己',
    ('西大地', '東海大学'): '西大智', ('川瀬祐太', '国士舘大学'): '川瀬佑太', ('ト部尚', '国士舘大学'): '卜部尚', ('桜澤章太郎', '専修大学'): '櫻澤章太郎', ('斉藤銀地', '国士舘大学'): '斎藤銀地',
    ('浅野辰也', '拓殖大学'): '浅野辰弥', ('浜野雄次', '専修大学'): '濱野雄次', ('篠原宏耀', '日本大学'): '篠原広耀', ('高梨惠介', '東洋大学'): '高梨恵介', ('斎藤遼太', '明治大学'): '斎藤遼大',
    ('齋藤遼大', '明治大学'): '斎藤遼大', ('齋藤遼太', '明治大学'): '斎藤遼大', ('髙橋京輔', '日本大学'): '高橋京輔', ('髙橋隼斗', '専修大学'): '高橋隼斗', ('萩野勇人', '東洋大学'): '荻野勇人',
    ('甲斐野良平', '日本大学'): '甲斐野良介', ('泉田', '東洋大学'): '泉田智勇', ('西方', '東海大学'): '西方大智', ('山口隼弥', '拓殖大学'): '山口隼也', ('福島友洋', '拓殖大学'): '福島智洋',
    ('神野聖也', '拓殖大学'): '神野聖哉', ('横山太一朗', '國學院大學'): '横山太一郎', ('高野祐斗', '國學院大學'): '高野裕斗', ('服部琥珀', '日本大学'): '服部虎珀', ('川越有輝', '創価大学'): '川越勇輝',
    ('川越勇樹', '創価大学'): '川越勇輝', ('相川耀佑', '中央大学'): '相川燿佑', ('村松虎太郎', '東海大学'): '村松虎汰郎', ('野原康熙', '日本大学'): '野原康煕', ('宮下考太', '専修大学'): '宮下孝太',
    ('仲嶺真ノ介', '東洋大学'): '仲嶺真ノ輔', ('宇佐美隆史', '日本大学'): '宇佐美隆司', ('常磐清', '創価大学'): '常盤清', ('小島勇貴', '東洋大学'): '小嶋勇貴', ('中原昂生', '専修大学'): '中原昴生', ('齋場時大', '日本大学'): '齊場時大',
}
# (日付, 選手1, 選手2): 勝者。公式のページの○×と採点が逆のもの
WINNER = {
    ('2024-11-16', '鈴木オマル', '豊田将史'): '2',   # 採点は18-20が3人で、eFight（result-20241121_1557285）も豊田の勝ち
    ('2013-11-30', '田中大樹', '岡田宏生'): '',   # ○は岡田、判定2-0（30-28、30-29、29-29）は田中。ほかの出典が無いので決めない
}
WD = '月火水木金土日'


def lines(h):
    h = re.sub(r'(?s)<!--.*?-->', '', h)
    return [x.replace('︎', '').replace('️', '') for x in S.lines(h.replace('&#x2d;', '-'))]


def nk(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'(?<=\d)\s*[ー\-−―‐–—]\s*(?=\d)', '-', s)
    return re.sub(r'\s+', ' ', s).strip()


def day(ls, page):
    """大会の日。曜日が合わないときは年の書き間違いとして、1年後・1年前で曜日の合う年にする"""
    y0 = int(page['date'][:4])
    if page['id'] in DAY:
        return DAY[page['id']][0]
    for x in ls[:14]:
        m = re.search(r'(?:(20\d\d|平成\d+)年)?\s*(\d{1,2})月(\d{1,2})日\s*[(（]?([月火水木金土日])?', nk(x))
        if not m:
            continue
        y = m[1]
        y = int(y[2:]) + 1988 if y and y[0] == '平' else int(y) if y else y0
        for yy in (y, y + 1, y - 1):
            d = datetime.date(yy, int(m[2]), int(m[3]))
            if not m[4] or WD[d.weekday()] == m[4]:
                return d.isoformat()
    return ''


def venue(ls, pid):
    if pid in DAY and DAY[pid][1]:
        return DAY[pid][1]
    t = ' '.join(ls[:16])
    if '後楽園ホール' in t:
        return '東京・後楽園ホール'
    if re.search('大森ゴールドジム|ゴールドジム大森', t):
        return '東京・ゴールドジムサウス東京アネックス'
    if re.search('(?:國學院|国学院).{0,12}たまプラ', t):
        return '神奈川・國學院大學たまプラーザキャンパス'
    if re.search(r'専修大学\s*(?:生田|$|第)|日.{0,6} 専修大学(?! *\d)', t):
        return '神奈川・専修大学生田キャンパス'
    return ''


def uni(g):
    g = re.sub(r'\s*\d?\s*年?生?$', '', nk(g.replace('☆', ''))).strip()
    g = re.sub(r'(?:大学|大學|大)$', '', g)
    return UNI.get(g, g + '大学' if g else '')


HEAD = re.compile(r'^[<(〈▼]?\s*第\s*([\d一二三四五六七八九十]+)\s*試合\s*(.*)$')
HEAD2 = re.compile(r'^((?:男子|女子).*(?:級|契約|ライト交流戦).*(?:ルール|戦|マッチ))$')
MK = WIN + LOSE + DRAW
PERSON = re.compile(r'^\s*([%s]?)\s*☆?\s*([^()%s☆]+?)\s*\(([^()]*)\)\s*☆?\s*([%s]?)\s*☆?' % (MK, WIN + '×✕●△▵', MK))
KAN = {c: i for i, c in enumerate('〇一二三四五六七八九')}


def num(s):
    if s.isdigit():
        return int(s)
    a, _, b = s.partition('十')
    return (KAN.get(a, 1) * 10 if '十' in s else KAN[s]) + (KAN[b] if b else 0)


def people(x):
    """1行に書かれた選手（1人か2人）：[(印, 名前, 大学)]"""
    y = re.sub(r'[（]', '(', re.sub(r'[）]', ')', x))
    y = re.sub(r'[▲]', '△', y)
    out = []
    parts = re.split(r'\s*(?:ｖｓ|VS|vs|ＶＳ|Vs)\.?\s*', y, maxsplit=1)
    if len(parts) == 1:
        m = PERSON.match(y)
        rest = re.sub(r'^\s*[ー－―−-]\s*', '', y[m.end():]) if m else ''
        parts = [y[:m.end()], rest] if m and PERSON.match(rest) else [y]
    for p in parts:
        m = PERSON.match(p)
        if not m or re.search('判定|KO|契約|ドロー|引き?分|不戦勝|失格', nk(m[2])) or not re.search(r'[^\W\d_]', m[2]):
            return []
        n = re.sub(r'^X\s*', '', m[2]) if not m[1] else m[2]
        mk = m[1] or m[4] or ('×' if m[2] != n else '')
        out.append((mk, n, uni(m[3]), m[3]))
    return out


def result(x):
    """結果の行：(種類, ラウンド, 時間, 点) か None"""
    y = nk(x)
    y = re.sub(r"[’‘'′`]", "'", re.sub(r'[”“″〃]|\'\'', '"', y))
    if re.match(r'^※|.*優勢判定の?結果.*進出|.*により.*進出', y):
        return None
    if re.search('不戦勝|不成立', y):
        return ('不戦勝', '', '', None)
    if re.search('失格', y):
        return ('失格', '', '', None)
    r = re.search(r'(\d)\s*[R回]|(?:KO)\s*(\d)\s*[R回]', y)
    t = re.search(r"(\d+)\s*分\s*(\d+)\s*秒|(\d+)\s*['\"]\s*(\d\d)", y)
    s = re.search(r'(\d+)\s*秒', y)
    tm = ''
    if t:
        tm = '%d:%02d' % (int(t[1] or t[3]), int(t[2] or t[4]))
    elif s:
        tm = '0:%02d' % int(s[1])
    sc = re.search(r'(?<![\d-])([0-3])-([0-3])(?![\d-])', y)
    cards = [(int(a), int(b)) for a, b in re.findall(r'(?<!\d)([12]\d|30)[-,、]([12]\d|30)(?!\d)', y)]
    if re.search('KO', y):
        return ('TKO' if 'TKO' in y else 'KO', r[1] or r[2] if r else '', tm, None)
    if re.search('判定|ドロー|引き?分', y) or sc and (cards or re.fullmatch(r'\d-\d.*', y)):
        if '優勢判定' in y and sc and sorted((sc[1], sc[2])) in (['0', '0'], ['0', '1'], ['1', '1']):
            return ('優勢', '', '', ((int(max(sc[1], sc[2])), int(min(sc[1], sc[2]))), cards))   # 引き分けで、優勢判定で勝ち上がり
        hurt = bool(re.search('負傷|偶然|偶発|アクシデント', y))
        return ('負傷判定' if hurt and '判定' in y else '負傷引き分け' if hurt else '判定', r[1] or r[2] if r and hurt else '', '', (tuple(sorted((int(sc[1]), int(sc[2])), reverse=True)) if sc else None, cards))
    return None


def parse(page):
    """1ページを読み、(大会, 試合の一覧) を返す（結果の無いページは None）"""
    h = page['content']['rendered']
    ls = lines(h)
    for a, b in PAGEFIX.get(page['id'], []):
        ls = [x.replace(a, b) for x in ls]
    d = day(ls, page)
    rows, cur = [], None
    sect = cls = ''
    for x in ls:
        y = nk(x)
        m = HEAD.match(y)
        q = re.match(r'^[<(](.{2,6}級)[>)]$', y)
        if q:   # 「＜フライ級＞」の見出しの下に何試合か並ぶ大会
            cls, cur = q[1], None
            continue
        if m or HEAD2.match(y):
            no = num(m[1]) if m else (cur or {'no': 0})['no'] + 1
            cur = {'no': no, 't': re.sub(r'^[>)〉]\s*', '', m[2] if m else y) or cls, 'f': [], 'r': None, 'end': False, 'sect': sect}
            rows.append(cur)
            continue
        if re.match(r'^[<◆■●]?.*(チャンピオン.*((?<!準)(?<!々)決勝|決定戦))[>]?$', y) and not people(x) and len(y) < 45 and '選手' not in y:
            sect = '王座決定戦'
        if re.match(r'^[◆■◎◼]|^[<(〈]?(団体|個人)|^以上の結果|^また、|^当日は|^休憩', y) and not people(x):
            cur = None
        if cur is None or cur['end'] or len(y) > 110 and not people(x):
            continue
        p = people(x)
        if p:
            if len(p) == 2 or cur['f'] and not any(f[0] for f in cur['f']) and p[0][0] and len(cur['f']) == 2:
                if len(p) == 2 or len(cur['f']) == 2:
                    if not any(f[0] for f in cur['f']) or len(p) == 2 and not cur['f']:
                        cur['f'] = p
                        continue
            if len(cur['f']) < 2:
                cur['f'] += p
            continue
        r = result(x)
        if r and not cur['r']:
            cur['r'] = r
            if len(cur['f']) == 2 and any(f[0] for f in cur['f']):
                cur['end'] = True
        elif not r and not cur['f'] and len(y) < 30 and re.search('級|契約|フレッシュマン|分', y):
            cur['t'] = (cur['t'] + ' ' + y).strip()
    out = []
    for c in rows:
        if c['r'] and c['r'][0] == '不戦勝':
            continue
        f = c['f']
        if len(f) != 2:
            if c['r']:
                print('読めない試合', page['id'], d, c)
            continue
        f = [('△', a[1][1:], *a[2:]) if a[0] == '' and a[1][0] in 'ー−-' else a for a in f]   # eFight の引き分けの印
        k = ['1' if a[0] and a[0] in WIN else '0' if a[0] and a[0] in LOSE else 'd' if a[0] else '' for a in f]
        w = {'10': '1', '1': '1', '01': '2', 'dd': 'draw'}.get(''.join(k), '')
        if k == ['', '1'] or k == ['', '0']:
            w = '2' if k[1] == '1' else '1'
        elif k == ['0', '']:
            w = '2'
        if not c['r'] and not w:
            continue   # 結果の出ていないカード
        if not w:
            print('勝敗の印が無い・合わない', page['id'], d, c)
            continue
        kind, rd, tm, pt = c['r'] or ('', '', '', None)
        if kind == 'KO' and w == 'draw':
            print('KO と引き分けの印', page['id'], d, c)
        sc, cards = pt or (None, [])
        if kind == '優勢':
            kind, w = '判定', 'draw'
        meth = kind
        if sc:
            meth = kind + '%d-%d' % sc
        if w == 'draw':
            meth = '負傷引き分け' if kind.startswith('負傷') else '引き分け' + ('（判定%d-%d）' % sc if sc else '')
        if cards and not rd:
            rd = '3' if max(max(q) for q in cards) > 20 else '2'
        q = re.search(r'(\d)分\s*[×x]?\s*(\d)\s*[RＲ]', c['t'])
        if q and kind == '判定' and (not rd or rd == q[2]):
            rd, tm = q[2], q[1] + ':00'
        if cards and w in '12' and len(cards) == 3:
            a, b = sum(p > q for p, q in cards), sum(p < q for p, q in cards)
            if a == b or sc and {a, b} != set(sc):
                print('注意：点の内訳と合わない', page['id'], d, c['no'], sc, cards)
        t = re.sub(r'\s*[<>〈〉]\s*', ' ', c['t'])
        t = t.replace('ウエルター', 'ウェルター').replace('ウェルタ vs 級', 'ウェルター級').replace('バンタム教', 'バンタム級').replace('トーナメン ト', 'トーナメント')
        t = re.sub(r'\s*\d分\s*[×x]?\s*\d\s*R|\s*※\d|級(?=級)', '', t)
        t = re.sub(r'^(フライ|バンタム|フェザー|ライト|ウェルター|ミドル)(?:契約)?$', r'\1級', t)
        t = re.sub(r'\(?(U-[12])ルール\)?', r' \1 ', t).replace('kg 契約', 'kg契約')
        t = re.sub(r'\s+', ' ', t).strip()
        if c['sect'] and not re.search('決勝|決定', t):
            t += ' チャンピオン決定戦'
        nm = []
        for a in f:
            n = re.sub(r'\s+', '', S.name(nk(a[1]))) if not re.search('[A-Za-z]', a[1]) else S.name(nk(a[1]))
            g = a[2]
            nm += [ALIAS.get((n, g), n), g]
        w = WINNER.get((d, nm[0], nm[2]), w)
        if kind == '判定' and rd and not tm and d >= '2022-11-01' and {'U-1': '3', 'U-2': '2'}.get((re.search('U-[12]', t) or [''])[0]) == rd:
            tm = '3:00'   # U-1 は3分3R、U-2 は3分2R（2022年11月からの大会の表記）
        out.append({'match_no': str(c['no']), 'label': '', 'title': t, 'fighter1': nm[0], 'gym1': nm[1], 'fighter2': nm[2], 'gym2': nm[3], 'winner': w, 'method': meth, 'round': rd, 'time': tm, 'video': '',
                    'rule': 'アマチュア（立ち技）', '_c': cards, '_y': [a[3] for a in f]})
    if not out or not d:
        return None
    used = set()
    for r in out:   # 新人戦とトーナメントで番号が1に戻る大会
        while r['match_no'] in used:
            r['match_no'] = str(int(r['match_no']) + 50)
        used.add(r['match_no'])
    nm = nk(re.sub(r'&amp;|&#0?38;', '&', page['title']['rendered']))
    nm = evname(nm, int(d[:4]))
    return {'sb_id': d.replace('-', ''), 'date': d, 'name': nm, 'venue': venue(ls, page['id']), 'url': 'https://gakuseikick.net/?page_id=%d' % page['id']}, out


def evname(n, y):
    """ページの題（「第86回大会/チャンピオン決定戦」「11.26 第91回…」など）を大会名にする"""
    n = re.sub(r'^(?:\d{4}\.)?\d+\.\d+ ?|[ \d]{0,3}\d{4}\.\d+\.\d+$', '', n).strip()
    n = re.sub(r'^\d{4}\.\d+\.\d+ ', '', n)
    n = re.sub(r'(第\d+回)(?:選手権)?大会', r'\1全日本学生キックボクシング選手権大会', n)
    n = re.sub(r'選手権(?= ?&)', '選手権大会', n)
    n = re.sub(r'/チャンピオン(?:決定)?戦$', '・%d年度チャンピオン決定戦' % y, n)
    n = re.sub(r'チャンピオン戦予選準決勝$', '%d年度UKFチャンピオントーナメント準決勝' % y, n)
    n = re.sub(r'チャンピオン戦予選$', '%d年度UKFチャンピオントーナメント予選' % y, n)
    n = re.sub(r'^チャンピオントーナメント準々決勝$', '第11回大学交流戦・%d年度UKFチャンピオントーナメント準々決勝' % y, n)
    n = re.sub(r'^チャンピオントーナメント準決勝$', '第12回大学交流戦・%d年度UKFチャンピオントーナメント準決勝' % y, n)
    n = re.sub(r' ?(?:&|及び) ?(?:UKF)?(?:チャンピオン)?トーナメント', '・UKFチャンピオントーナメント', n)
    n = re.sub(r'^\d{4}年度交流戦$', '%d年度全日本学生キックボクシング連盟交流戦' % y, n)
    return re.sub(r'\s+', ' ', n).strip()


def collect(pages):
    got = {}
    for p in sorted(pages, key=lambda p: p['id']):
        r = parse(p)
        if not r or r[0]['date'] in SKIP:
            continue
        ev, rows = r
        k = ev['sb_id']
        if k in got:   # 同じ日の2つのページ
            ev0, rows0 = got[k]
            names = {frozenset((x['fighter1'], x['fighter2'])) for x in rows0}
            for x in rows:
                if frozenset((x['fighter1'], x['fighter2'])) not in names:
                    x['match_no'] = str(int(x['match_no']) + 100)
                    rows0.append(x)
            ev0['name'] += '・' + ev['name']
            continue
        got[k] = (ev, rows)
    for ev, rows in got.values():
        for r in rows:
            r['sb_id'] = ev['sb_id']
    return list(got.values())


def efight(have, saved=()):
    """公式のページにまだ結果が無い選手権大会（11月）は、eFight の「【学生キック】…」の結果の記事から取る。公式に結果が出たら、そちらで書き直される"""
    try:
        ps = json.load(open(saved[0], encoding='utf-8')) if saved else json.loads(S.get(EF))
    except Exception as e:
        print('eFight', e)
        return []
    out = []
    for p in ps:
        if '学生キック' not in p['title']['rendered'] or '/result-' not in p['link']:
            continue
        r = parse({'id': 0, 'date': p['date'], 'title': {'rendered': ''}, 'content': {'rendered': p['content']['rendered']}})
        if not r or r[0]['date'] in have | SKIP or r[0]['date'] < '2026':
            continue
        ev, rows = r
        m = re.search(r'『([^』]*選手権大会)', nk(S.H.unescape(p['content']['rendered'])))
        if not m:
            continue
        ev.update(name=re.sub(r'第 ?(\d+) ?回', r'第\1回', m[1]), url=p['link'])
        for x in rows:
            x['sb_id'] = ev['sb_id']
        out.append((ev, rows))
    return out


def main():
    if len(sys.argv) > 1:
        pages = json.load(open(sys.argv[1], encoding='utf-8'))
    else:
        pages = []
        for n in range(1, 9):
            try:
                b = json.loads(S.get(URL % n))
            except Exception as e:
                if n == 1:
                    raise
                print(n, e)
                break
            pages += b
            if len(b) < 100:
                break
    got = collect(pages)
    got += efight({e['date'] for e, _ in got} | {r['date'] for r in S.read(os.path.join(OUT, 'events.tsv'))}, sys.argv[2:3])
    M.save(OUT, got)


if __name__ == '__main__':
    main()
