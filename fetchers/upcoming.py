"""今後の大会予定（data/upcoming.json）を、毎日自動で新しくする。

読むところ（どれか一つが失敗しても、ほかは続けます）:
  1. eFight のイベント日程（いろいろな団体の予定と対戦カードがまとまっている）
  2. 各団体の公式サイト（eFight に載っていない大会を補う）
     DEEP / 修斗 / パンクラス / GRACHAN / PFC / ROMAN / WARDOG
書き方:
  ・日本で開かれる MMA の大会を載せる（キック・グラップリングだけの大会、アマチュア大会は載せない）
  ・柔術の大会は、BJJ MATCH LOG の大会スケジュール（JBJJF・SJJJF・ASJJF）と IBJJF の大会カレンダー（日本で開く大会）から載せる（g: bjj）
  ・終わった大会は自動で消える
  ・今回読めなかった大会（サイトの不調など）も、前回の内容を残しておく
"""
import datetime, html, json, os, re, urllib.parse, urllib.request
from common import fetch, text_lines, links, DATA

UP = os.path.join(DATA, 'upcoming.json')
JST = datetime.timezone(datetime.timedelta(hours=9))

# 団体名（表示名）と、大会名から見分けるための書き方
PROMOS = [
    ('DEEP JEWELS', r'JEWELS'),
    ('DEEP', r'(?<![☆A-Za-z])DEEP(?![☆])'),
    ('修斗', r'修斗|SHOOTO'),
    ('パンクラス', r'PANCRASE|パンクラス'),
    ('RIZIN', r'RIZIN'),
    ('GRACHAN', r'GRACHAN|グラチャン'),
    ('WARDOG', r'WARDOG'),
    ('KROSS×OVER', r'KROSS\s*[×xX]\s*OVER'),
    ('POUND 4 POUND FC', r'PFC\s*\.\s*\d|POUND\s*4\s*POUND'),
    ('ROOTS OF MARTIAL ARTS NETWORK', r'ROMAN\s*\d|ROMAN\s*[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]'),
    ('ONE Championship', r'^ONE\s|ONE SAMURAI|ONE Friday|ONE FIGHT NIGHT'),
    ('BLOOM FC', r'BLOOM\s*FC'),
    ('GFG', r'\bGFG\b'),
    ('BreakingDown', r'BREAKING\s*DOWN|ブレイキングダウン'),
    ('BRAVE FIGHT', r'BRAVE\s*FIGHT'),
    ('GRASP THE FUTURE CAGE', r'GRASP'),
    ('POUNDOUT', r'POUND\s*OUT'),
    ('Fighting NEXUS', r'Fighting\s*NEXUS|NEXUS MANIA'),
    ('GLADIATOR', r'GLADIATOR\s*\d'),
    ('格闘技のおもちゃ箱ACF（ATOYS CHALLENGE FIGHT）', r'\bACF\s*\d|ATOYS|A-Toys'),
    ('THE ACE', r'^(?:NTTドコモ\s*presents\s*)?THE\s*ACE\b'),   # 2027年の MMA の新しい大会（後楽園ホール。Lemino で配信。作業5 2027-01-02）
]
NOT_MMA = r'キック|KICK|ボクシング|BOXING|ムエタイ|柔術|グラップリング|GRAPPLING|アマチュア|AMATEUR|チャレンジ|CHALLENGE|ジュニア|キッズ|空手|Lethwei'
PREF = ('北海道', '青森', '岩手', '宮城', '秋田', '山形', '福島', '茨城', '栃木', '群馬', '埼玉', '千葉', '東京', '神奈川', '新潟', '富山', '石川', '福井',
        '山梨', '長野', '岐阜', '静岡', '愛知', '三重', '滋賀', '京都', '大阪', '兵庫', '奈良', '和歌山', '鳥取', '島根', '岡山', '広島', '山口', '徳島',
        '香川', '愛媛', '高知', '福岡', '佐賀', '長崎', '熊本', '大分', '宮崎', '鹿児島', '沖縄', '札幌', '名古屋', '横浜', '神戸', '仙台')


def promo_of(name):
    if re.search(NOT_MMA, name, re.I) and not re.search(r'MMA|総合', name):
        return ''
    for p, rx in PROMOS:
        if re.search(rx, name, re.I):
            return p
    return ''


def in_japan(venue):
    return not venue or venue.startswith(PREF) or bool(re.search('|'.join(PREF), venue[:12]))


def jvenue(v):
    """「東京・ニューピアホール」→「ニューピアホール（東京）」"""
    v = re.sub(r'\s+', ' ', v or '').strip()
    m = re.match(r'^([^・]{2,4})・\s*(.+)$', v)
    return f'{m.group(2).strip()}（{m.group(1)}）' if m and m.group(1).rstrip('都府県') in [p.rstrip('都府県') for p in PREF] else v


def clean_fighter(s):
    s = re.sub(r'^[・･\s]+', '', s.strip())   # 先頭の「・」（箇条書きの印）を取る
    s = re.sub(r'^[\d０-９]+\s*[.．:：]\s*', '', s)   # 「1. 名前」「1: 名前」（赤・青の番号。作業5 2026-12-31）
    s = re.sub(r'^(王者|挑戦者|暫定王者)\s*[：:]', '', s)
    s = re.sub(r'[：:]\s*(王者|挑戦者|暫定王者)$', '', s)
    s = re.split(r'\s*[（(]', s, maxsplit=1)[0]
    return s.strip(' 　※、，')


def is_label(s):
    return bool(re.search(r'級|kg|ＫＧ|KG|ラウンド|\dR|分\s*\d|タイトル|チャンピオン|トーナメント|決定戦|試合|ワンマッチ|契約|ルール', s)) and len(s) <= 80


def cards_from_lines(L):
    """対戦カードを読み取る。3つの書き方に対応：
       ▼(または◎・■)階級 / 選手A / vs / 選手B、 ◎階級 / 選手A / 選手B、 階級 / 選手A VS 選手B（1行）"""
    out, i, n = [], 0, len(L)
    entrants = False   # 「【第33回ネオブラッド・トーナメント参戦選手】」の下は出場選手の一覧で、対戦ではない（1: 猿魔 / 2: 今井洋希 を組にしていた。作業5 2027-01-03）
    while i < n:
        s = L[i]
        if s.startswith(('【', '［', '[')):
            entrants = bool(re.search(r'参戦選手|出場選手|エントリー選手|参加選手', s))
        m = re.match(r'^[▼◎■◆●]\s*(.+)$', s)
        if entrants and m and re.match(r'^[\d０-９]+\s*[.．:：]', L[i + 1] if i + 1 < n else ''):
            i += 1; continue
        if m and is_label(m.group(1)):
            label = m.group(1).strip()
            a = L[i + 1] if i + 1 < n else ''
            if re.search(r'\s(VS|vs|Vs|ｖｓ|VS\.)\s', a):
                x, y = re.split(r'\s(?:VS|vs|Vs|ｖｓ|VS\.)\s', a, maxsplit=1)
                out.append([clean_fighter(x), clean_fighter(y), label]); i += 2; continue
            if i + 3 < n and re.fullmatch(r'(?i)vs\.?|ｖｓ|×', L[i + 2]):
                out.append([clean_fighter(a), clean_fighter(L[i + 3]), label]); i += 4; continue
            if i + 2 < n and not re.match(r'^[▼◎■◆●［\[◇【]', L[i + 2]) and not re.match(r'^[▼◎■◆●［\[◇【]', a):
                out.append([clean_fighter(a), clean_fighter(L[i + 2]), label]); i += 3; continue
        m = re.match(r'^(.+?)\s*(?:VS|ＶＳ)\s*(.+)$', s)
        if m and i > 0 and is_label(L[i - 1]) and not re.search(r'[。、!！]', s) and len(s) < 90:
            out.append([clean_fighter(m.group(1)), clean_fighter(m.group(2)), L[i - 1].strip()]); i += 1; continue
        i += 1
    seen, res = set(), []
    for c in out:
        # 「ライト級暫定王者決定戦 5分3R」のような見出しが選手名の位置に入ったものは、読み違いなので載せない
        if c[0] and c[1] and len(c[0]) <= 30 and len(c[1]) <= 30 and not is_label(c[0]) and not is_label(c[1]) and (c[0], c[1]) not in seen:
            seen.add((c[0], c[1])); res.append(c)
    return res


def mma_card(c):
    lab = c[2] or ''
    if re.search(r'キッズ|ジュニア|少年|U-?1\d', lab):
        return False
    return not re.search(r'キック|ムエタイ|ボクシング|アマチュア|グラップリング|柔術|エキシビション|エキシビジョン', lab) or bool(re.search(r'MMA|総合', lab))


# 大会の結果のページにキック・ムエタイの試合も載る団体は、今後の予定のカードも全部載せる
# （BreakingDown のキックルール、ONE のキック・ムエタイ・サブミッショングラップリング。ONE SAMURAI 7 が MMA の2試合だけになっていた。作業5 2027-01-02 (cr)）
ALL_RULES = ('BreakingDown', 'ONE Championship')


def keep_card(p, c):
    if p in ALL_RULES:
        return not (len(c) >= 3 and re.search(r'キッズ|ジュニア|少年|U-?1\d', c[2] or ''))
    return len(c) < 3 or mma_card(c)


def ev(d, n, v, p, src, cards):
    cards = [c for c in cards if keep_card(p, c)]
    e = {'d': d, 'n': n, 'v': v, 'p': p, 'c': cards, 'src': [src] if src else []}
    if cards:
        e['m'] = {'f1': cards[0][0], 'f2': cards[0][1], 'l': cards[0][2]}
    return e


# ---------- eFight ----------
def efight_month_url(y, m, now):
    return 'https://efight.jp/schedule' if (y, m) == (now.year, now.month) else f'https://efight.jp/schedule?{y}&{m:02d}'


def parse_efight_month(page):
    """月の一覧から [日付, 大会名, 会場, 詳しいページ] を取り出す。"""
    out = []
    for blk in re.split(r'<div class="section entry"', page)[1:]:
        md = re.search(r'<h3>(\d{4})年(\d{1,2})月(\d{1,2})日', blk) or re.search(r'jump_schedule-(\d{4})(\d{2})(\d{2})_', blk)
        nm = re.search(r'<h4[^>]*>(.*?)</h4>', blk, re.S)
        if not md or not nm:
            continue
        name = re.sub(r'<[^>]+>', '', nm.group(1)).strip()
        name = (re.search(r'『(.+?)』', name) or re.search(r'(.+)', name)).group(1).strip()
        sub = re.search(r'class="subtitle_head">(.*?)</span>', blk, re.S)
        vv = re.sub(r'<[^>]+>', '', sub.group(1)).strip() if sub else ''
        vv = re.sub(r'^\s*\d{1,2}:\d{2}\s*〜\s*', '', vv).replace('　', ' ').strip()
        u = re.search(r'href="(https://efight\.jp/jump_schedule-[^"]+)"', blk)
        out.append([f'{md.group(1)}-{int(md.group(2)):02d}-{int(md.group(3)):02d}', name, vv, u.group(1) if u else ''])
    return out


def parse_efight_event(page):
    L = [l for l in text_lines(page) if l]
    venue = ''
    for l in L:
        m = re.match(r'^会場\s*[：:]\s*(.+)$', l)
        if m:
            venue = m.group(1).strip(); break
    i = L.index('対戦カード') if '対戦カード' in L else 0
    j = next((k for k in range(i, len(L)) if L[k] in ('地図', '関連記事')), len(L))
    return venue, cards_from_lines(L[i:j])


def from_efight(now):
    res = []
    y, m = now.year, now.month
    for _ in range(6):
        try:
            rows = parse_efight_month(fetch(efight_month_url(y, m, now)))
        except Exception as e:
            print(f'[予定] eFight {y}-{m:02d} 読めず: {e}'); rows = []
        for d, name, vv, u in rows:
            p = promo_of(name)
            if not p or not in_japan(vv) or d < now.strftime('%Y-%m-%d'):
                continue
            venue, cards = vv, []
            if u:
                try:
                    v2, cards = parse_efight_event(fetch(u))
                    venue = v2 or vv
                except Exception as e:
                    print(f'[予定] eFight 大会ページ読めず {u}: {e}')
            res.append(ev(d, name, jvenue(venue) if '・' in venue[:6] else venue, p, u, cards))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return res


# ---------- 公式サイト ----------
def date_of(s, year=None):
    m = re.search(r'(\d{4})\s*[年/.\-]\s*(\d{1,2})\s*[月/.\-]\s*(\d{1,2})', s)
    if m:
        return f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    m = re.search(r'(\d{1,2})月(\d{1,2})日', s)
    if m and year:
        return f'{year}-{int(m.group(1)):02d}-{int(m.group(2)):02d}'
    return ''


def from_deep(now):
    top = 'https://www.deep2001.com/'
    page = fetch(top)
    blk = page[page.find('newsRisultText'):] if 'newsRisultText' in page else page
    blk = blk[:blk.find('</ul>')] if '</ul>' in blk else blk
    urls = []
    for u in re.findall(r'href="(https://www\.deep2001\.com/[^"?#]+/)"', blk):
        if u not in urls:
            urls.append(u)
    res = []
    for u in urls[:12]:
        L = [l for l in text_lines(fetch(u)) if l]
        name = d = venue = ''
        for l in L:
            if not name and (m := re.match(r'^●\s*開催名\s*[：:]\s*(.+)$', l)): name = m.group(1).strip()
            if not d and re.match(r'^●\s*日時', l): d = date_of(l)
            if not venue and (m := re.match(r'^●\s*会場\s*[：:]\s*(.+)$', l)): venue = m.group(1).strip()
        if not name or not d:
            continue
        i = next((k for k, l in enumerate(L) if '【対戦カード】' in l), 0)
        # 「【決定対戦カード】」「【全対戦カード】」「【追加対戦カード】」の見出しも（DEEP 136 IMPACT・DEEP JEWELS 56 のカードが 0 だった。作業9 の受け箱 784。作業5 2027-01-01）
        i = i or next((k for k, l in enumerate(L) if re.match(r'^【[^】]{0,8}(?:対戦)?カード[^】]{0,8}】', l) and '結果' not in l), 0)
        j = next((k for k in range(i + 1, len(L)) if L[k].startswith('【') and not re.match(r'^【[^】]{0,8}(?:対戦)?カード[^】]{0,8}】', L[k])), len(L))
        cards = [c for c in cards_from_lines(L[i:j]) if not re.search(r'アマチュア', c[2])] if i else []
        res.append(ev(d, name, venue, 'DEEP JEWELS' if re.search('JEWELS', name) else 'DEEP', u, cards))
    return res


def from_shooto(now):
    base = 'https://www.shooto-mma.com/schedule/'
    page = fetch(base)
    res = []
    ids = []
    for u in links(page, base):
        if re.search(r'/schedule/\?id=\d+$', u) and u not in ids:
            ids.append(u)
    for u in ids[:10]:
        L = [l for l in text_lines(fetch(u)) if l]
        name = venue = d = ''
        for k, l in enumerate(L):
            if l.startswith('［大会名］'): name = l[5:].strip() + (' ' + L[k + 1] if k + 1 < len(L) and not L[k + 1].startswith('［') else '')
            if l.startswith('［日時］'): d = date_of(l)
            if l.startswith('［会場］'): venue = l[4:].strip()
        if not d:
            d = date_of(' '.join(L[:30]))
        if not name or not d:
            continue
        res.append(ev(d, name.strip(), venue, '修斗', u, cards_from_lines(L)))
    return res


def from_pancrase(now):
    res = []
    for y in (now.year, now.year + 1):
        u = f'https://www.pancrase.co.jp/rls/{y}/schedule.html'
        try:
            L = [l for l in text_lines(fetch(u)) if l]
        except Exception:
            continue
        for k in range(len(L) - 1):
            if re.match(r'^PANCRASE', L[k]) and re.match(r'^\d{1,2}月\d{1,2}日', L[k + 1]):
                d = date_of(L[k + 1], y)
                venue = re.sub(r'^\d{1,2}月\d{1,2}日\s*[（(][^）)]*[）)]\s*', '', L[k + 1]).strip()
                res.append(ev(d, L[k].strip(), venue, 'パンクラス', u, []))
    return res


def from_grachan(now):
    base = 'https://grachan.jp/schedule/'
    page = fetch(base)
    res = []
    for u in dict.fromkeys(x for x in links(page, base) if re.search(r'grachan\.jp/schedule/grachan[0-9a-z-]+/?$', x)):
        L = [l for l in text_lines(fetch(u)) if l]
        g = lambda key: next((L[k + 1] for k in range(len(L) - 1) if L[k] == key), '')
        name, d, venue = g('大会名'), date_of(g('開催日')), g('会場')
        if not name or not d or d < now.strftime('%Y-%m-%d') or re.search(r'チャレンジ|challenge', name, re.I):
            continue
        i = L.index('対戦カード') if '対戦カード' in L else len(L)
        res.append(ev(d, name, venue, 'GRACHAN', u, cards_from_lines(L[i:])))
    return res


def next_event(url, promo, rx_name):
    L = [l for l in text_lines(fetch(url)) if l]
    res = []
    for k, l in enumerate(L):
        if re.search(rx_name, l):
            for j in range(k, min(k + 6, len(L))):
                d = date_of(L[j])
                if d:
                    venue = re.split(r'[｜|]', L[j])[-1].strip() if re.search(r'[｜|]', L[j]) else re.sub(r'^.*?\d{1,2}日\s*(?:[（(][^）)]*[）)])?\s*', '', L[j]).strip()
                    res.append(ev(d, re.split(r'\s*/\s*', l)[0].strip(), venue, promo, url, []))
                    break
    return res


def from_pfc(now):
    return next_event('https://p4pfc.com/schedule-match', 'POUND 4 POUND FC', r'^PFC\.\d+')


def from_roman(now):
    return next_event('https://ro-man.site/event/', 'ROOTS OF MARTIAL ARTS NETWORK', r'^ROMAN\s*\d+$')


def from_wardog(now):
    return next_event('https://wardog-cf.jp/', 'WARDOG', r'^WARDOG\.\d+$')


# ---------- 柔術（BJJ MATCH LOG の大会スケジュールと IBJJF の大会カレンダー） ----------
JP_CITY = r'Tokyo|Chiba|Nagoya|Osaka|Takasaki|Yokohama|Kobe|Kyoto|Fukuoka|Sapporo|Saitama|Sendai|Hiroshima|Okinawa|Naha|Kawasaki|Shizuoka|Hamamatsu|Niigata|Kanazawa|Kumamoto|Kagoshima|Gifu|Japan'


def bjj_ev(d, n, v, p, src):
    return {'d': d, 'n': n, 'v': v, 'p': p, 'c': [], 'src': [src] if src else [], 'g': 'bjj'}


def _D(x):
    """JSON-LD の値が辞書でないとき（文字・一覧）は空の辞書にする（ページの書き方が変わっても止まらないように）"""
    return x if isinstance(x, dict) else {}


def _S(x):
    """JSON-LD の名前・場所・主催は、文字・{"name": …}・その一覧のどれでも文字にする"""
    if isinstance(x, list):
        x = x[0] if x else ''
    if isinstance(x, dict):
        x = x.get('name') or ''
    return x if isinstance(x, str) else ''


def _graphs(data):
    """JSON-LD のいちばん上が一覧・@graph・1つのもののどれでも、中のものを順に返す"""
    for d in (data if isinstance(data, list) else [data]):
        d = _D(d)
        yield from (d.get('@graph') if isinstance(d.get('@graph'), list) else [d])


def from_matchlog(now):
    import json as _j
    t = fetch('https://matchlog.bjjhub.biz/schedule')
    out = []
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        try:
            data = _j.loads(blk)
        except Exception:
            continue
        for g in _graphs(data):
            for it in _D(g).get('itemListElement') or []:
                e = _D(_D(it).get('item')) or _D(it)
                d = str(e.get('startDate') or '')[:10]
                if not re.match(r'\d{4}-\d{2}-\d{2}$', d):
                    continue
                n = _S(e.get('name')).strip()
                org = _S(e.get('organizer')).strip()
                p = 'IBJJF' if 'IBJJF' in n.upper() else (org or '柔術')
                v = re.sub(r'\s+', ' ', _S(e.get('location'))).strip()
                out.append(bjj_ev(d, n, v, p, _S(e.get('url'))))
    return out


def from_ibjjf(now):
    import json as _j
    req = urllib.request.Request('https://ibjjf.com/api/v1/events/calendar.json',
                                 headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'})
    with urllib.request.urlopen(req, timeout=60) as r:
        a = _j.load(r).get('infosite_events') or []
    mon = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
    out = []
    for e in a:
        if not re.search(JP_CITY, f"{e.get('city') or ''} {e.get('name') or ''}") or 'Indianapolis' in (e.get('name') or ''):
            continue
        try:
            d = f"{int(e['year']):04d}-{mon[e['month']]:02d}-{int(e['startDay']):02d}"
        except Exception:
            continue
        v = ' '.join(x for x in [e.get('local'), e.get('city')] if x)
        out.append(bjj_ev(d, (e.get('name') or '').strip(), v, 'IBJJF', f"https://ibjjf.com/events/{e.get('id')}" if e.get('id') else ''))
    return out


def parse_nexus_schedule(page):
    """Fighting NEXUS 公式の年間スケジュール（schedule.php）→ プロの MMA の大会の [(日付, 大会名, 会場, 住所)]（119回目）"""
    out = []
    for m in re.finditer(r'<a class="calendar-row[^"]*"([^>]*)>(.*?)</a>', page, re.S):
        at, blk = m.group(1), m.group(2)
        if 'data-type="FIGHTING NEXUS"' not in at or not re.search(r'data-level="(?:PRO)?"', at) or not re.search(r'data-discipline="(?:MMA[^"]*)?"', at):
            continue
        d = date_of((re.search(r'calendar-date">([^<]*)<', blk) or ['', ''])[1])
        n = re.sub(r'<[^>]+>', '', (re.search(r'calendar-title">(.*?)</div>', blk, re.S) or ['', ''])[1]).strip()
        v = re.sub(r'<[^>]+>', '', (re.search(r'calendar-meta">(.*?)</div>', blk, re.S) or ['', ''])[1])
        v = re.sub(r'\s*OPEN\b.*$', '', v.replace('　', ' ')).strip()
        u = (re.search(r'href="([^"]+)"', at) or ['', ''])[1]
        if d and n:
            out.append((d, n, v, 'https://fighting-nexus.net/' + u if u else ''))
    return out


def parse_nexus_cards(L):
    """大会ページの「第N試合（見出し）／名前／所属／VS／名前／所属」。中止・MMA でない試合は入れない"""
    out = []
    for i, s in enumerate(L):
        m = re.match(r'^第\d+試合\s*(.*)$', s)
        if not m or 'MMA' not in m.group(1) or '中止' in m.group(1):
            continue
        j = next((k for k in range(i + 1, min(i + 5, len(L))) if re.fullmatch(r'(?i)vs', L[k])), 0)
        if j and j + 1 < len(L) and j > i + 1 and not re.match(r'^第\d+試合', L[j + 1]):
            out.append([clean_fighter(L[i + 1]), clean_fighter(L[j + 1]), re.sub(r'^(?:セミファイナル|セミメイン(?:イベント)?|コ・?メイン(?:イベント)?|メインイベント)\s*', '', m.group(1)).strip()])
    return out


def from_nexus(now):
    res = []
    for d, n, v, u in parse_nexus_schedule(fetch('https://fighting-nexus.net/schedule.php')):
        cards = []
        if u and d >= now.strftime('%Y-%m-%d'):
            try:
                cards = parse_nexus_cards([l for l in text_lines(fetch(u)) if l])
            except Exception as e:
                print(f'[予定] NEXUS 大会ページ読めず {u}: {e}')
        res.append(ev(d, n, v, 'Fighting NEXUS', u or 'https://fighting-nexus.net/schedule.php', cards))
    return res


def parse_gonkaku(L):
    """ゴング格闘技の大会日程（月ごと）の行 →「MMA」の印のある大会の [(日付, 大会名, 会場)]（119回目）"""
    out = []
    for i in range(2, len(L)):
        m = re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日\(.\)', L[i])
        if m and L[i - 2] == 'MMA':
            v = L[i + 1] if i + 1 < len(L) else ''
            if v in ('MMA', 'キックボクシング', 'ムエタイ', 'K-1', 'ボクシング', 'シュートボクシング', 'グラップリング', 'BreakingDown', 'その他') or re.fullmatch(r'\d{1,2}月', v):
                v = ''
            out.append((f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}', L[i - 1], v))
    return out


GONKAKU_OK = set()   # この回に読めたゴング格闘技の月の予定表の住所（そこから消えた大会を今後の予定から外すため）


def from_gonkaku(now):
    """eFight と公式にまだ出ていない大会（Lemino修斗 など）を補う。対戦カードは読まない"""
    res, y, m = [], now.year, now.month
    for _ in range(5):
        u = f'https://gonkaku.jp/events?event%5Bmonth%5D={m}&event%5Byear%5D={y}'
        rows = parse_gonkaku([l for l in text_lines(fetch(u)) if l])
        if rows:
            GONKAKU_OK.add(u)
        for d, n, v in rows:
            p = promo_of(n)
            if p and (p != 'ONE Championship' or 'ONE SAMURAI' in n or (v and in_japan(v))):   # ONE はタイの大会が多い
                res.append(ev(d, n, jvenue(v), p, u, []))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return res


RIZIN_LIST = 'https://jp.rizinff.com/_tags/%E5%A4%A7%E4%BC%9A%E6%83%85%E5%A0%B1'


def parse_rizin_list(page):
    """RIZIN 公式の「大会情報」の一覧（div.person：日付<br>大会名、ページがあれば a href）→ [日付, 大会名, ページ]。
    2027年の大会（LANDMARK 17 香川・ハワイ・RIZIN.56・超RIZIN.7）が eFight の予定にまだ無く、今後の予定に出ていなかった（作業6・9 の報告。作業5 2027-01-02 58回目）"""
    out = []
    for blk in re.split(r'<div class="person">', page)[1:]:
        h = re.search(r'<h4>(.*?)</h4>', blk, re.S)
        if not h:
            continue
        parts = [re.sub(r'<[^>]+>', '', x).strip() for x in re.split(r'<br\s*/?>', h.group(1))]
        md = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', parts[0] if parts else '')
        name = ' '.join(x for x in parts[1:] if x)
        if not md or not name:
            continue
        u = re.search(r'<a[^>]+href="([^"]+)"', blk[:blk.find('<h4>')])
        u = u.group(1) if u else ''
        if u.startswith('/'):
            u = 'https://jp.rizinff.com' + u
        out.append([f'{md.group(1)}-{int(md.group(2)):02d}-{int(md.group(3)):02d}', html.unescape(name), u])
    return out


def parse_rizin_event(page):
    """RIZIN 公式の大会情報のページ → (会場, カード)。カードは「A vs. B」の行と、そのあとの「フライ級タイトルマッチ」「RIZIN MMAルール：5分3R（57.0kg）」の行"""
    L = [l for l in text_lines(page) if l]
    venue = ''
    for k, l in enumerate(L[:-1]):
        if l == '会場' and k > 0 and re.search(r'\d{4}年\d{1,2}月\d{1,2}日', L[k - 1]):
            venue = L[k + 1].strip()
            break
    vs = re.compile(r'^(.+?)\s+vs\.?\s+(.+)$', re.I)
    lab = {}
    order = []
    for k, l in enumerate(L):
        m = vs.match(l)
        if not m or len(l) > 80 or l.startswith(('【', '[')):   # 【試合結果】… の関連記事の題は読まない
            continue
        a = re.sub(r'^第\d+試合\s*[／/]\s*', '', m.group(1).strip())   # 「第15試合／RIZINライト級タイトルマッチ ルイス・グスタボ vs. 朝倉未来」
        a = a.rsplit('／', 1)[-1].strip()   # 「狼煙三番勝負 其の参／稲田将」「RIZIN甲子園 2026 決勝戦／松尾クリスチャンアキラ」
        if ' ' in a and (is_label(a.rsplit(' ', 1)[0]) or re.search(r'マッチ|勝負|GP|戦$', a.rsplit(' ', 1)[0])):   # 「下剋上マッチ クレベル・コイケ」
            a = a.rsplit(' ', 1)[1]
        pair = (clean_fighter(a), clean_fighter(m.group(2)))
        if pair not in lab:
            lab[pair] = ''
            order.append(pair)
        ls = []
        for x in L[k + 1:k + 4]:
            if vs.match(x) or not is_label(x):
                break
            ls.append(x)
        if len(' '.join(ls)) > len(lab[pair]):
            lab[pair] = ' '.join(ls)
    return venue, [[a, b, lab[(a, b)]] for a, b in order if a and b]


def from_rizin(now):
    res = []
    for d, name, u in parse_rizin_list(fetch(RIZIN_LIST)):
        if d < now.strftime('%Y-%m-%d'):
            continue
        venue, cards = '', []
        if u:
            try:
                venue, cards = parse_rizin_event(fetch(u))
            except Exception as e:
                print(f'[予定] RIZIN 大会ページ読めず {u}: {e}')
        res.append(ev(d, name, venue, 'RIZIN', u or RIZIN_LIST, cards))
    return res


SOURCES = [('eFight', from_efight), ('RIZIN', from_rizin), ('DEEP', from_deep), ('修斗', from_shooto), ('パンクラス', from_pancrase),
           ('GRACHAN', from_grachan), ('PFC', from_pfc), ('ROMAN', from_roman), ('WARDOG', from_wardog),
           ('NEXUS', from_nexus), ('ゴング格闘技', from_gonkaku),
           ('柔術（BJJ MATCH LOG）', from_matchlog), ('IBJJF', from_ibjjf)]


def key(e):
    """同じ大会かどうか：日付と団体が同じで、大会名の番号（例 134、6th）が同じ（番号がなければ同じ日・同じ団体）。
    柔術の大会は同じ日に別の大会（道着とノーギなど）があるので、大会名で見分ける。"""
    if e.get('g') == 'bjj':
        return (e.get('d'), 'bjj', re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', (e.get('n') or '').lower().replace('–', '-')))
    nums = re.findall(r'\d+', re.sub(r'20\d\d', '', e.get('n') or ''))
    return (e.get('d'), e.get('p'), nums[-1].lstrip('0') if nums else '')


def _fighters(e):
    return {re.sub(r'\s', '', x) for c in (e.get('c') or []) for x in (c[:2] if isinstance(c, (list, tuple)) else (c.get('a'), c.get('b'))) if x}


def merge(old, new_lists):
    out = {}
    for e in old:
        out[key(e)] = e
    for src_name, lst in new_lists:
        for e in lst:
            k = key(e)
            if k in out:
                o = out[k]
                if len(e.get('c') or []) >= len(o.get('c') or []):
                    o['c'] = e['c']; o.pop('m', None)
                    if e.get('m'): o['m'] = e['m']
                if not o.get('v') and e.get('v'): o['v'] = e['v']
                if len(e.get('n') or '') > len(o.get('n') or '') and src_name != 'eFight': o['n'] = e['n']
                o['src'] = list(dict.fromkeys((o.get('src') or []) + (e.get('src') or [])))
            else:
                # 番号が片方にしかない同じ日・同じ団体の大会は同じ大会とみなす
                same = [] if e.get('g') == 'bjj' else [kk for kk in out if kk[0] == k[0] and kk[1] == k[1] and (not kk[2] or not k[2])]
                # 同じ日・同じ団体に昼と夜の2大会があるとき（DEEP OSAKA IMPACT 2026 6th・7th ROUND）、番号の無い大会（eFight）のカードを
                # 違う方の大会に入れていた。カードがどちらにもあるときは、同じ選手が1人でもいる大会とだけまとめる（作業8 2026-12-27）
                if same and e.get('c'):
                    hit = [kk for kk in same if _fighters(out[kk]) & _fighters(e)]
                    same = hit or [kk for kk in same if not out[kk].get('c')][:1] if len(same) > 1 or out[same[0]].get('c') else same
                if same:
                    o = out[same[0]]
                    if len(e.get('c') or []) > len(o.get('c') or []):
                        o['c'] = e['c']; o['m'] = e.get('m')
                    if src_name != 'eFight' and k[2] and len(e.get('n') or '') > len(o.get('n') or ''):
                        o['n'] = e['n']   # 番号のある公式の大会名にする（作業8 2026-12-27）
                    o['src'] = list(dict.fromkeys((o.get('src') or []) + (e.get('src') or [])))
                else:
                    out[k] = e
    return list(out.values())


# ---------- 配信・放送（大会の公式ページなど、出典のページに書かれているものだけ） ----------
# (表示名, ページ内のリンク先に含まれる文字, 本文の言葉, 公式サイト)
TV = [
    ('U-NEXT', r'unext\.jp', r'U-?NEXT', 'https://video.unext.jp/'),
    ('ABEMA', r'abema\.tv|abema\.app', r'ABEMA|アベマ', 'https://abema.tv/'),
    ('Lemino', r'lemino\.docomo', r'Lemino|レミノ', 'https://lemino.docomo.ne.jp/'),
    ('RIZIN LIVE', r'rizinlive|live\.rizinff', r'RIZIN ?LIVE', 'https://rizinlive.com/'),
    ('DAZN', r'dazn\.com', r'DAZN', 'https://www.dazn.com/ja-JP/'),
    ('Prime Video', r'primevideo|amazon\.co\.jp/[^"]*(?:video|gp/video)', r'Prime ?Video|プライム・?ビデオ', 'https://www.amazon.co.jp/primevideo'),
    ('ニコニコ生放送', r'live\.nicovideo|nicochannel|ch\.nicovideo', r'ニコニコ生放送|ニコ生|ニコニコチャンネル', 'https://live.nicovideo.jp/'),
    ('SPWN', r'spwn\.jp', r'SPWN', 'https://spwn.jp/'),
    ('サムライTV', r'samurai-tv|samuraitv', r'サムライTV|サムライ ?TV', 'https://www.samurai-tv.com/'),
    ('FIGHTING TV サムライ', r'', r'FIGHTING ?TVサムライ', 'https://www.samurai-tv.com/'),
    ('TRILLER TV', r'trillertv|fite\.tv', r'TRILLER ?TV|FITE', 'https://www.trillertv.com/'),
    ('WOWOW', r'wowow\.co\.jp', r'WOWOW', 'https://www.wowow.co.jp/'),
    ('スカパー！', r'skyperfectv', r'スカパー', 'https://www.skyperfectv.co.jp/'),
    ('フジテレビ', r'fujitv\.co\.jp', r'フジテレビ', 'https://www.fujitv.co.jp/'),
    ('TBS', r'tbs\.co\.jp', r'TBS(?:テレビ)?', 'https://www.tbs.co.jp/'),
    ('YouTube', r'', r'YouTube(?:で|にて|ライブ|LIVE|生配信|生中継|無料配信|で無料)', 'https://www.youtube.com/'),
]


def find_tv(pages):
    """出典のページの中で「配信・中継・放送」と一緒に書かれた配信サービスを、書かれていた順に返す"""
    out = []
    for t in pages:
        if not t:
            continue
        body = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S | re.I)
        txt = re.sub(r'<[^>]+>', ' ', body)
        hrefs = re.findall(r'href=["\']([^"\']+)["\']', body)
        for name, dom, word, home in TV:
            if any(x['n'] == name for x in out):
                continue
            link = next((h for h in hrefs if dom and re.search(dom, h, re.I)), '')
            near = re.search(rf'(?:{word})[^。\n]{{0,40}}(?:配信|中継|放送|LIVE|ライブ|PPV|視聴)|(?:配信|中継|放送|視聴)[^。\n]{{0,40}}(?:{word})', txt, re.I)
            if link and near or near:
                out.append({'n': name, 'u': link if link.startswith('http') else home})
    return out


def cancel_cards(lst):
    """中止になった試合（data/upcoming_cancel.tsv：date, fighter1, fighter2, note）に【中止】を付ける"""
    p = os.path.join(os.path.dirname(UP), 'upcoming_cancel.tsv')
    if not os.path.exists(p):
        return
    k = lambda x: re.sub(r'[\s・･]', '', x or '')
    with open(p, encoding='utf-8') as fp:
        rows = [l.rstrip('\n').split('\t') for l in fp][1:]
    for e in lst:
        for c in e.get('c') or []:
            for r in rows:
                if len(r) >= 3 and r[0] == e.get('d') and {k(r[1]), k(r[2])} == {k(c[0]), k(c[1])} and not str(c[2] if len(c) > 2 else '').startswith('【中止】'):
                    if len(c) > 2:
                        c[2] = '【中止】' + (c[2] or '')
                    else:
                        c.append('【中止】')


def add_cards(lst):
    """取り込みの出典（eFight など）にまだ無い、公式で決まった追加・変更のカード（data/upcoming_add.tsv：date, event, fighter1, fighter2, label, source）を
    その日の大会（event の字が大会名に入っているもの）に足す。同じ2人のカードがもうあれば足さない（作業9 の受け箱 769。作業5 2027-01-01）"""
    p = os.path.join(os.path.dirname(UP), 'upcoming_add.tsv')
    if not os.path.exists(p):
        return
    k = lambda x: re.sub(r'[\s・･]', '', x or '')
    with open(p, encoding='utf-8') as fp:
        rows = [l.rstrip('\n').split('\t') for l in fp][1:]
    for r in rows:
        if len(r) < 5 or not r[0]:
            continue
        for e in lst:
            if e.get('d') == r[0] and r[1] and k(r[1]) in k(e.get('n')):
                cs = e.setdefault('c', [])
                if not any({k(r[2]), k(r[3])} == {k(c[0]), k(c[1])} for c in cs if len(c) >= 2):
                    cs.append([r[2], r[3], r[4]])


def drop_gone(merged, got):
    """出典がゴング格闘技の月の予定表だけの大会で、この回にその月の表を読めたのに載っていないものは外す。
    Lemino修斗.11（1/22）・.12（3/8）が表から消え、同じ日・同じ会場に「THE ACE.1」「THE ACE」が載ったのに、前の回の内容が残っていた（作業5 2027-01-02 58回目）"""
    new = {key(e) for _, lst in got for e in lst}
    out = []
    for e in merged:
        src = e.get('src') or []
        if e.get('g') != 'bjj' and src and all(u in GONKAKU_OK for u in src) and key(e) not in new:
            print(f"[予定] ゴング格闘技の予定表から消えたので外した: {e.get('d')} {e.get('n')}")
            continue
        out.append(e)
    return out


def run(dry=False):
    now = datetime.datetime.now(JST)
    today = now.strftime('%Y-%m-%d')
    old = []
    if os.path.exists(UP):
        old = json.load(open(UP, encoding='utf-8'))
    got = []
    for name, f in SOURCES:
        try:
            lst = [e for e in f(now) if e.get('d') and e['d'] >= today]
            print(f'[予定] {name}: {len(lst)}大会')
            got.append((name, lst))
        except Exception as e:
            print(f'[予定] {name} の読み取りに失敗（前回の内容を残します）: {e}')
    if not got:
        return 0
    merged = [e for e in merge(old, got) if (e.get('d') or '') >= today]
    merged = drop_gone(merged, got)
    for e in merged:
        if e.get('g') == 'bjj':
            continue
        e['c'] = [c for c in (e.get('c') or []) if keep_card(e.get('p'), c)]
        if e.get('m') and e['c'] and not any(c[0] == e['m'].get('f1') for c in e['c']):
            e['m'] = {'f1': e['c'][0][0], 'f2': e['c'][0][1], 'l': e['c'][0][2]}
        if not e.get('m'):
            e.pop('m', None)
    # 柔術：同じ名前の大会が日付違い（3日以内）で2つあれば1つにする（先に読んだ方を残す）
    seen = {}
    keep = []
    for e in sorted(merged, key=lambda e: e['d']):
        if e.get('g') == 'bjj':
            nk = key(e)[2]
            dd = datetime.date.fromisoformat(e['d'])
            if any(abs((dd - x).days) <= 3 for x in seen.get(nk, [])):
                continue
            seen.setdefault(nk, []).append(dd)
        keep.append(e)
    merged = keep
    # 配信・放送：MMA の大会は出典のページを読み、配信・放送の書かれたサービスを tv に入れる（読めなければ前回のまま）
    cache = {}
    for e in merged:
        if e.get('g') == 'bjj':
            continue
        pages = []
        for u in (e.get('src') or [])[:10]:
            if u not in cache:
                try:
                    cache[u] = fetch(u if u.startswith('http') else 'https://' + u)
                except Exception:
                    cache[u] = ''
            pages.append(cache[u])
        tv = find_tv(pages)
        if tv:
            e['tv'] = tv
    merged.sort(key=lambda e: (e['d'], e.get('p') or '', e.get('n') or ''))
    add_cards(merged)
    cancel_cards(merged)
    if not dry:
        with open(UP, 'w', encoding='utf-8') as fp:
            json.dump(merged, fp, ensure_ascii=False, indent=1)
    print(f'[予定] 今後の大会: {len(merged)}')
    return 0
