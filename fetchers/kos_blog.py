"""KING OF STRIKERS（福岡、2010年〜）の主催者・永椎太陽の公式ブログ（ameblo.jp/taiyo-msj）の「試合結果」の記事を読む（作業A 125回目。手で一度だけ）。

プロの大会 → data/mh_kos/（団体 king_of_strikers）、アマチュア（KOS Jr・ROAD TO KOS・GENERATIONS）→ data/mh_kos_ama/（団体 king_of_strikers_ama）。
ブログは2022年4月で更新が止まっている（そのあとの大会は BOUTREVIEW の記事が毎週自動で入る）ので、自動の取り込みは作らない。
記事の一覧は https://ameblo.jp/taiyo-msj/entrylist-N.html（1〜150、2,108件）の中の JSON（entry_id・entry_title）。

書き方は年によって違う：「A(所属)VS B(所属)○」「○A(所属) VS B(所属)」「A(所属) VS B(所属) 判定3-0 勝者 A」「A(所属)」「B(所属)」「3R判定 勝者 A」。
勝者は、○×の印・「勝者 名前」・「名前が王座防衛」・「0-3」（左の点-右の点。この人の書き方は左右の順）で決める。どれも無い試合は入れない（推測しない）。
エキシビション・「判定なし」・中止・棄権は入れない。

使い方: python3 fetchers/kos_blog.py <記事の本文（番号.txt）のフォルダ> [--write]
"""
import csv
import difflib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK, NT, FD, BU = '福岡・スカラエスパシオ', '福岡・西鉄ホール', '福岡・福岡歯科大学', '福岡・BARKUP'
# 記事の番号 → (日付, 大会名, 会場, 'pro'・'ama')。日付は記事・予告の記事・ほかの記事の「次回は…」で確かめたもの
E = {
    '10858504606': ('2011-04-10', 'KING OF STRIKERS ROUND4', '', 'pro'), '10858608104': ('2011-04-10', 'KING OF STRIKERS ROUND4 アマチュア', '', 'ama'), '10858570609': ('2011-04-10', 'KING OF STRIKERS ROUND4 アマチュア', '', 'ama'),
    '10951318374': ('2011-07-10', 'KING OF STRIKERS ROUND5', SK, 'pro'), '10951231815': ('2011-07-10', 'KING OF STRIKERS ROUND5 アマチュア', SK, 'ama'), '10951233546': ('2011-07-10', 'KING OF STRIKERS ROUND5 アマチュア', SK, 'ama'),
    '10951244977': ('2011-07-10', 'KING OF STRIKERS ROUND5 アマチュア', SK, 'ama'),
    '11045717166': ('2011-10-10', 'KING OF STRIKERS ROUND6', '', 'pro'), '11045744984': ('2011-10-10', 'KING OF STRIKERS ROUND6 アマチュア', '', 'ama'), '11047649334': ('2011-10-10', 'KING OF STRIKERS ROUND6 アマチュア', '', 'ama'),
    '11151419163': ('2012-01-29', 'KING OF STRIKERS ROUND7', SK, 'pro'), '11152310673': ('2012-01-29', 'KING OF STRIKERS ROUND7 アマチュア', SK, 'ama'), '11152430069': ('2012-01-29', 'KING OF STRIKERS ROUND7 アマチュア', SK, 'ama'),
    '11252568128': ('2012-05-13', 'KING OF STRIKERS ROUND8', SK, 'pro'), '11257974766': ('2012-05-13', 'KING OF STRIKERS ROUND8 アマチュア', SK, 'ama'),
    '11335139089': ('2012-08-19', 'KING OF STRIKERS ROUND9', '', 'pro'), '11337855135': ('2012-08-19', 'KING OF STRIKERS ROUND9 アマチュア', '', 'ama'), '11337888819': ('2012-08-19', 'KING OF STRIKERS ROUND9 アマチュア', '', 'ama'),
    '11413777081': ('2012-11-25', 'KING OF STRIKERS ROUND10', SK, 'pro'), '11416578817': ('2012-11-25', 'KING OF STRIKERS ROUND10 アマチュア', SK, 'ama'),
    '11495199403': ('2013-03-17', 'KING OF STRIKERS ROUND11', '', 'pro'), '11497792373': ('2013-03-17', 'KING OF STRIKERS ROUND11 アマチュア', '', 'ama'), '11497816627': ('2013-03-17', 'KING OF STRIKERS ROUND11 アマチュア', '', 'ama'),
    '11579124400': ('2013-07-21', 'KING OF STRIKERS ROUND12', '', 'pro'), '11583565926': ('2013-07-21', 'KING OF STRIKERS ROUND12 アマチュア', '', 'ama'), '11583571928': ('2013-07-21', 'KING OF STRIKERS ROUND12 アマチュア', '', 'ama'),
    '11956721071': ('2014-11-23', 'KING OF STRIKERS ROUND17', NT, 'pro'),
    '12042027282': ('2015-06-21', 'KOS GENERATIONS 2st（アマチュア）', '', 'ama'),
    '12067951035': ('2015-08-30', 'KING OF STRIKERS ROUND18 ～真夏の狂宴～', NT, 'pro'),
    '12144778882': ('2016-03-20', 'KING OF STRIKERS ROUND20 KOS GENERATIONS（アマチュア）', '', 'ama'),
    '12231188875': ('2016-12-18', 'KING OF STRIKERS ROUND23', FD, 'pro'),
    '12322256496': ('2017-10-22', 'KING OF STRIKERS ROUND26', '', 'pro'),
    '12492071150': ('2019-07-07', 'KING OF STRIKERS ROUND31', BU, 'pro'),
    '12666804682': ('2021-03-28', 'KOS アマチュア大会', '', 'ama'),
    '12681339535': ('2021-06-13', 'KING OF STRIKERS ROUND35 アマチュア', NT, 'ama'),
    '12707866394': ('2021-10-31', 'KING OF STRIKERS ROUND36・37 アマチュア', '', 'ama'),
}
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
O, X, D = '○〇◯', '×✕', '△'
MK = O + X + D
NUM = r'[一二三四五六七八九十百\d]+'
# 名前の前に付いている見出しの言葉
HEAD = re.compile(rf'^(?:\*\S*\s*|第\s*{NUM}\s*試(?:合|(?!合))|(?:第\s*)?{NUM}\s*試合勝者|トーナメント勝者|決定戦勝者|勝者\b|王者(?=\s|\S)|挑戦者|KOS(?![A-Za-z])|Jr(?![a-z])|[-‐ー－]?\d+(?:\.\d+)?\s*(?:kg|キロ)(?:以下)?(?:級|契約)?(?:以下)?|\([AB]クラス\)|[AB]\s?クラス|[AB](?=\s)|一般|女子|S?(?:ミニフライ|フライ|バンタム|フェザー|ライト|ウェルター|ミドル|ライトヘビー|ライトヘヴィー|ライトへヴィー|ヘビー|ヘヴィー|へヴィー|アトム|ピン|スーパー\S{{1,5}})級(?:クラス)?|契約|級|以下|'
                  rf'ワンマッチ|王者決定戦|王座決定|挑戦者決定戦?|挑戦権獲得試合|タイトルマッチ|トーナメント|準々決勝|準決勝|決勝戦?|第\d試合|\(勝者タイトルマッチ\)|\d分\s*\dR?|EX\dR|\(?マスト(?:システム|判定)?\)?|\dR\s*T?KO(?![A-Za-z])|\dR|T?KO(?![A-Za-z])|判定\s*ドロー|判定|ドロー|棄権|[・/]|級トーナメント)\s*', re.I)


def clean_name(s):
    s = s.strip()
    k = ''
    for _ in range(12):
        s0 = s
        m = re.match(rf'^([{MK}])\s*', s)
        if m:
            k, s = m[1], s[m.end():]
        s = HEAD.sub('', s, count=1) if HEAD.match(s) and len(HEAD.sub('', s, count=1)) else s
        if s == s0:
            break
    m = re.search(rf'\s*([{MK}])$', s)
    if m:
        k, s = m[1], s[:m.start()]
    s = re.sub(r'^(?:\(|第?\d+\s+(?=\S)|\d(?=[一-龥]))', '', s)
    s = re.sub(r'\s*(?:KOS|同級)\S*\d位$', '', s)
    s = re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-んァ-ヶ々])', '', s)
    return s.strip(' ・*'), k


def gym(g):
    for p in re.split(r'/', g):
        p = p.strip()
        if p and not re.search(r'\d位|王者|タイトル|KOS|J-NETWORK|J-G|WPMF|MA(?:日本|ミドル)|RKA|^日本$|^泰国$|^フリー$|挑戦者|NKB', p):
            return p
    return ''


def side(s, left):
    """VS の片側 →（名前, 所属, 印, 残り）"""
    s = s.strip()
    if left:
        m = re.match(rf'^(.*?)\s*\(([^()]*)\)\s*(?:王者|KOS\S*|元\S*|同級\S*)?\s*([{MK}]?)\s*$', s)
        if m:
            n, k = clean_name(m[1])
            return n, gym(m[2]), k or m[3], ''
        n, k = clean_name(s)
        return n, '', k, ''
    m = re.match(rf'^([{MK}]?\s*(?:(?:第\s*)?{NUM}\s*試合勝者\s*\(?|トーナメント勝者|決定戦勝者|\d(?=[^\d\s]))?\s*[^()]*?)\s*\(([^()]*)\)\s*(.*)$', s)
    if m:
        n, k = clean_name(m[1])
        rest = m[3]
        r = re.match(rf'^\s*([{MK}])', rest) or re.search(rf'(?:^|\d-\d|KO)\s*([{O}])', rest)
        return n, gym(m[2]), k or (r[1] if r else ''), rest
    m = re.match(rf'^(.*?)\s*([{MK}])?\s*(\d-\d.*|KO.*|\*.*|判定.*|ドロー.*)?$', s)
    n, k = clean_name(m[1])
    return n, '', k or m[2] or '', m[3] or ''


def who(w, n1, n2):
    """「勝者 服部」の名前が、2人のどちらか（'1'・'2'・''）"""
    z = lambda s: re.sub(r'[\s・☆★]', '', s).upper()
    w = z(re.sub(r'(?:初防衛|初戴冠|\(.*|\*.*|が.*|、.*|判定.*|\d+-\d.*)$', '', w))
    if not w:
        return ''

    def sc(n):
        n = z(n)
        if n == w or n.startswith(w) or w.startswith(n) and len(n) >= 2 or (len(w) >= 2 and w in n):
            return 1.0
        return max(difflib.SequenceMatcher(None, w, n).ratio(), difflib.SequenceMatcher(None, w, n[:len(w)]).ratio())
    a, b = sc(n1), sc(n2)
    return '1' if a >= .5 and a - b >= .25 else '2' if b >= .5 and b - a >= .25 else ''


def result(txt, n1, n2, k1, k2):
    """結果の文（決まり手の行・同じ行の後ろ）→（winner, method, round, time）"""
    t = re.sub(r'(?<=\d)\s*[‐–—ー−]\s*(?=\d)', '-', txt).replace('KOS', 'K0S')
    t = re.sub(r'ドロ\s*[ー-]?', 'ドロー', t).replace('KINGOF TERAPON69', 'テラポン')
    w = ''
    if k1 in O and k1 or k2 in X and k2:
        w = '1'
    elif k2 in O and k2 or k1 in X and k1:
        w = '2'
    elif k1 in D and k1 or k2 in D and k2:
        w = 'draw'
    if not w:
        m = re.search(r'勝者[:\s]*([^\s*(][^*\n(]{0,20})', t)
        if m:
            c = m[1].split()
            w = who(' '.join(c[:2]), n1, n2) or who(c[0], n1, n2)
            if not w:
                return None
    if not w:
        m = re.search(r'\*?\s*([^\s*、]{1,12}?)が(?:\S{0,14}(?:王座|王者|防衛|ベルト))', t)
        if m:
            w = who(m[1], n1, n2)
    if not w and 'ドロー' in t and not re.search(r'延長|EX', t):
        w = 'draw'
    s = re.search(r'(?<![\d.:])([0-3])-([0-3])(?![\d.:])', t)
    if not w and s:
        a, b = int(s[1]), int(s[2])
        w = '1' if a >= 2 and a > b else '2' if b >= 2 and b > a else 'draw'
    if not w or w == 'draw' and s and abs(int(s[1]) - int(s[2])) >= 2:   # 「0-3ドロー」は決められない
        return None
    rd = tm = ''
    m = re.search(r'(\d)\s*R\s*(?:(\d)分(\d\d)秒)?\s*(T?KO)', t)
    if m:
        rd, me = m[1], m[4]
        tm = f'{m[2]}:{m[3]}' if m[2] else ''
    elif re.search(r'T?KO', t):
        me = re.search(r'T?KO', t)[0]
        if re.search(r'ドロー.{0,6}EX\s*KO|延長\s*KO', t):
            me = 'KO'
    elif w == 'draw':
        me = f'判定{max(s[1], s[2])}-{min(s[1], s[2])}' if s else '引き分け'
    else:
        ex = re.search(r'(?:延長|EX)\s*(?:判定)?\s*(?:([0-3])-([0-3]))?', t)
        if ex and re.search(r'ドロー|延長判定|EX 判定|延長\s*\d', t):
            me = '延長判定' + (f'{max(ex[1], ex[2])}-{min(ex[1], ex[2])}' if ex[1] else '')
        else:
            me = ('負傷判定' if '負傷' in t else '判定') + (f'{max(s[1], s[2])}-{min(s[1], s[2])}' if s and max(int(s[1]), int(s[2])) >= 2 else '')
        if me == '判定' and not re.search('判定|トーナメント', t):
            me = ''
    if re.search(r'ドクタ-?ー?ストップ|Drストップ|によるカット|カット\)', t) and me == 'TKO':
        me = 'TKO（ドクターストップ）' if re.search('ドクタ|Dr', t) else 'TKO'
    return w, me, rd, tm


def parse(txt, cls):
    txt = txt.replace('田中隆(WSR九州)', '田中隆太(WSR九州)').replace('優斗Weed GYM)', '優斗(Weed GYM)')   # 同じ行の後ろの「勝者 田中隆太」に合わせる
    L = [re.sub(r'(?<=[ァ-ヶ])-(?=[ァ-ヶ級])', 'ー', x.strip()) for x in txt.split('\n') if x.strip()]
    L = [re.sub(r'(?<![A-Za-z])V\s?S\.?(?![A-Za-z])|(?<=\))\s*[Vv][Ss]\s*', ' VS ', x) for x in L]
    isH = lambda x: bool(re.search(rf'第\s*{NUM}\s*試|メインイベント|セミファイナル|オ.?プニング|級タイトルマッチ|^[-]?\d+kg級|試合 ', x, re.I))
    P2 = re.compile(r'^(?!.*(?:\dR|KO(?!S)|判定|勝者))([^()]{1,30})\(([^()]+)\)\s*(?:KOS\S*|元\S*|同級\S*)?\s*[○〇◯×△]?$')
    out, head, i = [], '', 0
    while i < len(L):
        x = L[i]
        a = b = None
        j = i + 1
        tail = ''
        if ' VS ' in x and x.count(' VS ') == 1 and len(x) < 190 and '。' not in x and not re.search(r'福岡\s*VS|VS\s*沖縄|VS\s*(?:KOS|MA)\b|KOS\s*VS|九州\s*VS', x):
            p, q = x.split(' VS ')
            a, b = side(p, True), side(q, False)
            tail = b[3]
            nn = re.sub(r'\s', '', a[0])
            at = max([q for q in range(len(p)) if nn and re.sub(r'\s', '', p[q:]).startswith(nn)] or [0])
            hd = re.sub(rf'(?:王者|[{MK}]|\S*勝者\s*\(?)\s*$', '', p[:at]).strip()
            if hd:
                wt = re.match(r'^[-]?\d+(?:\.\d+)?\s*kg', hd, re.I)
                head = (re.sub(r'\s*[-]?\d+(?:\.\d+)?\s*kg\S*$', '', head, flags=re.I) if wt else head) if head and not isH(hd) else ''
                head = (head + ' ' + hd).strip()
        elif cls == 'pro' and P2.match(x) and not re.search(r'\dR|級|試合|勝者|判定|分', x.split('(')[0]):
            y = L[i + 1] if i + 1 < len(L) else ''
            if y.strip() == 'VS' and i + 2 < len(L):
                y, j = L[i + 2], i + 2
            if P2.match(y):
                a, b = side(x, True), side(y, True)
                j += 1
            else:
                i += 1
                continue
        if not a:
            if isH(x) or re.search(r'\d分\s*\dR|クラス$|kg契約|級$', x, re.I):
                head = (head + ' ' + x) if head and i and L[i - 1] in head and not re.match(rf'^第\s*{NUM}', x) else x
            i += 1
            continue
        # 決まり手：同じ行の後ろと、次の選手・見出しの前まで（長い感想の文は読まない）
        rest = [tail]
        while j < len(L) and not (' VS ' in L[j] or isH(L[j]) or P2.match(L[j]) and cls == 'pro'):
            if len(L[j]) < 110 and ('。' not in L[j] or re.search(r'^.{0,6}(?:判定|T?KO(?!S)).{0,14}勝者', L[j])):
                rest.append(L[j])
            elif len(rest) > 1:
                break
            j += 1
        pre = re.search(r'(判定\s*ドロー|判定|\dR\s*T?KO(?!S)|T?KO(?!S)|\d-\d)\s*[○〇◯]?\s*$', head) or re.search(r'(\dR\s*T?KO|◯\s*T?KO|◯?判定)', x.split(' VS ')[0] if ' VS ' in x else '')
        rt = ' '.join(rest)
        if pre and not re.search(r'判定|KO(?!S)', rt):
            rt = pre[1] + ' ' + rt
        i = j
        n1, g1, k1 = a[:3]
        n2, g2, k2 = b[:3]
        if not n1 or not n2 or re.search(r'勝者|調整中', n1 + n2) or re.search(r'エキシ', head + rt) or re.search(r'中止|棄権|判定なし|ドクターストップにより', rt + x):
            head = ''
            continue
        r = result(rt, n1, n2, k1, k2)
        if not r:
            print('勝者が分からない', n1, n2, '|', rt[:60])
            head = ''
            continue
        ti = re.sub(rf'^.*?(第\s*{NUM}\s*試合?)\s*', '', head).strip(' *') if re.search(rf'第\s*{NUM}', head) else head
        ti = re.sub(r'(?<=R) (?:第?\d)$', '', ti.strip())
        ti = re.sub(r'^試合(?=K)|\s*[◯○]\s*(?:T?KO)?$', '', ti)
        ti = re.sub(rf'(?:判定|\dR\s*T?KO|[{MK}]|ドロー|棄権)\s*$', '', ti.strip()).strip()
        out.append({'label': (re.search(rf'第\s*{NUM}\s*試合?', head) or [''])[0], 'title': ti, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': r[0], 'method': r[1], 'round': r[2], 'time': r[3], 'video': ''})
        if ' VS ' in x:
            head = '' if cls == 'pro' else head if not re.search(rf'第\s*{NUM}', head) else ''
        else:
            head = ''
    return out


def main():
    src = sys.argv[1]
    evs, bts = {'pro': {}, 'ama': {}}, {'pro': {}, 'ama': {}}
    for k, (d, n, v, c) in E.items():
        with open(os.path.join(src, k + '.txt'), encoding='utf-8') as fp:
            bs = parse(fp.read(), c)
        sid = d.replace('-', '')
        u = f'https://ameblo.jp/taiyo-msj/entry-{k}.html'
        evs[c].setdefault(sid, {'sb_id': sid, 'date': d, 'name': n, 'venue': v, 'url': u})
        for b in bs:
            b['rule'] = 'キック' if c == 'pro' else 'アマチュア（立ち技）'
            b['title'] = re.sub(r'\s+', ' ', b['title'])
        bts[c].setdefault(sid, []).extend(bs)
        print('##', k, d, n, len(bs))
        if '--write' not in sys.argv:
            for b in bs:
                print('   ', b['label'], '|', b['title'], '|', b['fighter1'], f"<{b['gym1']}>", b['winner'], b['fighter2'], f"<{b['gym2']}>", '|', b['method'], b['round'], b['time'])
    if '--write' in sys.argv:
        for c, f in (('pro', 'mh_kos'), ('ama', 'mh_kos_ama')):
            folder = os.path.join(ROOT, 'data', f)
            os.makedirs(folder, exist_ok=True)
            for fn, cols, rows in (('events.tsv', EV, list(evs[c].values())), ('bouts.tsv', BT, [dict(b, sb_id=s, match_no=str(i)) for s, l in bts[c].items() for i, b in enumerate(l, 1)])):
                with open(os.path.join(folder, fn), 'w', encoding='utf-8', newline='') as fp:
                    w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n')
                    w.writeheader()
                    w.writerows(rows)
            print(f, '大会', len(evs[c]), '試合', sum(map(len, bts[c].values())))


if __name__ == '__main__':
    main()
