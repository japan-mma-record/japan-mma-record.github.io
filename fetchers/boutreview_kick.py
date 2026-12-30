"""公式サイトに結果の一覧が無いキックの団体・大会の試合結果を、BOUTREVIEW（www.boutreview.com）の「試合結果」の記事から取り込む（91回目）。

BOUTREVIEW は WordPress で、「試合結果」のカテゴリ（番号2、2018年からの約3,800件）の記事は
  https://www.boutreview.com/3/wp-json/wp/v2/posts?categories=2&per_page=50&page=N&_fields=date,link,title,content
で本文ごとまとめて取れる。記事の題名の頭（「KNOCK OUT 12.5 常葉（レポ）：…」「ホーストカップ 12.23 名古屋…」）で団体を決め、
下の PROMOS の団体の記事だけ読んで data/br_<フォルダ>/events.tsv（sb_id, date, name, venue, url）と
bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE・eFight と同じ形。build.py の「for SRCDIR, PKEY, EPRE, RULE, GYMOK in (...)」の一覧で取り込む）。

記事の形：
  アーネストホーストジムJAPAN「… HOOST CUP KINGS NAGOYA 5」      ← 大会名（日付の前の行）
  2018年12月23日(日/祝)　名古屋国際会議場 イベントホール           ← 日付と会場
  第11試合メインイベント　ISKA世界ムエタイSライト級タイトルマッチ3分5R
  〇大石駿介（OISHI GYM/ISKA世界ムエタイSライト級王者・王者）
  判定 3-0　48-47、49-46×2                                         ← 決まり手は2人の間か後ろ
  ×ウナイ・カロ［Unai Caro］（スペイン/ISKAムエタイヨーロッパSライト級王者・挑戦者)
勝者は名前の前の印（○〇◯◎＝勝ち、●×＝負け、△＝引き分け）だけで決める（推測しない）。
エキシビション・アマチュア・ジュニアの試合、アマチュアの大会は入れない。同じ日の同じ団体の記事（「結果」と「レポ」）は1つの大会にまとめる。
公式の取り込み（fetchers/knockout.py・hoostcup.py・nkb.py・jka.py）がある団体は、公式に無い年だけ（PROMOS の until）。

使い方: python3 fetchers/boutreview_kick.py [フォルダ ...]（空なら全部）
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
API = 'https://www.boutreview.com/3/wp-json/wp/v2/posts?categories=2&per_page=50&page={}&_fields=date,link,title,content'
# 題名の頭（正規表現）, data/ のフォルダ, 大会名が読めないときの名前, この日より前の大会だけ（公式の取り込みがある団体）
# build.py の一覧にも同じフォルダと団体のキーを書く
PROMOS = [
    (r'KNOCK OUT(?! MX)', 'br_knockout', 'KNOCK OUT', '2021-01-01'),
    (r'REBELS', 'br_rebels', 'REBELS', '2021-03-01'),   # 2021年1・2月の REBELS（1.11 New Year Festival・2.28 The FINAL）は KNOCK OUT 公式に無い（103回目）
    (r'ホーストカップ|HOOST CUP', 'br_hoostcup', 'HOOST CUP', '2022-12-01'),
    (r'新日本キック', 'br_shinnihon', '新日本キック', ''),
    (r'MAキック|MA日本キック', 'br_majkf', 'MA日本キック', ''),
    (r'J-NETWORK', 'br_jnetwork', 'J-NETWORK', ''),
    (r'NKB', 'br_nkb', 'NKB', '2019-01-01'),
    (r'ジャパンキック', 'br_jka', 'ジャパンキック', '2019-01-01'),
    (r'INNOVATION', 'br_innovation', 'INNOVATION', ''),
    (r'KHAOS', 'br_khaos', 'KHAOS', ''),
    (r'K-1甲子園', 'br_k1koshien', 'K-1甲子園', ''),
    (r'BOM\b', 'br_bom', 'BOM', ''),
    (r'スック・ワンキントーン', 'br_suk', 'スック・ワンキントーン', ''),
    (r'KING OF STRIKERS|KOS\s', 'br_kos', 'KING OF STRIKERS', ''),   # 題名が「KOS 9.21 アクロス福岡」の記事も（111回目）
    (r'KPKB|九州プロキック', 'br_kpkb', '九州プロキック', ''),
    (r'全日本キックボクシング協会', 'br_zennihon', '全日本キックボクシング協会', ''),
    (r'ムエローク', 'br_muaylok', 'ムエローク', ''),
    (r'ムエタイオープン', 'br_mtopen', 'ムエタイオープン', ''),
    (r'蹴拳', 'br_shuken', '蹴拳', ''),
    (r'NO KICK NO LIFE', 'br_nknl', 'NO KICK NO LIFE', ''),
    (r'聖域', 'br_seiiki', '聖域', ''),
    (r'S-BATTLE', 'br_sbattle', 'S-BATTLE', ''),
    # 92回目に足した：地方・小さいキックの大会（題名の頭）
    (r'KODO', 'br_kodo', 'KODO', ''),
    (r'Stand up|STAND UP', 'br_standup', 'Stand up', ''),
    (r'XSTREAM', 'br_xstream', 'XSTREAM', ''),
    (r'MuayThai Super Fight|スック・ワンチャイ・ムエタイスーパーファイト', 'br_mtsf', 'MuayThai Super Fight', ''),
    (r'野良犬祭', 'br_norainu', '野良犬祭', ''),
    (r'LEGION', 'br_legion', 'LEGION☆JAPAN', ''),
    (r'チャクリキ', 'br_chakuriki', 'チャクリキ', ''),
    (r'STRIKE NEXUS', 'br_strikenexus', 'STRIKE NEXUS', ''),
    (r'静岡キック', 'br_shizuokakick', '静岡キック', ''),
    (r'ジャパンカップキック', 'br_jcupkick', 'ジャパンカップキック', ''),
    (r'AJKN', 'br_ajkn', 'AJKN', ''),
    (r'いぶすキック', 'br_ibusukick', 'いぶすキック', ''),
    (r'OCEANS', 'br_oceans', 'OCEANS', ''),
    (r'RKS GOLD RUSH|RKSゴールドラッシュ', 'br_rks', 'RKS GOLD RUSH', ''),   # 「RKSゴールドラッシュ」の題名も（109回目）
    # 108回目に足した：これまで一度だけ手で読んでいた団体（年明けからも毎週入るように）
    (r'BOUT\s', 'br_bout', 'BOUT', ''),
    (r'広島キックボクシング協会|HKF\b', 'br_hkf', 'HKF', ''),
    (r'PRO-KARATEDO達人', 'br_tatsujin', 'PRO-KARATEDO達人', ''),
    (r'GLADIATOR KICK', 'br_gladiatorkick', 'GLADIATOR KICK', ''),
    (r'BURST', 'br_burst', 'BURST', ''),
    (r'GOAT\s|キックボクシングフェス', 'br_kbfes', 'キックボクシングフェス', ''),
    # 109回目に足した：BOUTREVIEW の試合結果の記事の一覧（3,796本）と照らし、このサイトに試合が無かった大会
    (r'Road to RWS|RWS JAPAN', 'br_rws', 'Road to RWS', ''),
    (r'ZAIMAX', 'br_zaimax', 'ZAIMAX MUAYTHAI', ''),
    (r'KORAKUEN JAMBULL', 'br_jambull', 'KORAKUEN JAMBULL', ''),
    (r'NEW GATE', 'br_newgate', 'NEW GATE', ''),
    (r'TWO ?FC', 'br_twofc', 'TWOFC', ''),
    (r'大和\s', 'br_yamato', '大和', ''),
    (r'GAINA魂', 'br_gaina', 'GAINA魂', ''),
    (r'PRINCE REVOLUTION', 'br_prince', 'PRINCE REVOLUTION', ''),
    # 111回目：BOUTREVIEW の試合結果の記事の一覧（3,796本）と大会名で照らし、このサイトに無かった TENKAICHI（沖縄・群馬）の2018〜2020年の6大会
    (r'TENKAICHI', 'br_tenkaichi', 'TENKAICHI', ''),
]
SKIP_HEAD = r'Amateur|AMATEUR|エキシ|アマチュア|ジュニア|JUNIOR|キッズ|U-?1\d|Jr\.?|柔術|グラップリング|MMA|総合|空手交流戦|グローブ空手|オヤジファイト'
MK = {'○': 'w', '〇': 'w', '◯': 'w', '◎': 'w', '●': 'l', '×': 'l', '✕': 'l', '△': 'd', '―': 'n'}   # 「―」はノーコンテストの印（KPKB、111回目）
HEAD = re.compile(r'^(?:\[[A-Z ]+\]\s*)?(?:▼\s*|※)?第\s*\d+\s*試合|^▼|^(?:W|ダブル|トリプル)?(?:メインイベント|セミファイナル)\s*第\s*\d+\s*試合|^(?:W|ダブル|トリプル)?(?:メインイベント|セミファイナル)\s*(?:第\s*\d+\s*試合)?\s*\d*\s*[(（]\s*第\s*\d+\s*試合')   # 「ダブルメインイベント第1試合（第10試合）」（110回目）   # 「メインイベント(第16試合)」（103回目）
METH = re.compile(r'^(再?延長|負傷|本戦)?\s*(?:(?<=延長)\s*\d?\s*R)?\s*(判定|T?KO|反則|失格|ドクター|ドロー|引き?分|無効|ノーコンテスト|一本|\d+\s*R\s*\d|\d+\s*R\s*(?:T?KO|判定|一本)|\d+\s*ラウンド\s*(?:T?KO|一本))')   # 「1R KO」「4R 判定0-3」（KING OF STRIKERS。103回目）


def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=90).read().decode('utf-8', 'replace')
        except Exception as ex:
            if '400' in str(ex):   # ページの終わり（rest_post_invalid_page_number）
                return ''
            time.sleep(8)
    return None


def body_lines(content):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', content, flags=re.S | re.I)
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', t, flags=re.I)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    out = []
    for x in t.split('\n'):
        x = unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip()
        if x and 'adsbygoogle' not in x:
            out.append(x)
    return out


def fighter(x):
    x = re.sub(r'^(?:暫定)?(?:王者|挑戦者)\s+(?=[○〇◯◎●×✕△―])', '', x)   # 「王者 ○中島龍之介(…)」「挑戦者 ×…」（KPKB の記事、111回目）
    if re.match(r'^[-－ー]\s*[^\s\d-].*\(', x) and len(x) <= 60:
        x = '―' + x[1:]   # 無効試合の印は「-」のこともある（120回目）
    m = re.match(r'^([○〇◯◎●×✕△―])\s*(.+?)\s*(?:\((.*)\)?)?\s*$', x)
    if not m:
        return None
    import shootboxing
    from rise import norm_name
    name = norm_name(re.sub(r'\s*\(.*$', '', m[2])).lstrip('○〇◯◎●×✕△― ')
    if not name or len(name) > 30 or '。' in name:
        return None
    g = m[3] or ''
    if g.count(')') > g.count('('):   # 「(渡辺ジム/山梨) / INNOVATION・S.ウェルター級9位」→ 外側のかっこの中だけ（110回目）
        dep = 0
        for k, ch in enumerate(g):
            if ch == '(':
                dep += 1
            elif ch == ')':
                if dep == 0:
                    g = g[:k]   # 中のかっこ（「(NEXT LEVEL渋谷/元LPNJ(ルンピニー日本)…王者)」）は飛ばして、外側の閉じかっこまで
                    break
                dep -= 1
    g = re.sub(r'(?:^|\s*/\s*)\d+(?:\.\d+)?\s*kg\s*$', '', g.strip())   # 「OISHI GYM/52.5kg」の計量の体重（110回目）
    g = re.sub(r'\s*/\s*(北海道|青森|岩手|宮城|秋田|山形|福島|茨城|栃木|群馬|埼玉|千葉|東京|神奈川|新潟|富山|石川|福井|山梨|長野|岐阜|静岡|愛知|三重|滋賀|京都|大阪|兵庫|奈良|和歌山|鳥取|島根|岡山|広島|山口|徳島|香川|愛媛|高知|福岡|佐賀|長崎|熊本|大分|宮崎|鹿児島|沖縄)\s*$', '', g)
    gym = shootboxing.gym(g)
    if re.search(r'級|王者|位$|選抜', gym):
        gym = ''
    return MK[m[1]], name, gym


def vs_fighter(x):
    """「斉藤 力毅(武心剛術会)さいとう・りきたか」「国本 哲太(36歳)(ELEVEN)くにもと てつた」→ (名前, 所属)"""
    from rise import norm_name
    x = re.sub(r'[ぁ-ゖー・\s]+$', '', x).strip()   # 後ろの読み（ひらがな）
    groups = [g for g in re.findall(r'\(([^()]*)\)', x) if not re.fullmatch(r'\d+歳', g.strip())]
    name = norm_name(re.sub(r'\s*\(.*$', '', x)).strip()
    if not name or len(name) > 30 or '。' in name or re.search(r'試合|kg|級|勝者', name):
        return None
    import shootboxing
    gym = shootboxing.gym(re.sub(r'※.*$', '', groups[-1])) if groups else ''   # 「TEAM TEPPEN※アマチュア…優勝」（111回目）
    if gym.lower() == 'free':
        gym = ''
    return name, gym


VS_SECTION = re.compile(r'プロマッチ|OPEN THE|MASTERS|マスターズ|セミプロ|アマチュア|アマ\b|ジュニア|キッズ|エキシ')


def add_vs(lines):
    """「第N試合 …」の見出しのすぐ後に「名前(所属)」が2行、その次が「勝者 名字 決まり手」の形（BOUT（札幌）の記事、111回目）は、
    2人の間に「VS」の行を入れて parse_vs で読めるようにする"""
    out, i = [], 0
    while i < len(lines):
        out.append(lines[i])
        if (i + 3 < len(lines) and re.match(r'^第\s*\d+\s*試合', lines[i]) and lines[i + 3].startswith('勝者')
                and vs_fighter(lines[i + 1]) and vs_fighter(lines[i + 2])):
            out += [lines[i + 1], 'VS', lines[i + 2]]
            i += 3
        else:
            i += 1
    return out


def parse_vs(lines):
    """「名前(所属)／VS／名前(所属)／勝者 名字 決まり手」の形の記事（NEW GATE・TWO FC の記事提供の結果、110回目）。
    勝者は「勝者」の後の名前が片方の選手の名前の頭（または全部）に当たるときだけ。区切りの見出しが「プロマッチ」以外
    （OPEN THE NEWGATE MATCH・MASTERS・セミプロ・アマチュア・ジュニアなど）の試合は入れない"""
    from rise import parse_method, norm_name
    lines = add_vs(lines)
    bouts, section, last = [], '', 0
    for i, x in enumerate(lines):
        if x.upper() != 'VS' or i < 1 or i + 2 >= len(lines):
            continue
        f1, f2 = vs_fighter(lines[i - 1]), vs_fighter(lines[i + 1])
        if not f1 or not f2:
            continue
        head = [y for y in lines[last:i - 1] if len(y) <= 60 and '。' not in y and not re.search(r'\d{4}年\s*\d+月', y)]
        if any(re.match(r'第\s*\d+\s*試合', y) for y in head):
            head = head[max(k for k, y in enumerate(head) if re.match(r'第\s*\d+\s*試合', y)):]
        for y in head:
            if VS_SECTION.search(y):
                section = y
            elif re.match(r'第\s*\d+\s*試合', y):
                section = ''
        last = i + 2
        wl = None
        for k in range(i + 2, min(i + 5, len(lines))):
            if lines[k].startswith('勝者'):
                wl = k
                break
        if wl is None:
            continue
        last = wl + 1
        title = ' '.join(head[-3:])
        if (section and ('プロマッチ' not in section or 'セミプロ' in section)) or re.search(r'エキシ|アマチュア|ジュニア|キッズ|MASTERS|セミプロ', title):
            continue
        rest = re.sub(r'^勝者\s*', '', lines[wl])
        tok = re.split(r'\s', rest, 1)
        wname = norm_name(tok[0])
        meth = tok[1].strip() if len(tok) > 1 else ''
        if not meth and wl + 1 < len(lines):
            meth, last = lines[wl + 1], wl + 2
        hit = [n for n, (nm, g) in ((1, f1), (2, f2)) if wname and (nm == wname or nm.startswith(wname))]
        if len(hit) != 1:
            continue
        meth = re.sub(r'(\d+)\s*ラウンド\s*', r'\1R', meth)   # 「KO 1ラウンド1分55秒」（BOUT の記事、111回目）
        m = re.match(r'^(\d+)\s*R\s*(?:(\d+)\s*分)?\s*(\d+)\s*秒\s*(T?KO|一本)', meth)
        if m:
            meth = f'{m[4]} {m[1]}R{m[2] or 0}分{m[3]}秒'
        meth = re.sub(r'^判定\s*(\d-\d)\s*\(延長\)', r'延長判定\1', meth)
        if not METH.match(meth):
            continue
        method, rd, tm = parse_method(meth, title)
        mno = re.search(r'第\s*(\d+)\s*試合', title)
        bouts.append({'match_no': mno[1] if mno else '', 'label': '', 'title': title,
                      'fighter1': f1[0], 'gym1': f1[1], 'fighter2': f2[0], 'gym2': f2[1], 'winner': str(hit[0]),
                      'method': method, 'round': rd, 'time': tm, 'video': ''})
    return bouts


ONE_LINE = re.compile(r'^([○〇◯◎●×✕△])\s*(.+?)\s*(?:【(.+?)】|\s+VS\s+)\s*([○〇◯◎●×✕△])\s*(.+?)(?:\s+(\S.*))?$')


def loose_meth(m, n1, n2):
    """「3-0で椋橋の判定勝利」→「判定3-0」、「角田3R 1:18 KO勝利」→「KO 3R1分18秒」、「1R 1’53” KO(…)」はそのまま（110回目）"""
    m = (m or '').strip()
    k = re.match(r'^(\d)-(\d)で.*判定(?:勝利|勝ち)', m)
    if k:
        return '判定%d-%d' % (max(int(k[1]), int(k[2])), min(int(k[1]), int(k[2])))
    k = re.search(r'(\d+)\s*R\s*(\d+)\s*[:：’\'′]\s*(\d+)\S*\s*(T?KO|一本)', m)
    if k and not re.match(r'^\d+\s*R', m):
        return f'{k[4]} {k[1]}R{k[2]}分{k[3]}秒'
    return m


def parse_loose(lines):
    """「第N試合」の見出しの無い記事（BOUT・INNOVATION・野良犬祭・STRIKE NEXUS・PRO-KARATEDO達人の記事提供の結果など、110回目）。
    ①印つきの選手の行が2行続く（「○名前(所属)」「×名前(所属)」）、その後の2行のうちに決まり手、②1行に2人（「○名前(所属)【判定3-0】×名前(所属)」
    「○名前(所属) VS ×名前(所属) 3-0で名前の判定勝利」）。見出しは選手の行のすぐ前の行。勝者は印だけで決める"""
    from rise import parse_method, norm_name
    import shootboxing
    bouts, i = [], 0
    while i < len(lines):
        x = lines[i]
        head = lines[i - 1] if i > 0 and len(lines[i - 1]) <= 80 and '。' not in lines[i - 1] else ''
        one = ONE_LINE.match(x)
        f1 = f2 = None
        meth, nxt = '', i + 1
        if one:
            f1 = fighter(one[1] + one[2])
            f2 = fighter(one[4] + one[5])
            meth = loose_meth(one[3] or one[6] or '', '', '')
        elif i + 1 < len(lines) and fighter(x) and fighter(lines[i + 1]) and not (i > 0 and fighter(lines[i - 1])):
            f1, f2 = fighter(x), fighter(lines[i + 1])
            nxt = i + 2
            for k in range(i + 2, min(i + 4, len(lines))):
                if METH.match(loose_meth(lines[k], '', '')):
                    meth, nxt = loose_meth(lines[k], '', ''), k + 1
                    if meth.startswith('本戦') and k + 1 < len(lines) and lines[k + 1].startswith('延長') and METH.match(lines[k + 1]):
                        meth, nxt = lines[k + 1], k + 2   # 「本戦3R 判定0-1」の次の行の「延長1R 2:27 KO」が結果（TENKAICHI の記事、111回目）
                    break
        kids = re.search(r'(?<![\d.])(?:[1-3]\d|4[0-5])(?:\.\d+)?\s*kg', head) and not re.search(r'女子|ミネルヴァ', head)   # 45kg 以下は子どもの試合
        if not f1 or not f2 or not meth or not METH.match(meth) or re.search(SKIP_HEAD + r'|アルティメットボクシング|トライアウト', head) or kids or re.search(r'エキシ|アマチュア|勝敗な|不戦|中止', meth):
            i += 1
            continue
        (k1, n1, g1), (k2, n2, g2) = f1, f2
        winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
        if k1 == k2 and re.search(r'無効|ノーコンテスト', meth):
            winner = 'nc'   # 無効試合（120回目）
        if not winner:
            i += 1
            continue
        mt = re.sub(r'\s*※.*$', '', meth)
        _ext = re.search(r'延長\s*(?:\d+\s*R\s*)?(?:判定|T?KO)\s*\S+', mt)
        if _ext and not mt.startswith('延長'):
            mt = _ext[0]   # 「判定1−1(…)延長判定0−3(…)」の1行は延長の結果（KPKB の記事、111回目）
        mt = re.sub(r'^(\d+)\s*R\s*(\d+)\s*[’\'′:]\s*(\d+)\s*[”"″′]*\s*(T?KO|一本|反則|失格|ドクターストップ)', r'\4 \1R\2分\3秒', mt)
        mt = re.sub(r'^(\d+)\s*R\s*(判定.*)$', r'\2', mt)
        mt = re.sub(r'^(延長|本戦)?\s*\d+\s*R\s*判定\s*', r'\1判定', mt)   # 「延長1R判定 0-3(…)」→「延長判定0-3(…)」
        mt = re.sub(r'^延長\s*(\d+)\s*R\s*(\d+)\s*[’\'′:]\s*(\d+)\s*[”"″′]*\s*(T?KO|一本)', r'\4 \1R\2分\3秒', mt)   # 延長の KO の R は延長の中の R なので下で外す
        method, rd, tm = parse_method(mt, head)
        if '判定' in method and not tm:
            rd = ''   # 「判定0-2(…)Tomo1R右フックでダウンあり」のダウンの R を判定の R にしない（111回目）
        if meth.startswith('延長') and not re.search('判定', method):
            rd, tm = '', ''   # 延長の中の R・時間は試合全体の R・時間と違うので入れない
            method = method if method.startswith('延長') else '延長' + method if method else method
        if winner == 'nc':
            method = '無効試合'
        if winner == 'draw' and method in ('', 'ドロー', '判定'):
            method = '引き分け'
        bouts.append({'match_no': '', 'label': '', 'title': head, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2,
                      'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
        i = nxt
    return bouts


def fix_year(d, posted):
    """記事の本文の年の書き違い（2022年3月13日の大会の記事に「2021年3月13日」）を、記事を出した日の年に直す。
    本文の日付が記事を出した日より60日以上前で、年だけ記事の年にすると記事を出した日の0〜14日前になるときだけ直す。"""
    import datetime
    try:
        a, p = datetime.date.fromisoformat(d), datetime.date.fromisoformat(posted[:10])
        b = a.replace(year=p.year)
    except ValueError:
        return d
    if (p - a).days > 60 and 0 <= (p - b).days <= 14:
        return b.isoformat()
    return d


def jp_res(x):
    """文章で書いた決まり手（静岡キックの記事など、112回目）：「2RD、MASATOのKO勝利」「1ラウンド、浅岡のKO勝ち」→「KO 2R」、
    「2-0で雅也の判定勝ち」→「判定2-0」。勝者は○×の印で決める"""
    m = re.match(r'^(\d+)\s*(?:RD|R|ラウンド)\s*[、,]\s*\S+?の\s*(T?KO)\s*勝[ちり利]', x)
    if m:
        return f'{m[2]} {m[1]}R'
    m = re.match(r'^(\d+)\s*R\s*[:：]\s*(T?KO)\s*勝ち?\s*[(（]\s*\d+\s*R\s*[:：]\s*(?:(\d+)\s*分)?\s*(\d+)\s*秒', x)   # 「2R:KO勝ち(2R:2分15秒)」（楠誠会館の記事）
    if m:
        return f'{m[2]} {m[1]}R{m[3] or 0}分{m[4]}秒'
    m = re.match(r'^((?:延長)?判定)\s*[:：]\s*勝ち\s*(\d-\d)', x)   # 「判定:勝ち 0-3」（楠誠会館の記事。前は「判定1-0」と読んでいた）
    if m:
        return m[1] + m[2]
    m = re.match(r'^(\d-\d)\s*で\s*\S+?の\s*判定勝[ちり利]', x)
    if m:
        return '判定' + m[1]
    return x


def paren_meth(x):
    """かっこで書いた決まり手（PRO-KARATEDO達人の記事など、110回目）：「(4R0分43秒、TKO)」→「TKO 4R0分43秒」、「(判定3-0)※50-46、…」→「判定3-0」、
    「(2R負傷判定3-0)」→「負傷判定3-0」、「(1-0ドロー)」→「ドロー1-0」。それ以外はそのまま"""
    m = re.match(r'^[\[〔]\s*([^\]〕]*?)\s*(?:※[^\]〕]*)?[\]〕]', x)   # 「[3R判定 3-0 ※30-29(×3)]」「〔1R3分00秒 TKO〕」「[3Rドロー 0-1 ※…]」（ZAIMAX の記事、111回目）
    if m:
        y = re.sub(r'^\d+\s*R\s*(?=判定|ドロー)', '', m[1])
        y = re.sub(r'^ドロー\s*(\d-\d)$', r'ドロー\1', y)
        return re.sub(r'^(\d+)\s*R\s*(\d+)\s*分\s*(\d+)\s*秒\s*(T?KO|一本|反則|失格)$', r'\4 \1R\2分\3秒', y)
    m = re.match(r'^\(\s*(\d+)\s*R\s*(\d+)分(\d+)秒\s*[、,]\s*(T?KO|一本)\s*\)', x)
    if m:
        return f'{m[4]} {m[1]}R{m[2]}分{m[3]}秒'
    m = re.match(r'^\(\s*(?:\d+\s*R\s*)?((?:延長|負傷|本戦)?判定\s*\d-\d)\s*\)', x)
    if m:
        return m[1]
    m = re.match(r'^\(\s*(\d-\d)\s*ドロー\s*\)', x)
    if m:
        return 'ドロー' + m[1]
    return x


def parse(lines, loose=True):
    """記事の行 → (大会, 試合)。loose=False のときは見出しの無い形（parse_loose）を読まない"""
    from rise import parse_method
    ev = {'date': '', 'name': '', 'venue': ''}
    for i, x in enumerate(lines[:40]):
        m = re.match(r'^(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(?:\([^)]*\))?\s*(.*)$', x)
        if m:
            ev['date'] = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            ev['venue'] = re.sub(r'^[・\s]+', '', m[4]).strip()
            if len(ev['venue']) > 60 or '。' in ev['venue']:
                ev['venue'] = ''
            if i > 0 and len(lines[i - 1]) <= 80 and '。' not in lines[i - 1] and 'GYM VILLAGE' not in lines[i - 1]:
                nm = lines[i - 1]
                q = re.search(r'[『「]([^』」]+)[』」]', nm)
                ev['name'] = (q[1] if q else nm).strip()
            break
    bouts = []
    blocks, cur = [], None
    for x in lines:
        if HEAD.match(x):
            cur = [x]
            blocks.append(cur)
        elif cur is not None:
            cur.append(x)
    for blk in blocks:
        head = re.sub(r'^▼\s*', '', blk[0]).strip()
        if re.search(SKIP_HEAD, head):   # 「空手交流戦」は子どもの空手の試合（99回目）
            continue   # キックの大会の中の柔術・MMA の試合も入れない
        if len(blk) > 1 and not fighter(blk[1]) and re.search(r'アマチュア|1分30秒|2分2R', blk[1]):
            continue   # 見出しの次の行がアマチュアのルール（「58kg最強決定:1DAYトーナメント:決勝戦 2分2R」、112回目）
        fs, meth = [], ''
        for x in blk[1:12]:
            if re.match(r'^(?:試合)?中止|^不戦', x) and not meth:
                fs = []   # 「―名前」2人の後の「中止」：その試合は無く、次の行からは別の試合（見出しの無いオープニングファイトなど。111回目）
                continue
            f = fighter(x)
            if f:
                fs.append(f)
                if len(fs) == 2 and meth:
                    break
                continue
            x = paren_meth(jp_res(x))
            if fs and not meth and METH.match(x):
                meth = x
                if len(fs) == 2:
                    break
        if len(fs) < 2 or not meth:
            continue
        (k1, n1, g1), (k2, n2, g2) = fs[:2]
        if re.search(r'エキシ|アマチュア|勝敗な|不戦|中止', meth):
            continue
        winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
        if re.search(r'無効|ノーコンテスト', meth) and k1 == k2:
            winner = 'nc'
        if not winner:
            continue
        mt = re.sub(r'\s*※.*$', '', meth)
        _ext = re.search(r'延長\s*(?:\d+\s*R\s*)?(?:判定|T?KO)\s*\S+', mt)
        if _ext and not mt.startswith('延長'):
            mt = _ext[0]   # 「判定1−1(…)延長判定0−3(…)」の1行は延長の結果（KPKB の記事、111回目）
        # INNOVATION（山梨）の記事の形（110回目）：「1ラウンドTKO 1’17″・ローキックで…」「判定=0-3(28‐30 28‐30 28‐29)」
        mt = re.sub(r'^(\d+)\s*ラウンド\s*(T?KO|一本)\s*(\d+)\s*[’\'′]\s*(\d+).*$', r'\2 \1R\3分\4秒', mt)
        mt = re.sub(r'^((?:延長|負傷|本戦)?判定)\s*=\s*', r'\1 ', mt)
        # 「1R 2’38” KO」「4R 1'34\" TKO」の形 → 「KO 1R2分38秒」
        mt = re.sub(r'^(\d+)\s*R\s*(\d+)\s*[’\'′]\s*(\d+)\s*[”"″]?\s*(T?KO|一本|反則|失格|ドクターストップ)', r'\4 \1R\2分\3秒', mt)
        mt = re.sub(r'^(T?KO)\s*(\d+)\s*R\s*(\d+)分(\d+)秒', r'\1 \2R\3分\4秒', mt)
        mt = re.sub(r'^(T?KO|一本)\s*(\d+)\s*R\s*(\d+)\s*[:：]\s*(\d+)', r'\1 \2R\3分\4秒', mt)   # 「TKO 3R1:08 ハイキック」（ムエロークの記事、111回目）
        mt = re.sub(r'^(\d+)\s*R\s*(T?KO|一本)\s*$', r'\2 \1R', mt)   # 「1R KO」→「KO 1R」（時間は書かれていない。103回目）
        mt = re.sub(r'^(\d+)\s*R\s*(判定.*)$', r'\2', mt)   # 「4R 判定0-3」（延長の判定。ラウンド・時間は入れない）
        method, rd, tm = parse_method(mt, head)
        if not rd:
            r2 = re.search(r'(\d+)\s*R', mt)
            rd = r2[1] if r2 and not method.startswith('判定') else ''
        if winner == 'draw' and method in ('', 'ドロー', '判定'):
            method = '引き分け'
        mno = re.search(r'[(（]\s*第\s*(\d+)\s*試合', head) or re.search(r'第\s*(\d+)\s*試合', head)
        rest = re.sub(r'^第\s*\d+\s*試合\s*', '', head)
        lab = re.match(r'^(メインイベント|セミファイナル|ダブルメインイベント)', rest)
        bouts.append({'match_no': mno[1] if mno else '', 'label': lab[1] if lab else '', 'title': rest,
                      'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    if not bouts:
        bouts = parse_vs(lines)
    if not bouts and loose:
        bouts = parse_loose(lines)
    if not bouts and loose:
        bouts = parse_res(lines)
    return ev, bouts


RES_HEAD = re.compile(r'\d分\s*\d+\s*(?:R|ラウンド)')


def res_winner(rest, names):
    """「勝者」の後ろの文字 → (勝った選手の番号, 残り)。名前（全部か頭の2文字以上）が rest の頭に当たる選手が1人だけのとき"""
    rest = rest.strip()
    hits = []
    for n, nm in enumerate(names, 1):
        nm = nm.replace(' ', '')
        k = len(nm)
        while k >= 1 and not rest.startswith(nm[:k]):
            k -= 1
        if k >= 2 or (k >= 1 and (k == len(nm) or rest[k:k + 1] in ('', ' ', '('))):   # 1文字の名字「勝者 林」は後ろが切れているときだけ
            hits.append((n, k))
    if len(hits) != 1:
        return None, ''
    return hits[0][0], rest[hits[0][1]:].strip()


def parse_res(lines):
    """見出し／（ルールの行）／名前(所属)／名前(所属)／結果の行 の形（KING OF STRIKERS・BOUT（札幌）の記事、111回目）。
    結果の行は「5R判定3-0 勝者 崎野」「1R KO *左肘 勝者 JOH」「勝者愛翔判定(2-1)」「勝者谷岡TKO3R37秒」「3R判定1-1 ドロー」「ドロー(麓1-0)」。
    勝者は「勝者」の後ろの名前（全部か頭の2文字以上）が片方の選手だけに当たるときだけ。見出しは「第N試合」か「…3分3R」の行"""
    lines = [x.lstrip('\ufeff').strip() for x in lines]
    isno = [bool(re.match(r'^第\s*\d+\s*試合', x)) for x in lines]
    heads = [i for i, x in enumerate(lines) if len(x) <= 80 and '。' not in x
             and (isno[i] or (RES_HEAD.search(x) and not (i > 0 and isno[i - 1])))]   # 「第N試合」のすぐ次のルールの行は同じ見出し
    bouts = []
    for j, h in enumerate(heads):
        end = heads[j + 1] if j + 1 < len(heads) else min(len(lines), h + 12)
        blk = lines[h:end]
        fs, res, title = [], None, []
        for k, x in enumerate(blk):
            if k == 0 or (not fs and len(x) <= 60 and '(' not in x and '（' not in x and RES_HEAD.search(x)):
                title.append(x)
                continue
            if re.search(r'勝者|ドロー', x) and len(x) <= 50 and '。' not in x:
                res = x
                break
            if '。' in x or len(x) > 120:
                break
            f = vs_fighter(re.sub(r'\[[^\]]*\]', '', x)) if re.search(r'[(（]', x) else None
            if f:
                fs.append(f)
            elif x.strip():
                if fs:
                    break
                title.append(x)
        title = ' '.join(title)
        if len(fs) != 2 or not res or re.search(SKIP_HEAD, title):
            continue
        res = unicodedata.normalize('NFKC', res).replace('*', ' ')
        if '勝者' in res:
            pre, rest = res.split('勝者', 1)
            w, rest = res_winner(rest, [fs[0][0], fs[1][0]])
            if not w:
                continue
            winner, mt = str(w), (pre + ' ' + rest).strip()
        else:
            winner, mt = 'draw', res
        method, rd, tm = '', '', ''
        m = re.search(r'判定\s*\(?\s*(?:\D{0,6}?)(\d-\d)', mt)
        if m:
            method = ('延長判定' if '延長' in mt or 'EX' in mt else '判定') + m[1]
        elif re.search(r'(?<![A-Z])(T?KO)', mt):
            method = re.search(r'(?<![A-Z])(T?KO)', mt)[1]
        elif winner == 'draw':
            method = 'ドロー'
        m = re.search(r'(\d+)\s*(?:R|ラウンド)\s*(?:(\d+)\s*分)?\s*(\d+)\s*秒', mt)
        if m:
            rd, tm = m[1], f'{int(m[2] or 0)}:{int(m[3]):02d}'
        elif method in ('KO', 'TKO'):
            m = re.search(r'(\d+)\s*(?:R|ラウンド)', mt)
            rd = m[1] if m else ''
        if not method and not tm:
            continue
        mno = re.search(r'第\s*(\d+)\s*試合', title)
        bouts.append({'match_no': mno[1] if mno else '', 'label': '', 'title': re.sub(r'^第\s*\d+\s*試合\s*', '', title),
                      'fighter1': fs[0][0], 'gym1': fs[0][1], 'fighter2': fs[1][0], 'gym2': fs[1][1], 'winner': winner,
                      'method': method, 'round': rd, 'time': tm, 'video': ''})
    return bouts


def fetch_all():
    posts = []
    for n in range(1, 200):
        page = get(API.format(n))
        if page is None:
            print('!!! 読めないページ', n)
            return None
        if not page.strip():
            break
        try:
            d = json.loads(page)
        except Exception:
            print('!!! JSON でないページ', n, page[:200])
            return None
        if not d:
            break
        posts.extend(d)
        time.sleep(1)
    print('試合結果の記事', len(posts))
    return posts


def skip_title(title):
    """アマチュアだけの大会・記者会見の記事。「アマチュア大会も開催」（INNOVATION 2025年5月25日）は飛ばさない（110回目）"""
    return bool(re.search(r'アマ(チュア)?キック|アマチュア大会(?!も)|アマ大会(?!も)|記者会見', title))


def run(posts, only):
    import common
    ok = True
    for rx, folder, defname, until in PROMOS:
        if only and folder not in only:
            continue
        byday = {}
        for p in posts:
            title = H.unescape(re.sub(r'<[^>]+>', '', p['title']['rendered']))
            title = unicodedata.normalize('NFKC', title)
            if not re.match(rx, title) or skip_title(title):
                continue
            lines = body_lines(p['content']['rendered'])
            e, b = parse(lines, loose=folder != 'br_k1koshien')   # K-1甲子園は手で入れた大会（data/br100_…）と同じ記事なので見出しの無い形は読まない
            nh = sum(1 for x in lines if HEAD.match(x) and not re.search(SKIP_HEAD, x))
            if b and nh - len(b) >= 3:   # 見出しの数より読めた試合がずっと少ない記事（読み落としを見つけるため。110回目）
                print('試合の読み落としがあるかもしれない記事', p['link'], e['date'], '見出し', nh, '試合', len(b))
            if bool(e['date']) != bool(b):
                print('読めなかった記事（日付か試合の片方だけ読めた）', p['link'], e['date'], len(b or []))   # 見落としを見つけるため（97回目）
            if not e['date'] or not b or (until and e['date'] >= until):
                continue
            e['date'] = fix_year(e['date'], p['date'])
            if abs(int(p['date'][:4]) - int(e['date'][:4])) > 1:   # 記事の日付と大会の日付が離れすぎ（読み違い）
                continue
            if re.search(r'アマチュア|記者会見', e['name']):
                continue
            e['name'] = e['name'] or defname
            sid = e['date'].replace('-', '')
            cur = byday.setdefault(sid, {'ev': dict(e, sb_id=sid, url=p['link']), 'bouts': []})
            have = {frozenset((x['fighter1'], x['fighter2'])) for x in cur['bouts']}
            add = [x for x in b if frozenset((x['fighter1'], x['fighter2'])) not in have]
            if len(b) > len(cur['bouts']):   # 試合の多い記事を大会の出典にする
                cur['ev'] = dict(e, sb_id=sid, url=p['link'], venue=e['venue'] or cur['ev']['venue'])
            for x in add:
                x['sb_id'] = sid
            cur['bouts'] += add
        evs, bs = [], []
        for sid, v in sorted(byday.items()):
            nums = [x['match_no'] for x in v['bouts']]
            if not all(nums) or len(set(nums)) < len(nums):
                for i, x in enumerate(v['bouts']):
                    x['match_no'] = str(len(v['bouts']) - i)
            evs.append(v['ev'])
            bs.extend(v['bouts'])
        path = os.path.join(ROOT, 'data', folder)
        # 手で足した大会（BOUTREVIEW でない出典。作業3 が団体公式の全試合結果から足した PRINCE REVOLUTION 13大会・S-BATTLE など）は残す。
        # 前は取り込み直すたびに消える形で、読めた大会が前の半分より少ないとして br_prince が止まり、ほかの団体の分まで保存されなかった（作業5 36回目）
        evs, bs = keep_manual(path, evs, bs)
        if common.shrank(os.path.join(path, 'events.tsv'), len(evs), least=5):
            print('!!! 読めた大会が前より大きく少ないので書き込まない', folder, len(evs))
            ok = False
            continue
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows(evs)
        with open(os.path.join(path, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows(bs)
        print(folder, '大会', len(evs), '試合', len(bs))
    return ok


def keep_manual(path, evs, bs):
    """今の events.tsv・bouts.tsv のうち、大会の出典が BOUTREVIEW でなく、同じ日の大会が今回の取り込みに無いものを、evs・bs に足して返す。"""
    ep, bp = os.path.join(path, 'events.tsv'), os.path.join(path, 'bouts.tsv')
    if not os.path.exists(ep):
        return evs, bs
    have = {e['sb_id'] for e in evs}
    with open(ep, encoding='utf-8') as fp:
        old = [r for r in csv.DictReader(fp, delimiter='\t') if r.get('sb_id') and r['sb_id'] not in have and 'boutreview.com' not in (r.get('url') or '')]
    if not old:
        return evs, bs
    ids = {r['sb_id'] for r in old}
    ob = []
    if os.path.exists(bp):
        with open(bp, encoding='utf-8') as fp:
            ob = [r for r in csv.DictReader(fp, delimiter='\t') if r.get('sb_id') in ids]
    keys = ['sb_id', 'date', 'name', 'venue', 'url']
    bkeys = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
    evs = sorted(evs + [{k: r.get(k) or '' for k in keys} for r in old], key=lambda e: e['sb_id'])
    bs = bs + [{k: r.get(k) or '' for k in bkeys} for r in ob]
    print('  手で足した大会を残した', os.path.basename(path), len(old), '大会', len(ob), '試合')
    return evs, bs


if __name__ == '__main__':
    posts = fetch_all()
    if not posts or len(posts) < 1000:
        print('!!! 記事が少なすぎるので書き込まない')
        sys.exit(1)
    sys.exit(0 if run(posts, set(sys.argv[1:])) else 1)
