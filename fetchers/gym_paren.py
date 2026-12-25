"""出典の結果ページ（probe-web で取ったもの）から「選手名（所属）」を読み取り、data/gyms.tsv に足す行を作る。

使い方: python3 build.py のあと、python3 fetchers/gym_paren.py [--near N] DIR [DIR...] >> data/gyms.tsv
  DIR は probe-web ブランチの probe/ と同じ形（index.txt と out/N.html）のフォルダ。
  index.txt の URL が _site/data/events.json の出典URLに入っている大会の試合だけを見る。
  --dates FILE で URL ごとの大会の日付（URL<TAB>YYYYMMDD）を渡せる（--near と一緒に使う）。
  --one-side を付けると、出典のページに試合の2人とも名前があり片方だけ「名前（所属）」の形のときも、その1人の所属を入れる（相手が外国の選手・フリーなど）。
  --name-only を付けると、大会の出典に挙げた結果ページ（Wikipedia・選手紹介のページは除く）に、片方の選手だけ「名前（所属）」があり、
    相手の名前がページに無いとき（相手がローマ字・別のリングネームで入っているなど）も、その1人の所属を入れる。
    --name-only-sameday（--near 0 と一緒に使う）を付けると、出典に挙げていない、URL の日付が大会と同じ日の結果ページ（eFight・GBR の速報）でも同じようにする。
    ただし、その選手がその大会の1試合だけに出ているとき（トーナメントで複数試合のときは同じ所属に決まるとき）だけ。
  --senshu を付けると、「名前選手（所属）」の形（ZST 公式ブログの読み物の記事など）も読む。
  --variant-only を付けると、異体字（髙・﨑・郞・邊 など）をそろえたときだけ見つかる試合だけを出す（読み直し用）。
  --long N を付けると、（ ）の中が N 字まで（ふだんは40字）の所属も読む。GBR の速報のシュートボクシングの結果は
    「（タイ/ポー.プラムック/K-1 WORLDMAX世界トーナメント2004・2006優勝）」のように国名・所属・肩書きが長く続くので、
    肩書き・国名を外したあとの所属が40字までなら入れる。
  --near N を付けると、出典に挙げていないページ（URL に日付 YYYYMMDD が入っている eFight の結果ページなど）も、
  その日付の前後 N 日の大会（柔術の団体は除く）の試合と照らし合わせる。
決まり:
  ・その試合の2人ともの名前が「名前（所属）」「名前(所属)」の形でページにあり、その選手の所属が1つに決まるときだけ入れる。
  ・Fighting NEXUS 公式（fighting-nexus.net）は「名前／所属／VS／名前／所属」の並びが試合の2人と合うときだけ。
  ・肩書き（推薦・王者・デビュー戦・〇〇級など）、国名・都道府県、名前の読み、「監督：」、「フリー」は入れない。
  ・すでに所属が入っている試合（data/gyms.tsv・表彰台）は出さない。Shift_JIS・EUC-JP のページも読む。
  ・「名前［読み・英字］（所属）」の［ ］は外して読む（BOUTREVIEW の結果記事。2026年12月1日・27回目）。
"""
import json, re, html, sys, os, collections

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ev = json.load(open(f'{REPO}/_site/data/events.json'))
bouts = json.load(open(f'{REPO}/_site/data/bouts.json'))
url2ev = collections.defaultdict(list)
for e in ev:
    for u in e[5]:
        url2ev[u].append(e[0])
have = set()
for line in open(f'{REPO}/data/gyms.tsv', encoding='utf-8').read().splitlines()[1:]:
    p = line.split('\t')
    if len(p) >= 4 and p[3].strip():
        have.add((p[0], p[1], re.sub(r'\s', '', p[2])))

COUNTRIES = set('U.S.A. コートジボアール U.S.A スコットランド イングランド ウェールズ 北アイルランド コートジボワール ガボン マリ ギニア ベナン トーゴ ニジェール チャド マダガスカル モーリシャス ハイチ パナマ コスタリカ グアテマラ ホンジュラス エルサルバドル ニカラグア トリニダード・トバゴ アルジェリア チュニジア リビア スーダン エチオピア ソマリア コンゴ アンゴラ ジンバブエ ザンビア ウガンダ タンザニア イラク シリア ヨルダン レバノン サウジアラビア クウェート カタール バーレーン オマーン アフガニスタン ブータン マカオ 東ティモール ブルネイ パプアニューギニア スロバキア スロベニア ボスニア 北マケドニア マケドニア アルバニア コソボ モンテネグロ キプロス アイスランド ルクセンブルク モナコ アイルランド ポルトガル ベルギー スイス オーストリア チェコ ハンガリー ルーマニア ブルガリア セルビア クロアチア ギリシャ エジプト モロッコ ケニア ガーナ コロンビア ベネズエラ エクアドル ボリビア ウルグアイ パラグアイ プエルトリコ ドミニカ タジキスタン トルクメニスタン ダゲスタン チェチェン パキスタン バングラデシュ スリランカ サモア トンガ フィジー リトアニア ラトビア エストニア モルドバ イスラエル UAE 日本 アメリカ 米国 ブラジル 韓国 中国 タイ ロシア フランス イギリス 英国 オランダ カナダ モンゴル フィリピン オーストラリア ドイツ イタリア スペイン ポーランド ウクライナ カザフスタン キルギス ウズベキスタン 台湾 香港 シンガポール マレーシア インドネシア ベトナム インド ニュージーランド メキシコ ペルー アルゼンチン チリ グアム ハワイ スウェーデン ノルウェー フィンランド デンマーク ベラルーシ ジョージア グルジア アルメニア アゼルバイジャン トルコ イラン ネパール ミャンマー カンボジア ラオス 北朝鮮 南アフリカ ナイジェリア カメルーン セネガル ジャマイカ キューバ USA Japan Brazil Korea Thailand China Russia 中華台北 チャイニーズタイペイ カーボベルデ ベトナム JPN USA BRA KOR CHN TPE THA RUS FRA GBR NED CAN MGL PHI AUS GER ITA ESP POL UKR KAZ KGZ UZB HKG SGP MAS INA VIE IND NZL MEX PER ARG CHI GUM SWE NOR FIN DEN BLR GEO ARM AZE TUR IRN 豪 米 英 仏 独 伯 韓 露 蘭 加 スリナム イエメン ボスニア・ヘルツェゴビナ ヘルツェゴビナ セルビア・モンテネグロ ガイアナ スーダン 中華人民共和国 中華人民共和国香港特別行政区 香港特別行政区 マカオ特別行政区 アラブ首長国連邦 キュラソー オランダ領キュラソー タヒチ ニューカレドニア マーシャル諸島 ミクロネシア パラオ 豪州 大韓民国 台北 ラトヴィア 赤道ギニア アルバ キルギスタン ヴァージン諸島 内モンゴル自治区 内モンゴル ブラル ノルウェイ チェニジア 北マリアナ諸島 モルドヴァ アッシリア パレスチナ サイパン オランダ領キュラソー島 クルディスタン 横田飛行場 伊布格勒 wpy セネガル相撲プロ力士 モルジブ スリナメ タジギスタン チャイナ 中国k Scotland アメリカ領ヴァージン諸島 泰国'.split())
PREFS = set('北海道 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈川 新潟 富山 石川 福井 山梨 長野 岐阜 静岡 愛知 三重 滋賀 京都 大阪 兵庫 奈良 和歌山 鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄'.split())
PREFS |= {p + s for p in list(PREFS) for s in '都道府県'}
# 「LEGION TOP TEAM/名古屋」「TS GYM/名古屋」の地名（市の名前）も所属にしない
PREFS |= set('名古屋 横浜 川崎 札幌 仙台 神戸 博多 北九州 浜松 堺 那覇 金沢 岐阜 熊谷 八王子 立川 町田 船橋 柏 姫路 倉敷 豊橋 豊田 岡崎 宇都宮 前橋 高崎 水戸 つくば 盛岡 郡山 いわき 函館 旭川 帯広 釧路 苫小牧 松本 沼津 富士 四日市 津 大津 和歌山 下関 久留米 佐世保 都城 宮古島 石垣 奄美 種子島'.split())
BAD = re.compile(r'所属不明|賞金|^通称|[｜|]\s*\d+-\d+|^国$|^[赤青黒白]$|Getty|Zuffa|^c$|失格|指導|勝ち点|^黒帯$|\d+(\.\d+)?\s*(kg|ｋｇ|Kg|KG|lb|cm|ｃｍ)|\d+\s*(勝|敗|分|戦|歳|才|年生|位)|戦績|王者|挑戦者|チャンピオン|優勝|ランキング|ランカー|位$|代表|選手|出身|高校|中学|小学|大学$|学年|職業|会社員|^[\d\s\-－:：.]+$|vs|ＶＳ|VS|反則|判定|一本|(?<![A-Za-z.])T?KO(?![A-Za-z.]|\s*(?:GYM|SHOOTO|シュート)|[一-龥ァ-ヶー]{1,6}(?:BJJ|MMA|柔術)?(?:クラブ|ジム|道場))|(?<!グ)ラウンド|^\d+R(?![A-Za-z])|^\d(?![\d’‘′`\x27A-Za-zｓ .]*(?:GYM|Gym|gym|ジム|道場|MMA|BJJ|TEAM|Team|ACADEMY|ボクシングクラブ))|第\d|招待|推薦枠|試合|ドクター|減点|イエローカード|計量|kg|延長|※|→|http|監督|コーチ$|^コーチ|芸人|タレント|俳優|アイドル|グラビア|YouTuber|ユーチューバー|^株式会社|会長$|格闘家$|空手家$|ラーメン屋')

TITLE = re.compile(r'女王$|ベスト\s*[0-9０-９]+|覇者|推薦|メダリスト|連覇|冠王|冠$|制覇|王者|挑戦者|チャンピオン|優勝|代表|ランカー|ランキング|位$|招待|甲子園|世界一|日本一|^元|^現|MVP|賞$|デビュー|参戦|出場|復帰|引退|ラストファイト|キング・オブ|クイーン・オブ|級|外敵|軍$')

ANNOT = re.compile(r'社長$|^勝ち点\s*\d+$|^\d+(\.\d+)?\s*[kKｋ][gGｇ]$|\d年生$|^POWERGATE\d+戦|^戦極育成選手$|新人王$|^\d{1,2}\s*(歳|才)$|^(\S+\s+)?\d{1,2}\s*(歳|才)$|社員|職員|店長|医師|課長|経営|自営業|公務員|プログラマー|美容師|営業|非公開')
POS = set('C KOTC KOK Win Lose Draw WIN LOSE DRAW win lose draw 吉田☆16号 無 なし 不明 アウトサイダー アウトサイダー軍 右 左 奥 手前 中央 上 下 写真 写真右 写真左 右から 左から'.split())
STYLES = set('修斗 プロレスリング グレコローマン・レスリング グレコローマンレスリング フリースタイル・レスリング フリースタイルレスリング 柔術 ブラジリアン柔術 総合格闘技 カポエイラ ルタ・リブレ ルタリーブリ 空手 空手道 キックボクシング キック ボクシング レスリング アマレス 柔道 サンボ 相撲 プロレス ムエタイ 極真空手 テコンドー MMA アマMMA 格闘技 XXX ??? ？？？'.split())

def clean_gym(g):
    import unicodedata
    g = re.sub(r'[\uff61-\uff9f]+', lambda m: unicodedata.normalize('NFKC', m.group(0)), g)
    g = re.sub(r'[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a\uff0e\uff06\uff0d\uff07]+', lambda m: unicodedata.normalize('NFKC', m.group(0)), g)   # 全角の英数字（ＳＴＧ大宮・Ｋ’ｚ ＦＡＣＴＯＲＹ）は半角に
    g = re.sub(r'\s+', ' ', g).strip().strip('　 ・,、')
    g = re.sub(r'所属$', '', g).strip()
    g = re.sub(r'(?<=\S)(先鋒|次鋒|中堅|副将|大将)$', '', g).strip()   # 団体戦の「TEAM SOLDIER先鋒」
    g = re.sub(r'/(DREAM|SRC)$', '', g)
    g = re.sub(r'(?<=\S)・(柔道|空手|キックボクシング|総合格闘技|ブラジリアン柔術|柔術|レスリング|ボクシング|プロレスリング|プロレス)$', '', g)   # BOUTREVIEW の「真武館・空手」「周南武徳会・柔道」の競技名   # 「マッハ道場/DREAM」の契約団体
    g = re.sub(r'^[ぁ-んー・“”\s]*\d{0,2}\s*[＝=]\s*', '', g)   # 「ぼく・こうてつ42＝KRAZY BEE」の読みと年齢   # eFight の「（26＝チームドラゴン）」の年齢
    # 「勝ち点2／高田馬場道場」「同級7位・リバーサルジム横浜グランドスラム」のリーグ戦の勝ち点・順位
    g = re.sub(r'^(?:リーグ戦?)?勝ち点\s*\d+\s*[・／/]\s*', '', g)
    g = re.sub(r'^同級(?:世界)?\d+位\s*[・／/]\s*', '', g)
    for c in ('北朝鮮', '韓国', '中国', '台湾', '香港', '日本', '米国', '英国'):
        if g.startswith(c) and len(g) > len(c) + 1:
            g = g[len(c):].strip(' ・')
            break
    if re.sub(r'^\S+\s+', '', g) in ('フリー', '無所属', 'FREE', 'Free', 'free'):
        return ''
    if not g or len(g) > LONG:
        return ''
    if '：' in g or re.search(r'\w:\s', g) or 'との' in g or g.startswith('以下'):
        return ''
    parts = [x.strip() for x in re.split(r'[/／]', g)]
    keep = []
    if len(parts) > 1 and any(x in ('フリー', '無所属') for x in parts):   # 「フリー／お笑いコンビ・オードリー」
        return ''
    for x in parts:
        if not x:
            continue
        if all(y in COUNTRIES for y in x.split('・')) or re.search(r'(共和国|合衆国|王国|連邦)$', x) or x in COUNTRIES or x in PREFS or x.rstrip('出身') in COUNTRIES | PREFS:
            continue
        if x[0] in '＝=' or TITLE.search(x) or x in STYLES or x in POS:
            continue
        if ANNOT.search(x):   # 「BLUE DOG GYM/106Kg」「〇〇高等学校3年生/ALLジム」の体重・学年
            continue
        if BAD.search(x):
            return ''
        keep.append(x)
    if not keep:
        return ''
    g = g if len(keep) == len(parts) else '/'.join(keep)
    if len(g) > 40:
        return ''
    if g in ('フリー', 'フリーランス', '無所属', 'なし', '-', '－', 'ー', '不明', '未定', 'FREE', 'Free', 'free'):
        return ''
    return g


def is_reading(name, g):
    # （ ）の中が名前の読み（ひらがな、またはローマ字の名前のカタカナ読みに「/フリー」など）なら所属ではない
    parts = [x.strip() for x in re.split(r'[/／]', g)]
    for x in parts:
        if re.fullmatch(r'[ぁ-んー“”"・\s]+', x):
            return True
    if len(parts) > 1 and re.fullmatch(r'[ァ-ヶー・“”"\s]+', parts[0]) and '・' in parts[0] and re.fullmatch(r'[A-Za-z .\'-]+', name):
        return True
    return False


def page_text(path):
    raw = open(path, 'rb').read()
    m = re.search(rb'charset=["\']?([A-Za-z0-9_-]+)', raw[:3000])
    enc = (m.group(1).decode().lower() if m else 'cp932')   # charset の書き方が無い古いページ（BOUTREVIEW の report/…）は Shift_JIS
    enc = {'shift_jis': 'cp932', 'sjis': 'cp932', 'x-sjis': 'cp932', 'shift-jis': 'cp932', 'euc-jp': 'euc_jp'}.get(enc, enc)
    try:
        t = raw.decode('utf-8')
    except UnicodeDecodeError:
        try:
            t = raw.decode(enc, errors='replace')
        except LookupError:
            t = raw.decode('cp932', errors='replace')
    t = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', '', t)
    t = re.sub(r'(?is)<!--.*?-->', '', t)
    t = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|td|th|h\d|dt|dd)>', '\n', t)
    t = re.sub(r'<[^>]+>', '', t)
    t = html.unescape(t).replace('　', ' ').replace('\xa0', ' ')
    # 「ジェイク・ウィルキンス［Jake Wilkins］（所属）」「琥［こはく］（所属）」のように名前と（所属）の間にある［読み・英字］は外す（BOUTREVIEW の結果記事）
    t = re.sub(r'[［\[][^］\]\n]{1,40}[］\]](?=[ \t]*[（(])', '', t)
    return t


NAMECH = re.compile(r'[\w぀-ヿ一-鿿・ー"”“’\'.＝=]')


# 異体字（髙・﨑・郞・邊 など）を同じ字とみなし、名前の中の「・」「＝」は空白と同じに扱って名前を探す（1字を1字に置きかえるので、位置は元の文と同じ）
VARIANT = str.maketrans({'髙': '高', '﨑': '崎', '嵜': '崎', '郞': '郎', '德': '徳', '濵': '浜', '濱': '浜', '瀨': '瀬',
                         '𠮷': '吉', '⻫': '斉', '齊': '斉', '齋': '斎', '邉': '辺', '邊': '辺', '栁': '柳', '惠': '恵',
                         '眞': '真', '澤': '沢', '櫻': '桜', '龍': '竜', '彌': '弥', '廣': '広', '國': '国', '亞': '亜',
                         '冨': '富', '槇': '槙', '藪': '薮', '嶋': '島', '條': '条', '戶': '戸', '黑': '黒', '淸': '清',
                         '・': ' ', '･': ' ', '＝': ' ', '=': ' ', '\u3000': ' ',
                         '“': '"', '”': '"', '″': '"', '〝': '"', '〟': '"', '’': "'", '‘': "'"})   # 異名の引用符の違い（関根“シュレック”秀樹・関根”シュレック”秀樹）
VARIANT_ONLY = False
LONG = 40   # --long N: （ ）の中の字数の上限
ONE_SIDE = False   # --one-side（下の説明）
ONE_SIDE_DAYS = 0   # --one-side-days N: 片方だけのときに許す日付の差（eFight の URL は記事を上げた日なので1日ずれることがある）
ONE_SIDE_SAMEDAY = False   # --one-side-sameday: 出典に挙げていないページでも、URL の日付が大会と同じ日なら片方だけでも入れる
NAME_ONLY = False   # --name-only（上の説明）
NAME_ONLY_SAMEDAY = False   # --name-only-sameday
SENSHU = False   # --senshu: 「名前選手（所属）」（ZST 公式ブログの記事など）も読む


def vfold(s):
    return s.translate(VARIANT)


def vname(s):
    return re.sub(r'\s', '', vfold(s))


def paren_map(text, name, orig=None):
    """name（空白は無視）の直後（空行をはさんでもよい）に（所属）が付いた箇所を全部拾う。
    orig を渡したときは、text は異体字をそろえた文で、所属は元の文 orig から取る"""
    out = []
    if not name or name[0] not in text or name[-1] not in text:
        return out
    pat = r'[ \t]*'.join(re.escape(c) for c in name) + (r'(?:選手)?' if SENSHU else '') + r'[ \t]*[○×〇●△▲◯]?(?:[ \t]*\n){0,4}[ \t]*[（(]([^（）()\n]{1,%d})[)）]' % LONG
    for m in re.finditer(pat, text):
        s = m.start()
        pre = re.sub(r'[ \t]', '', text[max(0, s - 6):s])
        if pre:
            pc = pre[-1]
            # 行の頭の半角の「o」「x」（BOUTREVIEW の LEGION など、勝ち・負けの印の代わり）も印とみなす
            ox = pc in 'oxOX' and re.search(r'(?:^|\n)[ \t]*[oxOX][ \t]*$', text[max(0, s - 8):s])
            if not ox and pc not in '〇○●◯×✕✖△▲☆★◎◇◆□■' and NAMECH.match(pc) and pre[-2:].lower() != 'vs' and pre[-2:] not in ('ＶＳ', 'ｖｓ') and pc != '対':   # 「名前(所属) 対 名前(所属)」（古い BOUTREVIEW の結果記事。作業B 5回目）
                continue
        out.append(orig[m.start(1):m.end(1)] if orig is not None else m.group(1))
    return out


def vs_pairs(text):
    L = [x.strip() for x in text.split('\n') if x.strip()]
    pairs = []
    for i, x in enumerate(L):
        if x in ('VS', 'vs', 'ＶＳ', 'Vs', 'vs.') and 2 <= i < len(L) - 2:
            pairs.append((L[i - 2], L[i - 1], L[i + 1], L[i + 2]))
    return pairs


def nz(s):
    return re.sub(r'\s', '', s or '')


NEAR = None
JJ = {'jbjjf', 'ibjjf', 'asjjf', 'sjjjf', 'groundimpact'}
date2ev = collections.defaultdict(list)
for e in ev:
    if e[2] not in JJ:
        date2ev[e[1]].append(e[0])


DIST = {}
BEST = {}


URLDATE = {}


def page_date(url, text):
    """ゴング格闘技の大会ページ（gonkaku.jp/events/…）は URL に日付が無いので、ページの最初の「YYYY年M月D日」を使う。
    --dates FILE（URL と YYYYMMDD をタブで区切った行）で、ページごとの大会の日付を渡すこともできる
    （大会ページからつながっているゴング格闘技の記事 gonkaku.jp/articles/… は、その大会の日付にする）"""
    if url in URLDATE:
        return URLDATE[url]
    if 'gonkaku.jp/events/' in url and text:
        m = re.search(r'((?:19|20)\d{2})年(\d{1,2})月(\d{1,2})日', text)
        if m:
            return f'{m.group(1)}{int(m.group(2)):02d}{int(m.group(3)):02d}'
    return ''


def events_for(url, text=''):
    """出典の大会（距離0）と、--near のときは日付の近い大会。DIST[(url, eid)] に日付の差を入れる"""
    got = list(url2ev.get(url, []))
    for eid in got:
        DIST[(url, eid)] = 0
    if NEAR is not None:
        du = url + ' ' + page_date(url, text)
        m = (re.search(r'result((?:19|20)\d{2})_(\d{2})/(\d{2})(\d{2})_', url)  # GBR の速報
             or re.search(r'(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)', du)
             or re.search(r' (19\d{2})(\d{2})(\d{2})$', du))   # --dates で渡した1990年代の日付
        if m:
            import datetime
            try:
                if m.lastindex == 4:
                    d = datetime.date(int(m.group(1)), int(m.group(3)), int(m.group(4)))
                else:
                    d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                return got
            for k in range(-NEAR, NEAR + 1):
                for eid in date2ev.get((d + datetime.timedelta(k)).isoformat(), []):
                    if eid not in got:
                        got.append(eid)
                        DIST[(url, eid)] = abs(k)
    return got


def run(dirs):
    res = []
    for d in dirs:
        idx = {}
        for line in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
            p = line.split()
            if len(p) >= 4 and p[1] == '200':
                idx[p[0]] = p[3]
        for n, url in idx.items():
            path = os.path.join(d, 'out', f'{n}.html')
            if not os.path.exists(path):
                continue
            text = page_text(path)
            # 「関根“シュレック”秀樹」のような異名と、「サイ・チャオチュアン[Tsai, Chao Chuan]」のローマ字を外した文も見る
            nick = re.sub(r'\[[A-Za-z][A-Za-z ,.\'-]{1,40}\]', '', re.sub(r'[“"][^“”"\n]{1,20}[”"]', '', text))
            if nick != text:
                text = text + '\n\n' + nick
            vtext = vfold(text)
            pairs = vs_pairs(text) if 'fighting-nexus.net' in url else []
            for eid in events_for(url, text):
                for b in bouts.get(eid, []):
                    no = str(b[0]) if b[0] else ''
                    n1, n2 = nz(b[2]), nz(b[4])
                    if not n1 or not n2 or '＆' in n1 or '&' in n1:
                        continue
                    got = {}
                    nameonly = False
                    if pairs:
                        for a, ga, c, gc in pairs:
                            if {nz(a), nz(c)} == {n1, n2}:
                                got = {nz(a): ga, nz(c): gc}
                    else:
                        plain = 0
                        for nm in (n1, n2):
                            raw = paren_map(text, nm)
                            if raw:
                                plain += 1
                            elif vname(nm) != nm or vtext != text:
                                raw = paren_map(vtext, vname(nm), text)
                            if raw:
                                got[nm] = raw
                        if len(got) < 2:
                            # --one-side: 出典のページ（日付の近い別のページではない）に2人とも名前があり、
                            # 片方だけ「名前（所属）」の形のとき（相手は外国の選手・フリーなど）は、その1人の所属を入れる
                            if not (ONE_SIDE and len(got) == 1 and DIST.get((url, eid), 0) <= ONE_SIDE_DAYS and (eid in url2ev.get(url, []) or ONE_SIDE_SAMEDAY)):
                                continue
                            other = n2 if n1 in got else n1
                            if not (other in re.sub(r'\s', '', text) or vname(other) in re.sub(r'\s', '', vtext)):
                                # --name-only: 相手の名前がページに無くても、出典の結果ページならその1人の所属を入れる
                                if not (NAME_ONLY and (eid in url2ev.get(url, []) or NAME_ONLY_SAMEDAY and DIST.get((url, eid), 99) == 0) and not re.search(r'wikipedia\.org|/fighters?/|profile', url)):
                                    continue
                                nameonly = True
                        if VARIANT_ONLY and plain == 2:
                            continue
                        BEST[url] = min(BEST.get(url, 99), DIST.get((url, eid), 0))
                        g2 = {}
                        for nm, raw in got.items():
                            cs = {clean_gym(g) for g in raw}
                            cs.discard('')
                            if len(cs) == 1 and all(clean_gym(g) for g in raw) or (len(cs) == 1):
                                g2[nm] = cs.pop()
                        got = g2
                    if got:
                        BEST[url] = min(BEST.get(url, 99), DIST.get((url, eid), 0))
                    for nm, orig in ((n1, b[2]), (n2, b[4])):
                        g = got.get(nm)
                        if g is None:
                            continue
                        g = clean_gym(g)
                        rp = re.split(r'[/／]', g)
                        if len(rp) > 1 and re.fullmatch(r'[ぁ-んー・“”"\s]+', rp[0]):   # 「さきむら・あきと/グラップリングシュートボクサーズ」の読みを外す
                            g = clean_gym('/'.join(rp[1:]))
                        if not g or is_reading(orig, g):
                            continue
                        if (eid, no, nm) in have or (eid, '', nm) in have:
                            continue
                        cur = b[16] if nm == n1 else b[17]
                        if cur:
                            continue
                        res.append((eid, no, orig, g, url) + (('name-only',) if nameonly else ()))
    # 1つのページが日付の違う複数の大会の試合に当たったときは、日付がいちばん近い大会の試合だけにする
    # （すでに所属が入っている試合も含めて、いちばん近い大会を決める）
    res = [r for r in res if DIST.get((r[4], r[0]), 0) == BEST.get(r[4], 0)]
    # --name-only で入れた所属は、その選手がその大会の1試合だけに出ているか、同じ所属に決まるときだけ
    many = collections.Counter((eid, nz(x)) for eid in {r[0] for r in res} for b in bouts.get(eid, []) for x in (b[2], b[4]))
    gyms_of = collections.defaultdict(set)
    for r in res:
        gyms_of[(r[0], nz(r[2]))].add(r[3])
    # 出典に挙げていない同じ日のページ（--name-only-sameday）では、かなだけ・英字だけの短い名前（同じ名前の別人のおそれ）は外す
    def short(nm):
        nm = nz(nm)
        return len(nm) <= 2 or (len(nm) <= 4 and re.fullmatch(r'[ぁ-んァ-ヶー・]+', nm)) or re.fullmatch(r"[A-Za-z.'\- ]+", nm)
    res = [r[:5] for r in res if len(r) == 5 or ((many[(r[0], nz(r[2]))] == 1 or len(gyms_of[(r[0], nz(r[2]))]) == 1)
                                                  and (r[0] in url2ev.get(r[4], []) or not short(r[2])))]
    seen = set()
    for r in res:
        k = r[:3]
        if k in seen:
            continue
        seen.add(k)
        print('\t'.join(r))


if __name__ == '__main__':
    a = sys.argv[1:]
    while a and a[0] in ('--near', '--dates', '--long', '--variant-only', '--senshu', '--one-side', '--one-side-sameday', '--one-side-days', '--name-only', '--name-only-sameday'):
        if a[0] in ('--name-only', '--name-only-sameday'):
            ONE_SIDE = NAME_ONLY = True
            if a[0] == '--name-only-sameday':
                NAME_ONLY_SAMEDAY = ONE_SIDE_SAMEDAY = True
            a = a[1:]
            continue
        if a[0] == '--one-side-days':
            ONE_SIDE = ONE_SIDE_SAMEDAY = True
            ONE_SIDE_DAYS = int(a[1])
            a = a[2:]
            continue
        if a[0] in ('--one-side', '--one-side-sameday'):
            ONE_SIDE = True
            ONE_SIDE_SAMEDAY = a[0] == '--one-side-sameday'
            a = a[1:]
            continue
        if a[0] == '--senshu':
            SENSHU = True
            a = a[1:]
            continue
        if a[0] == '--variant-only':
            VARIANT_ONLY = True
            a = a[1:]
            continue
        if a[0] == '--long':
            LONG = int(a[1])
        elif a[0] == '--near':
            NEAR = int(a[1])
        else:
            for line in open(a[1], encoding='utf-8'):
                p = line.rstrip('\n').split('\t')
                if len(p) == 2:
                    URLDATE[p[0]] = p[1]
        a = a[2:]
    run(a)
