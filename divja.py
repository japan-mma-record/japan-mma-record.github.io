"""英語・ポルトガル語の柔術の区分名（IBJJF・ASJJF など）を、JBJJF と同じ日本語の書き方に直す（template/app.js の divNorm と同じ決まり）"""
import re
import unicodedata

EBELT = [('白', r'\b(white|branca)\b'), ('灰', r'\b(gr[ae]y|cinza)\b'), ('黄', r'\b(yellow|amarela)\b'), ('オレンジ', r'\b(orange|laranja)\b'),
         ('緑', r'\b(green|verde)\b'), ('青', r'\b(blue|azul)\b'), ('紫', r'\b(purple|roxa)\b'), ('茶', r'\b(brown|marrom)\b'), ('黒', r'\b(black|preta)\b')]
EWT = [('オープンクラス ライト', r'\b(?:open|absolut[eo])\b(?:\s*(?:class|weight))?\s*light\b'), ('オープンクラス ヘビー', r'\b(?:open|absolut[eo])\b(?:\s*(?:class|weight))?\s*heavy\b'),   # 「Open Class Light」「Open Heavy」（体重で2つに分かれた無差別。前は1つの「オープンクラス」にまざり、優勝が2人の区分に見えていた。作業D 2026-12-15）
       ('ライトフェザー級', r'light[\s-]*feather|pluma|super[\s-]*feather'),   # 「Super Feather」は2008年までの IBJJF の英語の名前（Pluma＝今の Light Feather）
       ('ミディアムヘビー級', r'medium[\s-]*heavy|meio[\s-]*pesado'),
       ('ライトヘビー級', r'light[\s-]+heavy\b'), ('ライトミドル級', r'light[\s-]+middle\b'),   # パラ柔術などの階級
       ('スーパーヘビー級', r'super[\s-]*heavy|super[\s-]*pesado'), ('ウルトラヘビー級', r'ultra[\s-]*heavy|pesad[ií]ssimo'),
       ('オープンクラス', r'open|absolut'), ('ルースター級', r'rooster|\bgalo\b'), ('フェザー級', r'feather|\bpena\b'),
       ('ライト級', r'\blight\b|\bleve\b'), ('ミドル級', r'middle|m[eé]dio'), ('ヘビー級', r'heavy|pesado')]
EWTN = [('rooster', 'ルースター級'), ('light feather', 'ライトフェザー級'), ('feather', 'フェザー級'), ('light', 'ライト級'), ('middle', 'ミドル級'),
        ('medium heavy', 'ミディアムヘビー級'), ('heavy', 'ヘビー級'), ('super heavy', 'スーパーヘビー級'), ('ultra heavy', 'ウルトラヘビー級'), ('open', 'オープンクラス')]
MAGE = {30: 1, 35: 2, 36: 2, 40: 3, 41: 3, 45: 4, 46: 4, 50: 5, 51: 5, 55: 6, 56: 6, 60: 7, 61: 7}


JWT = [('スーパーフェザー級', r'スーパ[ー]?フェザー'), ('スーパーライト級', r'スーパ[ー]?ライト'),   # SJJIF ワールド（2015〜2019年）の階級（前は「フェザー級」「ライト級」とまざっていた。作業D 2026-12-15）
       ('ライトヘビー級', r'ライトヘビー'), ('ウェルター級', r'ウェルター'),   # プロの区分の「ライトヘビー」「ウェルター」（前は「ライト級」・階級なしになっていた。作業H 2026-12-15）
       ('ライトフェザー級', r'ライトフェザー|プルーマ|ブルーマ'), ('ミディアムヘビー級', r'ミディアムヘビー|メイオペ[サザ]ード|メイオ・ペ[サザ]ード|メジオペ[サザ]ード'),
       ('スーパーヘビー級', r'スーパーヘビー|スーペルペ[サザ]ード|スーペル・ペ[サザ]ード|スペルペ[サザ]ード|スーパーペ[サザ]ード'), ('ウルトラヘビー級', r'ウルトラヘビー|ペサディシモ|ペサディッシモ'),
       ('オープンクラス', r'オープン|アブソ|無差別'), ('ルースター級', r'ルースター|ガロ'), ('フェザー級', r'フェザー|ペナ'),
       ('ライト級', r'ライト|レーヴィ|レービ|レーベ'), ('ミドル級', r'ミドル|メジオ|ミディオ'), ('ヘビー級', r'ヘビー|ペ[サザ]ード')]
JAGE = [('インファントジュブナイル', r'インファントジュ(?:ベニウ|ベニュウ|ベニール|ブナイル)'), ('アドレセンティ', r'アドレセンティ'),   # 前は「ジュブナイル」「ジュニア」とまざっていた（作業D 2026-12-15）
        ('トドラー', r'トドラー'), ('キンダーガーテン', r'キンダーガーテン|キンダガートン'), ('ユース', r'ユース'), ('プレティーン', r'プレティーン'), ('ジュニアティーン', r'ジュニアティーン'),   # ASJJF のキッズの年代（2020〜2024年。作業H 2026-12-15）
        ('マイティーマイト', r'マイティー?マイト|マーティー?マイト'),   # 「マーティーマイト」（ブルテリアの大会の書き方。作業F 2026-12-14）
        ('ピーウィー', r'ピーウィー|ピーウイー'), ('ジュニア', r'ジュニア'),
        ('ティーン', r'ティーン'), ('ジュブナイル', r'ジュブナイル|ジュベニウ|ジュベニュウ|ジュベニール|ジュベナイル'),
        ('プレミリン', r'プレミリン'), ('ミリン', r'ミリン'), ('インファンティウ', r'インファンティウ|インファンチウ|インファウティウ|インファンテウ|インファンチュウ'), ('アダルト', r'アダルト'),
        ('マスター', r'マスター'), ('シニア', r'シニア'), ('キッズ', r'キッズ|キッド(?=\d)')]   # 「キッズ ミリン 軽量級」は「ミリン」を先に読む。「キッド５黄帯」は「キッズ5」（作業H 2026-12-15 3回目）
JBELT = [('白', '白'), ('灰', '灰'), ('黄', '黄'), ('オレンジ', 'オレンジ|橙'), ('緑', '緑'), ('青', '青'), ('紫', '紫'), ('茶', '茶'), ('黒', '黒')]


def ja_canon(s):
    """日本語の区分名を「女子＋年代＋帯＋（ビギナーなど）＋ 階級」の形にそろえる。読めないものはそのまま"""
    # 「ぺサード」（ひらがなの「ぺ」）・全角の「ｋｇ」なども読めるように（作業D 2026-12-14）
    s0 = s
    s = unicodedata.normalize('NFKC', s).replace('ぺ', 'ペ').replace('べ', 'ベ')
    # 「白帯 20キロ以下」（スプラッシュのキッズの大会）の「キロ」は kg と同じ（前は体重が落ちて、ほかの体重の区分と1つにまとまっていた。作業8 2026-12-30）
    s = re.sub(r'(?<=\d)\s*キロ', 'kg', s)
    s = re.sub(r'(\d),(\d{1,2})\s*kg', r'\1.\2kg', s)   # 「ジュニア1白帯 -30,20 kg」（PEACE CUP。小数点がカンマ。作業8 2026-12-30）
    # 「キッズ（ジュニア）黄帯 34kg」「キッズ（ティーン）」（AJP の大会。前はかっこの中の年代が落ちて、ジュニアとティーンが同じ「キッズ」になっていた。作業8 2026-12-31）
    s = re.sub(r'キッズ\s*[（(](ジュニア|ティーン|ピーウィー|マイティー?マイト|ジュブナイル)[）)]', r'\1', s)
    kg = (re.search(r'[（(]([^）)]*(?:kg|lb|ｋｇ)[^）)]*)[）)]', s, re.I) or [None, ''])[1]
    t = re.sub(r'[（(][^）)]*[）)]', '', s)
    t = re.sub(r'[■□●◆※\s　・/／]', '', t) if False else re.sub(r'[■□●◆\s　・]', '', t)
    fem = re.search(r'女子|女性|ウィメン|レディース|^女|ジュエルス|(?i:female|wom[ae]n|girls?)', t) or re.search(r'[（(]女子[）)]', s)   # 「白帯 ライトフェザー級（女子）」、DEEP X の「グラップリング ジュエルス」（女子の部）。前は女子が落ちて男子の区分に見えていた（作業H 2026-12-15 5回目）
    t2 = re.sub(r'女子|女性|ウィメン|レディース|男子|男性', '', t)
    age = ''
    if 'アダルトマスター' in t2:
        t2 = t2.replace('アダルトマスター', 'マスター')   # 2000年の JBJJF の結果の「青 アダルトマスター ガロ」（作業D 2026-12-14）
    t2 = t2.replace('アダルトシニア', 'シニア')   # 同じ2000年の「青 アダルトシニア プルーマ」
    for j, r in JAGE:
        m = re.search(f'(?:{r})(?:(\\d{{1,2}})(?![\\d.]|kg))?', t2)
        if m:
            age = j + (m.group(1) or '')
            if j == 'マスター' and m.group(1) and int(m.group(1)) >= 30:   # 「マスター36」（年齢で書いたもの）は「マスター2」
                age = j + str(MAGE.get(int(m.group(1)), int(m.group(1))))
            # 「ティーン2-3」「ジュニア3・ティーン1」のように年代がまたがる合同の区分（ブルテリアキッズオープンなど。作業F 2026-12-14）
            m2 = re.match(r'(?:-(\d)(?![\d.]|kg)|・?(ジュニア|ティーン|ピーウィー|キッズ|ミリン|インファンティウ)(\d))', t2[m.end():]) if m.group(1) else None   # 「ミリン2・インファンティウ1」（JJFJ。作業8 2026-12-30）
            if m2:
                age += ('-' + m2.group(1)) if m2.group(1) else ('・' + m2.group(2) + m2.group(3))
            # 「ミリン・インファンティウ白・黄帯」「プレミリン・ミリン白帯」（JJFJ のキッズの2つの年代の合同の区分）は、前は最初の年代だけになり、
            # 「ミリン白/黄帯」の区分と1つにまとまって優勝が2人に見えていた（作業8 2026-12-30）
            elif not m.group(1) and j in ('プレミリン', 'ミリン', 'インファンティウ'):
                m3 = re.match(r'(ミリン|インファンティウ|インファンチウ|ジュブナイル|ジュベニウ)(?!\d)', t2[m.end():])
                if m3:
                    age += '・' + ('インファンティウ' if m3.group(1).startswith('インファン') else 'ジュブナイル' if m3.group(1).startswith('ジュ') else m3.group(1))
            break
    belts = []
    t2 = re.sub(r'(?<=[白灰黄橙緑青紫茶黒])&(?=[白灰黄橙緑青紫茶黒])', '/', t2)   # 「女子/黒＆茶＆紫帯」は「黒/茶/紫帯」（前は最後の「紫帯」だけになっていた。作業H 2026-12-15 5回目）
    for m in re.finditer(r'((?:白|灰|黄|オレンジ|橙|緑|青|紫|茶|黒)(?:[/／・]?(?:白|灰|黄|オレンジ|橙|緑|青|紫|茶|黒))*)帯', t2):
        # 「茶黒帯」（区切りの無い合同の区分）は「茶/黒帯」にする（前は「黒帯」だけになっていた。作業H 2026-12-15）
        belts = '/'.join(re.findall(r'白|灰|黄|オレンジ|橙|緑|青|紫|茶|黒', m.group(1))).replace('橙', 'オレンジ'); break
    if not belts:
        # 2000年の JBJJF の結果のように「紫 アダルト ガロ」と、帯の字を書かずに色だけを頭に書いたもの（作業D 2026-12-14）
        m = re.match(r'^(白|灰|黄|オレンジ|橙|緑|青|紫|茶|黒)(?=アダルト|マスター|シニア|ジュブナイル|ジュベニウ|ジュベニール|ティーン|キッズ|ジュニア)', t2)
        # 「アダルト茶アブソルート」「マスター茶メイオペサード」のように、年代のすぐ後に色だけを書いたもの（作業H 2026-12-15 3回目）
        m = m or re.search(r'(?:アダルト|マスター\d?|シニア\d?)(白|青|紫|茶|黒)(?=アブソ|ガロ|プルーマ|ペナ|レー|メジオ|メイオ|ペサ|スーペル|スーパー|ルースター|フェザー|ライト|ミドル|ミディアム|ヘビー|ウルトラ|オープン)', t2)
        # 「ジュニア 灰」「ピーウィー 男女／灰」（レグナムなどのキッズの試合の区分。帯の字の無い色だけ。前は帯が落ちて、ほかの帯の区分と1つにまとまっていた。作業8 2026-12-30）
        m = m or re.search(r'(?:ジュニア|ピーウィー|ティーン|マイティーマイト|キッズ|プレミリン|ミリン|インファンティウ)\d?(?:男女)?[/／]?(白|灰|黄|オレンジ|橙|緑|青|紫|茶|黒)$', t2)
        if m:
            belts = m.group(1).replace('橙', 'オレンジ')
    belt = belts or ''
    lvl = next((x for x in ('プレビギナー', 'ビギナー', 'エキスパート', 'アドバンス', 'インターミディエイト', '初級', '中級', '上級') if x in t2), '')   # 初級・中級：白帯カーニバルなどのローカル大会（作業F 2026-12-14）
    # ADCC の日本の大会の「男子 プロフェッショナル -65.9kg」「男子 35歳以上 プロフェッショナル -65.9kg」は、前は「-65.9kg」だけになり、
    # プロと35歳以上の区分が同じ区分にまざって出ていた（優勝が2人など）。「プロフェッショナル」と「35歳以上」を残す（作業H 2026-12-15）
    if not lvl and 'プロフェッショナル' in t2:
        lvl = 'プロフェッショナル'
    if not age and (m := re.search(r'\d{2}歳以上', t2)):
        age = m.group(0)
    if not age and (m := re.search(r'\d{1,2}[〜~]\d{1,2}歳', t2)):   # ADCC の「男子 15〜18歳 ビギナー -65kg」
        age = m.group(0).replace('~', '〜')
    if not age and (m := re.search(r'(?<![\d.])(\d{1,2})(?:[-〜~](\d{1,2}))?[歳才](?!以上|以下|代)', t2)):   # 「白帯/8-9才」「白帯/10才」（NEWAZA WORLD OPEN 2012。作業8 2026-12-30）
        age = m.group(1) + ('〜' + m.group(2) if m.group(2) else '') + '歳'
    # 「キッズ柔術 8-9歳重量級」「キッズグラップリング 12歳重量級」（NRC）・「女子キッズ（キッズ3）」「女子キッズ（インファント）」（AJP）は、
    # 前は年齢が落ちて、ほかの年齢の同じ階級と1つにまとまっていた（作業8 2026-12-30）
    if age == 'キッズ' and (m := re.search(r'(?<![\d.])(\d{1,2})(?:[-〜~](\d{1,2}))?歳(?!以上|以下)', t2)):
        age = 'キッズ' + m.group(1) + ('〜' + m.group(2) if m.group(2) else '') + '歳'
    elif age == 'キッズ' and (m := re.search(r'[（(](キッズ\d|インファント)[）)]', s)):
        age = 'キッズ（' + m.group(1) + '）'
    # 「アダルト茶帯 146-160LBS」（マリアナスプロジャパン2018 の体重のポンドの区分。前は落ちて、茶帯の区分が1つになっていた。作業8 2026-12-30）
    lbs = (re.search(r'(\d{2,3}(?:-\d{2,3})?|\d{2,3}\+?)\s*LBS', s, re.I) or [None, ''])[1]
    if lbs and not kg:
        kg = lbs + 'lbs'
    # 同じ階級に部門がいくつもある大会（コンバットレスリングの「スタンドの部・グランドの部・3年未満の部」、「クラスA・B・C」、DEEP X の「リアルキング・フューチャーキング」など）は、
    # 部門の名前を残す（前は落ちて、1つの区分に優勝が何人もいるように見えていた。作業H 2026-12-15 3回目）
    ex, kgn = [], ''
    # 「小学5・6年の部」「小学生4-6」「中学生」「中学3年、高校1年の部」：前は落ちて、体重だけの区分になっていた（作業H 2026-12-15 5回目）
    if (not age or age == 'キッズ') and (m := re.search(r'(?:小学|中学|高校)[^\s-]*?年(?:[、,・/]?(?:小学|中学|高校)\d年)?(?=の部|\D|$)|小学生\d[-~〜]\d|小学校[高低中]学年|(?:小学|中学|高校)生', re.sub(r'[（(][^）)]*[）)]|\s', '', s))):
        age = m.group(0).replace('~', '〜')
    if not kg and (m := re.search(r'[（(]([0-9]{1,2})[）)]\s*$', s)):   # 2000年の第2回全日本の「青 アダルト ペナ（１３）」は、数字をそのまま後ろに残す。前は落ちて、1つの区分に優勝が何人もいるように見えていた（作業H 2026-12-15 5回目）
        kgn = m.group(1)
    if m := re.search(r'[（(](その\d|第\d部|ネイキッド|ジャケット)[）)]', s):
        ex.append(m.group(1))
    for r_, f_ in ((r'デスマッチトーナメント', lambda m: m.group(0)), (r'(スタンド|グランド|寝技)の部', lambda m: m.group(0)), (r'(?:競技歴)?([一二三四五1-5])年未満(?:の部)?', lambda m: str('一二三四五'.find(m.group(1)) + 1 or m.group(1)) + '年未満の部'),
                   (r'クラス([A-Ca-c])(?![a-z])', lambda m: 'クラス' + m.group(1).upper()), (r'チャレンジトーナメント|チャンピオンシップ|リアルキング|フューチャーキング|おやじクラス|エリート|プログレス', lambda m: m.group(0)), (r'ジャケット|ネイキッド', lambda m: m.group(0)),   # 修斗グラップリングの道着あり・なし
                   
                   (r'U-?(\d{2})(?!\d)', lambda m: 'U' + m.group(1)), (r'団体戦', lambda m: m.group(0)),
                   # 「抑え込みルール」（NRC のキッズ）・コンバットレスリングの「ベテラン1」「マスターA」は、前は落ちて、同じ階級のほかの部門と1つにまとまっていた（作業8 2026-12-30）
                   (r'抑え込みルール', lambda m: m.group(0)), (r'セクション\d', lambda m: m.group(0)), (r'(?<![A-Za-z])([AB])ルール', lambda m: m.group(1) + 'ルール'), (r'ベテラン(?:[1-9A-E](?![\d.]))?', lambda m: m.group(0)), (r'(?<=マスター)([A-C])(?![a-z])', lambda m: 'クラス' + m.group(1))):
        m = re.search(r_, t2)
        if m:
            ex.append(f_(m))
    wt = ''
    m = re.search(r'([^\d]*?)級', t2)
    seg = t2
    # 「オープンクラスライト」「オープンクラス（ヘビー）」「オープンヘビー」：体重で2つに分かれた無差別（作業D 2026-12-15）
    mo = re.search(r'(?:オープン(?:クラス)?|(?:アブソルート|無差別)級?)[\s　]*[（(]?[\s　]*(ライト|ヘビー|軽量級|重量級)(?!フェザー)', s)
    if mo:
        wt = 'オープンクラス ' + {'軽量級': 'ライト', '重量級': 'ヘビー'}.get(mo.group(1), mo.group(1))   # 「茶帯オープンクラス（軽量級）／（重量級）」（作業8 2026-12-30）
    elif re.search(r'帯\s*ライトオープン', s):   # 「アダルト黒帯ライトオープンクラス」
        wt = 'オープンクラス ライト'
    for j, r in JWT if not wt else []:
        if re.search(r, seg):
            wt = j; break
    if not wt and not kg:
        # 「75kg未満」「-67.0kg」「27.0kg以下級」のように、括弧に入っていない体重（作業D 2026-12-14。前は落ちていた）
        m = re.search(r'(?:[-~～+＋]\s*)?\d+(?:\.\d+)?\s*kg(?:未満|以下|以上|超)?', t2, re.I)   # 「+99kg」の「+」も残す（作業H 2026-12-15）
        if m:
            wt = m.group(0).replace('＋', '+')
    if not wt and '体重無制限' in t2:
        wt = '体重無制限'
    if not wt and not kg and (m := re.search(r'(?:軽中|軽重|軽|中|重)量級[A-D]?', t2)):   # 「女子紫茶黒帯 軽量級」「キッズ ミリン 中量級」
        wt = m.group(0)
    if wt and not kg and wt[-1:] in '級ス' and (m := re.search(r'(?:[-~～+＋]\s*)?\d+(?:\.\d+)?\s*kg(?:未満|以下|以上|超)?', re.sub(r'合計[^ ]*', '', t2), re.I)):
        kg = m.group(0).replace('＋', '+')   # 「フェザー級 -62kg」「ミドル（年代） 74kg」のように、階級の名前と体重が並ぶもの
    # 「キンダーガーテン白帯 ライト級 B」（SJJIF ワールド 2015〜2017年のキッズの、同じ階級の2つ目の山）は、前は「B」が落ちて1つ目の山と1つにまとまり、
    # 優勝が2人に見えていた（作業8 2026-12-30）
    if wt and wt.endswith('級') and (mb := re.search(r'級\s*([A-D])\s*$', s)):
        wt += ' ' + mb.group(1)
    if not (age or belt or wt):
        return s0
    if 'グラップリング' not in t2 and re.match(r'grap+l+ing', t2, re.I):   # 「GRAPLLING/マスター青帯/紫帯プルーマ級」（COPA DE SAITAMA。前は柔術の同じ区分とまざっていた。作業8 2026-12-30）
        t2 = 'グラップリング' + t2
    nogi = ('修斗グラップリング' if '修斗グラップリング' in t2 else 'Giグラップリング' if 'Giグラップリング' in t2 else 'グラップリング') if 'グラップリング' in t2 else 'ノーギ' if re.search(r'ノーギ|no-?gi', t2, re.I) else ''   # 道着とグラップリングを同じ大会で行うローカル大会（作業F 2026-12-14）
    if not nogi and re.search(r'[（(]ノーギ[）)]', s):   # 「ADCC部門（ノーギ） アダルトアドバンス」
        nogi = 'ノーギ'
    if 'パラ柔術' in t2:
        nogi = 'パラ柔術 ' + nogi
    # 「男女混合 ミリン・インファンティウ白・黄帯 -32kg」（JJFJ のキッズ）は、前は「男女混合」が落ちて男子の同じ区分と1つにまとまっていた（作業8 2026-12-30）
    head = nogi + ('男女混合' if ('男女混合' in t2 or re.search(r'男女[/／]', t2)) and not fem else '女子' if fem else '') + age + (belt + '帯' if belt else '') + lvl + ''.join('・' + x for x in ex)
    kg = kg or kgn
    return (head.lstrip('・') + (' ' + wt if wt else '') + (f'（{kg}）' if kg else '')).strip()


def div_ja(raw):
    s = str(raw or '').strip()
    if not s:
        return s
    # ADCC JAPAN の英語の区分（パラエストラのブログの写し「Male +18 Years Old (Intermediate) / -76 kg」・JBJJF の ADCC 予選の「Woman -59.9kg」）は、
    # 公式の日本語の区分（「男子 インターミディエイト -76kg」）と同じ書き方に（前は英語のまま別の区分になり、同じ入賞が2つ出ていた。作業8 2026-12-30）
    m = re.fullmatch(r'(Male|Female|Men|Women|Woman)\s*(?:\+?18\s*Years\s*Old\s*)?(?:\((Beginner|Intermediate|Professional|Pro|Advanced)\))?\s*/?\s*([-+]\s*\d+(?:\.\d+)?)\s*kg', s, re.I)
    if m:
        lv = {'beginner': 'ビギナー', 'intermediate': 'インターミディエイト', 'professional': 'プロフェッショナル', 'pro': 'プロフェッショナル', 'advanced': 'アドバンス'}.get((m.group(2) or '').lower(), '')
        return div_ja(('女子 ' if m.group(1).lower().startswith(('f', 'wo')) else '男子 ') + (lv + ' ' if lv else '') + m.group(3).replace(' ', '') + 'kg')
    m = re.fullmatch(r'Absolute\s+(Beginner|Intermediate|Professional|Pro|Advanced)\s*\+?18\s*Years\s*Old\s*\((Male|Female)\)\s*/\s*Open\s*Weight', s, re.I)
    if m:   # 同じ ADCC JAPAN の無差別（公式は「男子 インターミディエイト 体重無制限」。作業8 2026-12-30）
        lv = {'beginner': 'ビギナー', 'intermediate': 'インターミディエイト', 'professional': 'プロフェッショナル', 'pro': 'プロフェッショナル', 'advanced': 'アドバンス'}[m.group(1).lower()]
        return div_ja(('女子 ' if m.group(2).lower() == 'female' else '男子 ') + lv + ' 体重無制限')
    # Smoothcomp の英語の区分（PEACE CUP など。パラエストラのブログの写し）「Male Gi（大人男性ギ） / Blue / Master 4 (46+) / -70 kg (Feather)」
    # 「Boys Gi（キッズ男子） / Grey - Green / Teen / -73,0 kg」（前は日本語の字があるので帯・年代が落ちて「-70kg」だけになっていた。作業8 2026-12-31）
    m = re.fullmatch(r'(Male|Female|Men|Women|Boys|Girls|Mixed)\s*(No[\s-]*Gi|Gi)\s*(?:[（(][^)）]*[)）])?\s*/\s*([^/]+?)\s*/\s*([^/]+?)\s*/\s*([^/]+?)', s, re.I)
    if m and not re.search(r'[ぁ-んァ-ヶ一-龥]', m.group(3) + m.group(4) + m.group(5)):
        w = m.group(5)
        kg = re.search(r'([-+]\s*\d+(?:[.,]\d+)?)\s*kg', w, re.I)
        cls = re.sub(r'[-+]\s*\d+(?:[.,]\d+)?\s*kg', ' ', w, flags=re.I)
        age = re.sub(r'\b(IV|III|II|I)\b', lambda x: {'I': '1', 'II': '2', 'III': '3', 'IV': '4'}[x.group(1)], m.group(4))   # 「Teen I (13yrs)」「Junior III」
        e = ('Female ' if m.group(1).lower() in ('female', 'women', 'girls') else '') + age + ' ' + m.group(3) + ' ' + re.sub(r'[()]', ' ', cls)
        r = div_ja(e.strip() + (' (' + kg.group(1).replace(' ', '').replace(',', '.') + 'kg)' if kg else ''))
        return ('ノーギ' if 'no' in m.group(2).lower() else '') + r
    # 「キッズ男子ティーン III 灰帯」のローマ数字の年代（同じ PEACE CUP。作業8 2026-12-31）
    s = re.sub(r'(ピーウィー|ジュニア|ティーン|マイティー?マイト|ジュブナイル|マスター)\s*(III|II|IV|I)(?![A-Za-z])', lambda x: x.group(1) + {'I': '1', 'II': '2', 'III': '3', 'IV': '4'}[x.group(2)], s)
    if re.search(r'[ぁ-んァ-ヶ一-龥]', s):
        if '階級別' in s:
            # ジムの戦績に「アダルト紫帯 階級別 優勝」とだけあって階級が書かれていないもの。前は「アダルト紫帯」になり、同じ順位の無差別級の入賞と1つにまとまっていた（作業D 2026-12-15 11回目）
            r = ja_canon(s.replace('階級別', ' ').strip())
            return r if re.search(r'級|kg|クラス', r) else (r + ' 階級別').strip()
        return ja_canon(s)
    kg = (re.search(r'\(([^)]*(?:kg|lb)[^)]*)\)', s, re.I) or [None, ''])[1]
    # かっこの中が階級の名前だけのもの（bjj.space の写しの「Juvenile boys / -69 kg (Light) / White」）は階級として読む（前は落ちて「ジュブナイル白帯」だけになっていた。作業8 2027-01-01）
    t = re.sub(r'\(([^)]*)\)', lambda x: ' ' + x.group(1) + ' ' if re.fullmatch(r'\s*(?:rooster|light[\s-]*feather|feather|light|middle|medium[\s-]*heavy|heavy|super[\s-]*heavy|ultra[\s-]*heavy)\s*', x.group(1), re.I) else ' ', s)
    fem = re.search(r'\b(female|feminino|wom[ae]n)\b', t, re.I)
    # 「White Blue Purple」のように帯が並ぶもの（ASJJF の柔術甲子園などの合同の区分）は「白/青/紫帯」（作業D 2026-12-14。前は最初の帯だけ）
    _bs = sorted((m.start(), j) for j, r in EBELT for m in re.finditer(r, t, re.I))
    belt = '/'.join(dict.fromkeys(j for _, j in _bs))
    wt = next((j for j, r in EWT if re.search(r, t, re.I)), '')
    if s.endswith('..') and (_tk := re.search(r'([A-Za-z]+ [A-Za-z]+)\.\.$', s)):   # 「Light Fe..」は Light ではなく Light Feather
        _c = {j for n, j in EWTN if n.startswith(_tk.group(1).lower())}
        wt = _c.pop() if len(_c) == 1 else wt
    if not wt and s.endswith('..'):
        # 区分名が「… Fe..」のように途中で切れているもの：頭の字で1つに決まる階級だけ（「Li..」は Light と Light Feather のどちらか分からないので「ライトフェザー級かライト級」と書く）
        _tk = re.search(r'([A-Za-z]+)\.\.$', s)
        if _tk:
            _c = {j for n, j in EWTN if n.startswith(_tk.group(1).lower())}
            wt = _c.pop() if len(_c) == 1 else 'ライトフェザー級かライト級' if _tk.group(1) == 'Li' else _tk.group(1) + '..'   # 公式のページでも「Li..」で切れている（作業H 2026-12-15 3回目）
    age = ''
    if len(_ms := re.findall(r'\bmaster\s*(\d+)', t, re.I)) > 1:
        # 「Master 36 Master 41 Master 46」のように年代が並ぶ合同の区分（作業D 2026-12-14。前は最初の年代だけ）
        age = 'マスター' + '/'.join(dict.fromkeys(str(MAGE.get(int(x), int(x))) for x in _ms))
    elif m := re.search(r'\bmaster\s*(\d+)', t, re.I):
        age = 'マスター' + str(MAGE.get(int(m.group(1)), int(m.group(1))))
    elif re.search(r'\bmaster\b', t, re.I):
        age = 'マスター'
    elif m := re.search(r'\bsenior\s*(\d+)', t, re.I):
        age = 'シニア' + m.group(1)
    elif m := re.search(r'\bjuvenil(?:e)?\s*(\d(?![\d-]))?', t, re.I):
        age = 'ジュブナイル' + (m.group(1) or '')
    elif re.search(r'\b(adult|adulto)\b', t, re.I):
        age = 'アダルト'
    # ASJJF の2020〜2024年の大会のキッズの年代（前は Toddler・Kindergarten・Youth が落ちて「白帯 フェザー級」になり、Pre Teen・Junior Teen は
    # どちらも「ティーン」になって、別の年代の区分が1つにまざっていた。IBJJF の Mighty-Mite も。作業H 2026-12-15）
    elif re.search(r'\btoddler', t, re.I):
        age = 'トドラー'
    elif re.search(r'\bkindergarten', t, re.I):
        age = 'キンダーガーテン'
    elif m := re.search(r'\bmighty[\s-]*mite\s*(\d)?', t, re.I):
        age = 'マイティーマイト' + (m.group(1) or '')
    elif re.search(r'\bpre[\s-]*teen', t, re.I):
        age = 'プレティーン'
    elif re.search(r'\bjunior[\s-]*teen', t, re.I):
        age = 'ジュニアティーン'
    elif re.search(r'\byouth\b', t, re.I):
        age = 'ユース'
    elif m := re.search(r'\bteen\s*(\d)?', t, re.I):
        age = 'ティーン' + (m.group(1) or '')
    elif m := re.search(r'\bjunior\s*(\d)?', t, re.I):
        age = 'ジュニア' + (m.group(1) or '')
    elif m := re.search(r'\bpee[\s-]*wee\s*(\d)?', t, re.I):
        age = 'ピーウィー' + (m.group(1) or '')
    elif m := re.search(r'\b(infant|kids?|mirim|infantil)\s*(\d)?', t, re.I):
        age = 'キッズ' + (m.group(2) or '')
    if not (belt or wt or age):
        return s
    return (('女子' if fem else '') + age + (belt + '帯' if belt else '') + (' ' + wt if wt else '') + (f'（{kg}）' if kg else '')).strip()
