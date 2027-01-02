"""公式の結果の一覧を自動で読んでいない MMA の団体・大会の全試合結果を、BOUTREVIEW（www.boutreview.com）の「試合結果」の記事から自動で取り込む（作業E 10回目）。

THE ACE・KROSS×OVER・PFC・ROMAN・BLOOM FC・HEAT・ACF・POUNDOUT・Breakthrough Combat・TTF CHALLENGE・TOPTIER・DEFEAT・BEAST・STYLE FC。
（パンクラス・DEEP・修斗・RIZIN・GRACHAN・WARDOG・NEXUS・GLADIATOR は公式から毎日入る。そのうち DEEP・NEXUS・GRACHAN・修斗は、公式の取り込みが読まない
キック・グラップリングの試合だけをこの記事から足す。キックだけの団体は fetchers/boutreview_kick.py）
BOUTREVIEW は WordPress なので、「試合結果」のカテゴリ（番号2）の新しい100本を JSON でまとめて取り、題名の頭で団体を決める。
書く形は K-1・RISE と同じ（data/bm_<団体>/ の events.tsv・bouts.tsv）。大会の番号は記事の番号（item_155122 → 155122）。
手で入れた大会（data/core/events.tsv に同じ団体・同じ日の大会があるもの）と、START より前の大会は書かない。

記事の形（団体によって3通り）：
  第10試合 メインイベント … PRO-MMA WELTERWEIGHT(-77.1kg) … 5分3R    第8試合 MMAバンタム級        ×島袋チカラ(CORE)【1R3:08 TKO】○浩志(BRAVE)
  ○マックス・ザ・ボディ(BRAVE/王者)                                     青木大地(POD GYM) vs 中西テツオ(EQUIPO CERO)
  ×高木 健太(KICK THE BEAT 国立/挑戦者)                                 勝者:中西テツオ
  2R 0′21′′TKO パウンド                                               延長判定3–0(28-29/28-29/28-29)
勝者は印か「勝者:」の名前だけで決める（推測しない）。ルールは見出し（無ければ「MMA PART」「KICK PART」の区切り）で決め、分からない試合は入れない（ログに出す）。
エキシビション・ジュニア・キッズ・アマチュア・プロレス・ボクシングなどの試合は入れない。

使い方: python3 fetchers/boutreview_mma.py [--jsonl 保存したJSONの行]   （--jsonl は表示だけ）
"""
import csv
import html as H
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boutreview_kick as BK   # noqa: E402

ROOT = BK.ROOT
API = 'https://www.boutreview.com/3/wp-json/wp/v2/posts?categories=2&per_page=50&page={}&_fields=date,link,title,content'
START = '2026-12-01'
# 題名の頭, 団体のキー（フォルダは data/bm_<キー>/。build.py の一覧にも同じキーを書く）
PROMOS = [
    (r'(?i)[【\[]?\s*(?:NTT\s*(?:ドコモ|docomo)\s*presents\s*)?THE\s*ACE\b', 'the_ace'),   # THE ACE（Lemino修斗 が 2027年1月22日の THE ACE.1 から独立。修斗公式の結果の一覧に無いので、この記事から大会ごと入れる。build.py の ACE の段。作業5 2027-01-02 61回目）
    (r'KROSS.OVER(?!.*アマチュア大会)', 'krossxover'), (r'PFC\b', 'pound_4_pound_fighting_championship'), (r'ROMAN\b', 'roots_of_martial_arts_network'),
    (r'BLOOM', 'bloom_fighting_championship'), (r'HEAT\b', 'heat'), (r'ACF\b', 'atoys_challenge_fight'), (r'POUND ?OUT\b', 'poundout'),
    (r'Breakthrough Combat|BREAKTHROUGH COMBAT', 'breakthrough_combat'), (r'TTF\b', 'tribe_tokyo_fight'), (r'TOP ?TIER', 'top_tier_fighting_championship'),
    (r'DEEP(?!☆)', 'deep'), (r'(?:Fighting )?NEXUS', 'nexus'), (r'GRACHAN|グラチャン', 'grachan'), (r'(?:Lemino)?修斗', 'shooto'),   # 公式から毎日入る団体：中のキック・グラップリングの試合だけ足す（build.py の BMX）
    (r'DEFEAT\b', 'defeat'), (r'BEAST\b', 'beast'), (r'STYLE ?FC', 'style_fight_challenge'),
]
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
HEAD = re.compile(r'^(?:▼\s*)?(?:\S{0,8}(?:メインイベント|セミファイナル)\s*)?第\s*(\d+)\s*試合\s*(.*)$')
SKIP = re.compile(r'エキシ|ジュニア|JUNIOR|キッズ|KIDS|アマチュア|AMATEUR|プロレス|タッグ|相撲|アームレスリング|チキンコンバット|タイヤ|中学生|高校生|U-?1\d|空手|2対2|3対3', re.I)
T = r'[’\'′:：分]\s*(\d{1,2})\s*(?:[”"″秒]|[’\'′]{2})?'
MMA_ONLY = {'poundout', 'tribe_tokyo_fight', 'pound_4_pound_fighting_championship', 'top_tier_fighting_championship', 'bloom_fighting_championship', 'breakthrough_combat', 'deep', 'nexus', 'grachan', 'shooto', 'the_ace'}
RES = re.compile(r'^ポイント\s*\d|^フルタイムドロー|^(?:\d+\s*R\s*)?(?:延長\S{0,3}|負傷|本戦|再延長|テクニカル)?\s*判定|^\d+\s*R(?:\s|\d|T?KO|終了)|^\d{1,2}\s*[’\'′]\s*\d{1,2}|^T?KO|^一本|^反則|^失格|^時間切れ|^ノーコンテスト|^無効|^ドロー|^引き?分け|^\d{1,2}\s*[:分]\s*\d{1,2}')


def rule_of(head, section=''):
    """見出し（無ければ区切り）からルール：'MMA'・'キック'・'グラップリング'・'柔術'・''（分からない）"""
    for t in (head, section):
        if re.search(r'組技|GRAPPLING|グラップリング|サブミッション|コンバットレスリング', t, re.I):
            return 'グラップリング'
        if re.search(r'柔術|JIU-?JITSU', t, re.I):
            return '柔術'
        if re.search(r'MMA|総合|バーリ・?トゥード|バーリトゥード', t, re.I):
            return 'MMA'
        if re.search(r'KICK|キック|ムエタイ|MUAY|立ち技|K-1', t, re.I):
            return 'キック'
        if re.search(r'ボクシング|BOXING|空道|ラウェイ', t, re.I):
            return ''
    return ''


def method_of(m, head=''):
    """結果の行 → (決まり手, R, 時間)"""
    m = m.strip()
    m = re.sub(r'\s*※.*$', '', m)
    rd = tm = ''
    if re.match(r'^\d\s*[-–−ー―]\s*\d$', m):
        m = '判定' + m   # 「×YUMI(翔拳道)【0-3】○極楽鳥花(…)」（NEXUS の記事）
    k = re.search(r'(延長|再延長)?\s*(テクニカル|負傷)?\s*判定\s*[:：]?\s*(?:勝ち\s*)?(?:(\d)\s*[-–−ー―:]\s*(\d))?', m)
    if k:
        sc = ''
        if k[3]:
            a, b = sorted((int(k[3]), int(k[4])), reverse=True)
            sc = f'{a}-{b}'
        ext = k[1] or ('延長' if re.match(r'延長', m) else '')
        return f'{ext}{k[2] or ""}判定{sc}', '', ''
    k = re.match(r'^ポイント\s*(\d+)\s*[-–−ー:]\s*(\d+)', m)
    if k:
        a, b = sorted((int(k[1]), int(k[2])), reverse=True)
        return f'ポイント{a}-{b}', '', ''
    ext = bool(re.match(r'(?:再)?延長', m))
    r = re.search(r'(\d+)\s*R', m)
    if r:
        rd = r[1]
    t = re.search(r'(\d{1,2})\s*' + T, m)
    if t and int(t[2]) < 60:
        tm = f'{int(t[1])}:{int(t[2]):02d}'
    if not t:
        t2 = re.search(r'\d\s*R\s*(\d{1,2})\s*秒', m)   # 「1R17秒 TKO」
        if t2 and int(t2[1]) < 60:
            tm = f'0:{int(t2[1]):02d}'
            m = m.replace(t2[0], t2[0].split('R')[0] + 'R ', 1)
    rest = re.sub(r'(?:再?延長)?\s*\d+\s*R\s*(?:終了時?)?', ' ', m, count=1)
    if t:
        rest = re.sub(r'\d{1,2}\s*' + T, ' ', rest, count=1)
    rest = re.sub(r'^[\s、,・]+|[\s、,・]+$', '', rest)
    k = re.search(r'T?KO', rest)
    if k:
        det = (rest[:k.start()] + ' ' + rest[k.end():]).strip()
        det = re.sub(r'^[（(]\s*(.*?)\s*[)）]?$', r'\1', det).strip(' ・:：')
        det = re.sub(r'にて|による', '', re.sub(r'[（(]?\s*によるダウン×?\d*', '', det)).strip()
        kind = f'{k[0]}（{det}）' if det and len(det) <= 40 else k[0]
    elif re.search(r'ノーコンテスト|無効|によるNC', rest):
        kind = '無効試合'
    elif re.search(r'反則|失格', rest):
        kind = '反則'
    elif re.search(r'時間切れ|ドロー|引き?分け', rest):
        return '引き分け', '', ''
    elif re.search(r'ドクターストップ|レフェリーストップ|タオル|棄権|負傷', rest):
        kind = f'TKO（{rest[:30]}）'
    else:
        det = re.sub(r'^(?:テクニカル)?(?:一本|1本|サブミッション)(?:勝ち)?\s*', '', rest)
        det = re.sub(r'^[（(]\s*(.*?)\s*[)）]?$', r'\1', det).strip(' (（・※')
        kind = f'一本（{det}）' if det and len(det) <= 30 else '一本' if rest else ''
    if ext:
        rd = ''
    return kind, rd, tm


def person(x):
    """印のついた選手の行 → (印, 名前, 所属)"""
    x = re.sub(r'^[-ー–−―](?=\S)', '―', x)
    x = re.sub(r'^([○〇◯×●✕△―])\s*(?:暫定)?(?:王者|挑戦者)\s*(?=\S)', r'\1', x)
    f = BK.fighter(re.sub(r'\[[^\]]*\]', '', x))
    return (f[0], f[1], gym(f[2])) if f else None


def gym(g):
    """所属でないもの（国名だけ・フリー・読み仮名）を外す"""
    g = re.sub(r'^(?:韓国|台湾|中国|ブラジル|アメリカ|米国|タイ|モンゴル|フィリピン)[ /]\s*', '', g or '').strip()
    return '' if re.search(r'^フリー|^(?:韓国|台湾|中国|ブラジル|アメリカ|米国|タイ|モンゴル|フィリピン|無)$|^[ぁ-ん・ ]+$', g) else g


def plain(x):
    f = BK.fighter('○' + re.sub(r'\[[^\]]*\]|^\s*(?:暫定)?(?:王者|挑戦者)\s*', '', x.strip()))
    return (f[1], gym(f[2])) if f else None


def title_of(head, rule):
    """見出し → 「バンタム級(-61.2kg) 5分3R・キック」。階級・時間・タイトルマッチだけ残す"""
    EN = {'SUPERBANTAM': 'スーパーバンタム', 'SUPERFEATHER': 'スーパーフェザー', 'SUPERLIGHT': 'スーパーライト', 'SUPERWELTER': 'スーパーウェルター', 'LIGHTHEAVY': 'ライトヘビー', 'STRAW': 'ストロー', 'FLY': 'フライ',
          'BANTAM': 'バンタム', 'FEATHER': 'フェザー', 'FEATER': 'フェザー', 'LIGHT': 'ライト', 'WELTER': 'ウェルター', 'MIDDLE': 'ミドル', 'HEAVY': 'ヘビー', 'ATOM': 'アトム'}
    w = re.search(r'((?:スーパー|ライト|ミニ|ストロング)?(?:アトム|ストロー|フライ|バンタム|フェザー|ライト|ウェルター|ミドル|ヘビー|クルーザー)級|無差別級|オープンウェイト)', head)
    cls = w[1] if w else ''
    if not cls:
        e = re.search(r'(SUPER\s?BANTAM|SUPER\s?FEATHER|SUPER\s?LIGHT|SUPER\s?WELTER|LIGHT\s?HEAVY|STRAW|FLY|BANTAM|FEATHER|FEATER|LIGHT|WELTER|MIDDLE|HEAVY|ATOM)\s*WEIGHT', head)
        cls = EN[re.sub(r'\s', '', e[1])] + '級' if e else ''
    kg = re.search(r'-?\d+(?:\.\d+)?\s*kg', head, re.I)
    if kg:
        cls = f'{cls}({kg[0]})' if cls else kg[0] + '契約'
    tm = re.search(r'\d+\s*分\s*\d+\s*R', head)
    women = '女子 ' if re.search(r'女子|GIRLS', head) else ''
    ti = 'タイトルマッチ' if re.search(r'タイトルマッチ|王座決定(?!トーナメント(?!決勝))|王者決定(?!トーナメント(?!決勝))', head) else ''
    a = ' '.join(x for x in (women + cls, re.sub(r'\s', '', tm[0]) if tm else '') if x)
    return '・'.join(x for x in (a, '' if rule == 'MMA' else rule, ti) if x)


def blocks(lines):
    """「第N試合」の見出しごとに (番号, 見出し, 区切り, 中の行)"""
    out, cur, sec, part = [], None, '', 0
    last = None
    for x in lines:
        m = HEAD.match(x)
        if m and len(x) <= 160:
            n = int(m[1])
            cur = (n, m[2].strip(), sec, [])
            out.append(cur)
            last = n
            continue
        if re.fullmatch(r'[■◆▼【\s]*(?:[A-Z\s-]*MMA|[A-Z\s-]*KICK|GRAPPLING|グラップリング|キック(?:ボクシング)?)\s*(?:PART|パート|の部|部門)?[】\s]*', x):
            sec = x
            cur = None
            continue
        if cur is not None:
            cur[3].append(x)
    return out


def parse_body(lines, default=''):
    """記事の行 → (試合の一覧, 読めなかった見出し)"""
    out, bad = [], []
    for no, head, sec, body in blocks(lines):
        if body and not head:
            head = body[0] if len(body[0]) <= 100 and not person(body[0]) and ' vs ' not in body[0] else head
        elif body and not person(body[0]) and not re.search(r'\bvs\b', body[0]) and len(body[0]) <= 70 and '。' not in body[0] and re.search(r'級|kg|\d分|ルール|MMA|KICK', body[0]):
            head = head + ' ' + body[0]
        if not rule_of(head, sec):   # 「(株)イサミ presents 宿命 22」のように、ルールの書いた見出しが2〜3行目にある試合
            for x in body[:4]:
                if person(x):
                    break
                if len(x) <= 90 and '。' not in x and rule_of(x):
                    head = x
                    break
        if SKIP.search(head):
            continue
        fs, win, meth, k = [], '', '', 0
        for x in body[:14]:
            if re.match(r'^[(（※【\s]*(?:試合)?中止|^.{0,40}(?:欠場|計量失格).{0,20}(?:中止|不戦)|^※?\s*(?:この)?試合(?:は|が)?中止', x) and not meth:
                fs = []
                break
            one = re.match(r'^([○〇◯×●✕△―ー-].+?)\s*【(.+?)】\s*([○〇◯×●✕△―ー-].+)$', x)
            if one and not fs:
                a, b = person(one[1]), person(one[3])
                if a and b:
                    fs, meth = [a, b], one[2]
                break
            q = re.match(r'^(?:王者|挑戦者|暫定王者)?\s*([○〇◯×●✕△])\s*(.+?\))\s*(?:vs\.?|VS\.?)\s*(?:王者|挑戦者)?\s*(.+?)([○〇◯×●✕△])\s*(\(.*)$', x)
            if q and not fs:   # 「○ソ・スヒョク(韓国 TEAM MAD)vs 中嶋紳乃介×(皇子山MMA)」（ACF の記事）
                a, b = person(q[1] + q[2]), person(q[4] + q[3] + q[5])
                if a and b:
                    fs = [a, b]
                continue
            p = person(x) if len(x) <= 140 else None
            if p and len(fs) < 2:
                fs.append(p)
                continue
            v = re.match(r'^(.+?\))\s*(?:vs\.?|VS\.?|対)\s*(.+)$', x)
            if v and not fs and '。' not in x and len(x) <= 140:
                a, b = plain(v[1]), plain(v[2])
                if a and b:
                    fs = [('?',) + a, ('?',) + b]
                continue
            w = re.match(r'^(?:勝者|結果)\s*[:：]?\s*(.+)$', x)
            if w and fs:
                win = re.sub(r'\s', '', w[1])
                continue
            note = re.match(r'^※.{0,40}?(反則|失格|ノーコンテスト)(?:$|と|勝ち|負け|による)', x) if len(fs) == 2 and not meth else None
            if note and not re.search(r'場合|計量', x):   # 「※度重なるローブローによる反則」「※…の為ノーコンテストとなる」が結果の行の代わりの記事
                meth = note[1]
                break
            y = re.sub(r'^※\s*', '', x)
            if fs and not meth and RES.match(y) and len(x) <= 110:
                meth = y
                if len(fs) == 2:
                    break
            if len(fs) == 2 and ('。' in x and len(x) > 60):
                break
        if len(fs) == 2 and not any(f[0] in 'wl' for f in fs) and not meth:
            if not any(re.search('中止', x) for x in body[:6]):
                bad.append((no, head, '結果の行が無い'))
            continue
        if not fs and any(re.search('中止|不戦', x) for x in body[:8]):
            continue
        if len(fs) != 2 or not meth:
            if not any(re.search('中止|勝敗なし', x) for x in body[:8]):
                bad.append((no, head, '選手か結果が読めない'))
            continue
        (k1, n1, g1), (k2, n2, g2) = fs
        winner = {('w', 'l'): '1', ('l', 'w'): '2', ('d', 'd'): 'draw', ('n', 'n'): 'nc'}.get((k1, k2), '')
        if k1 == '?':
            hit = [i for i, n in ((1, n1), (2, n2)) if win and win.startswith(re.sub(r'\s', '', n))]
            winner = str(hit[0]) if len(hit) == 1 else 'draw' if re.search(r'ドロー|引き?分', win + meth) else ''
        method, rd, tm = method_of(meth, head)
        if re.search(r'勝敗なし|中止', meth):
            continue
        rule = rule_of(head, sec) or (default if re.search(r'(?:5|10)\s*分', head) and not re.search(r'ボクシング|BOXING', head) else '')
        if rule == 'キック' and method.startswith('一本'):
            method = method.replace('一本', 'KO', 1)   # 「2R 2’26” 右フック」と技だけ書いてあるキックの試合
        if winner == 'nc' or method == '無効試合':
            winner, method = 'nc', '無効試合'
        if winner == 'draw':
            method = '引き分け'
        if not winner or not rule:
            bad.append((no, head, 'ルールが分からない' if winner else '勝者が分からない'))
            continue
        out.append({'match_no': str(no), 'label': '', 'title': title_of(head, rule), 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': '', 'rule': rule})
    nums = [int(x['match_no']) for x in out]
    if nums and len(set(nums)) < len(nums):   # 1部・2部で番号が重なる大会は通し番号にする（上がメインなので下から）
        for i, x in enumerate(reversed(out), 1):
            x['match_no'] = str(i)
    out.sort(key=lambda x: int(x['match_no']))
    return out, bad


def parse(p):
    """WordPress の記事1本 → (団体のキー, 大会, 試合, 読めなかった見出し)"""
    title = H.unescape(p['title']['rendered'])
    key = next((k for pat, k in PROMOS if re.match(pat, title)), '')
    if not key:
        return '', {}, [], []
    lines = BK.body_lines(p['content']['rendered'])
    lines = [re.sub(r'\s*\((?:試合映像掲載)\)', '', re.sub(r'\s*\u0301', '’', re.sub(r'\s*\u030b', '”', x))) for x in lines]
    ev, _ = BK.parse(lines, loose=False)
    ev['date'] = BK.fix_year(ev['date'], p['date']) if ev['date'] else ''
    if not ev['name'] or len(ev['name']) < 3 or not re.search(r'[A-Za-z×一-龥ァ-ヶ]', ev['name']):
        ev['name'] = re.split(r'[（(]', title)[0].strip()
    ev['venue'] = re.sub(r'^(?:北海道|東京|神奈川|千葉|埼玉|愛知県?|大阪|京都|兵庫|福岡|沖縄)[・]\s*', '', ev['venue'])
    no = re.search(r'item_(\d+)', p['link'])
    ev.update(sb_id=no[1] if no else ev['date'].replace('-', ''), url=p['link'])
    bs, bad = parse_body(lines, 'MMA' if key in MMA_ONLY else '')
    return key, ev, bs, bad


def rows(path):
    return list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t')) if os.path.exists(path) else []


def save(path, cols, rs):
    with open(path, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rs)


def run():
    core = {(r['promotion'], r['date']) for r in rows(os.path.join(ROOT, 'data', 'core', 'events.tsv'))}
    posts = []
    for n in (1, 2):
        s = BK.get(API.format(n))
        if not s or not s.strip().startswith('['):
            print('!!! 記事の一覧が読めない', n)
            return n > 1
        posts += json.loads(s)
    data = {}
    for p in sorted(posts, key=lambda p: p['date']):
        key, ev, bs, bad = parse(p)
        if not key or not ev['date'] or ev['date'] < START or (key, ev['date']) in core:
            continue
        for b in bad:
            print('入れない試合', ev['date'], ev['name'], *b)
        if not bs:
            print('試合が読めない記事', p['link'])
            continue
        print('大会', key, ev['date'], ev['name'], len(bs), '試合')
        data.setdefault(key, []).append((ev, bs))
    for key, items in data.items():
        d = os.path.join(ROOT, 'data', 'bm_' + key)
        os.makedirs(d, exist_ok=True)
        new = {e['sb_id'] for e, _ in items}
        evs = [r for r in rows(os.path.join(d, 'events.tsv')) if r['sb_id'] not in new] + [e for e, _ in items]
        bts = [r for r in rows(os.path.join(d, 'bouts.tsv')) if r['sb_id'] not in new] + [dict(b, sb_id=e['sb_id']) for e, bs in items for b in bs]
        evs.sort(key=lambda r: (r['date'], r['sb_id']))
        od = {r['sb_id']: i for i, r in enumerate(evs)}
        bts.sort(key=lambda r: od.get(r['sb_id'], 0))
        save(os.path.join(d, 'events.tsv'), EV, evs)
        save(os.path.join(d, 'bouts.tsv'), BT, bts)
    return True


if __name__ == '__main__':
    if sys.argv[1:2] == ['--jsonl']:
        for ln in open(sys.argv[2], encoding='utf-8'):
            k, e, b, x = parse(json.loads(ln))
            if k:
                print('==', k, e['date'], e['name'], '|', e['venue'], len(b))
                for y in b:
                    print('  ', *[y[c] for c in ('match_no', 'rule', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time')], sep=' / ')
                for y in x:
                    print('   !!', *y)
    else:
        sys.exit(0 if run() else 1)
