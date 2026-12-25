"""日本の選手の海外のキック・ムエタイの試合を、eFight と BOUTREVIEW の試合結果の記事から取り込む（2026-12-16・作業A 124回目）。

GitHub Actions（.github/workflows/overseas_news.yml、毎週木曜）で動かす。
data/overseas_news/bouts.tsv（date, event, venue, url, title, fighter1, gym1, fighter2, gym2, winner, method, round, time）に、
会場が海外の大会の、日本の選手が出た試合だけを書く（前からある行は変えず、新しい記事の試合を足す）。
記事の読み方は fetchers/efight_kick.py・boutreview_kick.py の parse と同じ（勝者は印だけで決める。推測しない）。
日本の選手かどうか：所属の頭が外国の名前（「タイ/…」）なら外国の選手。「(=福田海斗/キングムエ/…)」のように本名があれば本名にする。
build.py の add_overseas_kick が、Wikipedia の戦績表より先にこの表を使って団体 overseas_kick の大会にする。

使い方：python3 fetchers/overseas_news.py          新しい記事（eFight 300本・BOUTREVIEW 200本）
        python3 fetchers/overseas_news.py all      全部の記事（題名で選んで約1,000本の中身を読む。作ったときに一度）
        python3 fetchers/overseas_news.py file X   取ってある記事の JSON から
"""
import csv
import html as H
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as br   # noqa: E402
import efight_kick as ek   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'overseas_news', 'bouts.tsv')
COLS = ['date', 'event', 'venue', 'url', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time']
COUNTRY = ('タイ|中国|韓国|香港|台湾|マカオ|ミャンマー|カンボジア|ラオス|ベトナム|フィリピン|マレーシア|シンガポール|インドネシア|インド|モンゴル|ウズベキスタン|カザフスタン|キルギス|タジキスタン|トルクメニスタン|イラン|トルコ|レバノン|イスラエル|UAE|'
           'アラブ首長国連邦|ロシア|ウクライナ|ベラルーシ|モルドバ|ジョージア|グルジア|アルメニア|アゼルバイジャン|オランダ|ベルギー|フランス|ドイツ|イギリス|英国|イングランド|スコットランド|ウェールズ|アイルランド|北アイルランド|スペイン|ポルトガル|イタリア|スイス|'
           'オーストリア|ポーランド|チェコ|スロバキア|スロヴァキア|キュラソー島?|ハンガリー|ルーマニア|ブルガリア|ギリシャ|キプロス|クロアチア|セルビア|スロベニア|ボスニア|アルバニア|マケドニア|スウェーデン|ノルウェー|フィンランド|デンマーク|エストニア|ラトビア|リトアニア|アイスランド|マルタ|'
           'アメリカ|米国|USA|カナダ|メキシコ|キューバ|ジャマイカ|ブラジル|アルゼンチン|チリ|ペルー|コロンビア|スリナム|コートジボワール|オーストラリア|豪州|ニュージーランド|グアム|モロッコ|アルジェリア|チュニジア|エジプト|南アフリカ|ナイジェリア|ガーナ|セネガル|カメルーン|コンゴ|'
           'アンゴラ|カーボベルデ|カーボヴェルデ|モナコ|ルクセンブルク|サウジアラビア|バーレーン|クウェート|ヨルダン|シリア|イラク|パレスチナ|パキスタン|ネパール|スリランカ|北朝鮮|プエルトリコ|ドミニカ共和国|コスタリカ|ベネズエラ')
CC = re.compile(r'^(?:\d+\s*(?:=|/|歳[/・]?)\s*)?(?:' + COUNTRY + r')(?:$|[/／・(（\s]|系|出身)')
# 会場の行が海外と分かるもの
ABROAD = re.compile(r'^(?:[^\s・/]{0,12}[・/\s])?(?:' + COUNTRY + r')(?:[・/\s国]|$)|ラジャダムナン|ルンピニ|バンコク|オムノーイ|ランシット|アユタヤ|パタヤ|プーケット|サムロン')
DOMESTIC = re.compile(r'後楽園|東京|大阪|名古屋|横浜|新宿|ディファ|福岡|札幌|仙台|神戸|京都|埼玉|千葉|広島|沖縄|日本武道館|代々木|有明|両国|ゴールドジム|エディオン|ニューピア')
# 記事の題名で、海外の試合らしいもの（中身を読む記事を選ぶ）
TITLE = re.compile(r'海外|【(?:GLORY|グローリー|武林風|英雄伝説|クンルンファイト|KUNLUN|LION FIGHT|MAX FC|MAX MUAY|THAI FIGHT|タイファイト|RWS|Road to RWS|WAR WOLF|WLF|SENSHI|ENFUSION|Enfusion|ルンピニー|ラジャダムナン|ムエタイ|中日|IT.S SHOWTIME|ショータイム|'
                   r'SUPERLEAGUE|OKTAGON|オクタゴン|YOKKAO|ISKA|WKA|WBC|WMC|WPMF|MUAY|戦士|K-1)|ラジャダムナン|ルンピニ|タイで|中国で|韓国で|敵地|現地|遠征|イタリアで|フランスで|香港|台湾|アメリカで|米国で|ラスベガス|オランダで|カンボジア|RWS|GLORY|クンクメール|'
                   r'オムノーイ|Kunlun|武林風')
NOTITLE = re.compile(r'海外MMA|【(?:UFC|ONE|ベラトール|PFL|極真|新極真|ボクシング|海外ボクシング|海外総合|パンクラス|修斗|DEEP|RIZIN)|会見|予想|展望|意気込|計量')
NOEV = re.compile(r'ONE Championship|ONE FRIDAY|ONE:|ONE Fight|ONE CENTURY|IFMA|アマチュア|UFC|ベラトール|BELLATOR|総合格闘技|MMA|プロレス|空手|PRIDE|STRIKEFORCE|BUSHIDO|M-1 Challenge', re.I)


REAL = re.compile(r'^[一-龥々][一-龥々ぁ-んァ-ヶー]{1,5}$')
NOTNAME = re.compile(r'(?:ジム|塾|館|会|道場|流|団|部|堂|舎|拳|心|アカデミー|クラブ|スクール|プロモーション|フリー|代|級|王者)$')
JGYM = re.compile(r'[一-龥々]|ウォーワンチャイ|エクシンディコン|エクシディコン|エイワ|JAPAN|ジャパン|キング・?ムエ|OISHI|オオイシ|NEO|TEAM TEPPEN|フェアテックス|WSR|MIYABI|BK GYM|OGUNI|REV[AI]+[VB]AL|KICK REVOLUTION|DRAGON GYM|BRING IT ON|ウォー?ワンチャイ|TARGET|TRY HARD|STRUGGLE|SQUARE|PHOENIX|クロスポイント|ブリングイットオン')


# タイでのリングネームと本名（eFight の記事で本名が書かれているもの。「○○・ジムの名前」の頭の名前と、その時のジム）
RING = [(r'カイト・?(?:ウォー|エクシディ|キング)', '福田海斗'), (r'イッセイ・?(?:ウォー|エクシ)', '石井一成'), (r'ジュライ・?(?:ウォー|エクシ)', '石井寿来'), (r'(?:名高|ナダカ)・?エイワ', '吉成名高'),
        (r'竜哉・?エイワ', '奥脇竜哉'), (r'士門(?:・?エイワ|・?P\.?K)', '吉成士門'), (r'朝陽・?エイワ', '品川朝陽'), (r'オーサキ・?オオイシ', '大﨑一貴'), (r'シロー・?ペ', '志朗'), (r'シモン・?エイワ', '吉成士門'), (r'T-98$', 'T-98'), (r'ユウ・ウォー', '齋藤祐希'), (r'ワカナ・?ブリング', '辻井和奏'), (r'ユースケ・エクシ', '大田原友亮')]
NOTJP = {'方便', '謝雷', '周志鵬', '汪柯函', '孔明', '陳啟聰', '一龍', '康恩', 'ファビアーノ・サイクロン'}
NOTNAMES = {'仁川ムビ', '水源闘魂', '谷山'}   # ジムの名前などの読み違い


def side(name, gym):
    """(名前, 所属, 日本の選手か)"""
    if not re.search(r'[ぁ-ふほぼぽま-ん一丁-亅亍-龥々]', name):   # 「ドゥンべ」「ユースリー・ベルガロウ二」のひらがな・漢字の書き間違い
        name = name.translate(str.maketrans('へべぺ二', 'ヘベペニ'))
    name = re.sub(r'\d\d歳$', '', name)
    name = re.sub(r'^([一-龥々]{2,4}) [A-Z][A-Za-z ]+$', r'\1', name)   # 「王洪祥 Wang HongXiang」
    g = unicodedata.normalize('NFKC', gym or '').strip(' ・')
    if re.search(r'県出|メダリスト|旧名|勝者|領', g) or name in NOTJP:
        return name, '', False
    g = re.sub(r'^(?:\d+\s*(?:歳)?\s*)?[=/]\s*', '', g)   # 「21=福田海斗/キング・ムエ」「27=スロヴァキア/…」の年齢
    if CC.match(g) or re.search(r'中国|韓国|香港|台湾', g):
        return name, '', False
    if re.match(r'^日本(?:$|[/／=])', g):
        return name, re.sub(r'^日本[/／=]?', '', g).split('/')[0], True
    seg = [re.sub(r'^(?:\d+\s*=|本名は)\s*', '', x).strip() for x in g.split('/')]
    if not re.search(r'[一-龥々]', name):   # 「カイト・ウォーワンチャイ(=福田海斗/キングムエ/…)」のリングネームの後ろの本名
        for i, x in enumerate(seg):
            if REAL.match(x) and not NOTNAME.search(x):
                rest = [y for j, y in enumerate(seg) if j != i and y and not re.search(r'王者|位$|級', y) and not re.match(r'^\d', y)]
                return x, rest[0] if rest else '', True
    for rx, to in RING:
        if re.match(rx, name):
            return to, next((y for y in re.split(r'[/=]', g) if y and not re.match(r'^\d+$', y.strip()) and y.strip() not in (to, 'たくや', '大崎一貴', '44・ユウ') and not re.search(r'王者|位$|ポンド$', y)), '').strip(), True
    g = '' if re.search(r'王者|挑戦者|位$|ポンド$', seg[0]) else seg[0]
    return name, g, bool(re.search(r'[ぁ-ん一-龥々]', name) or JGYM.search(g))


DLINE = re.compile(r'^(?:(\d{4})年)?\s*(\d{1,2})月(\d{1,2})日\s*(?:[(（][^)）]*[)）])*\s*(.*)$')


def gbr_parts(lines, pub):
    """GBR（gbring.com）の速報の記事を、日付の行ごとに分ける（「海外遠征試合結果」のように1つの記事に2つの大会がある）。年の無い日付には年を補う。"""
    i = next((i for i, x in enumerate(lines) if '試合結果TOPに戻る' in x), -1)
    L = lines[i + 1:]
    at = []
    for j, x in enumerate(L):
        m = DLINE.match(x)
        if m and len(x) <= 70 and '。' not in x and (ABROAD.search(m[4]) or DOMESTIC.search(m[4])):
            y = m[1] or str(int(pub[:4]) - (f'{int(m[2]):02d}-{int(m[3]):02d}' > pub[5:]))
            L[j] = f'{y}年{m[2]}月{m[3]}日 {m[4]}'
            at.append(j)
    out = []
    for k, j in enumerate(at):
        e = at[k + 1] - 1 if k + 1 < len(at) else len(L)
        out.append(L[max(j - 1, 0):e])
    return out


MARK = re.compile(r'^\s*([○〇●×△])\s*(\S.*)$')
RES = re.compile(r'判定|KO|ドロー|引き?分|反則|ノーコンテスト|無効試合|ドクターストップ')
PAREN = re.compile(r'^(.*?)\s*[(（](.*)[)）]\s*(?:[\d.]+\s*(?:P|ポンド|kg|キロ|㎏)?)?\s*$')


def gym_clean(g):
    """所属の欄の読みがな・ローマ字の名前・かっこの切れはし・年齢を落とす"""
    g = re.sub(r'^\d{2}(?=[ァ-ヶ一-龥])', '', g).strip()
    if re.match(r'^(?:[ぁ-ん]+|[A-Z][a-z]+ (?:[A-Z][a-z]+){1,2}|ARTHUR MEYER|DEION|本名.*)$', g) or g.count('(') != g.count(')') or re.search(r'\)[(・]', g):
        return ''
    return re.sub(r'^(?:松本志朗:|石井寿来 )', '', g)


def loose(lines, url, pub, ptitle=''):
    """見出しの無い短い記事（1〜3試合）：日付の行の後の「○名前(所属)」「●名前(所属)」の2行の組と、その間か次の行の決まり手"""
    at = -1
    if not ptitle or re.search(r'(?:^|[\s【=])ONE(?:[\s】:]|$)|MMA|総合|UFC|PRIDE|DREAM|Strikeforce|SENGOKU|戦極|VT|柔術|ADCC|修斗|パンクラス|K-1|IFMA|アマチュア|ストライクフォース', ptitle):
        return []
    for j, x in enumerate(lines):
        m = re.match(r'^(?:[「『].*[」』]\s*)?(?:(\d{4})\s*年+\s*)?(\d{1,2})月(\d{1,2})日\s*(?:[(（][^)）]*[)）])*[、,]?\s*(.*)$', x)
        if m and len(x) <= 90:
            v = re.sub(r'(?:に|にて|で)(?:開催|行われ|元|、).*$', '', re.sub(r'^(?:[・\s]*(?:[(（]?現地時間[)）]?))?[\s・]*', '', m[4])).strip()
            if '。' not in v and len(v) <= 40 and ABROAD.search(v) and not DOMESTIC.search(v):
                at = j
                break
    if at < 0:
        return []
    y = m[1] or str(int(pub[:4]) - (f'{int(m[2]):02d}-{int(m[3]):02d}' > pub[5:]))
    ev = dict(date=f'{y}-{int(m[2]):02d}-{int(m[3]):02d}', venue=v, name='')
    h = re.match(r'^\s*[「『](.{2,50})[」』]', lines[at]) or (at and re.match(r'^\s*[「『【](.{2,50})[」』】]\s*$', lines[at - 1]))
    if h:
        ev['name'] = h[1]
    bs, j = [], at + 1
    while j < len(lines):
        a = MARK.match(lines[j])
        if not a:
            j += 1
            continue
        k = next((k for k in range(j + 1, min(j + 4, len(lines))) if MARK.match(lines[k])), None)
        if k is None or any(len(x) > 70 for x in lines[j + 1:k]):
            j += 1
            continue
        c = MARK.match(lines[k])
        s = {'○': 'W', '〇': 'W', '●': 'L', '×': 'L', '△': 'D'}
        w = {'WL': '1', 'LW': '2', 'DD': 'D'}.get(s[a[1]] + s[c[1]])
        pa, pc = (PAREN.match(re.sub(r'\[[^\]]*\]', '', z[2])) for z in (a, c))
        res = next((x.strip(' 【】') for x in lines[j + 1:k] + lines[k + 1:k + 2] if RES.search(x) and len(x) <= 70 and '。' not in x), '')
        if w and pa and (pc or len(c[2]) <= 25) and res:
            t = next((x for x in (lines[j - 1], lines[max(j - 2, 0)]) if j - 1 > at - 1 and re.search(r'契約|級|試合|マッチ|戦$|\dR$', x) and len(x) <= 70 and not MARK.match(x) and not re.match(r'.*月\d+日', x)), '')
            r = re.search(r'(\d)\s*R', res)
            tm = re.search(r"(\d{1,2})\s*分\s*(\d{1,2})\s*秒|(\d{1,2})[:：'′](\d{2})", res)
            me = re.sub(r'^\s*(?:延長)?\s*\d\s*R\s*(?:終了時?)?\s*|\s*\d\s*R(?:\s*終了時?)?|\d{1,2}\s*分\s*\d{1,2}\s*秒|\d{1,2}[:：\'′]\d{2}|※.*$', '', res).strip(' 　・、')
            me = re.sub(r'^延長\s*[:：]\s*', '延長', me)
            nm = lambda p, z: re.sub(r'\s*[\d.]+\s*(?:P|ポンド|kg)$', '', (p[1] if p else z[2])).strip()
            bs.append(dict(title=re.sub(r'^[▼■◆●\s]+', '', t), fighter1=nm(pa, a), gym1=pa[2], fighter2=nm(pc, c), gym2=pc[2] if pc else '',
                           winner='draw' if w == 'D' else w, method=me or 'ドロー', round=r[1] if r else '',
                           time=f'{int(tm[1] or tm[3])}:{int(tm[2] or tm[4]):02d}' if tm else ''))
        j = k + 1
    return rows_ev(url, pub, ev, bs) if bs else []


def rows_of(p):
    """記事（WP の JSON。GBR のページは同じ形にしたもの）→ data/overseas_news/bouts.tsv の行"""
    return rows_main(p) or loose(br.body_lines(p['content']['rendered']), p['link'], p['date'][:10], H.unescape((p.get('title') or {}).get('rendered') or ''))


def rows_main(p):
    pub = p['date'][:10]
    if 'gbring' in p['link']:
        return [r for L in gbr_parts(br.body_lines(p['content']['rendered']), pub) for r in rows_ev(p['link'], pub, *br.parse(L))]
    if 'efight' in p['link']:
        return rows_ev(p['link'], pub, *ek.parse(ek.body_lines(p['content']['rendered']), 'x', pub))
    ev, bs = br.parse(br.body_lines(p['content']['rendered']))
    if ev['date']:
        ev['date'] = br.fix_year(ev['date'], p['date'])
    return rows_ev(p['link'], pub, ev, bs)


def rows_ev(url, pub, ev, bs):
    ven = re.sub(r'^(?:[・\s]*(?:[(（]?現地時間[)）]?))?[\s・]*', '', ev.get('venue') or '').strip()
    if not ev['date'] or not bs or NOEV.search(ev['name'] + ' ' + ven) or abs(int(ev['date'][:4]) - int(pub[:4])) > 1:
        return []
    if not ABROAD.search(ven) or DOMESTIC.search(ven):
        return []
    name = '' if re.match(r'^[●○〇×]', ev['name']) else re.sub(r'^[『「](.*)[』」]$', r'\1', ev['name'])
    if name.count('」') > name.count('「'):
        name = name.replace('」', '', 1)
    if re.search(r'入会|キャンペーン|オープン!|大歓迎|初心者|会員募集|無料体験', name) or re.fullmatch(r'[<＜〈《]?\s*(?:主な)?(?:試合)?結果\s*[>＞〉》]?', name):   # 記事の中の広告の文、記事の小見出し「<主な試合結果>」（eFight 2011-09-17。作業5 2026-12-26）。広告の文（BOUTREVIEW 2018-09-29 ルンピニーの記事「3号店25年7月オープン!入会キャンペーン…」。作業5 2026-12-25。前からある行は大会番号 ovk… が変わらないようにそのままにし、event_fixes.tsv で名前を直した）
        name = ''
    out = []
    for b in bs:
        t = b.get('title') or ''
        if re.search(r'総合|MMA|グラップリング|ボクシングルール|アマチュア|エキシビ|柔術|一本|絞め|チョーク|固め', t + ' ' + (b.get('method') or '')):
            continue
        n1, g1, j1 = side(b['fighter1'], b['gym1'])
        n2, g2, j2 = side(b['fighter2'], b['gym2'])
        if not (j1 or j2) or not n1 or not n2 or max(len(n1), len(n2)) > 30 or {n1, n2} & NOTNAMES:
            continue
        out.append(dict(_r1=b['fighter1'], _r2=b['fighter2'], date=ev['date'], event=name, venue=ven, url=url, title=t, fighter1=n1, gym1=gym_clean(g1), fighter2=n2, gym2=gym_clean(g2), winner=b['winner'], method=b['method'], round=b['round'], time=b['time']))
    return out


def real_names(rows):
    """同じリングネームの本名がほかの記事に書かれていれば、本名にする（「カイト・ウォーワンチャイ(キング・ムエ)」だけの記事）"""
    real = {}
    for r in rows:
        for k in '12':
            if r['_r' + k] != r['fighter' + k]:
                real.setdefault(re.sub(r'\s', '', r['_r' + k]), set()).add(r['fighter' + k])
    for r in rows:
        for k in '12':
            x = real.get(re.sub(r'\s', '', r.pop('_r' + k)))
            if x and len(x) == 1:
                r['fighter' + k] = next(iter(x))
    return rows


def posts(all_):
    import common
    P = []
    for base, cat, n in (('https://efight.jp/wp-json', 4, 100 if all_ else 3), ('https://www.boutreview.com/3/wp-json', 2, 60 if all_ else 2)):
        for pg in range(1, n + 1):
            try:
                j = json.loads(common.fetch(f'{base}/wp/v2/posts?categories={cat}&per_page=100&_fields=id,date,link,title&page={pg}'))
            except Exception:
                break
            if not isinstance(j, list) or not j:
                break
            ids = [x['id'] for x in j if TITLE.search(H.unescape(x['title']['rendered'])) and not NOTITLE.search(H.unescape(x['title']['rendered']))]
            for i in range(0, len(ids), 15):
                P += json.loads(common.fetch(f'{base}/wp/v2/posts?per_page=15&_fields=id,date,link,title,content&include=' + ','.join(map(str, ids[i:i + 15]))))
    return P


def main():
    import common
    P = json.load(open(sys.argv[2], encoding='utf-8')) if sys.argv[1:2] == ['file'] else posts(sys.argv[1:2] == ['all'])
    old = common.read_tsv(OUT)
    have = {r['url'] for r in old}
    P = list({p['link']: p for p in P}.values())
    new = [r for p in P if p['link'] not in have for r in rows_of(p)]
    new = real_names(new)
    print('読んだ記事', len(P), '海外の試合', len(new), '前からある試合', len(old))
    if not P:
        sys.exit('!!! 記事が読めない')
    if not new:
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, COLS, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(old + new, key=lambda r: (r['date'], r['url'])))


if __name__ == '__main__':
    main()
