"""RIZIN公式サイト（jp.rizinff.com）の「試合結果一覧」記事から、新しい大会を取り込む。
一覧: https://jp.rizinff.com/_tags/試合結果
各試合の行は「（WIN）選手A vs. 選手B（LOSE）」の形で、勝敗がはっきり書かれている。
大会の日付が本文に「YYYY年M月D日」で書かれていない記事は、本文の「M月D日(曜)」と記事の公開日（data-pubdate）から年を決める
（公開日の前 14日以内で、曜日が合うときだけ。超RIZIN.6 の記事が「12月31日(木)」だけだった。作業5 2027-01-01）。それも無ければ取り込まない。
"""
import re, urllib.parse, html as H
from common import fetch, text_lines, known_sources, is_known, append, is_out_of_scope

PROMO = 'rizin'
LIST = 'https://jp.rizinff.com/_tags/' + urllib.parse.quote('試合結果')
VS = re.compile(r'^（(WIN|LOSE|DRAW|-|－)）\s*(.+?)\s+vs\.?\s+(.+?)\s*（(WIN|LOSE|DRAW|-|－)）$')
HEAD = re.compile(r'^(OPENING FIGHT\s*)?第\s*(\d+)\s*試合／')
# 「第N試合」の無い見出し（「DELiGHTWORKS presents RIZIN甲子園 2026 決勝戦／A vs. B」「狼煙三番勝負 其の参／A vs. B」。超RIZIN.6。作業5 2027-01-01）
HEAD2 = re.compile(r'^(?:\S+\s+presents\s+)?([^／]{2,40}?)\s*／\s*\S.*\svs\.?\s')
RES = re.compile(r'^(\d+)R\s*(?:(\d+)分(\d+)秒|(\d+)秒)?\s*(.*)$')


def dec_time(meth, rule, rnd):
    """判定の試合の時間。ルール（「RIZIN MMAルール：5分 3R（61.0kg）」「RIZIN甲子園 MMA特別ルール 3分2R」）に試合時間が1つだけ書かれていて、
    結果のラウンドがそのラウンド数と同じで、延長判定・負傷判定・テクニカル判定でないときだけ、そのラウンドの終了時間にする。"""
    import unicodedata
    if not meth.startswith('判定') or any(w in meth for w in ('延長', '負傷', 'テクニカル')):
        return ''
    ms = re.findall(r'(\d+)\s*分\s*[×xX]?\s*(\d+)\s*R', unicodedata.normalize('NFKC', rule))
    if len(ms) != 1 or re.search(r'延長|[+＋]', rule) or ms[0][1] != str(rnd):
        return ''
    return f'{int(ms[0][0])}:00'


def date_from_weekday(L, page, url, name):
    """本文の「12月31日(木)にバンテリンドーム ナゴヤにて開催される『（大会名）』」と記事の公開日（data-href がこの記事の
    data-pubdate）から年を決める。大会名が同じ行で「…にて開催」と書かれ、公開日の前 14日以内で、曜日が合うときだけ。
    返すのは (日付, 会場)。合わなければ ('', '')。"""
    import datetime
    m = re.search(r'data-href="' + re.escape(url) + r'"\s*data-pubdate="(\d{4})-(\d{2})-(\d{2})"', page)
    if not m or not name:
        return '', ''
    pub = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    WD = '月火水木金土日'
    for l in L:
        if name not in l:
            continue
        d = re.search(r'(\d{1,2})月(\d{1,2})日\s*[（(]\s*([月火水木金土日])\s*[）)]\s*に\s*(.{1,30}?)\s*にて開催', l)
        if not d:
            continue
        for y in (pub.year, pub.year - 1):
            try:
                c = datetime.date(y, int(d.group(1)), int(d.group(2)))
            except ValueError:
                continue
            if c <= pub and (pub - c).days <= 14 and WD[c.weekday()] == d.group(3):
                return c.isoformat(), d.group(4).strip()
    return '', ''


def parse(page, url):
    L = [l for l in text_lines(page) if l]
    name = ''
    for l in L:
        m = re.match(r'^『?(.+?)』?\s*試合結果一覧$', l)
        if m:
            name = m.group(1).strip('『』 ')
            break
    date = ''
    for l in L:
        m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日', l)
        if m:
            date = f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
            break
    venue = ''
    if not date:
        date, venue = date_from_weekday(L, page, url, name)
    if not name or not date:
        return None, []
    bouts, cur = [], None
    for l in L:
        h = HEAD.match(l)
        if h:
            cur = {'open': bool(h.group(1)), 'no': int(h.group(2)), 'rule': '', 'vs': None, 'res': '', 'label': '', 'head': l}
            continue
        h2 = HEAD2.match(l) if (cur is None or not cur['vs']) else None
        if h2 and not VS.match(l):
            cur = {'open': False, 'no': '', 'rule': '', 'vs': None, 'res': '', 'label': h2.group(1).strip()}
            continue
        if cur is not None and not cur['vs'] and not cur['rule'] and not cur.get('title') and 'ルール' not in l \
                and re.search(r'タイトルマッチ|トーナメント|GP', l) \
                and re.sub(r'\s', '', l) != re.sub(r'\s', '', cur.get('label') or ''):
            cur['title'] = l.strip()   # 「フェザー級タイトルマッチ」「RIZIN ヘビー級GP JAPANトーナメント 決勝」
            if not cur['title'].startswith('RIZIN') and ('RIZIN' + re.sub(r'\s', '', cur['title'])) in re.sub(r'\s', '', cur.get('head') or ''):
                cur['title'] = 'RIZIN' + cur['title']   # 見出しの「第14試合／RIZINフェザー級タイトルマッチ …」に合わせる（歴代王者の表を前からの RIZIN の王座につなぐため）
            continue
        if cur is None:
            continue
        if 'ルール' in l and not cur['rule']:
            cur['rule'] = l
        v = VS.match(l)
        if v:
            cur['vs'] = v.groups()
            continue
        if cur['vs'] and not cur['res']:
            r = RES.match(l)
            if r:
                cur['res'] = r
                a, n1, n2, b = cur['vs']
                rule = cur['rule']
                if 'MMA' in rule and not is_out_of_scope(rule):
                    win = '1' if a == 'WIN' else '2' if b == 'WIN' else 'draw' if a == b == 'DRAW' else ''
                    meth = r.group(5).strip()
                    if 'ノーコンテスト' in meth or '無効' in meth:
                        win = 'nc'
                    meth = re.sub(r'^SUB', '一本', meth)
                    meth = re.sub(r'^（(.*)）$', r'\1', meth)
                    # 「3R終了（ノーコンテスト：体重超過）」→「ノーコンテスト（体重超過）」（超RIZIN.6 ケラモフ vs 三井。作業5 2027-01-01）
                    meth = re.sub(r'^終了（(ノーコンテスト|無効試合)[：:]\s*(.+)）$', r'\1（\2）', meth)
                    t = f'{int(r.group(2))}:{int(r.group(3)):02d}' if r.group(2) else f'0:{int(r.group(4)):02d}' if r.group(4) else ''
                    if not t:
                        t = dec_time(meth, rule, r.group(1))
                    no = cur['no'] if not cur['open'] else 0
                    label = cur.get('label') or ''
                    if label:
                        label = re.sub(r'(RIZIN甲子園)\s+(\d{4})', r'\1\2', label) + '・'
                    # 階級の欄は data/core の RIZIN の大会と同じ形「66.0kg・RIZIN MMAルール：5分 3R」「57.0kg・フライ級タイトルマッチ RIZIN MMAルール：5分 3R」（作業5 2027-01-01）
                    kg = re.search(r'[（(]\s*(\d+(?:\.\d+)?)\s*kg\s*[）)]', rule)
                    rule_s = re.sub(r'[（(]\s*\d+(?:\.\d+)?\s*kg\s*[）)]', '', rule).strip()
                    if cur.get('title'):
                        rule_s = cur['title'] + ' ' + rule_s
                    bouts.append({'match_no': no, 'fighter1': n1, 'fighter2': n2, 'winner': win, 'method': meth,
                                  'round': r.group(1), 'time': t,
                                  'weight': (kg.group(1) + 'kg・' if kg else '') + ('オープニングファイト・' if cur['open'] else '') + label + rule_s})
                cur = None
    # オープニングファイトは本戦より前の番号にする
    for b in bouts:
        if b['match_no'] == 0:
            b['match_no'] = ''   # オープニングファイトは番号なし（階級欄に「オープニングファイト」と書く）
    return {'promotion': PROMO, 'date': date, 'name': name, 'venue': venue, 'sources': url}, bouts


def run(limit=10, dry=False):
    known = known_sources()
    idx = fetch(LIST)
    pages = []
    for m in re.finditer(r'<a[^>]+href="([^"]*/_ct/(\d+))[^"]*"[^>]*>(.*?)</a>', idx, re.S):
        text = re.sub(r'<[^>]+>', '', H.unescape(m.group(3)))
        if '試合結果一覧' in text:
            u = 'https://jp.rizinff.com/_ct/' + m.group(2)
            if u not in pages:
                pages.append(u)
    added = 0
    for u in pages[:limit]:
        if is_known(u, known):
            continue
        try:
            ev, bouts = parse(fetch(u), u)
        except Exception as e:
            print(f'[RIZIN] 読み取り失敗 {u}: {e}'); continue
        if not ev or not bouts:
            # 日付・大会名が読めなかったときだけ Actions の画面に注意として出す（MMA の試合が無い大会は毎日出るので出さない。
            # 超RIZIN.6 が日付の形で止まっていたのに気づくのが遅れた。作業5 2027-01-01）
            print(f'{"" if ev else "::warning::"}[RIZIN] 取り込まず（日付が書かれていない・結果なし・ページの形が変わった可能性）: {u}'); continue
        ev['event_id'] = 'a-rizin-' + re.sub(r'\D', '', ev['date']) + '-' + u.rsplit('/', 1)[-1]
        for b in bouts:
            b['event_id'] = ev['event_id']
        if not dry:
            append(ev, bouts)
        added += 1
        print(f'[RIZIN] 追加: {ev["date"]} {ev["name"]}（{len(bouts)}試合）')
    return added


if __name__ == '__main__':
    run()
