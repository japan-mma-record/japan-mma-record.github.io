"""IBJJF のグランドスラム大会（World・Pan・European・Brasileiro・World Master とそれぞれのノーギ版）の公式の結果ページから、
日本の所属の選手の入賞（1〜3位）を自動で取り込む（作業D 2026-12-15）。GitHub Actions（ibjjf_gs.yml、毎週）で動かす。

やること：
  1. https://ibjjf.com/events/results（全大会の結果の一覧）から、名前がグランドスラム大会のもの（GS の正規表現）を選ぶ。
  2. 各大会の結果ページ https://ibjjf.com/events/<番号>/results の「by category」の部の、区分（h3）ごとの順位・選手・所属を読む。
  3. 所属が日本のジム（data/ibjjf_gs/japan_teams.tsv）の入賞だけを残す。
     tier A：所属の名前だけで日本のジムと分かるもの（トライフォース・パラエストラ・カルペディエムの日本の支部 など）。
     tier B：海外に同じ名前のジムや支部がありうるもの（「Carpe Diem」だけ・「Over Limit BJJ」だけ・Impacto など）。選手のローマ字の名前が、
             このサイトの日本の大会（ASJJF・SJJJF・IBJJF の日本の大会など）に日本のジムの所属で2つ以上の年に入賞した選手のローマ字の名前と同じ（姓・名の順は問わない）か、
             名前がどの語も日本語のローマ字の音でできている（ROMAJI）ときだけ入れる。
     一覧に無い所属でも、名前に日本の地名（Japan・Tokyo・Osaka など。JP_PLACE）が入っていれば tier B として扱う。
     所属の名前に「International」が付くもの（海外の支部のことがある）も tier B。
     どちらの tier でも、名前が上の「日本の大会の入賞者」と同じか、日本語のローマ字の名前のときだけ入れる（トライフォース・カルペディエム・
     オガワ柔術などは海外の支部・同じ名前の海外のチームの選手が同じ所属名で出ているため。2026-12-15）。
     海外の地名・国名（Guam・Manila・Korea・Portugal・Belgium など。FOREIGN）が入る所属は入れない。
     match 列が exact の行は所属の名前がまったく同じときだけ、prefix の行は前方一致（「Tri-Force」→「Tri-Force Gotanda」）。
  4. data/podium.tsv に同じ大会（同じ番号の結果ページ）・区分・順位・名前の行があれば入れない（手で入れたものが先）。
     同じ大会の行が data/podium.tsv にあれば、大会の日付・名前はそれに合わせる。無ければ BJJ MATCH LOG の一覧（data/matchlog）の日付、
     それも無ければ年だけ。大会名は公式の一覧の名前と年（例：World IBJJF Jiu-Jitsu No-Gi Championship 2024）。
  5. data/auto/ibjjf_gs/podium.tsv（data/podium.tsv と同じ列）に書き、data/auto/ibjjf_gs/done.tsv に読んだ大会を書く。
漢字の名前は、日本の公式結果（data/podium.tsv の漢字とローマ字の両方がある行）で、ローマ字の名前に漢字の名前が1つだけ対応し、
その所属が同じジム（TEAM_JA）のときだけ入れる（kanji_for）。それ以外はローマ字のまま（推測で漢字にしない）。
ふだんは今年と去年の大会と、done.tsv に無い大会だけを読む。IBJJF_GS_ALL=1 で全部の年を読み直す。
2026-12-16（作業D 15回目）から、パンパシフィック・マスターインターナショナル・アジア/オセアニア/ハワイのオープン（OVERSEAS）も同じやり方で読む。
2026-12-16（作業D 16回目）から、アメリカ・ヨーロッパ・南米などすべての国のオープンと国別の選手権も読む（other_open）。海外の人の多い大会なので、
tier B の所属（日本にも海外にも同じ名前のあるジム）は、日本の大会で入賞したことのある選手の名前と合うときだけ入れる。
海外のジムの所属で出た日本の選手（AOJ・Alliance などで練習している選手）は、data/ibjjf_gs/japan_athletes.tsv（name_en, name_ja, team, source）に
書いた名前と所属（前方一致）か、data/en_links.tsv で漢字の名前の選手につながっている名前と所属のときだけ入れる。書く候補は data/auto/ibjjf_gs/candidates.tsv（名前は日本の大会の入賞者と同じで、所属が日本のジムでない入賞）に出る。
読み方を変えたら SCAN を1つ上げると、古い読み方で読んだ大会を少しずつ（1回 MAX_MIN 分まで）読み直す。
使い方: python3 fetchers/ibjjf_gs.py（IBJJF_GS_NEW=1 で、done.tsv に無い大会だけを読む）
"""
import collections
import csv
import datetime
import html as H
import os
import re
import sys
import time
import unicodedata

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
ROOT = os.path.dirname(here)
sys.path.insert(0, ROOT)
import divja  # noqa: E402
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'auto', 'ibjjf_gs')
LIST = 'https://ibjjf.com/events/results'
COLS = ['promotion', 'date', 'event_name_ja', 'division', 'place', 'name_ja', 'name_en', 'team', 'source_url', 'venue', 'entrants']

GS = re.compile(r'^(?:(?:World|Pan|European)(?: IBJJF)? Jiu-?Ji?tsu(?: No-?Gi)?(?: IBJJF)? Championship'
                r'|World (?:IBJJF )?Jiu-?Ji?tsu No-?Gi Championship'
                r'|World Master (?:IBJJF )?Jiu-?Ji?tsu(?: IBJJF)? Championship'
                r'|Master (?:&|and) Senior World Jiu-?Ji?tsu Championship'
                r'|Campeonato Brasileiro de Jiu-?Ji?tsu(?: Sem Kimono)?(?: \(Juvenil, Adulto e Master\))?'
                r'|Brazilian National (?:IBJJF )?Jiu-?Ji?tsu(?: No-?Gi)? Championship)$', re.I)
# 日本の外で開かれる、日本の選手がよく出る大会（パンパシフィック・マスターインターナショナル・アジアとオセアニアとハワイの
# インターナショナルオープン）。日本で開かれた大会（アジア選手権・マスターインターナショナルのアジア など）は全区分が別に入っているので除く（作業D 2026-12-16 15回目）
OVERSEAS = re.compile(r'^(?:Pan Pacific|Master International|(?:Seoul|Korea|Korean|Busan|Taipei|Taiwan|Hong Kong|Macau|Shanghai|Beijing|Shenzhen|'
                      r'Guangzhou|China|Manila|Philippines?|Bangkok|Thailand|Phuket|Singapore|Kuala Lumpur|Malaysia|Jakarta|Bali|Indonesia|Vietnam|'
                      r'Ho Chi Minh|Mongolia|Ulaanbaatar|Guam|Honolulu|Hawaii|Sydney|Melbourne|Brisbane|Gold Coast|Perth|Adelaide|Australian?|'
                      r'Auckland|New Zealand|Oceania)\b.*\bOpen)\b.*\bChampionship', re.I)
# そのほかの国のオープン・国別の選手権（作業D 2026-12-16 16回目）
OTHER = re.compile(r'\b(?:Open|National|Nationals|Championships?|Campeonato|Championnat|Internacional|International)\b', re.I)
NOT_OTHER = re.compile(r'\bAsian?\b|Japan|Tokyo|Nagoya|Osaka|Kyoto|Kids|Crian|Juvenile|Juvenil\b|Para\b|Teen|Team|Equipes|Social|Escolar|School|Grand Prix', re.I)
# キッズの大会（パンキッズ・ヨーロピアンキッズ・ブラジルのクリアンサ など。作業D 2026-12-16 16回目）。日本で開かれたアジアンキッズは全区分が別に入っている
KIDS = re.compile(r'\bKids\b|Crian[cç]as?\b', re.I)
SCAN = '3'
MAX_MIN = 100
NOT_OVERSEAS = re.compile(r'\bAsian?\b|Japan|Tokyo|Nagoya|Osaka', re.I)
JP_PLACE = re.compile(r'\b(Japan|Tokyo|Tokio|Osaka|Yokohama|Nagoya|Kyoto|Kobe|Fukuoka|Sapporo|Sendai|Okinawa|Hiroshima|Chiba|Saitama|'
                      r'Kawasaki|Shinjuku|Shibuya|Gifu|Shizuoka|Hamamatsu|Niigata|Kumamoto|Kagoshima|Nagano|Kanazawa|Okayama|'
                      r'Ibaraki|Tochigi|Gunma|Wakayama|Hyogo|Ehime|Kochi|Tokushima|Kagawa|Oita|Miyazaki|Nagasaki|Aomori|Iwate|'
                      r'Yamagata|Fukushima|Hokkaido|Toyama|Yamanashi)\b', re.I)
FOREIGN = re.compile(r'\b(Guam|Manila|Singapore|Philippines?|Thailand|Bangkok|Korea|Seoul|Taiwan|Taipei|Hong Kong|China|Shanghai|Beijing|'
                     r'Shenzhen|Australia|USA|Canada|Brasil|Brazil|Vietnam|Indonesia|Bali|Malaysia|Mongolia|India|Europe|UK|London|'
                     r'France|Germany|Dubai|UAE|Mexico|Hawaii|Saipan|Portugal|Belgium|Spain|Italy|Netherlands|Holland|Sweden|Norway|'
                     r'Denmark|Finland|Poland|Russia|Ireland|Scotland|Switzerland|Austria|Hungary|Czech|Chile|Argentina|Peru|Colombia|'
                     r'Israel|e\.V)\b', re.I)
INTL = re.compile(r'Internationa?l|Internacional', re.I)
# 日本語のローマ字の名前（Hepburn 式・訓令式の音のつながりだけでできた語）
ROMAJI = re.compile(r'^(?:n|(?:kk|ss|tt|pp|cch|tch)?(?:[kgsztdnhbpmr]y?|sh|ch|ts|j|f|w|y)?[aiueo])+$')


def norm(s):
    return re.sub(r'\s+', ' ', H.unescape(s or '')).strip()


def name_key(s):
    t = unicodedata.normalize('NFKD', re.sub(r'\(.*?\)', '', norm(s)).lower())   # 「Guimarães」と「Guimaraes」を同じにする（17回目）
    return ' '.join(sorted(re.findall(r'[a-z]+', re.sub('[\u0300-\u036f]', '', t))))


def romaji_name(s):
    """名字・名前のどちらもローマ字の日本の名前らしい（2語以上・どの語も2字以上）か。"""
    w = name_key(s).split()
    return len(w) >= 2 and all(len(x) >= 2 and ROMAJI.match(x) for x in w)


# 韓国の名字（トライフォース・オーバーリミットは韓国に支部が多く、日本の大会にも毎年来るので、OVERSEAS の大会では名字で外す）
KOREAN = set('ha cho son seo ko noh no lee kim park pak choi jung jeong jeon bae yoon yun lim im oh han kang jang shin hong song an ahn ryu yoo yu kwon hwang moon nam min ji heo suh woo yang'.split())


# 日本語のローマ字の音にも読める、海外の支部の選手（結果を見て確かめた分）
OVERSEAS_NG = {"jason mondigo", "calvin chua",
               # ブラジルの Infight JJ の選手（INFIGHT JAPAN も2026年からは公式で「Infight JJ」と書かれる。17回目）
               "andre araujo da felipe silva", "ruan santana", "da felipe gois joao silva", "da felipe luiz silva"}   # name_key の形（語を ABC 順に並べた小文字）


def overseas_ok(name_en, team):
    """日本の外の大会（OVERSEAS）の入賞で、海外に支部の多いジム（トライフォース・オーバーリミット）の選手は、
    名前のどれかの語（4字以上）が日本語のローマ字で、韓国の名字を含まないときだけ入れる（作業D 2026-12-16 15回目）。"""
    if name_key(name_en) in OVERSEAS_NG:
        return False
    if not re.match(r'(?i)(tri-?force|over ?limit)', norm(team)):
        return True
    w = name_key(name_en).split()
    return not (set(w) & KOREAN) and any(len(x) >= 4 and ROMAJI.match(x) for x in w)


def other_open(name):
    """グランドスラムでも OVERSEAS でもない、日本の外のオープン・国別の選手権か。"""
    return bool(not GS.match(name) and not OVERSEAS.match(name) and OTHER.search(name) and not NOT_OTHER.search(name))


def kids(name):
    return bool(KIDS.search(name) and not re.search(r'\bAsian?\b|Japan|Tokyo|Nagoya|Osaka|Kyoto|Para\b|Team', name, re.I))


def initial_name(s):
    """「Y. Ozaki」のように名が頭文字だけで、名字が日本語のローマ字（韓国の名字を除く）か。キッズ・ジュブナイルの公式結果の書き方。"""
    m = re.match(r'^[A-Z]\.\s+(.+)$', norm(s))
    w = re.findall(r'[a-z]+', m.group(1).lower()) if m else []
    return bool(w) and all(len(x) >= 4 and ROMAJI.match(x) and x not in KOREAN for x in w)


def plain_div(d):
    """体重のかっこを外した区分名（記事の「ミドル級」と公式の「ミドル級（60.00kg）」を比べる）"""
    return re.sub(r'[（(][^（）()]*[）)]$', '', divja.div_ja(d)).strip()


def load_athletes(path=os.path.join(DATA, 'ibjjf_gs', 'japan_athletes.tsv')):
    """海外のジムの所属で出た日本の選手：名前の鍵 → [(所属の始まり, 日本語の名前)]。"""
    m = collections.defaultdict(list)
    for r in read_tsv(path):
        m[name_key(r['name_en'])].append((norm(r.get('team')).lower(), norm(r.get('name_ja'))))
    if path.startswith(DATA):
        # サイトで漢字の名前の日本の選手につながっているローマ字の名前と所属（data/en_links.tsv。「Yuta Shimada・Alliance」→ 嶋田裕太 など）も使う
        for r in read_tsv(os.path.join(DATA, 'en_links.tsv')):
            if romaji_name(r['name_en']) and len(re.findall('[\u4e00-\u9fff]', r['name_ja'])) >= 2 and len(norm(r['team'])) >= 3 and not (set(name_key(r['name_en']).split()) & KOREAN):
                m[name_key(r['name_en'])].append((norm(r['team']).lower(), norm(r['name_ja'])))
    return m


def athlete(name_en, team, ath):
    for t, ja in (ath or {}).get(name_key(name_en), ()):
        if t and norm(team).lower().startswith(t):
            return ja or True
    return None


def load_teams(path=os.path.join(DATA, 'ibjjf_gs', 'japan_teams.tsv')):
    out = []
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if r.get('team'):
                out.append((r['team'].strip().lower(), (r.get('tier') or 'A').strip(), (r.get('match') or 'prefix').strip()))
    return out


def team_tier(team, teams):
    """所属が日本のジムなら 'A'（所属だけで決める）か 'B'（名前でも確かめる）、そうでなければ ''。"""
    t = norm(team)
    if not t or FOREIGN.search(t):
        return ''
    tl = t.lower()
    for k, tier, m in teams:
        if m == 'exact' and tl == k:
            return tier
    best = ''
    for k, tier, m in teams:
        if m != 'exact' and (tl == k or (tl.startswith(k) and not tl[len(k)].isalnum())):
            if tier == 'A' and not INTL.search(t):
                return 'A'
            best = 'B'   # 「International」の付く支部（Tri-Force International など）は海外の支部のことがあるので名前でも確かめる
    if JP_PLACE.search(t):
        return 'B'   # 一覧に無いが日本の地名の付く所属（同じ地名の名字・海外のチーム名もあるので名前でも確かめる）
    return best




def events(page):
    """結果の一覧から (番号, 名前, 年) を、グランドスラム大会と OVERSEAS の大会だけ返す。"""
    out, seen = [], set()
    for a in re.findall(r'<a[^>]*class="event-year-result"[^>]*>', page):
        n = re.search(r'data-n="([^"]*)"', a)
        y = re.search(r'data-y="(\d{4})"', a)
        u = re.search(r'href="(?:https://ibjjf\.com)?/events/(\d+)/results"', a)
        if not (n and y and u):
            continue
        name = norm(n.group(1))
        if not (GS.match(name) or (OVERSEAS.match(name) and not NOT_OVERSEAS.search(name)) or other_open(name) or kids(name)) or re.search(r'Juvenile|Para\b', name, re.I):
            continue
        if u.group(1) in seen:
            continue
        seen.add(u.group(1))
        out.append((u.group(1), name, y.group(1)))
    return out


def parse(page):
    """結果ページの「by category」の部から [区分, 順位, 名前, 所属] を返す。"""
    m = re.search(r"<span class='category'>by category</span>", page)
    body = page[m.end():] if m else page
    out = []
    for blk in re.split(r'<h3 class="category[^"]*">', body)[1:]:
        div = norm(re.sub(r'<[^>]+>', '', blk.split('</h3>', 1)[0]))
        for pl, nm, tm in re.findall(r"<td class='place'>\s*(\d+)\s*</td>\s*<td class='athlete-academy'>\s*"
                                     r"<div class='athlete-name'>(.*?)</div>\s*(?:<div class='academy-name'>(.*?)</div>)?", blk, re.S):
            if pl in ('1', '2', '3'):
                out.append([div, pl, norm(re.sub(r'(?i)\(\s*(?:repetido|duplicated)[^)]*\)', '', re.sub(r'<[^>]+>', '', nm))), norm(re.sub(r'<[^>]+>', '', tm or ''))])   # 「(repetido 215896)」は公式の重複登録の印
    return out


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def known(teams=None):
    """data/podium.tsv の IBJJF の行：番号→(日付, 大会名)、すでにある入賞の鍵、日本の大会のローマ字の名前
    （所属が日本のジム〔japan_teams.tsv・日本語の所属名〕のときだけ。日本の大会に来た海外のジムの選手は入れない）。"""
    teams = teams if teams is not None else load_teams()
    ev, have, jpnames = {}, set(), set()
    jpev = collections.defaultdict(set)
    for r in read_tsv(os.path.join(DATA, 'podium.tsv')):
        m = re.search(r'ibjjf\.com/events/(\d+)/results', r.get('source_url') or '')
        if not m and r.get('promotion') == 'ibjjf' and 'ibjjf.com' not in (r.get('source_url') or ''):
            have.add((r.get('event_name_ja') or '', plain_div(r.get('division') or ''), r.get('place')))
        if m and r.get('promotion') == 'ibjjf':
            n = m.group(1)
            d = r.get('date') or ''
            if n not in ev or (len(d) == 10 and len(ev[n][0]) < 10):
                ev[n] = (d, r.get('event_name_ja') or '')
            have.add((n, norm(r.get('division')).lower(), r.get('place'), name_key(r.get('name_en') or r.get('name_ja'))))
        if r.get('name_en') and r.get('promotion') in ('asjjf', 'sjjjf', 'sjjif', 'jbjjf', 'ibjjf', 'adcc') and \
                (r.get('promotion') != 'ibjjf' or re.search(r'Japan|Tokyo|Nagoya|Osaka|Kyoto', r.get('event_name_ja') or '')) and \
                (team_tier(r.get('team'), teams) or re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', r.get('team') or '')):
            jpev[name_key(r['name_en'])].add((r.get('date') or '')[:4])
    # 日本の大会に2つ以上の年に入賞している選手だけ（日本の大会に来ただけの海外の選手を入れない）
    jpnames = {k for k, v in jpev.items() if len(v) >= 2}
    mdate = {}
    dates = {r['tid']: r.get('date') for r in read_tsv(os.path.join(DATA, 'matchlog', 'dates.tsv'))}
    for r in read_tsv(os.path.join(DATA, 'matchlog', 'tournaments.tsv')):
        m = re.search(r'ChampionshipResults/(\d+)', r.get('official_url') or '')
        d = r.get('date') or dates.get(r.get('tid')) or ''
        if m and d:
            mdate[m.group(1)] = d
    jpnames.discard('')
    return ev, have, jpnames, mdate


# 所属の英字の名前（前方一致）→ 日本の公式結果の所属の書き方に入る語（漢字の名前を決めるときに、所属が同じジムかを見る）
TEAM_JA = [
    ('tri-force', 'トライフォース|TRI-FORCE'), ("dragon's den", 'DRAGON'), ('fujita', '藤田柔術'), ('suita', '吹田'), ('pato studio', 'パトスタジオ|PATO'),
    ('pogona', 'ポゴナ|POGONA'), ('splash', 'スプラッシュ|SPLASH'), ('tokushima', '徳島'), ('carpe diem', 'CARPE ?DIEM|カルペディエム'),
    ('paraestra', 'パラエストラ|PARAESTRA'), ('axis', 'アクシス|AXIS'), ('max jiu', 'MAX柔術|マックス'), ('max jj', 'MAX柔術|マックス'),
    ('wajutsu', '和術慧舟會|WAJUTSU'), ('strapple', 'ストラップル|ストライプル|STRAPPLE'), ('trust', 'トラスト|TRUST'), ('takatsuki', '高槻'),
    ('free & free', 'FREE ?& ?FREE'), ('ogawa', 'OGAWA|小川'), ('grounnd core', 'GROUND ?CORE|グラウンドコア'), ('newaza world', 'ねわざワールド|NEWAZA'),
    ('visca', 'ビスカ|VISCA'), ('x-treme', 'X-TREME|エクストリーム'), ('isshin', '一心'), ('grabaka', 'GRABAKA|グラバカ'), ('nexusense', 'ネクサセンス|NEXUSENSE'),
    ('union g', 'ユニオン|UNION'), ('impacto', 'インパクト|IMPACTO'), ('bjj core', 'BJJ ?CORE'), ('infight', 'インファイト|INFIGHT'),
    ('over limit', 'オーバーリミット|OVER ?LIMIT'), ('yawara', 'ヤワラ|YAWARA'), ('purebred', 'ピュアブレッド|PUREBRED'), ('alma fight', 'アルマ|ALMA'),
    ('bull-terrier', 'ブルテリア|BULL'), ('hiro bjj', 'HIRO|ヒロ'), ('starta', 'スタルタ|STARTA'), ('aacc', 'AACC'), ('alive', 'アライブ|ALIVE'),
    ('tokyo yellowmans', 'イエローマン|YELLOWMAN'), ('grappling shoot boxers', 'グラップリングシュートボクサーズ|GRAPPLING SHOOT'), ('bon-sai', 'ボンサイ|BONSAI|BON-SAI'),
    ('tsuruya', '鶴屋|TSURUYA'), ('yanagisawa', '柳澤|柳沢'), ('katayama', '片山|KATAYAMA'), ('takamoto', '高本'), ('igloo', 'イグルー|IGLOO'),
    ('shrapnel', 'シュラプネル|SHRAPNEL'), ('tatoru', 'タトル|TATORU'), ('nr jiu', 'NR'), ('evox', 'EVOX'), ('reversal', 'リバーサル|REVERSAL'),
    ('damm fight', 'DAMM'), ('checkmat', 'チェックマット|CHECKMAT'), ('tribe tokyo', 'トライブ|TRIBE'), ('s/wells', 'ウェルズ|WELLS'),
]


def kanji_names():
    """日本の公式結果（data/podium.tsv の漢字とローマ字の両方がある行）：ローマ字の名前の鍵 → [(漢字の名前, 所属)]。"""
    m = collections.defaultdict(list)
    for r in read_tsv(os.path.join(DATA, 'podium.tsv')):
        ja = re.sub(r'[\s\u3000]', '', r.get('name_ja') or '')
        if r.get('name_en') and re.search(r'[\u4e00-\u9fff\u3040-\u30ff]', ja):
            m[name_key(r['name_en'])].append((ja, r.get('team') or ''))
    return m


def kanji_for(name_en, team, km):
    """ローマ字の名前に漢字の名前が1つだけ対応し、その日本の公式結果の所属が同じジム（TEAM_JA）のときだけ漢字の名前を返す。"""
    v = km.get(name_key(name_en))
    if not v or len({x[0] for x in v}) != 1:
        return ''
    tl = norm(team).lower()
    pats = [ja for k, ja in TEAM_JA if tl.startswith(k)]
    if not pats:
        return ''
    if any(re.search(pats[0], t, re.I) for _, t in v):
        return v[0][0]
    return ''


_LOOSE = None


def in_japan(name_en, teams):
    """日本の大会に、日本のジムの所属で入賞したことのある選手か（名前の一部だけのときも：「Huendel Dinelly Osaki」と「Huendel Osaki」）。
    日本に住む日系ブラジル人などの選手は、名前がローマ字の日本の名前でなく、日本の大会の入賞が1年だけのことがあるので、2つ以上の大会に入賞していればよい（作業D 2026-12-15 10回目）。"""
    global _LOOSE
    if _LOOSE is None:
        _LOOSE, cnt = collections.defaultdict(set), collections.defaultdict(set)
        for r in read_tsv(os.path.join(DATA, 'podium.tsv')):
            if r.get('name_en') and r.get('promotion') in ('asjjf', 'sjjjf', 'jbjjf', 'ibjjf') and \
                    (r['promotion'] == 'jbjjf' or 'asjjf' in (r.get('source_url') or '') or re.search(r'Japan|Tokyo|Nagoya|Osaka|Kyoto|Asian', r.get('event_name_ja') or '')) and \
                    (team_tier(r.get('team'), teams) or re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', r.get('team') or '')):
                k = frozenset(x for x in name_key(r['name_en']).split() if len(x) >= 3)
                if len(k) >= 2:
                    cnt[k].add((r.get('date'), r.get('event_name_ja')))
        for k, v in cnt.items():
            if len(v) >= 2:   # 日本の大会に1回だけ来た海外の支部の選手（トライフォースのベルギーの選手など）は入れない
                for x in k:
                    _LOOSE[x].add(k)
    a = frozenset(x for x in name_key(name_en).split() if len(x) >= 3)
    return len(a) >= 2 and any(len(k & a) >= 2 and (k <= a or a <= k) for x in a for k in _LOOSE.get(x, ()))


def event_info(path=os.path.join(DATA, 'ibjjf_gs', 'events.tsv')):
    """公式の一覧には年しか無いので、記事で確かめた日付・大会名・会場（data/ibjjf_gs/events.tsv：event〔公式の番号〕, date, name, venue, source）。
    data/bjj_reports/events.tsv など別の取り込みに同じ大会があるときは、日付と大会名をそれと同じに書くと1つの大会になる。"""
    return {r['event']: r for r in read_tsv(path)}


def final_date(page):
    """結果ページの「Final result Dec/12/2026 19:02:14」の日付（結果が確定した日。ふつうは大会の最後の日）。"""
    m = re.search(r'Final result\s+([A-Z][a-z]{2})/(\d{1,2})/(\d{4})', norm(re.sub(r'<[^>]+>', ' ', page)))
    mon = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    return f'{m.group(3)}-{mon.index(m.group(1)) + 1:02d}-{int(m.group(2)):02d}' if m and m.group(1) in mon else ''


def final_dates(done, manual=()):
    """結果の確定した日（done.tsv の final）を、大会の日付として使ってよい大会の {番号: 日付}（作業D 2026-12-16 17回目）。
    確定した日は、ふつうは大会の最後の日（日付の分かっている大会52のうち42が同じ日、5つが3日以内）だが、薬物検査の違反などであとから結果が
    直された大会は、その日に変わってしまう（World 2026 が 9月28日 など）。そこで、次の全部が合うときだけ使う：
      ・大会の年と同じ年で、土曜か日曜
      ・道着とノーギの同じ名前の大会の確定した日と2日以内、または、ほかの年の同じ名前の大会の月日と24日以内
    上で決まらない大会は、同じ年の同じ大会のノーギ・キッズ・ノービスの部（同じ会場で続けて開かれる）を見る（20回目）：
      ・確定した日が土日で、その部の確定した日と2日以内、または、平日（木・金）で、2日以内にその部の土日の確定した日が来る → 自分の確定した日
      ・確定した日がその部より3日以上あと（結果があとから直された）で、2つ以上の部の確定した日が同じ土日 → その日
    manual（data/ibjjf_gs/dates.tsv：event, date, venue, source）に書いた日付は、そのまま使う。"""
    def base(n):
        return re.sub(r'\W+', ' ', re.sub(r'(?i)\b(ibjjf|no-?gi)\b', '', n)).strip().lower()

    def nogi(n):
        return bool(re.search(r'no-?gi|sem kimono', n, re.I))
    fam = collections.defaultdict(list)
    names = {r['event']: re.sub(r'\s+', ' ', re.sub(r'\b(kids|novice)\b', '', base(r['name']))).strip() for r in done}
    for r in done:
        if re.match(r'\d{4}-\d\d-\d\d$', r.get('final') or '') and r['final'][:4] == r['year']:
            fam[base(r['name'])].append((r['event'], datetime.date.fromisoformat(r['final']), nogi(r['name'])))
    out = {}
    for v in fam.values():
        for n, d, ng in v:
            if d.weekday() < 5:
                continue
            for n2, d2, ng2 in v:
                if n2 == n:
                    continue
                far = abs(d.timetuple().tm_yday - d2.timetuple().tm_yday)
                if (d2.year == d.year and ng2 != ng and abs((d2 - d).days) <= 2) or (d2.year != d.year and min(far, 365 - far) <= 24):
                    out[n] = d.isoformat()
                    break
    sis = collections.defaultdict(list)
    for v in fam.values():
        for x in v:
            sis[names[x[0]], x[1].year].append(x)
    for v in sis.values():
        for n, d, _ in v:
            if n in out:
                continue
            o = [d2 for n2, d2, _ in v if n2 != n]
            we = [x for x in o if x.weekday() >= 5]
            if d.weekday() >= 5 and any(abs((x - d).days) <= 2 for x in o) or d.weekday() in (3, 4) and any(0 < (x - d).days <= 2 for x in we):
                out[n] = d.isoformat()
            elif len(o) == len(we) >= 2 and len(set(o)) == 1 and (d - o[0]).days >= 2 and (d - o[0]).days != 7:
                out[n] = o[0].isoformat()
    for r in manual:
        if r.get('date'):
            out[r['event']] = r['date']
    return out


def rows_for(n, name, year, page, teams, ev, have, jpnames, mdate, km=None, ath=None, cand=None):
    url = f'https://ibjjf.com/events/{n}/results'
    if n in ev:
        date, ename = ev[n]
    else:
        date, ename = (mdate.get(n) if (mdate.get(n) or '')[:4] == year else '') or year, f'{name} {year}'
    info = event_info().get(n)
    if info:
        date, ename = info['date'], info['name']
    out = []
    for div, pl, nm, tm in parse(page):
        tier = team_tier(tm, teams)
        ja = athlete(nm, tm, ath)
        k = name_key(nm)
        if not ja:
            ok = bool(tier) and k not in OVERSEAS_NG and (k in jpnames or romaji_name(nm) or in_japan(nm, teams))   # 所属が日本のジムでも、海外の支部の選手がいるので名前でも確かめる（作業D 2026-12-15）
            if not ok and tier == 'A' and initial_name(nm):
                ok = True
            elif ok and not GS.match(name) and not overseas_ok(nm, tm):
                ok = False
            if ok and other_open(name) and tier == 'B' and k not in jpnames and not in_japan(nm, teams):
                ok = False
            if not ok:
                if cand is not None and (n, div.lower(), pl, k) not in have and (k in jpnames or tier and romaji_name(nm) or not other_open(name) and in_japan(nm, teams)):   # 在日の外国籍の選手は公式の名前が長いことがある（17回目）
                    cand.append({'event': n, 'event_name': name, 'year': year, 'division': div, 'place': pl, 'name_en': nm, 'team': tm})
                continue
        if (n, div.lower(), pl, name_key(nm)) in have or (ename, plain_div(div), pl) in have:   # 2つ目は記事から手で入れた入賞（漢字・カタカナの名前）
            continue
        out.append({'promotion': 'ibjjf', 'date': date, 'event_name_ja': ename, 'division': div, 'place': pl, 'name_ja': ja if isinstance(ja, str) else kanji_for(nm, tm, km or {}),
                    'name_en': nm, 'team': tm, 'source_url': url, 'venue': (info or {}).get('venue', ''), 'entrants': ''})
    return out


def main():
    from common import fetch
    os.makedirs(OUT, exist_ok=True)
    teams = load_teams()
    ev, have, jpnames, mdate = known(teams)
    km = kanji_names()
    done = {r['event']: r for r in read_tsv(os.path.join(OUT, 'done.tsv'))}
    old = read_tsv(os.path.join(OUT, 'podium.tsv'))
    ath = load_athletes()
    oldcand = read_tsv(os.path.join(OUT, 'candidates.tsv'))
    candev = {r['event'] for r in oldcand}
    again = {r['event'] for r in oldcand if athlete(r['name_en'], r['team'], ath)}   # japan_athletes.tsv に足した選手がいた大会は読み直す（17回目）
    cand, t0 = [], time.time()
    allm = os.environ.get('IBJJF_GS_ALL') == '1'
    this = datetime.date.today().year
    lst = events(fetch(LIST))
    print(len(lst), 'grand slam events')
    if os.environ.get('IBJJF_GS_NEW') == '1':   # まだ読んでいない大会（done.tsv に無い大会）と読み直す大会だけ（今年と去年の読み直しをとばす。17回目）
        lst = [x for x in lst if x[0] not in done or x[0] in again]
        print(len(lst), 'not read yet')
    res = {}
    for n, name, year in lst:
        if not allm and n in done and n not in again and int(year) < this - 1 and (
                done[n].get('scan') == SCAN or done[n].get('scan') == '2' and done[n]['japan_rows'] == '0' and n not in candev and not kids(name)):   # 2→3 は結果の確定した日を読むだけなので、日本の選手のいない大会は読み直さない
            continue
        if time.time() - t0 > MAX_MIN * 60:
            print('time up')
            break
        try:
            page = fetch(f'https://ibjjf.com/events/{n}/results')
        except Exception as e:   # noqa: BLE001
            print('skip', n, e)
            continue
        cats = parse(page)
        res[n] = rows_for(n, name, year, page, teams, ev, have, jpnames, mdate, km, ath, cand)
        done[n] = {'event': n, 'name': name, 'year': year, 'divisions': str(len({c[0] for c in cats})), 'japan_rows': str(len(res[n])),
                   'checked': datetime.date.today().isoformat(), 'scan': SCAN, 'final': final_date(page)}
        print(n, name, year, len(cats), len(res[n]))
        time.sleep(1)
    keep = [r for r in old if (re.search(r'/events/(\d+)/', r['source_url']) or [None, ''])[1] not in res]
    new = keep + [r for n in res for r in res[n]]
    new.sort(key=lambda r: (r['date'], r['source_url'], r['division'], r['place']))
    with open(os.path.join(OUT, 'podium.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(new)
    with open(os.path.join(OUT, 'done.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['event', 'name', 'year', 'divisions', 'japan_rows', 'checked', 'scan', 'final'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(done.values(), key=lambda r: int(r['event'])))
    cand = [r for r in oldcand if r['event'] not in res] + cand
    cand.sort(key=lambda r: (name_key(r['name_en']), r['year'], int(r['event']), r['division']))
    with open(os.path.join(OUT, 'candidates.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['event', 'event_name', 'year', 'division', 'place', 'name_en', 'team'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(cand)
    print('rows', len(new), 'candidates', len(cand))


if __name__ == '__main__':
    main()
