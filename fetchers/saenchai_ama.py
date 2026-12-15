"""MuayThaiOpen のアマチュア大会（センチャイムエタイジム主催）の公式サイトの対戦結果を自動で取り込む（作業E 16回目）。

読む所：http://www.saenchai-gym.com/amataikai2019.html（1ページに新しい大会から順に全部載っている。第44・45回と第51回から。ページの名前は2019だが更新は続いている）
書く所：data/mh_saenchai_ama/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。前に読んだ大会は、ページから消えても残す。
行の形：「第１試合　高山光翔（TSKJapan）　VS　斉藤心海（HIDEGYM）」の下の行に「〇　×」（左の印が左の選手）。間に「TKO」「KO」。「ドロー」は引き分け。
  階級とクラスは前の行の見出し（「少年部」「Bクラス」「３０Kg」）。見出しが試合の番号の後ろにある大会もある。
  印の無い試合（対戦カードだけ・結果の書き忘れ）と「勝敗なし」は入れない。第51回（2025年12月6日）は対戦カードだけなので入らない。

使い方: python3 fetchers/saenchai_ama.py [保存したページのファイル]
"""
import collections
import html
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_saenchai_ama')
URL = 'http://www.saenchai-gym.com/amataikai2019.html'
VEN = [('GENスポーツパレス', '東京・GENスポーツパレス'), ('墨田区', '東京・墨田区総合体育館'), ('新宿FACE', '東京・新宿FACE')]
VENUE = {'2026-12-05': '東京・墨田区総合体育館'}   # ページに会場が書かれていない大会（公式のトップページの日程にある）
ALIAS = {'中村芹蘭': '中村芹籣', '岡村智憲': '岡村知憲', '井野瀬遙輝': '井野瀬遥輝', '櫻井颯斗': '櫻井颯人'}   # 同じジムで漢字が1字違うもの
GYM = [(r'^P\.?K ?ムエタイジム$', 'P.Kムエタイジム'), (r'^TSKJAPAN$', 'TSK JAPAN'), (r'^HIDEGYM$', 'HIDE GYM'), (r'^CYCLONEGYM$', 'CYCLONE GYM'), (r'^BURNINGGYM$', 'BURNING GYM'), (r'^BANGBANGGYM$', 'BANGBANG GYM'), (r'^TRYHARDGYM$', 'TRY HARD GYM'),
       (r'^K-1 ?GYM ?WOLF$', 'K-1 GYM WOLF'), (r'^FLYSKYGYM$', 'FLYSKY GYM'), (r'^AKTGYM$', 'AKT GYM'), (r'^エムトーン$', 'エムトーンジム'), (r'^ラジャサクレック$', 'ラジャサクレックムエタイジム'), (r'^シリラックジャパン$', 'シリラックジャパンムエタイジム'),
       (r'^マイウエイジム$', 'マイウェイジム'), (r'^センチャイムタイジム', 'センチャイムエタイジム'), (r'^KNOCK ?OUT ?クロスポイント大泉$', 'KNOCK OUTクロスポイント大泉'), (r'^RIKIX百合丘$', 'RIKIX百合ヶ丘')]
HEAD = re.compile(r'^(.*?)第?\s*(\d[\d ]*)\s*試合\s*(.*)$')
MARK = re.compile(r'[〇○◯×]')
WT = re.compile(r'\d{2}(?:\.\d)?\s*kg(?:級|契約)?|(?:S[・/ ]?)?(?:ミニマム|フライ|バンタム|フェザー|ライトヘビー|ライト|ウ[エェ]ルター|ミドル|ヘビー|クルーザー)級?', re.I)


def text(page):
    t = re.sub(r'(?s)<(script|style)\b.*?</\1>|<!--.*?-->', '', page)
    t = re.sub(r'\s+', ' ', t)
    t = html.unescape(re.sub(r'<[^>]*>', '', re.sub(r'(?i)<br\s*/?>|</(?:p|div|tr|h\d)>|<p\b[^>]*>', '\n', t)))
    return [x for x in (re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', x).replace('〇', '○').replace('◯', '○')).strip(' >') for x in t.split('\n')) if x]


def fighter(s):
    """「田中 敦(センチャイムエタイジム中野)」→ (名前, ジム)。閉じるかっこが無いこともある"""
    m = re.match(r'^(.*?)\(+(.*)$', s.strip()) or re.match(r'^(\S+?)(HIDEGYM)\)$', s.strip())
    if not m:
        return None
    n = re.sub(r'[」」\]]', '', m[1]).strip()
    g = re.sub(r'\s*\)+\s*$', '', m[2]).strip()
    n = n if re.fullmatch(r"[A-Za-z .\-']+", n) else re.sub(r'\s+', '', n)
    for p, r in GYM:
        if re.search(p, re.sub(r'(?<=[A-Z]) (?=[A-Z])', '', g).upper() if p[1].isascii() and not p.startswith('^(?') else g):
            g = re.sub(p, r, re.sub(r'(?<=[A-Z]) (?=[A-Z])', '', g).upper() if p[1].isascii() and not p.startswith('^(?') else g)
            break
    return ALIAS.get(n, n), g


def bout(buf):
    """1試合分の行：((名前, ジム), (名前, ジム), 勝者, 決まり手, 見出し) か None"""
    t = ' '.join(buf)
    ms = MARK.findall(t)
    draw = 'ドロー' in t
    ko = re.search(r'\bT?KO\b(?! ?クロス)', re.sub(r'KNOCK ?OUT', '', t))
    if not draw and sorted(ms) != ['×', '○']:
        return None
    t = re.sub(r'ドロー.*$', '', MARK.sub(' ', t))
    if ko:
        t = re.sub(r'(?<![A-Za-z])T?KO(?![A-Za-z])', ' ', t)
    p = re.split(r'(?<![A-Za-z])VS(?![A-Za-z])|VS(?=[^A-Za-z])', t, maxsplit=1)
    if len(p) != 2:
        return None
    a, b = fighter(p[0]), fighter(p[1])
    if not a or not b or not a[0] or not b[0] or '探し中' in b[0]:
        return None
    w = 'draw' if draw else '1' if ms[0] == '○' else '2'
    return a, b, w, '引き分け' if draw else ko[0] if ko else ''


def parse(ls):
    """ページの行を読み、[(大会, 試合の一覧)] を返す"""
    ix = [i for i, x in enumerate(ls) if re.match(r'^MuayThaiOpen ?\d{2}(?!\d| ?kg)', x, re.I)]
    out = []
    for n, i in enumerate(ix):
        no = re.match(r'^MuayThaiOpen ?(\d+)', ls[i])[1]
        sec = ls[i:ix[n + 1] if n + 1 < len(ix) else len(ls)]
        hd = ' '.join(sec[:4])
        d = re.search(r'(20\d\d)年(\d+)月(\d+)日', hd)
        if not d:
            print('日付が読めない大会:', hd[:60])
            continue
        date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
        grp = cls = wt = ''
        ttl = False
        rows, cur = [], None

        def flush():
            if cur:
                r = bout(cur['buf'])
                if r:
                    (f1, g1), (f2, g2), w, m = r
                    t = ('タイトルマッチ ' + cur['wt'] if cur['ttl'] else ' '.join(x for x in (cur['grp'] + cur['cls'], cur['wt']) if x)).strip()
                    rows.append(dict(sb_id=date.replace('-', ''), match_no=cur['no'], label='', title=t, fighter1=f1, gym1=g1, fighter2=f2, gym2=g2, winner=w, method=m, round='', time='', video='', rule='アマチュア（立ち技）'))

        def heading(x):
            nonlocal grp, cls, wt, ttl
            if re.match(r'^(?:少|MVP賞|敢闘賞|技能賞|努力[賞翔]|本日|表彰)(?!年)', x):
                return
            g = re.search('少年|女子|一般', x)
            c = re.search(r'([ABC])\s*クラス', x)
            if g:
                grp = {'少年': '少年', '女子': '女子', '一般': '一般女子' if '女子' in x else '一般'}[g[0]]
                cls = ''
            if c:
                cls, ttl = c[1] + 'クラス', False
                if '女子' in x:
                    grp = '一般女子'
            if 'タイトルマッチ' in x:
                ttl, wt = True, ''
            k = WT.search(x)
            if k:
                wt = re.sub('(?i)kg', 'kg', k[0]).replace(' ', '').replace('S/', 'S・')
                if ttl:
                    o = re.search(r'LPNJ|ルン[ピヒ]゚?[ニ二].?ジャパン', x)
                    wt = ('ルンピニージャパン ' if o else 'MuayThaiOpen ') + wt

        done = False
        for x in sec[1:]:
            m = HEAD.match(x)
            if m and not re.search('VS', m[1]):
                flush()
                if m[1].strip():
                    heading(m[1])
                cur = dict(no=m[2].replace(' ', ''), buf=[], wt='', grp='', cls='', ttl=False)
                x, done = m[3].strip(), False
                k = re.match(r'^((?:LPNJ )?\S*?(?:kg|級)(?:契約)?) (?=\S.*\()', x, re.I)   # 「第28試合 LPNJ ウエルター級 谷津公一郎（…」
                if k:
                    heading(k[1])
                    x = x[k.end():]
                cur.update(wt=wt, grp=grp, cls=cls, ttl=ttl)
                if not x:
                    continue
            if cur is None or done or (not re.search(r'VS|[()]', x) and not MARK.search(x) and not re.fullmatch('ドロー|勝敗なし', x)):
                heading(x)
                if cur and not done and not cur['buf']:
                    cur.update(wt=wt, grp=grp, cls=cls, ttl=ttl)
                continue
            cur['buf'].append(x)
            t = ' '.join(cur['buf'])
            done = len(MARK.findall(t)) >= 2 or 'ドロー' in t or '勝敗なし' in t
        flush()
        v = VENUE.get(date) or next((b for a, b in VEN if a in re.sub(' ', '', hd)), '')
        out.append((dict(sb_id=date.replace('-', ''), date=date, name='MuayThaiOpen%s アマチュア大会' % no, venue=v, url=URL), rows))
    return out


def main():
    pg = open(sys.argv[1], encoding='utf-8', errors='replace').read() if len(sys.argv) > 1 else S.get(URL)
    old = collections.Counter(b['sb_id'] for b in S.read(os.path.join(OUT, 'bouts.tsv')))
    oldv = {e['sb_id']: e['venue'] for e in S.read(os.path.join(OUT, 'events.tsv'))}
    res = [(e, b) for e, b in parse(text(pg)) if len(b) >= 5 and len(b) >= old[e['sb_id']] * 0.8]   # 急に少なくなったときは前の試合を残す
    if not res:
        sys.exit('試合が1つも読めなかった（ページの形が変わった？）: ' + URL)
    for e, _ in res:
        e['venue'] = e['venue'] or oldv.get(e['sb_id'], '')
    new = {e['sb_id'] for e, _ in res}
    ep, bp = os.path.join(OUT, 'events.tsv'), os.path.join(OUT, 'bouts.tsv')
    E = [e for e in S.read(ep) if e['sb_id'] not in new] + [e for e, _ in res]
    B = [b for b in S.read(bp) if b['sb_id'] not in new] + [b for _, r in res for b in r]
    E.sort(key=lambda e: e['date'])
    B.sort(key=lambda b: (b['sb_id'], int(b['match_no'])))
    os.makedirs(OUT, exist_ok=True)
    for p, rs, h in ((ep, E, 'sb_id date name venue url'.split()), (bp, B, 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split())):
        with open(p, 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(str(r.get(k, '') or '') for k in h) + '\n' for r in rs))
    for e, r in res:
        print(e['date'], e['name'], e['venue'], len(r))


if __name__ == '__main__':
    main()
