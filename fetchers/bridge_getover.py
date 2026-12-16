"""名古屋のアマチュアキックボクシング大会「BRIDGE」（GET OVER 主催。2002年から）の公式ブログの試合結果を自動で取り込む（作業E 16回目）。

読む所：http://bridge.getover.jp/category/702882-N.html（「BRIDGE情報」の記事の一覧。1ページに本文ごと12記事ほど）
書く所：data/mh_bridge/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は記事の番号。2009年3月の10回目から。
行の形（年によって少しずつ違う）：
  2009〜2011年：「1st.　Bクラスフライ級　×岩下良太（west-o）　判定　榊原央也（名古屋JKF）○」
  2012年から  ：「1	st.	ジュニア　Bクラス　22.0kg契約」の次の行に「×中川　陣之介	9歳	K-style	1分30秒2R	上野　蓮真	12歳	西田☆キックボクシングジム○」
  ◎＝KO・TKO 勝ち（「1RTKO◎」のように R が付く）、○＝判定勝ち、△＝引き分け。片方の印しか無い試合はその印で決める。両方に○など食い違う試合と、不戦勝・エキシビションは入れない。
日付：対戦カードの記事の「2026.12.6(SUN)」と同じ大会のもの（結果の記事の前の12日以内で、いちばん近い日曜日など。自動では「20xx.x.x(SUN)」の形の日付だけを使う）。古い大会は年間予定・開催のお知らせの記事で確かめて DAY に書いた。
入れないもの：HOOST CUP などの「BRIDGE提供試合」（それぞれの大会に入れる）、20xx年の王者の一覧。

使い方: python3 fetchers/bridge_getover.py [保存したページのファイル…]
"""
import datetime
import glob
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oyazikick as O
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_bridge')
LIST = 'http://bridge.getover.jp/category/702882-%d.html'
TOKAI, CHUNICHI, GAISHI, PORT, GETOVER = '愛知・東海ボクシングジム', '愛知・中日ボクシングジム', '愛知・日本ガイシスポーツプラザ第3競技場', '愛知・名古屋港ポートハウス', '愛知・KICKBOXING GYM GETOVER'
# 記事の番号：(日付, 大会名, 会場)。記事に日付や大会名が書かれていないもの・書き方が違うもの
DAY = {'27792345': ('2009-03-22', '10th', TOKAI), '33024507': ('2009-10-18', '12th', TOKAI), '35491561': ('2010-02-21', '13th', TOKAI), '39312351': ('2010-06-27', '14th', CHUNICHI), '41639775': ('2010-11-07', '15th', CHUNICHI),
       '43732580': ('2011-03-06', '16th', CHUNICHI), '46206898': ('2011-06-19', '17th', CHUNICHI), '48977809': ('2011-10-16', '18th', CHUNICHI), '54301682': ('2012-03-04', '19th', CHUNICHI), '55867346': ('2012-05-13', '20th', ''), '57135006': ('2012-07-15', '21st', ''),
       '58492161': ('2012-09-23', '22nd', CHUNICHI), '60164599': ('2012-11-18', '23rd', CHUNICHI), '63842077': ('2013-03-17', '24th', CHUNICHI), '68449925': ('2013-05-26', '25th', CHUNICHI), '71473852': ('2013-07-28', '26th', CHUNICHI),
       '75897957': ('2013-09-15', '27th', CHUNICHI), '85714399': ('2014-01-19', '28th', GAISHI), '97016695': ('2014-05-18', '29th', GAISHI), '112676406': ('2015-01-25', '30th', GAISHI), '131898982': ('2015-05-17', '31st', GAISHI),
       '164307860': ('2015-09-20', 'BRIDGE road to SENDAI 2015', PORT), '174167913': ('2016-02-21', '32nd', GAISHI), '175496149': ('2016-05-29', '33rd', GAISHI), '177223392': ('2016-10-09', 'BRIDGE road to SENDAI 2016', PORT),
       '179151608': ('2017-03-19', '34th', GAISHI), '180019432': ('2017-06-11', '35th', GAISHI), '181378734': ('2017-10-22', '36th', GAISHI), '182466974': ('2018-02-18', '37th', GAISHI), '183424443': ('2018-06-03', '38th', GAISHI),
       '184639568': ('2018-10-07', 'BRIDGE road to SENDAI 2018', PORT), '185452724': ('2019-01-27', '39th', GAISHI), '185654973': ('2019-03-03', '40th', GAISHI), '186218347': ('2019-06-30', '41st', GAISHI),
       '186708384': ('2019-10-19', 'BRIDGE road to SENDAI 2019', PORT), '187087489': ('2020-01-26', '42nd', GAISHI), '188360778': ('2021-01-31', 'EX-1', GETOVER), '188760696': ('2021-06-13', 'EX-4', GETOVER),
       '189780577': ('2022-08-28', 'EX-16', GETOVER), '190527873': ('2023-08-27', 'EX-25', GETOVER), '190631957': ('2023-10-29', 'EX-27', GETOVER), '190791807': ('2024-02-25', 'EX-30', ''), '191161203': ('2024-12-01', 'EX-39', ''),
       '191403887': ('2025-06-29', 'EX-45', ''), '191434905': ('2025-07-27', 'EX-46', ''), '191489449': ('2025-08-31', 'EX-47', ''), '191606928': ('2026-01-25', 'EX-51', ''), '191697263': ('2026-04-26', 'EX-54', ''), '191735259': ('2026-06-28', 'EX-56', '')}
SKIP = {'63842478', '175381168', '49303372', '191735269'}   # 24回目の一部だけの記事・33回目の対戦カード・NAGOYA KICK の中のトーナメント・代表の一覧
GYM = {}
for _l in ('GET OVER=GETOVE=GET OVERT=OVER', 'KANALOA GYM=kANALOA GYM=KANALOA=カナロアジム=カナロアキックボクシングジム', 'LEGEND GYM=LEGEND=LEGEN=LEGEND 本戦', '西田☆キックボクシングジム=西田☆キックボクシング=西田キックボクシングジム=西田ジム=西田☆キックボクシ=西田☆キッbクボクシングジム', '真樹ジムAICHI=真樹ジムアイチ=真樹ジム愛知',
           'WATANABE GYM=WATANABE', 'K-style=KICK BOXING K style=KICK BOXING K styl=KICK BOXING K sty=KICK BOXING K-stile=KICK BOXING K styleb=K style fitness', 'OISHI GYM=OISHI GYMmaru', 'INSPIRE.S=インスパイアS=インスパイア・エス=INSPIRE.S 1R終了', 'KOUKEN GYM=KOUKENGYM〉=KOKEN GYM=KOUKEN',
           'BFA-SEED=B・F・A-SEED=B・F・AーSEED', 'ムエタイファイティングアカデミー=ムエタイファイティング゙アカデミー', 'センモラコットムエタイジムジャパン', 'ザ・ボディボックス=The Body Box=ボディボックス=ザ・ディボックス', 'ライジング己道会=ライジング弓道会=ライジング', 'CIKIジム=CIKジム', 'ZERO ONE GYM=ZERO ONE× GYM', 'ブレイヴ=ブレイブ=BRAVE=格闘技道場BRAVE=格闘技集団ブレイヴ=格闘集団ブレイヴ=格闘技集団ブレイブ=ブレイブっ',
           'B9 GYM Handa=B9GYM hannda', 'TAISHO GYM Handa=TAISYO GYM半田=TAISYO GYM handa', 'TAISHO GYM大垣=TAISYO GYM大垣', 'UNDERGUARD=UNDERGURAD=UNDERGURD', '志村道場中川', 'ウルブズスクワッド=ウルブズスクワット=ウルフルズスクワット', '大和ジム=大和曾', 'GSB多治見=GBS多治見', 'GRATINESS=GRTINESS', '風吹ジム=風吹ジム判定', '昇龍会=昇龍会判定',
           'キングムエ=キンムエ', '一宮ムエタイジム=一ノ宮ムエタイジム', 'チームグラディエーター=テーム・グラディエーター', 'WIN RAD GYM=WIN RAD=WIN RADなる', 'TEIKOKU GYM=帝国ジム', 'Forest＋=Forest+=フォレストプラス', 'ハイマウント=High-Mount', 'TEAM KAMIKAZE=TEAM KAMIKAZE 本戦', 'フリー=フリー 本戦', '練正館=錬正館', 'チームバルボーザジャパン半田', 'エンドレストップ',
           'レジェンド・ドラゴンGYM=レジェンド・ドラゴン=レジェンド ドラゴンジム', '名古屋ファイトクラブ=ナゴヤファイトクラブ', 'DRAGON GYM=ドラゴンジム', 'フリーダム・オズ=freedom@OZ', 'アーネストホーストジム', 'ユナイテッドワン=UNITED ONE', 'KU GYM='):
    _g = [x for x in _l.split('=') if x]
    for _x in _g:
        GYM[re.sub(r"[\s・･.\-‐'’]", '', unicodedata.normalize('NFKC', _x)).upper()] = _g[0]
MARK = '[○◎×△]'
KO = r'(?:\d\s*R\s*T?KO(?![A-Za-z])|(?<![A-Za-z])T?KO(?![A-Za-z]))'
HEAD = re.compile(r'^\s*(\d{1,2})\s*(?:st|nd|rd|th)\s*[.,、]?\s*(.*)$', re.I)
MID = re.compile(r'[\s　]*(判定(?:\s*\([^)]{0,8}\))?|(?:延長)?\s*ドロ[ー\-]|%s|\d\s*分(?:\s*\d+\s*秒)?\s*[×x]?\s*\d\s*R|反則|失格|棄権|不戦勝?|無効試合|ノーコンテスト)[\s　]*' % KO)


def half(s):
    """全角の英数字・記号だけ半角にし、印をそろえる（全角の空白は名前の切れ目なので残す）"""
    s = re.sub(r'[！-～]', lambda m: chr(ord(m[0]) - 0xfee0), s)
    for a, b in (('〇', '○'), ('◯', '○'), ('⭕', '○'), ('✕', '×'), ('✖', '×'), ('㎏', 'kg'), ('ｋｇ', 'kg'), ('\xa0', ' ')):
        s = s.replace(a, b)
    return s


def nk(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s)).strip()


def gym(g):
    g = re.sub(r'^\s*%s\s*|^0\s+|\s*延長.*$|\s+[12]$|判定$' % MARK, '', nk(g)).strip('() ')
    return GYM.get(re.sub(r"[\s・･.\-‐'’]", '', g).upper(), g)


NAME = {'パヤヨ・センモラコット': 'パヤヨー・センモラコット', 'パヤイヨー・センモラコット': 'パヤヨー・センモラコット', 'プラザジョンハーベイ': 'プラザ・ジョン・ハーベイ', '増田 𠮷彦': '増田𠮷彦'}
TAIL = re.compile(r'^([一-龥々ぁ-んァ-ヶー]{3,6}) ?(GET|LEGEND|WATANABE)$')   # 「加藤一虎 GET OVER」の空白の入れ方が違って、ジムの名前の頭が残ったもの


def person(n):
    n = re.sub(r'^(?:R|DRAGON GYM) (?=[一-龥])', '', nk(n))
    n = person0(n)
    m = TAIL.match(n)
    return NAME.get(m[1] if m else n, m[1] if m else n)


def person0(n):
    return O.person(re.sub(r'\s*\d+\.?$', '', re.sub('　+', ' ', n).strip(' \t()')) if not re.search(r'9%$', n) else n)


def side(s):
    """「中川　陣之介	9歳	K-style」「岩下良太(west-o)」「弘松　蓮 GET OVER」→ (名前, ジム)"""
    s = re.sub('[①-⑳]', '', s).strip(' \t　')
    s = re.sub(r'^(?:、?延長[\d\-R]*|、|1R|判定|本戦|\d分\d*秒?\s*\d?R)[\s　]+', '', s)
    if '歳' in s or '才' in s:
        m = re.match(r'^(.+?)[\s　]*\d{0,2}\s*[歳才][\s　]*(.*)$', s)
    else:
        m = re.match(r'^(.+?)[\s　]*[(](.*?)[)]?[\s　]*$', s) or re.match(r'^(.+?)[\s　]*\t[\s　]*\d{1,2}[\s　]*\t[\s　]*(.*)$', s) or re.match(r'^(.+?)　{3,}(.*)$', s)
    if m:
        t = TAIL.match(person0(m[1]))
        return person(m[1]), gym(t[2] if t else m[2])
    p = [x.strip(' 　') for x in re.split(r'\t+| +', s) if x.strip(' 　')]
    if not p:
        return '', ''
    if len(p) == 1 and p[0].count('　') > 1:
        q = [x for x in p[0].split('　') if x]
        return person(' '.join(q[:2])), gym(' '.join(q[2:]))
    return person(p[0]), gym(' '.join(p[1:]))


def parse(lines):
    """記事の行 → (試合の一覧, 読めなかった行)"""
    out, bad, no, ti = [], [], '', ''
    ls = []
    for x in lines:   # 1行に2試合以上が続けて書かれている記事（2010・2011年）を分ける
        ls += re.split(r'(?:\t|　{3,}| {3,})[\s　]*(?=\d{1,2}(?:st|nd|rd|th)\s*\.)', half(x))
    for ln in ls:
        m = HEAD.match(ln)
        r = ln
        if m:
            no, r, ti = m[1], m[2], ''
        r = re.sub(r'調整中[\s　]+(?=\S)', '', r)
        if not re.search(MARK, r) or not MID.search(r):
            t = r.strip(' \t　.')
            if m:
                ti = t
            elif ti and t and len(t) < 45 and re.search('王座|決定戦|トーナメント|タイトル', t) and 'チャンピオン' not in t and not MID.search(t):
                ti += ' ' + t
            continue
        k = re.search(r'(?:%s\s*)?%s' % (KO, MARK), r)
        pre = r[:k.start()]
        if pre.strip() and re.search(r'クラス|級|契約|戦|トーナメント', pre) and not MID.search(pre):
            ti, r = pre.strip(' \t　.'), r[k.start():]
        r = r.strip(' \t　')
        a = re.match(r'^(%s)?\s*(%s)\s*(%s)?' % (KO, MARK, KO), r)
        m1, k1 = (a[2], a[1] or a[3] or '') if a else ('', '')
        r = r[a.end():] if a else r
        b = re.search(r'(%s)?\s*(%s)\s*(%s)?[\s　b]*$' % (KO, MARK, KO), r) or re.search(r'()(%s)()(?=[\s　]*(?:\d+歳|\S))' % MARK, r)
        m2, k2 = (b[2], b[1] or b[3] or '') if b else ('', '')
        r = r[:b.start()] + '\t' + r[b.end():] if b else r
        mm = [x for x in MID.finditer(r) if x.start() > 0 and r[x.end():].strip()]
        if not mm:
            bad.append(ln)
            continue
        e = mm[0]
        for x in mm[1:]:   # 「1分30秒2R	判定」のように続けて書かれているもの
            if x.start() - e.end() <= 1:
                e = x
        md = re.sub(r'\s', '', ''.join(x[1] for x in mm if x.start() <= e.start()))
        (f1, g1), (f2, g2) = side(r[:mm[0].start()]), side(r[e.end():])
        w = ('draw' if 'ドロ' in md or m1 == m2 == '△' else '1' if m1 and m1 in '○◎' and m2 in ('×', '') else '2' if m2 and m2 in '○◎' and m1 in ('×', '') else '2' if m1 == '×' and not m2 else '1' if m2 == '×' and not m1 else '')
        if not w or '不戦' in md or not f1 or not f2 or re.search(r'試合|判定|[()○×◎△]|\dR', f1 + f2):
            bad.append(ln)
            continue
        ko = re.sub(r'\s', '', k1 or k2 or (md if 'KO' in md else ''))
        rd = re.search(r'(\d)R?T?KO', ko)
        me = '引き分け' if w == 'draw' else ('TKO' if 'TKO' in ko else 'KO') if ko or '◎' in (m1, m2) else next((x for x in ('判定', '反則', '失格', '棄権') if x in md), '')
        if out and no and int(no) <= int(out[-1]['match_no']):
            no = str(int(out[-1]['match_no']) + 1)
        t = re.sub(r'[\s○◎△×]+$|\s*b$', '', re.sub(r'(?<=[\dｇ])\s*(?=kg)', '', nk(ti))).strip(' ."')
        out.append(dict(match_no=no or str(len(out) + 1), label='', title=t, fighter1=f1, gym1=g1, fighter2=f2, gym2=g2, winner=w, method=me, round=rd[1] if rd and w != 'draw' else '', time='', video='', rule='アマチュア（立ち技）', _rule=rule_of(ln), _ext='延長' in ln))
        no = str(int(out[-1]['match_no']) + 1)
    return out, bad


RT = re.compile(r'(\d)\s*分(?:\s*(\d+)\s*秒)?\s*[×x]?\s*([1-5])\s*R(?![A-Za-z])')


def rule_of(ln):
    """1試合の行の「1分30秒2R」→ ('2', '1:30')。延長のある行・2つ以上ある行は使わない（作業B 17回目）"""
    x = set(RT.findall(nk(ln)))
    if len(x) != 1 or '延長' in ln:
        return None
    m, sec, r = x.pop()
    return r, '%s:%02d' % (m, int(sec or 0))


def card_rules(A):
    """対戦カードの記事の試合ごとのルール → {(記事の日付, 2人の名前の組): (R, 時間)}"""
    C = {}
    for d, t, ls in A.values():
        if '結果' in t:
            continue
        for ln in ls:
            ln = half(ln)
            q = RT.search(ln)
            ru = rule_of(ln)
            if not ru or not q or not ln[q.end():].strip():
                continue
            a, b = side(HEAD.sub(r'\2', ln[:q.start()])), side(ln[q.end():])
            if a[0] and b[0]:
                C[d, frozenset((a[0], b[0]))] = ru
    return C


def fill_rounds(ev, rows, C):
    """判定・引き分けの試合の R・時間を、結果の行か、その大会の対戦カード（大会の前40日以内の記事）の試合ごとのルールから入れる。タイトルマッチ・トーナメントは延長があるので入れない"""
    day = datetime.date.fromisoformat(ev['date'])
    K = {}
    for (d, k), ru in C.items():
        if 0 <= (day - datetime.date.fromisoformat(d)).days <= 40:
            K.setdefault(k, set()).add(ru)
    for b in rows:
        ru = {b['_rule']} if b.get('_rule') else K.get(frozenset((b['fighter1'], b['fighter2'])), set())
        if b['method'] in ('判定', '引き分け') and not b['round'] and len(ru) == 1 and not b.get('_ext') and not re.search('王座|決定戦|タイトル|トーナメント|リーグ|決勝|[一二三1-3]回戦', b['title']):
            b['round'], b['time'] = list(ru)[0]


def articles(pages):
    """一覧のページ → {記事の番号: (日付, 題名, 行)}"""
    A = {}
    for t in pages:
        d, cur = '', None
        for ln in t.split('\n'):
            m = re.fullmatch(r'\s*(20\d\d)年(\d+)月(\d+)日\s*', ln)
            if m:
                d, cur = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])), None
                continue
            m = re.match(r'^(.*?)\s*⟨http://bridge\.getover\.jp/article/(\d+)\.html⟩\s*$', ln)
            if m and d and not m[1].startswith(('|', '[')):
                cur = None if m[2] in A else A.setdefault(m[2], (d, m[1].strip(), []))[2]
                continue
            if ln.startswith('posted by'):
                cur = None
            if cur is not None:
                cur.append(ln)
    return A


def text(page):
    """ページの HTML を、リンクの住所を ⟨⟩ で残した行にする"""
    t = re.sub(r'(?s)<(script|style)\b.*?</\1>|<!--.*?-->', '', page)
    t = re.sub(r'(?is)<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', r'\2 ⟨\1⟩', t)
    t = re.sub(r'(?i)<br\s*/?>|</(?:p|div|tr|h\d|li|dt|dd)>', '\n', t)
    return '\n'.join(O.html.unescape(re.sub(r'<[^>]+>', '', x)).strip('\r') for x in t.split('\n'))


def build(A):
    cards = []   # 対戦カードの記事の「2026.12.6(SUN)」
    for d, t, ls in A.values():
        for x in ls[:14]:
            m = re.search(r'(20\d\d)\.(\d+)\.(\d+)\s*\((?:SUN|SAT|日|土|祝)', nk(x), re.I)
            if m:
                cards.append('%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])))
    res, C = [], card_rules(A)
    for i, (d, t, ls) in sorted(A.items(), key=lambda x: x[1][0]):
        if i in SKIP or '提供試合' in t:
            continue
        rows, bad = parse(ls)
        if len(rows) < 4:
            continue
        day, nm, ven = DAY.get(i, ('', '', ''))
        if not day:
            post = datetime.date.fromisoformat(d)
            c = sorted(x for x in set(cards) if 0 <= (post - datetime.date.fromisoformat(x)).days <= 12)
            day = c[-1] if c else ''
            m = re.search(r'EX\s*-?\s*(\d+)', nk(t + ' ' + ' '.join(ls)))
            nm = 'EX-' + m[1] if m else ''
            ven = GETOVER if '2021' <= day[:4] <= '2023' else ''   # 2021〜2023年は「会場はすべて GET OVER」とお知らせにある
        if not day or not nm:
            print('日付か大会名が分からない', i, d, t)
            continue
        ev = dict(sb_id=i, date=day, name=nm if nm.startswith('BRIDGE') else 'BRIDGE one match challenge ' + nm, venue=ven, url='http://bridge.getover.jp/article/%s.html' % i)
        fill_rounds(ev, rows, C)
        res.append((ev, [dict(b, sb_id=i) for b in rows], bad))
    return res


def main():
    O.OUT = OUT
    if len(sys.argv) > 1:
        pages = [open(f, encoding='utf-8', errors='replace').read() for a in sys.argv[1:] for f in sorted(glob.glob(a))]
    else:
        pages = []
        for n in (1, 2):
            r = O.S.urllib.request.urlopen(O.S.urllib.request.Request(LIST % n, headers={'User-Agent': S.UA}), timeout=60).read()
            pages.append(text(r.decode('utf-8', 'replace') if b'charset=UTF-8' in r[:3000] or b'utf-8' in r[:3000].lower() else r.decode('cp932', 'replace')))
            time.sleep(1)
    A = articles(pages)
    if len(A) < 5:
        sys.exit('記事が読めない（ページの形が変わった？）')
    E = {e['sb_id']: e for e in S.read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in S.read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    for ev, rows, bad in build(A):
        if len(rows) < len(B.get(ev['sb_id'], [])) * 0.8:
            continue
        old = {(b['fighter1'], b['fighter2']): b for b in B.get(ev['sb_id'], [])}
        for b in rows:   # 対戦カードの記事が一覧の後ろのページへ行っても、前に入れた R・時間を残す
            o = old.get((b['fighter1'], b['fighter2']))
            if o and o['time'] and not b['time'] and o['method'] == b['method']:
                b['round'], b['time'] = o['round'], o['time']
        E[ev['sb_id']], B[ev['sb_id']] = ev, rows
        print(ev['date'], ev['name'], ev['venue'], len(rows), *(['読めない行:'] + [x.strip()[:90] for x in bad] if bad else []))
    O.save(E, B)


if __name__ == '__main__':
    main()
