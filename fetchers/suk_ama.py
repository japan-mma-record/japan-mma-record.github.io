"""スック・ワンキントーンのアマチュア大会（SUK WAN KINGTHONG Samak Len、アマチュアムエタイ）の公式サイトの試合結果を自動で取り込む（作業E 16回目）。

読む所：https://suk-wankingthong.com/ の WordPress の JSON（題名に「アマチュア」のある記事）。【試合結果】の記事から試合、【対戦表】・申し込みの記事から会場と階級。
書く所：data/mh_suk_ama/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。
行の形：「1 松本大地ﾀﾞｲﾁ 市原ジム VS 島村和宏 ﾉｰﾅｸｼﾝ東京 3-0赤」（左が赤コーナー）。結果は「3-0赤」「青2RKO」「赤　１R　TKO」「ﾄﾞﾛｰ」「青　不戦勝」など。
  名前の後ろの半角のカタカナは読み（「大地ﾀﾞｲﾁ」）なので外す。ただし名字だけが漢字の人（「川本ｴｽﾃﾙ」）は名前なので残す（KANA と kana()）。
  2023年7月・9月・12月と2024年2月の記事は、名前・ジム・VS の間に空白が無い。ジムの名前の表（data/mh_suk_ama/gyms.tsv：書き方のかぎ, そろえた名前）で、後ろから一番長く合うところで切る。
  第1部・第2部で番号が1に戻るので、2つ目からは200ずつ足す。
新しいジムが出ると、空白で切れる行はそのまま入り、gyms.tsv に無いジムは「新しいジム」と出る（足さなくても動く）。

使い方: python3 fetchers/suk_ama.py [保存した JSON のファイル…]
"""
import collections
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mondomuyou as M
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_suk_ama')
URL = 'https://suk-wankingthong.com/wp-json/wp/v2/posts?per_page=50&page=%d&search=%%E3%%82%%A2%%E3%%83%%9E%%E3%%83%%81%%E3%%83%%A5%%E3%%82%%A2&_fields=id,date,link,title,content'
HW = 'ｦ-ﾟ･'
VEN = [('大森ゴールドジム', '東京・ゴールドジムサウス東京アネックス'), ('GENスポーツパレス', '東京・GENスポーツパレス'), ('新宿FACE', '東京・新宿FACE'), ('新宿フェイス', '東京・新宿FACE')]
# 漢字の部分が2文字でも、後ろのカタカナが読みの人（名字1文字＋名前1文字）・3文字以上でも名前の人
YOMI2 = {'希龍キリュウ', '志祈シキ', '橘海カイ', '海カイ'}
ALIAS = {'ハーパラン空': '空ハーパラン', '見目ラズワン・ケンモク': '見目ラズワン', '立川勇来ユウク': '立川勇来', 'ジャックジョンソン': 'ジャック・ジョンソン', 'タングハルジョシュア': 'タングハル・ジョシュア', 'タングハルジョシア': 'タングハル・ジョシュア',
         'ムミンジョノフアミルジョン': 'ムミンジョノフ・アミルジョン', 'ムミンジョノフ・アルミジョン': 'ムミンジョノフ・アミルジョン', 'ダン・トウン・ウイ': 'ダン・トゥン・ウイ', 'マ・ティ・ティ': 'マ・テイテイ', 'チャナティップノーナクシン': 'チャナティップ・ノーナクシン',
         'ユウキオーチャロンチャイ': 'ユウキ・オーチャロンチャイ', 'アキト・チャロンチャイ': 'アキト・オーチャロンチャイ', 'ウメオカ・レナン': '梅岡レナン', 'ニコラスCatalon': 'ニコラス・カタロン', 'トモコエンジェル': 'トモコ・エンジェル', '波田キング': '波多キング', '林ノーナクシン': '林・ノーナクシン',
         'マロウ': 'マロウ・フレデリック',
         # 同じジムで漢字が1字だけ違うもの（多く書かれている方・読みと合う方にそろえた）
         '森山恒凪': '森山惺凪', '須藤凉太朗': '須藤涼太朗', '須藤誇太朗': '須藤誇太郎', '寺西祐紀': '寺西裕紀', '田中瑛琉': '田中瑛流', '沢邉夏輝': '澤邉夏輝', '澤邊夏輝': '澤邉夏輝', '鈴木成流': '鈴木成琉', '染谷菜友': '深谷菜友', '山崎慧悟': '山崎慧梧', '石塚寛大': '石塚寛汰', '足達丈流': '足達丈琉', '永田里依沙': '永田里依紗', '新井宇':
         '新井宙', '大賀虎男': '大牙虎男', '大雅虎男': '大牙虎男', '大雅虎美': '大牙虎美', '吉田我耳': '吉田我聞', '日野浩成': '日野浩聖', '大阪琉月': '大坂琉月', '中島望': '中嶋望', 'プァンピー': 'プァンピーララ', '小野普作': '小野晋作', '奥村祐介': '奥村裕介', 'シード武内太陽': '武内太陽', '宮本優貴': '宮本裕貴', '今俊太郎': '今俊太朗',
         '糸永壮次朗': '糸永壮次郎', '東條柚我': '東条柚我', 'ムギ': 'ムギ・エルデネ', '小倉吉絋': '小倉吉紘', '内藤憲弘': '内藤憲宏', 'Oropesaギャブ': 'ギャブ', '川久保颯太': '川久保颯汰', '浜田陽向': '浜野陽向', '藤元大介': '藤本大介', '亀井弘斗': '亀井優斗', '藤田晃樹': '藤田知樹', '佐川大泰': '佐川大秦', '山下士殻': '山下士毅',
         '山下榮斗': '山下栄斗', '板倉健基': '板倉健男', '宮城磺': '宮城碩', '中群羚王': '中郡羚王', '飯塚璃空': '飯塚璃久', '勝又蓮翔': '勝俣蓮翔', '發知楓': '発知楓', '黒沢遙馬': '黒澤遙馬', '渡辺力槇': '渡辺力槙', '水田勝真': '水田勝眞', '古川在冴都': '古川壮冴都', '川口峯弘': '川口峰弘', '渡邉太喜': '渡邊太喜', '降屋翔': '降谷翔',
         '小川潦': '小川遼', '山田次晶': '山田次昌', '渡邊怜央': '渡辺怜央', '青柳光潤': '青柳光樹', '草野大雅': '草野太雅', '相沢空音': '相澤空音', '山河流人': '山河琉人', '松元琥翔': '松本琥翔'}   # 同じ人の書き方違い（同じジム）
KEEP = set()


def nk(s):
    return unicodedata.normalize('NFKC', s)


def key(s):
    return re.sub(r"[\s・･.,､、`'’‘´＿\-ー－@~〜]", '', nk(s)).upper()


def gymtable():
    p = os.path.join(OUT, 'gyms.tsv')
    return {r['key']: r['name'] for r in S.read(p)}


def half(s):
    """全角の英数字・記号だけを半角にする（半角のカタカナはそのまま残す。読みを見分けるため）"""
    s = re.sub(r'[！-～]', lambda m: chr(ord(m[0]) - 0xfee0), s.replace('　', ' ').replace('\xa0', ' ').replace('●', ''))
    s = re.sub(r'(?<=\d)\s*[ｰー－−―‐–—]\s*(?=\d)', '-', s)
    return re.sub(r'\s+', ' ', s).strip()


KG = r'\d{2}(?:\.\d+)?\s*(?:kg)+(?:以下|以上|級|契約)?'
CLS = r'(?:少年[A-C]|ジュニア|[SABC]|L)'
RES = re.compile(r'(?P<cls>(?:\s*(?:%s\s*)?(?:女子|L)?%s(?:ﾀｲﾄﾙﾏｯﾁ|タイトルマッチ|(?:ﾄｰﾅﾒﾝﾄ)?(?:\d回戦|準?決勝戦?)|ﾄｰﾅﾒﾝﾄ)?|\s+%s(?:\s*\d{2}(?:\.\d)?)?)?)\s*(?P<res>'
                 r'(?:延長R?\s*)?[0-3]-[0-3]\s*[赤青]|[赤青]\s*(?:延長R?)?\s*[0-3]-[0-3]|[赤青]?\s*\d\s*R?[ .]*[RT]?\.?[Kk][Oo]\s*[赤青]?|[赤青]\s*T?K[Oo]|(?:[赤青]\s*)?不戦勝(?:\s*[赤青])?|ﾄﾞﾛｰ|ドロー|引き?分け?|無効試合|中止|ノーコンテスト|ﾉｰｺﾝﾃｽﾄ|[赤青]\s*(?:失格|反則|棄権)[^ ]*|(?:延長R?\s*)?[赤青](?![一-龥]))'
                 r'(?P<ext>\s*(?:優勝|決勝進出|準決勝\S{0,8}|延長\S{0,8}|\S{0,8}負傷\S{0,8}(?:\s*無効試合|\s*中止)?|\S{0,8}失格\S{0,8}|\S{0,8}棄権\S{0,8}|不戦勝|\S{0,8}[ﾁチ][ｬャ][ﾝン]\S{0,8}|\S{0,8}王者\S{0,8}|\S{0,8}決勝\S{0,8}|無効試合|\d{2}(?:\.\d)?kg\S{0,8}))*\s*$' % (CLS, KG, CLS))


def result(t):
    """結果の文字：(勝者, 決まり手, R) か None（試合が行われなかった）"""
    y = nk(t)
    if re.search('不戦勝|中止', y):
        return None
    w = '1' if '赤' in y else '2' if '青' in y else ''
    if re.search('無効|ノーコンテスト', y):
        return 'nc', 'ノーコンテスト', ''
    if re.search('ドロー|引き?分', y):
        return 'draw', '引き分け', ''
    r = re.search(r'(\d)\s*R', y, re.I) or re.search(r'(\d)\s*T?KO', y, re.I)
    if re.search('KO', y, re.I):
        return w, 'TKO' if 'TKO' in y.upper() else 'KO', r[1] if r else ''
    q = re.search(r'([0-3])-([0-3])', y)
    m = '失格' if '失格' in y else '棄権' if '棄権' in y else ''
    if q:
        a, b = sorted((int(q[1]), int(q[2])), reverse=True)
        m = ('延長' if '延長' in y else '') + '判定%d-%d' % (a, b)
    return w, m, ''


def full_time(ttl, method):
    """ワンマッチの判定・引き分けの R・時間。申し込みの記事のクラス表（2021年5月〜2026年11月の大会で同じ）：B 1分30秒2R、A・S 2分2R。「トーナメント、タイトルマッチは延長有り」なので、それとクラスの無い試合・L は入れない（作業B 19回目）"""
    m = re.fullmatch(r'(?:女子)?(?:少年)?([SAB])\s*(?:\d{2}(?:\.\d+)?\s*kg(?:以下|以上|級|契約)?)?|\d{2}(?:\.\d+)?\s*kg(?:以下|以上|級|契約)?\s*(?:女子)?(?:少年)?([SAB])', ttl.strip())
    if not m or not re.match('判定|引き分け', method):
        return '', ''
    return '2', '1:30' if (m[1] or m[2]) == 'B' else '2:00'


def kana(n):
    """名前の後ろの半角カタカナの読みを外し、名前として整える"""
    n = re.sub(r'^[A-P](?=[一-龥])', '', n.strip(' ･'))
    m = re.match(r'^(.*?[^%s\s])\s*([%s][%s\s]*)$' % (HW, HW, HW), n)
    if m:
        b = re.sub(r'\s', '', m[1])
        han = bool(re.fullmatch(r'[一-龥㐀-䶿豈-﫿々ヶ]+', b))
        if nk(n) in KEEP or re.search('[a-zA-Z]$', b) and b not in ('MARU',):
            pass
        elif len(b) >= 3 or ' ' in m[1].strip() or not han or nk(n).replace(' ', '') in YOMI2:
            n = m[1]
    n = nk(n).strip()
    n = ALIAS.get(re.sub(r'(?<=[^A-Za-z]) | (?=[^A-Za-z])', '', S.name(n)), n)
    if re.fullmatch(r'[A-Za-z .\-]+', n):
        return n
    return S.name(re.sub(r'\s+', ' ', n))


# ジムのところに書かれた階級・トーナメントの段
TAG = re.compile(r'\s*((?:(?:女子|L)?\d{2}(?:\.\d)?kg\s*)?(?:女子)?(?:ﾄｰﾅﾒﾝﾄ\s*)?(?:\d回戦|準?決勝戦?)|(?:(?:女子|L)?\d{2}(?:\.\d)?kg)?(?:女子)?ﾄｰﾅﾒﾝﾄ\s*(?:\d{2})?[A-Q]?|\d{2}kg[A-Q]|前大会優勝|少年[A-C]|ﾊﾞｯﾃｨﾝｸﾞにより負傷|(?<=\s)L)\s*$')
new = collections.Counter()


def side(s, G):
    """「名前 ジム（階級など）」を (名前, ジム, 題) にする"""
    s = s.strip()
    ttl = ''
    while True:
        m = TAG.search(s)
        if not m:
            break
        ttl = nk(m[1]) + ' ' + ttl
        s = s[:m.start()].strip()
    best = None
    for i in range(1, len(s)):   # 後ろから一番長く合うジム
        if s[i] == ' ' or s[i - 1] in '･' or key(s[i:]) == '' or len(re.sub(r'\s', '', s[:i])) < 2:
            continue
        if key(s[i:]) in G and (s[i - 1] == ' ' or ' ' not in s[i:] or re.search(r'[A-Za-z]', s[i:])):
            best = i
            break
    if best is not None:
        return kana(s[:best]), G[key(s[best:])], ttl.strip()
    t = s.split(' ')
    if len(t) == 1:
        return kana(s), '', ttl.strip()
    i = 1
    if len(t) > 2 and (re.fullmatch('[%s]+' % HW, t[1]) or len(re.sub('[%s]' % HW, '', t[0])) < 3 and not re.search('[%s]' % HW, t[0])):
        i = 2
    g = nk(' '.join(t[i:]))
    new[g] += 1
    return kana(' '.join(t[:i])), g, ttl.strip()


def text(p):
    return [half(x) for x in S.lines(re.sub(r'(?i)<br\s*/?>', '\n', p['content']['rendered']))]


def parse(p, G):
    t = nk(S.H.unescape(p['title']['rendered']))
    m = re.search(r'(?:(20\d\d)年)?(\d+)月(\d+)日', t)
    if not m:
        return None
    d = '%s-%02d-%02d' % (m[1] or p['date'][:4], int(m[2]), int(m[3]))
    rows, part, last = [], 0, 0
    for x in text(p):
        m = re.match(r'^(\d{1,3})\s*(?=\D)(.+)$', x)
        if not m or len(x) > 130:
            continue
        no, y = int(m[1]), m[2].strip()
        r = RES.search(y)
        if not r or re.match('^(?:kg|月|年|歳|名|R)', y):
            continue
        b = re.sub(r'第\d+試合勝者\s*', '', y[:r.start()])
        q = re.split(r'\s*(?:VS|vs|Vs)\s*', b)
        if len(q) == 3 and not q[2]:
            q = q[:2]
        if len(q) != 2:
            q = re.split(r'\s(?:ﾄｰﾅﾒﾝﾄ|決勝|トーナメント)\s', b)
            if len(q) != 2 and b.count(' ') == 3:   # VS の書き落とし（「名前 ジム 名前 ジム」）
                q = [' '.join(b.split(' ')[:2]), ' '.join(b.split(' ')[2:])]
            if len(q) != 2:
                print('読めない試合', d, x)
                continue
        if no < last and no <= 3:
            part += 1
        last = no
        w = result(r['res'] + ' ' + (r['ext'] or ''))
        if not w:
            continue
        n1, g1, t1 = side(q[0], G)
        n2, g2, t2 = side(q[1], G)
        if n1 == n2 or not n1 or not n2 or re.search('試合勝者|^中止$', n1 + ' ' + n2):
            print('読めない試合', d, x)
            continue
        ttl = ' '.join(dict.fromkeys(v for v in (re.sub(r'(?:kg)+', 'kg', nk(r['cls'] or '').strip()), t1, t2) if v))
        fr, ft = full_time(ttl, w[1])
        rows.append({'match_no': str(no + 200 * part), 'label': '', 'title': ttl, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w[0], 'method': w[1], 'round': w[2] or fr, 'time': ft, 'video': '',
                     'rule': 'アマチュア（立ち技）', 'sb_id': d.replace('-', '')})
    if not rows:
        return None
    gy = collections.defaultdict(set)   # トーナメントの2回戦からはジムの代わりに「35kgA」などとある。同じ大会のほかの試合のジムを入れる
    for r in rows:
        for k in '12':
            gy[r['fighter' + k]].add(r['gym' + k])
    for r in rows:
        for k in '12':
            g = gy[r['fighter' + k]] - {''}
            if not r['gym' + k] and len(g) == 1:
                r['gym' + k] = list(g)[0]
    return {'sb_id': d.replace('-', ''), 'date': d, 'name': 'スック・ワンキントーン アマチュア大会 %s' % d.replace('-', '.'), 'venue': '', 'url': p['link']}, rows


def rounds(x):
    """申し込みの記事の「Bクラス１分３０秒　２ラウンド」「B1分30秒×2R」→ ('B', '2', '1:30')（作業B 17回目）"""
    m = re.match(r'^([SAB])\s*(?:クラス)?\s*(\d)分\s*(?:(\d+)秒)?\s*[×x]?\s*(\d)\s*(?:ラウンド|R)', nk(x))
    return (m[1], m[4], '%s:%02d' % (m[2], int(m[3] or 0))) if m else None


def fill_rounds(rows, rule):
    """判定・引き分けの試合の R・時間を、その大会の申し込みの記事のクラスごとのルールから入れる。トーナメントとタイトルマッチは延長があるので入れない（同じ日に2試合した選手の試合も入れない）"""
    c = collections.Counter(r['fighter' + k] for r in rows for k in '12')
    for r in rows:
        m = re.match(r'^([SAB])(?:\s+\d{2}(?:\.\d+)?kg\S{0,2})?$', r['title'])
        if not m or m[1] not in rule or r['round'] or c[r['fighter1']] > 1 or c[r['fighter2']] > 1:
            continue
        if re.fullmatch(r'判定[23]-[01]', r['method']) or r['method'] == '引き分け' and r['winner'] == 'draw':
            r['round'], r['time'] = rule[m[1]]


def main():
    posts = []
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            posts += json.load(open(f, encoding='utf-8'))
    else:
        for n in (1, 2):
            posts += json.loads(S.get(URL % n))
    posts = list({p['id']: p for p in posts}.values())
    G = gymtable()
    ven, cls, rule = {}, {}, {}
    for p in posts:
        t = nk(S.H.unescape(p['title']['rendered']))
        m = re.search(r'(?:(20\d\d)年)?(\d+)月(\d+)日', re.sub(r'^【締切[^】]*】', '', t))
        if not m:
            continue
        d = '%s%02d%02d' % (m[1] or p['date'][:4], int(m[2]), int(m[3]))
        c = ' '.join(text(p))
        for a, b in VEN:
            if re.search(r'(?:会場\s*[「:]?\s*|\d+日\s*\([^)]*\)\s*[「]?\s*)' + a, c.replace('「', '')) or a in t:
                ven.setdefault(d, b)
                break
        if '申し込み' in t:
            rule.setdefault(d, {}).update({x[0]: x[1:] for x in map(rounds, re.split(r'(?=[SAB]\d分)', re.sub(r'[ \n]+', ' ', '\n'.join(text(p)))) + text(p)) if x})
        if '対戦表' in t and '結果' not in t:   # 階級は対戦表の方に書かれている大会が多い
            for x in text(p):
                m = re.match(r'^\d{1,3}\s*(.+?)\s*VS\s*(.+?)\s+((?:%s\s*)?(?:L?\d{2}(?:\.\d+)?kg\S*)?)(?:\s*\S*(?:回戦|決勝))?$' % CLS, x)
                if m and m[3]:
                    cls[d, frozenset((side(m[1], G)[0], side(m[2], G)[0]))] = nk(m[3]).strip()
    new.clear()
    got = []
    for p in posts:
        if '試合結果' not in p['title']['rendered'] or 'アマ' not in p['title']['rendered']:
            continue
        r = parse(p, G)
        if r:
            ev, rows = r
            ev['venue'] = ven.get(ev['sb_id'], '')
            for b in rows:
                b['title'] = b['title'] or cls.get((ev['sb_id'], frozenset((b['fighter1'], b['fighter2']))), '')
            fill_rounds(rows, rule.get(ev['sb_id'], {}))
            got.append(r)
    if new:
        print('新しいジム（gyms.tsv に無い）:', dict(new))
    M.save(OUT, got)


if __name__ == '__main__':
    main()
