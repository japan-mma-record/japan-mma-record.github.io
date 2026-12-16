"""TENKAICHI（沖縄・天下一ファイト）の公式ブログ（https://ameblo.jp/tenka-st/）の「試合結果」の記事から、全試合を読む（作業B 17回目。手で一度だけ動かす）。

ブログは 2006年12月（TENKAICHI 8）〜2019年3月（TENKAICHI 93）。総合・キック・ボクシング・アマチュアの全試合と所属が載っている。
記事の書き方は年ごとに違うが、どれも「見出し（第N試合・Fight N・【…】）→ 印つきの選手2人（1行に2人、または2行）→ 結果」の順。
  ・勝者は選手の前の印（○◎＝勝ち、×＝負け、△＝引き分け）だけで決める。印が「―」「■」の試合は、中止・エキシビション・ノーコンテストの文があるときだけ扱う。
  ・所属は（ ）の中。「読み／所属／肩書き」のように3つ並ぶことがあるので、読みと肩書き（級・王者・位・kg など）を外す。
  ・ルールは見出し：MMA・総合 → MMA、ボクシングルール → ボクシング、それ以外はキック。アマチュア・キッズの見出しの立ち技は「アマチュア（立ち技）」。

使い方: python3 fetchers/tenkaichi_blog.py <保存したページのフォルダ（probe と同じ形：index.txt と N.html）>
  data/mh_tenkaichi/events.tsv・bouts.tsv に書く（build.py の「mh_」の取り込み）。
"""
import collections
import csv
import datetime
import html
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_tenkaichi')
W, L, D, N = '○〇◯◎', '×✕☓✖', '△▲', '―－ー■—–‐-'
MARK = W + L + D + N
HEAD = re.compile(r'^[▼●■★☆◆◇～〜【『「-]*\s*(?:[#＃♯]\s*\d+|TENKAICHI\s*(?:Challenge|チャレンジ)|第\s*\d+\s*試合|(?:Amateur\s*|Opening\s*|Special\s*|Challenge\s*|Exhibition\s*)?Fight\s*\d|追加カード|Amateur\s*fight|エキ[シジ]ビ|Main Event|Double main|Semi|.{0,14}メインイベント|セミファイナル|オープニング|アマチュア)|^(?![※→判(])[^→※]{0,40}(?:【|第\s*\d+\s*試合|(?:Kick|MMA|Fight|Boxing)\s*\d+\b)', re.I)
TITLEW = re.compile(r'級|王者|位|㎏|kg|ランカー|代表|優勝|帯|チャンピオン|champion|戦|歳|準優|出身|ランキング|初代|元[^／]{2}', re.I)
COUNTRY = {'日本', 'タイ', '米国', 'アメリカ', '韓国', 'ブラジル', 'カナダ', 'オーストラリア', 'フィリピン', 'ロシア', '中国', '台湾', 'ニュージーランド', 'イギリス', 'フランス', '豪州', 'ペルー', 'モンゴル', 'USA', 'JAPAN', 'スペイン', 'アルゼンチン'}
# （ ）の中の読みのうち、上の決まりで外せないもの（手で確かめた）
READING = ('トリストン', 'CACAROT', 'CRAZY TERU', 'SYUN CHIBANA', 'KENTUCKY', 'Syuhei', 'Syun Chibana', 'Ko Jong Hyun', 'Christel Kusano', 'Maximum The Ryokun', 'Pupanrack', 'Super Onichan', 'Satopy', 'Mikael Eikichi', 'Takumi Uho.', 'Kongjak Por Pao-In',
           'MINO Tiger', 'Reck Eiwa Sports', 'LEE KYEONG JUN', 'Top Fighter', 'Dominic Zadora', 'Wilfried Martin', 'Koji of joytoy')
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
nk = lambda s: unicodedata.normalize('NFKC', s or '')


def lines(page):
    i = page.find('id="entryBody"')
    if i < 0:   # 公式サイト（tenkaichi-pro.co.jp）の記事（2023年の TENKAICHI 97 はブログに本文が無く、こちらにだけある）
        i = page.find('大会名')
        page = page[:i] + '>' + page[i:]
    i = page.find('>', i) + 1
    j = page.find('</article', i)
    t = page[i:j if j > 0 else None]
    t = re.sub(r'<(script|style).*?</\1>', '', t, flags=re.S)
    t = re.sub(r'<(br|/p|/div|/tr|/li|/h\d)[^>]*>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    ls = [x.strip(' 　\t') for x in t.split('\n')]
    out = []
    for x in ls:
        if not x:
            continue
        # 選手の行の（ ）が次の行にまたがるもの「○AK2 (WILD」「SEASAR 高崎／…)」をつなぐ
        p = nk(out[-1]) if out else ''
        if out and x[0] not in W + L + D and out[-1][0] in MARK and p.count('(') > p.count(')') and len(out[-1]) < 120:
            out[-1] += ' ' + x
        else:
            out.append(x)
    return out


def fighter(s):
    """「○CAVEMAN (ケイヴマン／Tenkaichi Dojo／王者)」→（印, 名前, [（ ）の中を／で分けたもの]）"""
    s = s.strip()
    if not s or s[0] not in MARK:
        return None
    m, s = s[0], s[1:].strip().lstrip('「『')
    s = re.sub(r'※.*$', '', s).strip()
    s = re.sub(r'[（）／]', lambda q: {'（': '(', '）': ')', '／': '/'}[q[0]], s)
    s = re.sub(r'\)\s*\(\s*|\)\s+(?=[^\s(])|(?<=[A-Za-z])\)(?=[A-Z])', '/', s)   # 「(Riki Naka)(赤雲会/…)」「(Masaki Miyazato) WILD SEASAR KOZA」
    s = re.sub(r'\(\s*\(', '(', s)
    q = re.match(r'^([^（(\[［]+)(?:[\[［][^\]］]*[\]］])?\s*(?:[（(](.*?)[)）]?)?\s*\]?$', s)
    if not q:
        return None
    nm = re.sub(r'\s+(?:VS|vs)\.?$', '', q[1].strip())
    parts = [p.strip() for p in re.split(r'[／/]|[)）]\s+(?=\S)', q[2] or '') if p.strip()]
    if not nm or len(nm) > 40 or re.search(r'試合|判定|KO|勝ち|負け|欠場|主催|会場', nm):
        return None
    if re.search(r'[Ａ-Ｚａ-ｚ０-９]', nm):
        nm = nk(nm)
    return m, nm, [re.sub(r'[()（）]|\s*勝者$', '', nk(p) if re.search(r'[Ａ-Ｚａ-ｚ０-９]', p) else p).strip() for p in parts]


def two(s):
    """1行に2人：「×HIROYA（ワイルドシーサー）VS　○Mr・神風（神風塾）」"""
    q = re.match(rf'^([{MARK}].+?[)）])\s*(?:VS|vs|ＶＳ|対)?\s*([{MARK}].+)$', s)
    if q:
        a, b = fighter(q[1]), fighter(q[2])
        if a and b:
            return a, b


def result(ls, draw=False):
    """結果の行 →（決まり手, R, 時間, 中止か）"""
    raw = nk(' '.join(ls))
    raw = re.sub(r'[’′`´‘]', "'", raw).replace('”', '"').replace('″', '"').replace("''", '"')
    t = raw.split('※')[0]
    if re.search(r'試合中止|中止と|不戦勝|不戦敗|キャンセル|試合無し|消滅', raw) and not re.search(r'判定\s*\d|KO|一本', t):
        return None
    rd = re.search(r'(\d)\s*(?:R|ラウンド|回)(?!\s*(?:制|戦))', t)
    r = rd[1] if rd else ''
    tm = ''
    for p in (r"(\d{1,2})\s*分\s*(\d{1,2})\s*秒", r"(\d{1,2})\s*:\s*(\d{2})(?!\d)", r"(\d{1,2})\s*'\s*(\d{1,2})\s*\"?"):
        q = re.search(p, t)
        if q and int(q[2]) < 60:
            tm = f'{int(q[1])}:{int(q[2]):02d}'
            break
    else:
        q = re.search(r"(?<![\d分:'])(\d{1,2})\s*秒", t)
        if q and int(q[1]) < 60:
            tm = f'0:{int(q[1]):02d}'
    det = lambda: next((x.strip() for x in re.findall(r'\(([^()]{2,30})\)', t) if re.search(r'[ァ-ヶ一-龥]', x) and not re.search(r'沿い|金一封|^アマチュア$|交差点|会場|スタジアム|ランク|王座|勝者|GROUP|タイトル', x) and not re.search(r'\d\s*[-:\']\s*\d|\d[-]\d|級|位|Punch', x)), '')
    if re.search(r'ノーコンテスト|No contest|無効', t, re.I):
        return 'ノーコンテスト', r, tm
    if re.search(r'反則', t) and not re.search(r'判定', t):
        return '反則', r, tm
    if re.search(r'(?<![KT])TO(?![A-Z])', t):   # 「TO」はタップアウト（凡例の「◎KOまたはTKO、TO勝ち」）
        q = re.search(r'秒\s*([ァ-ヶー一-龥]{3,20})|([ァ-ヶー一-龥]{2,14}(?:固め|絞め|チョーク|ホールド|十字))', t)
        d = det() or (q and (q[1] or q[2])) or ''
        return '一本' + (f'（{d}）' if d else ''), r, tm
    if re.search(r'TKO|T\.K\.O', t):
        d = det()
        return 'TKO' + (f'（{d}）' if d else ''), r, tm
    if re.search(r'レフ[ェリ]?[ェリ]?[リー]*ストップ', t) and not re.search(r'KO|K\.O', t):
        d = det()
        return 'TKO' + (f'（{d}）' if d else ''), r, tm
    if re.search(r'KO|K\.O', t):
        d = det()
        return 'KO' + (f'（{d}）' if d else ''), r, tm
    if re.search(r'一本|S勝|ギブアップ|タップ|サブミッション|Submission', t):
        d = det()
        return '一本' + (f'（{d}）' if d else ''), r, tm
    js = [(bool(re.search(r'延長[^判本]{0,6}(?:判定)?\s*$|延長.{0,4}$', t[max(0, m.start() - 10):m.start()])), int(m[1]), int(m[2])) for m in re.finditer(r'(?<!\d)([0-3])\s*[-−–―ー－]\s*([0-3])(?!\d)', re.sub(r'\([^)]*\)', lambda q: ' ' * len(q[0]), t))]
    if js:
        ex = [x for x in js if x[0]]
        if draw and not js[0][0]:   # 引き分けの試合は本戦の判定（勝ち上がりだけを決める延長は書かない）
            ex = []
        x = ex[-1] if ex else js[0]
        return ('延長判定' if ex else '判定') + f'{max(x[1:])}-{min(x[1:])}', '', ''
    if re.search(r'延長', t) and '判定' in t:
        return '延長判定', '', ''
    if '判定' in t:
        return '判定', '', ''
    d = det()
    if re.search(r'絞|締|固め|十字|チョーク|ホールド|アームロック|三角', d):   # 「1R 2'51"(スリーパーホールド)」
        return f'一本（{d}）', r, tm
    if not t.strip() and '反則' in raw:
        q = re.search(r'\((.*?)\)', raw)
        return '反則' + (f'（{q[1]}）' if q else ''), r, tm
    if re.search(r'ドロー|引き?分け|時間切れ|Draw', t, re.I):
        return '引き分け', '', ''
    return '', r, tm


def rule_of(h, sec):
    t = nk(h)
    if re.search(r'エキ[シジ]ビ|Exhibition|武勇伝', t, re.I):
        return 'エキシビション'
    if re.search(r'グラップリング|柔術|Grappling', t, re.I):
        return 'グラップリング'
    if re.search(r'MMA|総合|修斗', t) and not re.search(r'Kick|キック|K-1', t, re.I):
        return 'MMA'
    if re.search(r'Boxing Rule|ボクシングルール|ボクシング ルール|\(Boxing\)', t, re.I) and not re.search(r'Kick|キック', t, re.I):
        return 'ボクシング'
    if re.search(r'Amateur|アマチュア|キッズ|ジュニア|クラス\s*[A-CＡ-Ｃ]|[A-C]クラス', t + sec, re.I):
        return 'アマチュア（立ち技）'
    if re.search(r'Kick|キック|K-1|ムエタイ|Muay|ヒジ|肘', t, re.I):
        return 'キック'
    return '?5' if re.search(r'5分', t) else 'キック?'


def rule_ja(t):
    """「3分(min.)3R Extra(1R)」「3分3R (Extra 1R)」を「3分3R(延長1R)」の書き方に（build.py が判定の最終ラウンドと時間を読めるように）。"""
    t = re.sub(r'分\s*\(min\.?\)\s*', '分', t)
    return re.sub(r'\s*(?:[(（]\s*Extra\s*1R\s*[)）]|Extra\s*[(（]\s*1R\s*[)）]|Extra\s*1R(?![0-9A-Za-z]))', '(延長1R)', t)


def title_of(hs):
    hs = [h for h in hs if not re.match(r'^\s*(?:場所|会場|日時|主催|開場|大会名|認定|協賛|Sponsor|Place|Date|Open|～.{0,8}休憩|本戦$|[※→])|試合中止|都合により|判定\s*\d|^[^【]{2,20}\([^)]*(?:GYM|ジム|沖縄|王者)|^[-―－ー]|追悼', nk(h))]
    t = ' '.join(nk(h) for h in hs)
    t = re.sub(r'[（(][A-Za-z0-9 .,\'&/:%\-"’()]*[)）]', lambda q: q[0] if re.search(r'延長|Extra|MMA|Kick|K-1|Boxing', q[0]) else '', t)
    t = re.sub(r'(?:^|\s)[#♯]\s*\d+|(?:チャレンジファイト)?第\s*\d+\s*試合|(?:Amateur\s*)?(?:Kick|Fight|Event|MMA(?=\s*\d+\s*【))\s*\d+(?!\d*\s*(?:分|min))|20\d\d\.\d+\.\d+\s*TENKAICHI\s*\d*', ' ', t, flags=re.I)
    t = re.sub(r'20\d\d\s*年\s*\d+\s*月\s*\d+\s*日\s*(\(.\))?|\d+:\d\d\s*(開始|GONG)|TENKAICHI Challenge', ' ', t)
    t = re.sub(r'[▼★☆◆◇【】『』]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip(' -～')


def parse(page, url):
    ls = lines(page)
    full = nk(' '.join(ls[:14]))
    ti = re.search(r'<title[^>]*>(.*?)</title>', page, re.S)
    ti = nk(html.unescape(ti[1])).split('|')[0].strip() if ti else ''
    m = re.search(r'(20\d\d)\s*[.年]\s*(\d{1,2})\s*[.月]\s*(\d{1,2})', full) or re.search(r'(20\d\d)\s*[.年]\s*(\d{1,2})\s*[.月]\s*(\d{1,2})', ti)
    if not m:
        return None
    date = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3]))
    v = re.search(r'(?:場所|会場)\s*(?:\(Place\))?\s*:\s*([^\s].*?)(?=\s*(?:主催|日時|認定|開場|放映|協賛|TV|★|$))', nk('\n'.join(ls[:16])), re.M)
    nm = re.search(r'(?:大会名|イベント名)\s*(?:\(Title\))?\s*:\s*(.+)', nk('\n'.join(ls[:10])))
    name = nm[1].strip() if nm else re.sub(r'^.*?(TENKAICHI)', r'\1', re.sub(r'\s*(公式)?\s*試合結果.*$', '', ti))
    bouts, hs, cur, res, sec, fresh = [], [], [], [], '', True

    def flush():
        nonlocal cur, res, hs
        if len(cur) == 2:
            bouts.append((list(hs), cur, res, sec))
        cur, res = [], []

    for x in ls:
        t2 = two(x)
        f = None if t2 else fighter(x)
        # 「-」「ー」で始まるただの文（区切りの線など）を選手にしない
        if f and f[0] in N and not f[2]:
            f = None
        if t2:
            flush() if len(cur) == 2 else None
            cur = list(t2)
            res = []
            fresh = False
            flushed = True
            continue
        if f:
            if len(cur) == 2:   # 見出しの無いまま次の試合が始まった
                flush()
                hs = []
            if not cur and not fresh:
                hs = []
            cur.append(f)
            fresh = False
            continue
        if re.fullmatch(r'(?i)v\.?s\.?', nk(x).strip()):
            continue
        s = nk(x)
        if len(cur) == 2 and not HEAD.match(s) and not re.match(r'^[▼★☆【～〜]', s):
            res.append(x)
            continue
        if len(cur) == 2:
            flush()
            hs = []
            fresh = True
        if len(cur) == 1 and not HEAD.match(s) and not re.match(r'^[▼★【]', s):
            continue
        if len(cur) == 1:   # 相手の行が読めなかった
            cur = []
            hs = []
            fresh = True
        if not fresh:
            hs = []
            fresh = True
        if re.search(r'大会名|イベント名|日時|開場|場所|主催|計量', s):
            continue
        if re.search(r'アマチュア|Amateur|チャレンジ|Challenge', s, re.I) and re.match(r'^[★☆～〜■【<≪]|^TENKAICHI', s) and not re.search(r'\d分|級|契約|kg', s):
            sec = s
        if re.search(r'Super\s*Fight|スーパーファイト|本戦|プロ', s, re.I) and re.match(r'^[★☆～〜■【<≪]|^TENKAICHI', s) and not re.search(r'\d分|級|契約|kg', s):
            sec = s
        hs.append(x)
        if len(hs) > 5:
            hs = hs[-5:]
    flush()
    vn = re.split(r'/\s*Place', v[1].strip())[0] if v else ''
    vn = re.sub(r'\((?:Music Town|Koza)[^)]*\)|\(沖縄市上地1-1-1\)', '', vn).replace('TENKAICHI STADIUM', '天下一スタジアム').strip()
    vn = {'天下一スタジアム': '天下一スタジアム(沖縄県北谷町)', 'ミュージックタウン音市場': 'コザ・ミュージックタウン音市場'}.get(vn, vn)
    return {'date': date, 'name': name, 'venue': vn, 'url': url, 'bouts': bouts}


def main():
    src = sys.argv[1]
    evs = []
    for l in open(os.path.join(src, 'index.txt'), encoding='utf-8'):
        i, _, _, url = l.rstrip('\n').split(' ', 3)
        e = parse(open(os.path.join(src, f'{i}.html'), encoding='utf-8', errors='replace').read(), url)
        if e and 'HEAT' in e['name'] and 'TENKAICHI' not in e['name']:   # 廣虎が出た HEAT の大会の記事（HEAT はほかの出典から入っている）
            continue
        if e and e['bouts']:
            evs.append(e)
        else:
            print('読めない', url, e and e['date'])
    # 所属の言葉の表：（ ）の中が1つだけのもの
    voc = collections.Counter(nk(p).lower().replace(' ', '') for e in evs for _, c, _, _ in e['bouts'] for f in c for p in f[2] if not TITLEW.search(nk(p)))
    one = collections.Counter(nk(f[2][0]).lower().replace(' ', '') for e in evs for _, c, _, _ in e['bouts'] for f in c if len(f[2]) == 1 and not TITLEW.search(nk(f[2][0])))
    persons = collections.defaultdict(set)
    for e in evs:
        for _, c, _, _ in e['bouts']:
            for f in c:
                for p in f[2]:
                    persons[nk(p).lower().replace(' ', '')].add(nk(f[1]))

    KNOWN = set()
    with open(os.path.join(ROOT, 'data', 'gyms.tsv'), encoding='utf-8', newline='') as fp:
        KNOWN = {k for k, n in collections.Counter(nk(r['gym']).lower().replace(' ', '') for r in csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE)).items() if n >= 2}

    def gym(f):
        ps = [p for p in f[2] if nk(p) not in COUNTRY and not TITLEW.search(nk(p))]
        k = [nk(p).lower().replace(' ', '') for p in ps]
        if not ps:
            return ''
        strong = lambda q: len(persons[q]) >= 2 or q in KNOWN
        # 「読み」らしいもの：日本語の名前のあとのローマ字（「Masato Teruya」「KEISUKE」）、英字の名前のあとのカタカナ（「ジェイク」）
        SYL = r"(?:(?:[kgsztdnhbpmyrwjfcv]|sh|ch|ts|ky|gy|ny|hy|by|py|my|ry|tch|ss|kk|pp|tt)?[aeiou]{1,2}(?:n|h|m(?=[bp]))?)+"
        jp = re.search(r'[ぁ-ん一-龥ァ-ヶ]', f[1])
        yomi = lambda p: bool(jp and re.fullmatch(rf"(?:{SYL}[\s'-]*){{1,3}}", nk(p).lower()) or re.fullmatch(r'[ァ-ヶー・ =“”"]+', nk(p)) and not re.search(r'[一-龥]', f[1]))
        cand = [(p, q) for p, q in zip(ps, k) if not yomi(p)]
        g = next((p for p, q in cand if strong(q)), '') or (cand[0][0] if cand else '')
        if not g:
            g = next((p for p, q in zip(ps, k) if q in KNOWN and len(persons[q]) >= 2 or len(persons[q]) >= 4), '')
        if nk(g) in ('1103', '公民館', 'U.S.A', 'U.S.A.', 'タイ国', 'Brazil', 'WS') + READING:
            g = ''
        g = re.sub(r'(?<=[一-龥會会塾心])\s*(?:Toshin|Sekiunkai|Sekiun[- ]?kai|Yomeikan|Kamikaze.*|Jinpuu.*)$', '', g, flags=re.I).strip()
        g = re.sub(r'\s+', ' ', g)
        g = re.sub(r'^WS\s*(?=KOZA|NAHA|沖縄|群馬|コザ|那覇)', 'WILD SEASAR ', g)
        g = re.sub(r'^ワイルドシーサー (?=\S)', 'ワイルドシーサー', g)
        g = re.sub(r'^(WILD ?SEASAR|SHINE|天下一道場) ?(?=[ぁ-ん一-龥ァ-ヶ])', lambda q: {'WILDSEASAR': 'ワイルドシーサー', 'WILD SEASAR': 'ワイルドシーサー'}.get(q[1], q[1]), g)
        return {'赤雲會': '赤雲会', 'SHINEa': 'SHINE', 'アスキジム': 'ASUKI GYM', 'ASUKIGYM': 'ASUKI GYM', 'TENKAICHI Dojo': 'Tenkaichi Dojo', 'Tenkaichi stadium': 'Tenkaichi Stadium', '闘心Toshin': '闘心', '多和田道場 Tawata dojo': '多和田道場',
                '習志野ジム Narashino': '習志野ジム', '祥空館 Syoukukan': '祥空館', 'ちゃんぷるー ビート Chanpuru Beet': 'ちゃんぷるービート', 'BREVE FIGHT CLUB': 'BRAVE FIGHT CLUB', 'FREE.': 'フリー', 'FREE': 'フリー', 'Free': 'フリー', 'free': 'フリー'}.get(g, g)

    # data/mh_tenkaichi/names.tsv（date, name, to）：このサイトに前からある試合の書き方にそろえる名前（手で確かめた対応表。date が空の行はどの大会にも当てる）
    NM = {}
    fn = os.path.join(OUT, 'names.tsv')
    if os.path.exists(fn):
        with open(fn, encoding='utf-8', newline='') as fp:
            NM = {(r['date'], r['name']): r['to'] for r in csv.DictReader(fp, delimiter='\t')}
    nm = lambda d, n: NM.get((d, n)) or NM.get(('', n)) or n

    eo, bo = [], []
    for e in sorted(evs, key=lambda e: e['date']):
        sid = e['date'].replace('-', '') + ('a' if re.search('アマチュア', e['name']) else '')
        eo.append([sid, e['date'], e['name'], e['venue'], e['url']])
        n = 0
        for hs, c, res, sec in e['bouts']:
            a, b = c
            r = result(res, a[0] in D and b[0] in D)
            if r is None:
                continue
            if 'commentator' in (a[1], b[1]):
                continue
            h = ' '.join(hs)
            rule = rule_of(h, sec)
            if rule.startswith('キック') and e['date'] >= '2011-12' and re.search(r'Challenge|チャレンジ|アマチュア|Amateur', sec, re.I):
                rule = 'アマチュア（立ち技）'   # 「TENKAICHI Challenge」の部は、見出しが「Amateur Kick」「クラスB」のアマチュアの試合
            rule = {'キック?': 'キック', '?5': 'MMA'}.get(rule, rule)
            if a[0] in W and b[0] in L:
                w = '1'
            elif a[0] in L and b[0] in W:
                w = '2'
            elif a[0] in D and b[0] in D:
                w = 'draw'
            elif a[0] in N and b[0] in N:
                if 'ノーコンテスト' in r[0]:
                    w = 'nc'
                elif rule == 'エキシビション' or re.search(r'勝敗無し|勝敗なし', nk(' '.join(res))):
                    w, rule, r = '', 'エキシビション', ('エキシビション（勝敗なし）', '', '')
                else:
                    continue
            else:
                print('印が合わない', e['date'], a[:2], b[:2])
                continue
            if w == 'draw' and re.match(r'(延長)?判定', r[0]):
                r = (f'引き分け（{r[0]}）', '', '')
            elif w == 'draw' and not r[0]:
                r = ('引き分け', '', '')
            n += 1
            bo.append([sid, str(n), sec if len(sec) < 40 else '', rule_ja(title_of(hs)), nm(e['date'], a[1]), gym(a), nm(e['date'], b[1]), gym(b), w, r[0], r[1], r[2], '', rule])
    return eo, bo


if __name__ == '__main__':
    eo, bo = main()
    os.makedirs(OUT, exist_ok=True)
    for fn, hd, rows in (('events.tsv', ['sb_id', 'date', 'name', 'venue', 'url'], eo), ('bouts.tsv', F, bo)):
        with open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='') as fp:
            w = csv.writer(fp, delimiter='\t', lineterminator='\n')
            w.writerow(hd)
            w.writerows(rows)
    print(len(eo), '大会', len(bo), '試合', collections.Counter(b[13] for b in bo))
