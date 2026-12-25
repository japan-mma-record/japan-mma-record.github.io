"""古い BOUTREVIEW（1999〜2009年）のキックの大会のレポートから試合結果を取り込む（91回目。一度だけ動かす。古いページは変わらないので毎週は動かさない）。

ページは2つの形がある：
  1) report/kick/YY/MMDD名前/index.html（1999〜2002年）：1試合ごとの表。HTML のコメントの印
     <!--勝敗-->○ … <!--選手名-->名前 … <!--所属-->(所属) … <!--時間-->3R2分54秒 … <!--決まり手-->KO … <!--選手名-->名前 … <!--勝敗-->×
  2) data/reports/YYMMDD名前.html（2002〜2004年）・data/reports05/YYMMDD名前.html（2005〜2009年。一覧が無いので、前に取ったページのリンクと
     対戦カードの記事 data/news05/ の名前から住所を作る。aj-kick・sn-kick・ma-kick・njkf・jnetwork・nkb・shootboxing・rise・ikusa）：今の BOUTREVIEW と同じ「第N試合…／○名前（所属／肩書き）／×名前（…）／判定3-0」の形
     （fetchers/boutreview_kick.py の parse で読む）
勝者は名前の横の印（○＝勝ち、×＝負け、△＝引き分け）だけで決める（推測しない）。
大会の団体はページの頭の団体名で決め、下の ORGS に無い団体（ムエタイの海外の大会・K-1 など）は入れない。

使い方: python3 fetchers/boutreview_old_kick.py 保存したページのフォルダ（probe-web の probe/out と index.txt）
  eFight の試合結果の記事（index.txt の5列目に見出しの【】の中を書いておく。data/efh_<団体>/ に書く）も読める。
  GBR（gbring.com）の速報の試合結果のページ（▼見出し・○●の印。BOUTREVIEW の今の形と同じに読める）も読める（data/gbr_<団体>/ に書く）。
  data/bro_<団体>/events.tsv・bouts.tsv に書く（build.py の「for SRCDIR, PKEY, EPRE, RULE, GYMOK in (...)」の一覧で取り込む）。
  前に書いた行は残し、同じ大会（出典の URL）は新しく読んだものに置き換える。
"""
import csv
import html as H
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK

# ページの頭の団体名（正規表現）→ data/ のフォルダ
ORGS = [
    (r'全日本キック', 'bro_ajkf'),
    (r'新日本キック', 'bro_shinnihon'),
    (r'^日本キック|\[日本キック\]', 'bro_nkb'),   # 当時の「日本キック」は日本キックボクシング連盟（NKB）
    (r'MA日本キック|MAキック|マーシャルアーツ日本キック', 'bro_majkf'),
    (r'NJKF|ニュージャパンキック', 'bro_njkf'),
    (r'シュートボクシング|SHOOT ?BOXING', 'bro_sb'),
    (r'J-NETWORK|J－NETWORK', 'bro_jnetwork'),
    (r'R\.I\.S\.E|RISE', 'bro_rise'),
    (r'IKUSA', 'bro_ikusa'),
    (r'NKB|日本キックボクシング連盟', 'bro_nkb'),
]
URLORG = [(r'all-japan-kick|aj-kick|/\d{4}all/', 'bro_ajkf'), (r'shin-nihon-kick|/\d{4}new/|/\d{4}nj/', 'bro_shinnihon'), (r'/\d{6}ma\.html|/\d{4}ma/', 'bro_majkf'),
          (r'njkf', 'bro_njkf'), (r'shootboxing|/\d{4}sb/', 'bro_sb'), (r'jnet|j-network', 'bro_jnetwork'), (r'/\d{4}nihon/|/nihon-kick|\d{6}nihon-kick', 'bro_nkb'),
          (r'rise', 'bro_rise'), (r'ikusa', 'bro_ikusa'), (r'nkb', 'bro_nkb')]
DEFNAME = {'efh_rebels': 'REBELS', 'efh_hoostcup': 'HOOST CUP', 'efh_innovation': 'INNOVATION', 'efh_jka': 'ジャパンキック', 'efh_knockout': 'KNOCK OUT',
           'efh_bom': 'BOM', 'efh_muaylok': 'ムエローク', 'efh_shuken': '蹴拳', 'efh_mtopen': 'ムエタイオープン', 'efh_khaos': 'KHAOS', 'efh_wpmf': 'WPMF',
           'gbr_rebels': 'REBELS', 'gbr_muaylok': 'ムエローク', 'gbr_nagoyakick': 'NAGOYA KICK', 'gbr_ajkf': '全日本キック', 'gbr_shinnihon': '新日本キック', 'gbr_majkf': 'MA日本キック', 'gbr_njkf': 'NJKF', 'gbr_sb': 'シュートボクシング',
           'gbr_jnetwork': 'J-NETWORK', 'gbr_rise': 'R.I.S.E.', 'gbr_nkb': 'NKB',
           'gbr_survivor': 'Survivor', 'gbr_sukdaawrung': 'Suk Daawrung Muay Thai', 'gbr_tenku': '天空', 'gbr_roots': 'KICK the ROOTS', 'gbr_apkf': 'APKF', 'gbr_realdeal': 'BATTLE EVENT REALDEAL', 'gbr_fujiwara': '藤原祭り', 'gbr_tenkaichi': 'TENKAICHI Fight', 'gbr_legend': 'レジェンド', 'gbr_windy': 'Muay Thai WINDY Super Fight',
           'bro_ajkf': '全日本キック', 'bro_shinnihon': '新日本キック', 'bro_majkf': 'MA日本キック', 'bro_njkf': 'NJKF', 'bro_sb': 'シュートボクシング',
           'bro_jnetwork': 'J-NETWORK', 'bro_rise': 'R.I.S.E.', 'bro_ikusa': 'IKUSA', 'bro_nkb': 'NKB'}
MK = {'○': 'w', '〇': 'w', '●': 'l', '×': 'l', '△': 'd'}


def dec(b):
    for enc in ('cp932', 'euc-jp', 'utf-8'):
        try:
            return b.decode(enc)
        except Exception:
            pass
    return b.decode('cp932', 'replace')


def clean(s):
    s = H.unescape(re.sub(r'<[^>]+>', ' ', s or ''))
    return unicodedata.normalize('NFKC', re.sub(r'\s+', ' ', s)).strip()


ABROAD = r'イタリア|オランダ|タイ[:：]|タイ$|ミャンマー|韓国|ドイツ|オーストラリア|ルンピニー|ラジャダムナン|ヨーロッパ|パタヤ|香港|フランス|アメリカ|中国|ロシア|イギリス|スイス|ベルギー|カナダ|ハワイ|マカオ|モスクワ|バンコク'


def head_info(t, url=''):
    """ページの頭 → (日付, 大会名, 会場, 団体の文字列, 海外の大会か)"""
    t1 = re.sub(r'<!--.*?-->', '', t, flags=re.S)
    t1 = re.sub(r'\r?\n', ' ', t1)
    lines = BK.body_lines(t1)
    date = name = venue = ''
    around = ' '.join(lines[:10])
    abroad = False
    # 2002〜2004年のページの頭「(レポ＆写真) [新日本キック] 12.12 後楽園：…」
    ttl = next((re.search(r'\[([^\]]+)\]\s*(\d{1,2})\.(\d{1,2})(?:-\d+)?\s*([^:：]*)[:：]', x) for x in lines[:5] if re.search(r'\[[^\]]+\]\s*\d{1,2}\.\d{1,2}', x)), None)
    if ttl and re.search(ABROAD, ttl[4]):
        abroad = True
    for i, x in enumerate(lines[:60]):
        m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(?:\([^)]*\))?\s*(.*)$', x)
        if m and not re.search(r'記事|更新', x[:m.start()]):
            date = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            pre = x[:m.start()].strip()
            name = pre if pre else (lines[i - 1] if i > 0 else '')
            venue = re.sub(r'^[・\s]+', '', m[4]).strip()
            venue = re.sub(r'\s*[=＝(（]?\s*(観衆|開場|開始|試合開始).*$', '', venue).strip()
            venue = re.sub(r'\s*[「(（].*$', '', venue).strip()
            venue = re.sub(r'\s*[【\[]\s*→.*$', '', venue).strip()   # 「後楽園ホール 【→大会前のカード紹介記事】 [→掲示板スレッド]」のリンクの文字（作業5 2026-12-26）
            if len(venue) > 60 or '。' in venue:
                venue = ''
            around = ' '.join(lines[max(0, i - 6):i + 1])
            break
    if not date:
        u = re.search(r'/kick/(\d\d)/(\d\d)(\d\d)', url)
        if u:
            date = f'{1900 + int(u[1]) if int(u[1]) > 50 else 2000 + int(u[1])}-{u[2]}-{u[3]}'
            # 1999〜2000年の表の形のページは、大会名と会場の行がコメントの中にある（「2000.2.26 日本キックボクシング連盟 "2000年感動シリーズ" 後楽園ホール」
            # 「99・10・8 全日本キックボクシング連盟 “WAVE-XIII” 後楽園ホール」）。日付が住所の日付と同じときだけ使う
            raw = BK.body_lines(re.sub(r'<!--|-->', ' ', re.sub(r'\r?\n', ' ', t)))
            for x in raw[:80]:
                m = re.search(r'(\d{2,4})\s*[・.･]\s*(\d{1,2})\s*[・.･]\s*(\d{1,2})\s+(.+?)\s*[“"”]([^“"”]+)[“"”]\s*(\S*)', x)
                if m:
                    y = int(m[1]) + (1900 if int(m[1]) > 50 and int(m[1]) < 100 else 2000 if int(m[1]) < 100 else 0)
                    if f'{y}-{int(m[2]):02d}-{int(m[3]):02d}' == date:
                        name = f'{m[4].strip()}「{m[5].strip()}」'
                        if m[6] and re.search(r'ホール|会館|体育館|アリーナ|有明|FACE|スタジオ|ドーム|センター|プラザ', m[6]):
                            venue = m[6]
                        break
        elif ttl:
            y = re.search(r'/reports/(\d\d)(\d\d)\d\d', url)
            if y:
                yy = 2000 + int(y[1]) - (1 if int(ttl[2]) > int(y[2]) + 1 else 0)
                date = f'{yy}-{int(ttl[2]):02d}-{int(ttl[3]):02d}'
    if venue and re.search(ABROAD, venue):
        abroad = True
    return date, name, venue, around, abroad


def parse_table(t):
    """1) の表の形 → 試合の一覧"""
    from rise import parse_method, norm_name
    import shootboxing
    out = []
    # 見出し（<STRONG>第4試合</STRONG> 全日本ウェルター級ランキング戦／５回戦）の位置
    heads = [(m.start(), clean(m[1] + ' ' + m[2])) for m in re.finditer(r'<STRONG>(?:<FONT[^>]*>)?([^<]*(?:試合|メイン|セミ)[^<]*)(?:</FONT>)?</STRONG>([^<]*)', t, re.I)]
    pat = re.compile(r'<!--勝敗-->\s*([^<\s]*)(.*?)<!--(?:選手名|名前)-->(.*?)(?:<!--所属-->(.*?))?<!--時間-->(.*?)<!--決まり手-->(.*?)</TABLE>'
                     r'(.*?)<!--(?:選手名|名前)-->(.*?)(?:<!--所属-->(.*?))?<!--勝敗-->\s*([^<\s]*)', re.S | re.I)
    for m in pat.finditer(t):
        k1, k2 = MK.get(clean(m[1])), MK.get(clean(m[10]))
        if not k1 or not k2:
            continue
        head = ''
        for pos, h in heads:
            if pos < m.start():
                head = h
        if re.search(r'エキシ|アマチュア|ジュニア|キッズ', head):
            continue
        n1, n2 = norm_name(clean(m[3])), norm_name(clean(m[8]))
        g1 = shootboxing.gym(clean(re.sub(r'</FONT>.*$', '', m[4] or '', flags=re.S | re.I)))
        g2 = shootboxing.gym(clean(re.sub(r'</FONT>.*$', '', m[9] or '', flags=re.S | re.I)))
        g1, g2 = ('' if re.search(r'級|王者|位$', g) else g for g in (g1, g2))
        tm, mt = clean(m[5]), clean(m[6])
        winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
        if not winner or not n1 or not n2:
            continue
        if re.search(r'無効|ノーコンテスト', mt) and winner == 'draw':
            winner = 'nc'
        rd = tim = ''
        r = re.match(r'^(\d+)\s*R\s*(?:(\d+)\s*分)?\s*(?:(\d+)\s*秒)?', tm)
        if r:
            rd = r[1]
            if r[2] or r[3]:
                tim = f'{int(r[2] or 0)}:{int(r[3] or 0):02d}'
        if re.match(r'^判定|^ドロー|^引', tm) or re.match(r'^判定', mt):
            sc = re.search(r'(?<![\d-])[0-3]-[0-3](?![\d-])', tm) or re.search(r'^判定\s*([0-3]-[0-3])(?![\d-])', mt)
            method = '判定' + ((sc[1] if sc.lastindex else sc[0]) if sc else '')
            rd = tim = ''
        else:
            method, _, _ = parse_method(mt, head)
            method = method or re.sub(r'\s*\(.*$', '', mt)
        if winner == 'draw' and method in ('', '判定', 'ドロー'):
            method = '引き分け'
        mno = re.search(r'第\s*(\d+)\s*試合', head)
        out.append({'match_no': mno[1] if mno else '', 'label': '', 'title': re.sub(r'^第\s*\d+\s*試合\s*', '', head),
                    'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tim, 'video': ''})
    return out


# GBR（gbring.com）の速報の試合結果（sokuho/result/resultYYYY_MM/MMDD_団体.htm、2004〜2012年）。団体 → (フォルダ, この日より前の大会だけ)
# 公式の取り込みがある団体は公式に無い年だけ（NJKF は2009年から公式、シュートボクシングは2010年から公式）
GBR = {'ajkick': ('gbr_ajkf', ''), 'shinkick': ('gbr_shinnihon', ''), 'makick': ('gbr_majkf', ''), 'njkf': ('gbr_njkf', '2009-01-01'),
       'j-net': ('gbr_jnetwork', ''), 'j-girls': ('gbr_jnetwork', ''), 'nkb': ('gbr_nkb', '2019-01-01'), 'sb': ('gbr_sb', '2010-01-01'),
       'rise': ('gbr_rise', '2003-01-01'), 'njkick': ('gbr_shinnihon', ''), 'rebels': ('gbr_rebels', ''), 'muaylok': ('gbr_muaylok', ''),
       'nagoyakick': ('gbr_nagoyakick', ''),
       # 92回目に足した：M-1ムエタイチャレンジ（m-1。m-1c は総合の DEEP M-1 CHALLENGE なので入れない）、住所の字の違い（jnet・muaylook・syuken）、新日本キックの TITANS、蹴拳
       'm-1': ('gbr_m1muaythai', ''), 'jnet': ('gbr_jnetwork', ''), 'muaylook': ('gbr_muaylok', ''),
       'titans': ('gbr_shinnihon', ''), 'syuken': ('gbr_shuken', ''), 'shuken': ('gbr_shuken', ''),
       'newkick': ('gbr_shinnihon', ''), 'ma': ('gbr_majkf', ''), 'nagoya': ('gbr_nagoyakick', ''), 'rebelsex': ('gbr_rebels', ''),
       'kick': ('gbr_kos', ''),
       # 94回目に足した：小林聡プロデュースの Survivor（新宿FACE、2009〜2011年）、横浜のムエタイ（Suk Daawrung Muay Thai・Muay Thai Wave from YOKOHAMA）（沖縄の琉球かきだみし（kakidamishi）はおやじバトル・アマチュアの試合が混ざり見分けがつかないので入れていない）
       'survivor': ('gbr_survivor', ''), 'yokohama': ('gbr_sukdaawrung', ''), 'muay': ('gbr_sukdaawrung', ''),
       # 女子キックの天空（2005〜2007年）、KICK the ROOTS（2010〜2011年）、APKF（アジア太平洋キックボクシング連盟。THE SUPER KICKBOXING）
       'tenku': ('gbr_tenku', ''), 'roots': ('gbr_roots', ''), 'apkf': ('gbr_apkf', ''),
       'realdeal': ('gbr_realdeal', ''),
       'fujiwara': ('gbr_fujiwara', ''),
       'tenkaichi': ('gbr_tenkaichi', ''),
       'legend': ('gbr_legend', '')}   # 宝塚の「レジェンド」（キックと空手の大会）のキックの試合だけ（熊本の LEGEND は総合の団体 legend_japan として入っているので、94回目は宝塚の会場のページだけ読んだ）   # 沖縄の TENKAICHI のキックの試合（総合の試合は海外の記録サイトから入っている。build の後でキックの見出しの無い試合は外した）   # 藤原祭り（2009年以降。2008年までは全日本キックの大会として入っている）   # 福岡の BATTLE EVENT REALDEAL（2006〜2012年）。ジム対抗戦・プロ査定試合・トライアウトなどは build の後で外した（94回目）
# 団体の名前が住所に無いページ（住所の団体名がほかの団体と同じ）を、住所ごとに決める（94回目）
GBR_URL = {'https://gbring.com/sokuho/result/result2010_08/0808_muaythai.htm': ('gbr_sukdaawrung', ''),   # MuayThai Wave from YOKOHAMA 9
           'https://gbring.com/sokuho/result/result2012_08/0805_muaythai.htm': ('gbr_sukdaawrung', ''),   # Muay Thai Wave from YOKOHAMA 11
           'https://gbring.com/sokuho/result/result2009_10/1012_krush_02.htm': ('gbr_survivor', ''),       # 小林聡プロデュース 中村高明引退記念興行
           # Muay Thai WINDY Super Fight vol.3・4・5・7・10（住所は _family。ジュニア・アマチュアの大会のページは入れない）
           'https://gbring.com/sokuho/result/result2010_06/0613_family.htm': ('gbr_windy', ''), 'https://gbring.com/sokuho/result/result2010_09/0919_family.htm': ('gbr_windy', ''),
           'https://gbring.com/sokuho/result/result2010_11/1107_family.htm': ('gbr_windy', ''), 'https://gbring.com/sokuho/result/result2011_06/0619_family.htm': ('gbr_windy', ''),
           'https://gbring.com/sokuho/result/result2011_12/1218_family.htm': ('gbr_windy', '')}   # kick の住所は KING OF STRIKERS（福岡）だけ入れる（下の main）
# 読まないページ（アマチュアの大会）
SKIP = {'https://gbring.com/sokuho/result/result2012_04/0401_rebels.htm'}


def gbr_org(url):
    if url in SKIP:
        return None
    if url in GBR_URL:
        return GBR_URL[url]
    m = re.search(r'gbring\.com/sokuho/result/.*/\d{4}_([a-z0-9-]+?)(?:_\d+)?\.htm', url)
    return GBR.get(m[1]) if m else None


# eFight の試合結果の記事（probe-web の履歴に残っていたもの。見出しの【】で団体を決める）→ (フォルダ, この日より前の大会だけ)
EFH = [(r'レベルス|REBELS', 'efh_rebels', '2021-01-01'), (r'新日本キック', 'efh_shinnihon', ''), (r'^NJKF$|ニュージャパンキック', 'efh_njkf', '2009-01-01'),
       (r'J-NETWORK|J-GIRLS', 'efh_jnetwork', ''), (r'MA日本キック|MAキック', 'efh_majkf', ''), (r'ホーストカップ|HOOST', 'efh_hoostcup', '2022-12-01'),
       (r'イノベーション|INNOVATION', 'efh_innovation', ''), (r'^NKB$', 'efh_nkb', '2019-01-01'), (r'ジャパンキック', 'efh_jka', '2019-01-01'),
       (r'KNOCK OUT', 'efh_knockout', '2021-01-01'), (r'^BOM$', 'efh_bom', ''), (r'ムエローク', 'efh_muaylok', ''), (r'蹴拳', 'efh_shuken', ''),
       (r'ムエタイオープン', 'efh_mtopen', ''), (r'全日本キック', 'efh_ajkf', '2011-01-01'), (r'KHAOS', 'efh_khaos', ''), (r'WPMF', 'efh_wpmf', '')]


def efh_org(tag):
    for rx, f, until in EFH:
        if re.search(rx, tag or ''):
            return f, until
    return None


def org_of(url, text):
    if 'efight.jp' in url:
        g = efh_org(text)
        return g[0] if g else ''
    if 'gbring.com' in url:
        g = gbr_org(url)
        return g[0] if g else ''
    for rx, f in URLORG:
        if re.search(rx, url):
            return f
    for rx, f in ORGS:
        if re.search(rx, text):
            return f
    return ''


def add_event(res, folder, date, name, venue, url, bouts):
    name = re.sub(r'\s+', ' ', name.replace('"', ' ')).strip()
    if re.match(r'^「[^「」]*」$', name):
        name = name[1:-1]
    if not name or len(name) > 70 or re.match(r'^開場|^\d', name):
        name = DEFNAME.get(folder) or DEFNAME.get('bro_' + folder.split('_', 1)[1], '') or folder.split('_', 1)[1].upper()
    sid = date.replace('-', '')
    cur = res.setdefault(folder, {}).setdefault(sid, {'ev': {'sb_id': sid, 'date': date, 'name': name, 'venue': venue, 'url': url}, 'bouts': []})
    have = {frozenset((x['fighter1'], x['fighter2'])) for x in cur['bouts']}
    if len(bouts) > len(cur['bouts']):
        cur['ev'] = {'sb_id': sid, 'date': date, 'name': name, 'venue': venue or cur['ev']['venue'], 'url': url}
    for x in bouts:
        if frozenset((x['fighter1'], x['fighter2'])) not in have:
            x['sb_id'] = sid
            cur['bouts'].append(x)


def main(d):
    idx, tags = {}, {}
    for l in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
        p = l.split()
        if len(p) >= 4 and p[1] == '200':
            idx[p[0]] = p[3]
            tags[p[0]] = ' '.join(p[4:])
    res = {}
    for n, url in idx.items():
        path = os.path.join(d, n + '.html')
        if not os.path.exists(path):
            continue
        t = dec(open(path, 'rb').read())
        if 'efight.jp' in url:
            import efight_kick
            g = efh_org(tags.get(n))
            if not g:
                continue
            e, bouts = efight_kick.parse(efight_kick.body_lines(t), '')
            if not e['date'] or not bouts or (g[1] and e['date'] >= g[1]) or re.search(r'アマチュア|記者会見', e['name']):
                continue
            add_event(res, g[0], e['date'], e['name'] or DEFNAME.get(g[0], ''), e['venue'], url, bouts)
            continue
        date, name, venue, around, abroad = head_info(t, url)
        if not date or abroad or re.search(r'アマチュア|記者会見', name):
            continue
        g = gbr_org(url) if 'gbring.com' in url else None
        if g and g[1] and date >= g[1]:
            continue
        folder = org_of(url, around + ' ' + name)
        if not folder:
            continue
        if folder == 'gbr_kos' and 'KING OF STRIKERS' not in name:
            continue
        if folder == 'gbr_m1muaythai':
            if re.search(r'Kid|九州大会|アマ', name):   # M-1 のアマチュア・キッズの大会は入れない
                continue
            if 'ムエローク' in name:   # GBR の m-1 の住所にあるムエロークの大会
                folder = 'gbr_muaylok'
        if '<!--選手名-->' in t or '<!--名前-->' in t:   # 1999年のページは <!--名前-->
            bouts = parse_table(t)
        else:
            _, bouts = BK.parse(BK.body_lines(t))
        if not bouts:
            continue
        name = re.sub(r'^\(?(レポ|結果|速報)[^)]*\)?\s*', '', name).strip()
        add_event(res, folder, date, name, venue, url, bouts)
    for folder, days in res.items():
        path = os.path.join(ROOT, 'data', folder)
        os.makedirs(path, exist_ok=True)
        old_e = BK_read(os.path.join(path, 'events.tsv'))
        old_b = BK_read(os.path.join(path, 'bouts.tsv'))
        evs = {e['sb_id']: e for e in old_e}
        bs = {}
        for b in old_b:
            bs.setdefault(b['sb_id'], []).append(b)
        for sid, v in days.items():
            nums = [x['match_no'] for x in v['bouts']]
            if not all(nums) or len(set(nums)) < len(nums):
                for i, x in enumerate(v['bouts']):
                    x['match_no'] = str(len(v['bouts']) - i)
            # 前に書いた同じ日の大会があれば試合を足す（同じ組み合わせは重ねない）。大会の出典は試合の多いほう
            prev = bs.get(sid, [])
            have = {frozenset((x['fighter1'], x['fighter2'])) for x in prev}
            add = [x for x in v['bouts'] if frozenset((x['fighter1'], x['fighter2'])) not in have]
            if sid not in evs or len(v['bouts']) > len(prev):
                evs[sid] = v['ev']
            merged = prev + add
            if add and prev:
                for i, x in enumerate(merged):
                    x['match_no'] = str(len(merged) - i)
            bs[sid] = merged
        with open(os.path.join(path, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows([evs[k] for k in sorted(evs)])
        with open(os.path.join(path, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            for k in sorted(bs):
                w.writerows(bs[k])
        print(folder, '大会', len(evs), '試合', sum(len(x) for x in bs.values()))


def BK_read(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


if __name__ == '__main__':
    main(sys.argv[1])
