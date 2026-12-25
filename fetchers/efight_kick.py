"""公式サイトに結果の一覧が無いキックの団体の試合結果を、eFight（efight.jp）の試合結果の記事から取り込む。

団体ごとの eFight のタグのページ（https://efight.jp/t/<タグ>/page/N）にある「result-」の記事を全部読み、
data/efight_<フォルダ>/events.tsv（sb_id, date, name, venue, url）と
data/efight_<フォルダ>/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。1つの大会に記事が何本かあるとき（メインだけの速報と全試合の記事）は、
大会の日付ごとに1つにまとめ、同じ組み合わせの試合は重ねない。sb_id は大会の日付（YYYYMMDD）。

記事の形：
  『KING OF SOUL: Vol.8.5（EX）』
  2025年10月19日（日）大阪・世界館
  ▼第23試合　…　3分3R
  〇ヤン・マイケル（ルーマニア/フリー/KROSS×OVER）
  判定3－0　※30－26、30－26、29－26
  ●サム“タンク”エマニュエル（グアム/Guam Muay Thai/KING OF SOUL）
勝者は印（○〇◎＝勝ち、●×＝負け、△＝引き分け）だけで決める（推測しない）。記事が何ページかに分かれていれば全部読む。
エキシビション・アマチュアの試合は入れない。

使い方: python3 fetchers/efight_kick.py [タグ ...]
"""
import csv
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://efight.jp'
# eFight のタグ → data/ のフォルダ（build.py の一覧にも同じフォルダを書く）
# KNOCK OUT・REBELS は2021年から KNOCK OUT 公式（fetchers/knockout.py）にあるので、それより前の大会だけ（同じ大会を二重に入れない）
# 大会名がこの形に合うものだけ入れる（knock-out のタグには、KNOCK OUT の前の「NO KICK NO LIFE」の大会も付いている）
NAME_OK = {'legend': r'火の国', 'knock-out': r'KNOCK OUT', 'm-1': r'ムエタイ|MUAY|Muay'}   # m-1 のタグには M-1 の総合格闘技の大会も付くので、ムエタイの大会（M-1ムエタイチャレンジ）だけ
TAGS = {'majapankick': ('efight_majkf', ''), 'rebels': ('efight_rebels', '2021-01-01'), 'j-network': ('efight_jnetwork', ''), 'knock-out': ('efight_knockout', '2021-01-01'),
        '新日本キック': ('efight_shinnihon', ''), 'khaos': ('efight_khaos', ''), 'wpmf': ('efight_wpmf', ''),
        'nkb': ('efight_nkb', '2019-01-01'),
        'K-1甲子園': ('efight_k1koshien', ''), 'ジャパンキック': ('efight_jka', '2019-01-01'), 'イノベーション': ('efight_innovation', ''),
        # 92回目に足した：公式の取り込みがある団体は、公式に無い年だけ（シュートボクシングは2010年から・NJKF は2009年から公式）
        'shootboxing': ('efight_sb', '2010-01-01'), 'njkf': ('efight_njkf', '2009-01-01'), 'j-girls': ('efight_jgirls', ''),
        '全日本キック': ('efight_ajkf', ''), 'ムエローク': ('efight_muaylok', ''), 'bom': ('efight_bom', ''), 'm-1': ('efight_m1muaythai', ''),
        'ムエタイsf': ('efight_mtsf', ''),   # 108回目：Suk Wanchai MuayThai Super Fight（名古屋。2015年から）
        'korakuen-jambull': ('efight_jambull', ''), 'goat': ('efight_goat', ''), 'burst': ('efight_burst', ''),   # 108回目：後楽園ジャンブル・キックボクシングフェス（GOAT）・BURST（栃木）
        # 108回目：試合結果の記事の一覧（カテゴリ「試合結果」8,586本）で、このサイトに大会が無かったタグ
        'tenkaichi': ('efight_tenkaichi', ''), 'バウト': ('efight_bout1', ''), 'bout': ('efight_bout2', ''), 'zone': ('efight_zone', ''),
        'no-kick-no-life': ('efight_nknl', ''), 's-battle': ('efight_sbattle', ''), 'm-one': ('efight_mone', ''),
        'stand-up': ('efight_standup', ''), 'スックワンキントーン': ('efight_suk', ''), 'チャクリキ': ('efight_chakuriki', ''), '野良犬祭': ('efight_norainu', ''),
        'バンゲリングベイ': ('efight_bungeling', ''), 'トリビュレート': ('efight_tribelate', ''), 'オラオラ': ('efight_oraora', ''), 'apkf': ('efight_apkf', ''),
        'blade': ('efight_blade', ''), 'arousal': ('efight_arousal', ''), 'legend': ('efight_legend', '')}   # legend のタグは宮野道場のレジェンド・ボクシングにも付くので、火の国格闘伝説 LEGEND（熊本）だけ（NAME_OK）   # KROSS×OVER のタグは、前からある大会の試合と二重になり data/fixes.tsv が当たらなくなったのでやめた（108回目）
# 108回目に足したタグ：海外の大会は入れない（会場で見る）。KICK_ONLY のタグは MMA・グラップリングの試合を入れない
# （TENKAICHI・BOUT はその日の MMA の試合が海外の記録サイトから英字の名前で入っていて、二重になるため）
NEW_TAGS = {'korakuen-jambull', 'goat', 'burst', 'tenkaichi', 'バウト', 'bout', 'zone', 'no-kick-no-life', 's-battle', 'm-one',
            'stand-up', 'スックワンキントーン', 'チャクリキ', '野良犬祭', 'バンゲリングベイ', 'トリビュレート', 'オラオラ', 'apkf', 'blade', 'arousal', 'legend'}
KICK_ONLY = {'tenkaichi', 'バウト', 'bout', 'zone', 'burst', 'チャクリキ', 'トリビュレート', 'オラオラ', '野良犬祭', 'arousal', 'legend'}
REQUIRE_R = {'arousal'}
ABROAD = r'中国|タイ|韓国|香港|台湾|ミャンマー|カンボジア|アメリカ|オランダ|イタリア|フランス|ドイツ|ロシア|オーストラリア|シンガポール|マカオ|ベトナム|フィリピン|モンゴル|ウズベキスタン'   # ジャパンキックは2019年から公式（fetchers/jka.py）   # NKB は2019年から NKB 公式（fetchers/nkb.py）にある
MK = {'○': 'w', '〇': 'w', '◯': 'w', '◎': 'w', '●': 'l', '×': 'l', '✕': 'l', '△': 'd', '-': 'n', '－': 'n', '―': 'n', 'ー': 'n'}   # 「-」は無効試合・エキシビションの印（無効試合だけ使う。120回目）。「▲」は写真の説明の印なので読まない


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def body_lines(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    i = t.find('（最終更新')
    t = t[i:] if i >= 0 else t
    t = t.split('ツイート')[0]
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in t.split('\n') if x.strip()]


def article_links(page):
    out = []
    for u in re.findall(r'href="(?:https://efight\.jp)?(/result-\d{8}_\d+)/?"', page):
        if u not in out:
            out.append(u)
    return out


def fighter(x):
    m = re.match(r'^([○〇◯◎●×✕△]|[-－―ー](?=[^\d\s-]))\s*(.+?)\s*(?:\((.*)\))?\s*$', x)
    if not m:
        return None
    import shootboxing
    from rise import norm_name
    name = norm_name(re.sub(r'\s*\(.*$', '', m[2]))
    name = re.sub(r'^(?:王者|挑戦者|前王者|暫定王者)[・･]', '', name)   # 「王者・入田和樹 vs 挑戦者・大道翔貴」（108回目）
    gym = shootboxing.gym(re.sub(r'^[ぁ-ゖー・\s]+/', '', m[3] or ''))   # 「吉野楓香(よしの・ふうか/闘神塾/…)」の読みがなは所属ではない（120回目）
    if re.search(r'級|王者|位$', gym):
        gym = ''
    return MK[m[1]], name, gym


def fix_day(d, wd, pub=''):
    """記事の日付と曜日が合わないとき（BOM ouroboros 2021 の「2021年9月25日(日)」。9月25日は土曜）、曜日の合う前後1日に直す（92回目）。
    pub（記事の住所の日付＝記事が出た日。result-YYYYMMDD_番号）より後の日には直さない（NKB 武士シリーズ VOL.2 の「2016年4月16日（日）」は
    4月16日に出た記事で、16日が正しかった。101回目）。"""
    import datetime
    W = '月火水木金土日'
    k = W.find(wd[:1]) if wd else -1
    try:
        a = datetime.date.fromisoformat(d)
    except ValueError:
        return d
    if k < 0 or a.weekday() == k:
        return d
    for dd in (1, -1):
        b = a + datetime.timedelta(days=dd)
        if b.weekday() == k:
            if pub and b.isoformat() > pub:
                return d
            return b.isoformat()
    return d


def oldform(lines):
    """2017年ごろまでの古い形の記事（見出しに▼が無く「第1試合 …」、負けた選手は「山口裕人●」と印が後ろ、所属は次の行の「(…)」）を新しい形にそろえる。"""
    if any(x.startswith('▼') for x in lines):
        return lines
    out = []
    for x in lines:
        if re.match(r'^(第\s*\d+\s*試合|メインイベント|セミファイナル|ダブルメインイベント)', x):
            out.append('▼' + x)
            continue
        m = re.match(r'^(.+?)\s*([○〇◯◎●×✕△])$', x)
        if m and len(m[1]) <= 30 and not re.search(r'[○〇◯◎●×✕△]', m[1]):
            x = m[2] + m[1]
        if x.startswith('(') and out and out[-1][:1] in MK and '(' not in out[-1]:
            out[-1] += x
            continue
        out.append(x)
    return out


def parse(lines, sb_id, pub=''):
    """記事の行 → (大会, 試合)"""
    from rise import parse_method
    lines = oldform(lines)
    ev = {'sb_id': sb_id, 'date': '', 'name': '', 'venue': ''}
    for i, x in enumerate(lines[:12]):
        m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日\s*(?:\(([^)]*)\))?\s*(.*)$', x)
        if m:
            ev['date'] = fix_day(f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}', m[4] or '', pub)
            ev['venue'] = m[5].strip()
            if i > 0 and len(lines[i - 1]) <= 60 and '。' not in lines[i - 1]:
                ev['name'] = re.sub(r'^[『「](.*)[』」]$', r'\1', lines[i - 1]).strip().strip('『』「」')
            break
    if not ev['date'] and pub:   # 年の無い日付の行「10月23日(日)東京・後楽園ホール」（TITANS NEOS 31 など）。年は記事が出た日から（記事は大会の数日後。103回目）
        for i, x in enumerate(lines[:12]):
            m = re.match(r'^(\d{1,2})月(\d{1,2})日\s*(?:\(([^)]*)\))?\s*(.*)$', x)
            if m and len(m[4]) <= 40 and '。' not in m[4]:
                y = int(pub[:4]) - (1 if f'{pub[:4]}-{int(m[1]):02d}-{int(m[2]):02d}' > pub else 0)
                ev['date'] = fix_day(f'{y}-{int(m[1]):02d}-{int(m[2]):02d}', m[3] or '', pub)
                ev['venue'] = m[4].strip()
                if i > 0 and len(lines[i - 1]) <= 60 and '。' not in lines[i - 1]:
                    ev['name'] = re.sub(r'^[『「](.*)[』」]$', r'\1', lines[i - 1]).strip().strip('『』「」')
                break
    bouts, head, fs, meth = [], '', [], ''
    for x in lines:
        if x.startswith('▼'):
            head, fs, meth = x.lstrip('▼').strip(), [], ''
            continue
        f = fighter(x)
        if f and f[0] == 'n' and ('(' not in x or len(x) > 120 or fs and fs[0][0] != 'n'):
            f = None   # 「-」で始まるただの文
        if f and fs and fs[0][0] == 'n' and f[0] != 'n':
            fs, meth = [], ''
        if f and head:
            fs.append(f)
            if len(fs) == 2:
                (k1, n1, g1), (k2, n2, g2) = fs
                fs = []
                if not meth or re.search(r'エキシ|アマチュア|勝敗な|不戦|中止', meth + head) or 'n' in (k1, k2) and not re.search(r'無効|ノーコンテスト', meth):
                    meth = ''
                    continue
                winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
                if re.search(r'無効|ノーコンテスト', meth):
                    winner = 'nc'
                if winner:
                    mt = re.sub(r'\s*※.*$', '', meth)
                    mt = re.sub(r'^(T?KO)\s*(\d+)\s*R\s*(\d+)分(\d+)秒', r'\1 \2R\3分\4秒', mt)
                    method, rd, tm = parse_method(mt, head)
                    if not rd:
                        r2 = re.search(r'(\d+)\s*R', mt)
                        rd = r2[1] if r2 and not method.startswith('判定') else ''
                    if winner == 'draw' and method in ('', 'ドロー', '判定'):
                        method = '引き分け'
                    dm = re.match(r'^(?:ドロー|引き?分け?)\s*[(（]?\s*(?:判定)?\s*(\d)\s*[-－]\s*(\d)', mt)
                    if winner == 'draw' and dm:   # 「ドロー(1-0/30-29、29-29、29-29)」は判定1-0の引き分け（採点から数え直さない。108回目）
                        method = f'判定{dm[1]}-{dm[2]}'
                    mno = re.search(r'第\s*(\d+)\s*試合', head)
                    lab = re.match(r'^(\S+)', head)
                    bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': lab[1] if lab else '', 'title': re.sub(r'^\S+\s*', '', head),
                                  'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
                meth = ''
            continue
        if len(fs) == 1 and not meth and re.match(r'^(再?延長|負傷|本戦)?\s*R?\s*(判定|T?KO|反則|失格|ドクター|ドロー|引き?分|無効|ノーコンテスト|\d+\s*R|一本)', x):
            meth = x
    return ev, bouts


def run(tag):
    import common
    folder = os.path.join(ROOT, 'data', TAGS[tag][0])
    until = TAGS[tag][1]
    if not GYMS_OUT:
        os.makedirs(folder, exist_ok=True)
    arts = []
    for n in range(1, 80):
        page = get(f'{BASE}/t/{urllib.parse.quote(tag)}' + (f'/page/{n}' if n > 1 else ''))
        got = [u for u in article_links(page) if u not in arts]
        if not page or ('/page/' + str(n + 1)) not in page and not got:
            break
        arts.extend(got)
        if ('/page/' + str(n + 1)) not in page:
            break
        time.sleep(1)
    print(tag, '試合結果の記事', len(arts))
    byday = {}
    for u in arts:
        page = get(BASE + u + '/')
        if not page:
            continue
        lines = body_lines(page)
        for k in range(2, 8):   # 何ページかに分かれた記事
            if f'{u}/{k}/' not in page:
                break
            lines += body_lines(get(f'{BASE}{u}/{k}/'))
            time.sleep(0.5)
        pm = re.search(r'result(?:_s)?-(\d{4})(\d{2})(\d{2})_(\d+)', u)   # 記事が出た日（記事番号が10万より小さい古い記事は日付があてにならないので使わない）
        e, b = parse(lines, '', f'{pm[1]}-{pm[2]}-{pm[3]}' if pm and int(pm[4]) >= 100000 else '')
        if bool(e['date']) != bool(b):
            print('読めなかった記事（日付か試合の片方だけ読めた）', u, e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if GYMS_OUT and e['date'] and b and not re.search(r'記者会見|アマチュア|J-GROW|SMASHERS', e['name']):   # 所属だけ出す（作業7 2026-12-25）
            for x in b:
                GYMROWS.append([tag, e['date'], e['name'], e['venue'], BASE + u + '/', x['match_no'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner']])
            time.sleep(0.7)
            continue
        if not e['date'] or not b or (until and e['date'] >= until) or re.search(r'記者会見|アマチュア|J-GROW|SMASHERS', e['name']):   # J-GROW は J-NETWORK のアマチュアの大会。同じ日のプロの大会（J-FIGHT 41 など）とまとめて消えていた。SMASHERS は INNOVATION の子どものアマチュアの大会で、同じ日の CHAMPIONS CARNIVAL2015 に50試合まざっていた（作業1 2026-12-25）
            continue
        if tag in NAME_OK and not re.search(NAME_OK[tag], e['name']):
            continue
        if tag in NEW_TAGS and re.search(ABROAD, e['venue'] or ''):
            continue
        if tag in REQUIRE_R:   # AROUSAL の記事の後ろの「51kg契約」のような、ラウンドの書かれていない子どもの試合は入れない
            b = [x for x in b if re.search(r'\d\s*R', x['title'] or '')]
            if not b:
                continue
        if tag in KICK_ONLY:
            b = [x for x in b if not re.search(r'MMA|総合|修斗|パンクラス|グラップリング|柔術|ボクシングルール|プロボクシング|バーリ|O・F特別', (x['label'] or '') + ' ' + (x['title'] or ''))]
            if not b:
                continue
        e['name'] = e['name'] or {'majapankick': 'MA日本キック', 'rebels': 'REBELS', 'j-network': 'J-NETWORK', '新日本キック': '新日本キック',
                                   'khaos': 'KHAOS', 'wpmf': 'WPMF', 'nkb': 'NKB',
                                   'K-1甲子園': 'K-1甲子園', 'ジャパンキック': 'ジャパンキック', 'イノベーション': 'INNOVATION',
                                   'shootboxing': 'シュートボクシング', 'njkf': 'NJKF', 'j-girls': 'J-GIRLS', '全日本キック': '全日本キック',
                                   'ムエローク': 'ムエローク', 'bom': 'BOM', 'm-1': 'M-1ムエタイチャレンジ', 'ムエタイsf': 'MuayThai Super Fight', 'korakuen-jambull': '後楽園ジャンブル', 'goat': 'キックボクシングフェス GOAT', 'burst': 'BURST', 'tenkaichi': 'TENKAICHI', 'バウト': 'BOUT', 'bout': 'BOUT', 'zone': 'ZONE', 'no-kick-no-life': 'NO KICK NO LIFE', 's-battle': 'S-BATTLE', 'm-one': 'M-ONE', 'stand-up': 'Stand up', 'スックワンキントーン': 'スック・ワンキントーン', 'チャクリキ': 'チャクリキ', '野良犬祭': '野良犬祭', 'バンゲリングベイ': 'バンゲリングベイ', 'トリビュレート': 'TRIBELATE', 'オラオラ': 'オラオラコロシアム', 'apkf': 'APKF', 'blade': 'BLADE', 'arousal': 'AROUSAL', 'legend': '火の国格闘伝説 LEGEND'}.get(tag, tag)
        sid = e['date'].replace('-', '')
        cur = byday.setdefault(sid, {'ev': dict(e, sb_id=sid, url=BASE + u + '/'), 'bouts': []})
        have = {frozenset((x['fighter1'], x['fighter2'])) for x in cur['bouts']}
        add = [x for x in b if frozenset((x['fighter1'], x['fighter2'])) not in have]
        if len(b) > len(cur['bouts']):   # 試合の多い記事（全試合の結果）を大会の出典にする
            cur['ev'] = dict(e, sb_id=sid, url=BASE + u + '/')
        for x in add:
            x['sb_id'] = sid
        cur['bouts'] += add
        time.sleep(0.7)
    if GYMS_OUT:
        return True
    evs, bs = [], []
    for sid, v in sorted(byday.items()):
        nums = [x['match_no'] for x in v['bouts']]
        if not all(nums) or len(set(nums)) < len(nums):
            for i, x in enumerate(v['bouts']):
                x['match_no'] = str(len(v['bouts']) - i)
        evs.append(v['ev'])
        bs.extend(v['bouts'])
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    if common.shrank(os.path.join(folder, 'events.tsv'), len(evs), least=5):
        print('!!! 読めた大会が前より大きく少ないので書き込まない', tag, len(evs))
        return False
    with open(os.path.join(folder, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(folder, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print(tag, '大会', len(evs), '試合', len(bs))
    return True


# GYMS_OUT＝ファイルの住所：大会・試合を書かず、記事の「名前（所属）」を全部（公式の取り込みがある年も）その表に出すだけ。
# 公式の結果に所属の無い試合の所属を埋めるため（作業7 2026-12-25）。TAGS に無いタグも読める。
GYMS_OUT = os.environ.get('GYMS_OUT', '')
GYMROWS = []

if __name__ == '__main__':
    if GYMS_OUT:
        for t in (sys.argv[1:] or list(TAGS)):
            TAGS.setdefault(t, ('efight_gymsonly', ''))
            try:
                run(t)
            except Exception as ex:
                print('ERR', t, ex)
        os.makedirs(os.path.dirname(os.path.join(ROOT, GYMS_OUT)), exist_ok=True)
        with open(os.path.join(ROOT, GYMS_OUT), 'w', encoding='utf-8', newline='') as fp:
            fp.write('tag\tdate\tname\tvenue\turl\tmatch_no\tfighter1\tgym1\tfighter2\tgym2\twinner\n')
            for r in GYMROWS:
                fp.write('\t'.join(str(c).replace('\t', ' ') for c in r) + '\n')
        print('所属の行', len(GYMROWS))
        sys.exit(0)
    ok = all([run(t) for t in (sys.argv[1:] or list(TAGS))])
    sys.exit(0 if ok else 1)
