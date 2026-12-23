"""自動取り込みの共通部品（Python標準機能だけで動きます）。"""
import csv, os, re, time, html, urllib.request, urllib.parse
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
AUTO = os.path.join(DATA, 'auto')
EV_COLS = ['event_id', 'promotion', 'date', 'name', 'venue', 'sources']
B_COLS = ['event_id', 'match_no', 'fighter1_id', 'fighter1', 'fighter2_id', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'note']
G_COLS = ['event_id', 'match_no', 'name', 'gym', 'source']   # data/auto/gyms.tsv（data/gyms.tsv と同じ形。取り込み元のページに書かれた所属）
UA = 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)'


def decode_euc(raw):
    """EUC-JP を読む。「髙」「﨑」などの機種依存文字（Python の euc_jp では読めず、次の字とくっついて別の字になる）は cp932 の表で読む（作業F 2026-12-15）。"""
    out, i, n = [], 0, len(raw)
    while i < n:
        b = raw[i]
        if b < 0x80:
            j = i
            while j < n and raw[j] < 0x80:
                j += 1
            out.append(raw[i:j].decode('ascii')); i = j; continue
        k = 3 if b == 0x8f else 2
        c = raw[i:i + k]
        try:
            out.append(c.decode('euc_jp')); i += k; continue
        except UnicodeDecodeError:
            pass
        if len(c) == 2 and 0xa1 <= c[0] <= 0xfe and 0xa1 <= c[1] <= 0xfe:
            r, t = c[0] - 0xa0, c[1] - 0xa0
            sj = bytes([(r + 1) // 2 + (0x80 if r <= 62 else 0xc0), t + 0x9e if r % 2 == 0 else t + 0x3f if t <= 63 else t + 0x40])
            out.append(sj.decode('cp932', 'replace')); i += 2; continue
        out.append('\ufffd'); i += 1
    return ''.join(out)


def fetch(url, tries=3):
    """ページを取ってきて文字列で返す。文字コードはページの指定に従う。"""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                cs = r.headers.get_content_charset()
            if not cs:
                m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000], re.I)
                cs = m.group(1).decode() if m else 'utf-8'
            cs = {'shift_jis': 'cp932', 'sjis': 'cp932', 'x-sjis': 'cp932', 'euc-jp': 'euc_jp'}.get(cs.lower(), cs)
            time.sleep(2)  # 相手のサイトに負担をかけないよう、1ページごとに少し待つ
            return decode_euc(raw) if cs == 'euc_jp' else raw.decode(cs, errors='replace')
        except Exception as e:  # 一時的な失敗はやり直す
            last = e
            time.sleep(5 * (i + 1))
    raise last


BLOCK = {'p', 'div', 'br', 'li', 'tr', 'td', 'th', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'dt', 'dd', 'section', 'article', 'table', 'ul', 'ol', 'header', 'footer', 'span'}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript'):
            self.skip += 1
        elif tag in BLOCK and tag != 'span':
            self.out.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript'):
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCK and tag != 'span':
            self.out.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def text_lines(page_html):
    """HTMLを、画面に見えている文字の行のならびにする。"""
    p = _Text()
    p.feed(page_html)
    txt = ''.join(p.out).replace('　', ' ').replace('\xa0', ' ')
    return [re.sub(r'[ \t]+', ' ', l).strip() for l in txt.split('\n')]


def links(page_html, base):
    out = []
    for m in re.finditer(r'href\s*=\s*["\']([^"\']+)["\']', page_html, re.I):
        out.append(urllib.parse.urljoin(base, html.unescape(m.group(1))))
    return out


def read_tsv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def known_sources():
    """すでに収録済みの出典URL（同じ大会を二重に取り込まないため）。"""
    s = set()
    for f in (os.path.join(DATA, 'core', 'events.tsv'), os.path.join(AUTO, 'events.tsv')):
        for r in read_tsv(f):
            for u in (r.get('sources') or '').split():
                s.add(u.rstrip('/').replace('://www.', '://'))
    return s


def is_known(url, known):
    return url.rstrip('/').replace('://www.', '://') in known


_KIND = re.compile(r'無効|ノーコンテスト|ドロー|引き分け|判定|一本|タップ|TKO|KO|レフェリーストップ|ドクターストップ|No Contest|Draw|Decision|Submission', re.I)


def sub_head(m):
    """決まり手の欄が技の名前だけ（DEEP 公式の「リアネイキッドチョーク」「腕十字」）のとき、「一本（RNC）」「一本（腕ひしぎ十字固め）」にする。
    種類（一本・TKO・判定など）の言葉が無いと、ビルドで海外の記録サイトの決まり手（別の技の名前）に置きかわってしまう（作業5 2026-12-23）。
    技の名前と分からないもの（「反則勝ち」「洗濯バサミ」など）はそのまま"""
    m = (m or '').strip()
    if not m or _KIND.search(m):
        return m
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    import methods
    t = methods.tidy(m)
    return t if t.startswith('一本（') else m


def dec_fill(b):
    """判定の試合で R・時間が空のとき、その試合のルール（weight 欄の「DEEPフェザー級 5分2R」「RIZIN MMAルール：5分 3R」など）に
    試合時間が1つだけ書かれていて延長が無ければ、本戦の最終ラウンドとその終了時間を入れる（R が書かれていてラウンド数と違うときは入れない）。
    延長判定・負傷判定・テクニカル判定、「1R2分2R1分」のようにラウンドごとに時間が違うルールは入れない。"""
    import unicodedata
    meth = b.get('method') or ''
    if b.get('time') or not meth.startswith('判定') or any(w in meth for w in ('延長', '負傷', 'テクニカル')):
        return b
    rule = unicodedata.normalize('NFKC', b.get('weight') or '')
    # 「5分2R 延長1R」のルールで、公式に R が本戦の最終ラウンド（2）と書いてある判定は、本戦の終了時間を入れる（GRACHAN 87。作業5 2026-12-23）
    ex = re.fullmatch(r'(.*?(?:(\d+)分(?:(\d+)秒)?|(\d+)秒)\s*[×xX]?\s*(\d)\s*R)\s*延長\s*\d\s*R', rule.strip())
    if ex and b.get('round') and str(b['round']) == ex.group(5) and not re.search(r'延長|EX|[+＋]|インターバル|\dR\s*\d+分', ex.group(1)):
        mi, se, so = ex.group(2), ex.group(3), ex.group(4)
        sec = int(mi) * 60 + int(se or 0) if mi else int(so)
        b['time'] = f'{sec // 60}:{sec % 60:02d}'
        return b
    if re.search(r'延長(?!なし|無し)|EX|[+＋]|インターバル|\dR\s*\d+分', rule):
        return b
    ms = re.findall(r'(?:(\d+)分(?:(\d+)秒)?|(\d+)秒)\s*[×xX]?\s*(\d)\s*R', rule)
    if len(ms) != 1:
        return b
    mi, se, so, n = ms[0]
    sec = int(mi) * 60 + int(se or 0) if mi else int(so)
    if b.get('round') and str(b['round']) != n:
        return b
    b['round'], b['time'] = n, f'{sec // 60}:{sec % 60:02d}'
    return b


def append(event, bouts):
    """自動取り込みした大会を data/auto に書き足す。"""
    bouts = [dec_fill(dict(b)) for b in bouts]
    os.makedirs(AUTO, exist_ok=True)
    for name, cols, rows in (('events.tsv', EV_COLS, [event]), ('bouts.tsv', B_COLS, bouts)):
        path = os.path.join(AUTO, name)
        new = not os.path.exists(path)
        with open(path, 'a', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, fieldnames=cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            if new:
                w.writeheader()
            for r in rows:
                w.writerow({k: (r.get(k) or '') for k in cols})
    # 所属（試合の gym1・gym2）は data/auto/gyms.tsv に書く。手で直す data/gyms.tsv があればそちらが優先（build.py）
    grows = []
    for b in bouts:
        for k in ('1', '2'):
            g = clean_gym(b.get(f'gym{k}'))
            if g and b.get(f'fighter{k}'):
                grows.append({'event_id': b.get('event_id') or event.get('event_id'), 'match_no': b.get('match_no'),
                              'name': b[f'fighter{k}'], 'gym': g, 'source': (event.get('sources') or '').split(' ')[0]})
    if grows:
        path = os.path.join(AUTO, 'gyms.tsv')
        new = not os.path.exists(path)
        with open(path, 'a', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, fieldnames=G_COLS, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            if new:
                w.writeheader()
            for r in grows:
                w.writerow({k: str(r.get(k) or '') for k in G_COLS})


def clean_gym(g):
    """取り込み元のページの所属の書き方から、所属だけを取り出す（「BRAVE／同級4位」→「BRAVE」、「Brazilian Top Team/ブラジル」→「Brazilian Top Team」）。
    所属でないもの（フリー・無所属・国名だけ・順位・肩書き）は空にする。"""
    g = re.sub(r'\s+', ' ', html.unescape(g or '')).strip().strip('（）()［］[]').strip()
    if not g:
        return ''
    parts = [x.strip() for x in re.split(r'[／/]', g) if x.strip()]
    keep = []
    for x in parts:
        if re.search(r'(同級|ランキング|位$|王者|チャンピオン|級\d|推薦|デビュー|代表|^\d+(\.\d+)?kg$|kg$)', x):
            continue
        if x in COUNTRIES:
            continue
        keep.append(x)
    if len(keep) != 1:   # 所属が2つ以上（「ジムA/ジムB」）のときも、1つに決められないので書いたまま残す（区切りが所属名の一部のことがある）
        keep = keep if len(keep) > 1 else []
    g = '/'.join(keep).strip()
    if re.fullmatch(r'(フリー|無所属|なし|-|－|―|FREE|Free|free|個人|未定)', g):
        return ''
    return g


COUNTRIES = {'日本', 'ブラジル', 'アメリカ', '米国', '韓国', '中国', 'タイ', 'ロシア', 'フランス', 'イギリス', '英国', 'オーストラリア', 'カナダ', 'メキシコ',
             'フィリピン', 'モンゴル', 'カザフスタン', 'キルギス', 'ウズベキスタン', 'タジキスタン', 'ウクライナ', 'ベラルーシ', 'ジョージア', 'アルメニア',
             'アゼルバイジャン', 'イラン', 'インド', 'インドネシア', 'マレーシア', 'シンガポール', 'ベトナム', 'ミャンマー', 'カンボジア', '台湾', '香港',
             'ニュージーランド', 'アルゼンチン', 'ペルー', 'チリ', 'コロンビア', 'ベネズエラ', 'キューバ', 'ドイツ', 'オランダ', 'ベルギー', 'スイス',
             'スペイン', 'ポルトガル', 'イタリア', 'ポーランド', 'チェコ', 'スウェーデン', 'ノルウェー', 'フィンランド', 'デンマーク', 'アイルランド',
             'トルコ', 'エジプト', 'モロッコ', 'ナイジェリア', 'カメルーン', '南アフリカ', 'セネガル', 'ガーナ', 'ケニア', 'アフガニスタン', 'パキスタン',
             'ネパール', 'スリランカ', 'バングラデシュ', 'グアム', 'ハワイ', 'USA', 'Japan', 'Brazil', 'Korea', 'Thailand', 'China', 'Russia'}


def is_out_of_scope(text):
    """キッズ・ジュニアの試合や、MMA以外の試合は取り込まない。"""
    t = re.sub(r'ジュニア[･・]?(ヘビー|ライト|ウェルター|ミドル|フェザー|バンタム|フライ)', '', text or '')
    if re.search(r'キッズ|少年|子供|子ども|小学|中学|高校生|ジュニア|Jr\.?|U-?1[0-8]', t):
        return True
    if re.search(r'(?i)グラップリング|キックボクシング|キック|柔術|ボクシング|エキシビション|エキシビジョン|\bkick|grappling|boxing', text or '') and not re.search(r'(?i)MMA|総合', text or ''):   # 「KICKルール」のような英字の書き方も
        return True
    return False


def shrank(path, n, ratio=0.5, least=20):
    """取り込み直した行数 n が、今のファイル（path）の行数の ratio より少ないとき True（75回目）。
    相手のサイトの作りが変わって読めなくなったとき、今までのデータを空の表で上書きしないために使う。
    True のときは書き込まずに sys.exit(1) する（GitHub Actions が赤い×になるので気づける。HANDOVER.md の「止まったときの直し方」）。
    今のファイルが無い・least 行より少ないときは比べない。"""
    if not os.path.exists(path):
        return False
    with open(path, encoding='utf-8') as fp:
        old = max(0, sum(1 for _ in fp) - 1)
    return old >= least and n < old * ratio
