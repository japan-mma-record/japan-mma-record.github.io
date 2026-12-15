"""NJKF 公式（njkf.info）の試合結果を全部取り込む（2009年から。NJKF・DUEL・NJKF CHALLENGER・west・ミネルヴァ など）。

公式サイトは WordPress で、試合結果の記事は「試合結果」「試合結果2021年以前」「result2009」〜「result2026」の分類に入っている。
WordPress の公開の API（/wp-json/wp/v2/posts?categories=…）で記事の本文を読み、
data/njkf/events.tsv（sb_id, date, name, venue, url）と
data/njkf/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は記事の番号。

記事の本文の形（年によって少し違う）：
  メインイベント ライト級 3分5R            ← 見出し（▼ が付くこともある）
  ○ HANAWA (ブリザード) NJKFライト級2位    ← 印・名前・（所属）・肩書き
  VS 判定2-0 (49-48、47-47、48-47)         ← 決まり手（「VS」だけの行の次の行に書くこともある）
  × KING皇兵 (S.F.K)
勝者は印（○◎＝勝ち、×＝負け、△＝引き分け）だけで決める（推測しない）。印の無い試合・「－」の試合（エキシビション）は入れない。
所属は（ ）の中（「タイ」などの国名は外す）。

使い方: python3 fetchers/njkf.py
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
BASE = 'https://www.njkf.info'
FOLDER = os.path.join(ROOT, 'data', 'njkf')
MARKS = {'○': 'w', '◯': 'w', '〇': 'w', '◎': 'w', '×': 'l', '✕': 'l', '●': 'l', '△': 'd', '－': '-', 'ー': '-', '-': '-', '―': '-'}
FIGHTER = re.compile(r'^([○◯〇◎×✕●△－ー\-―])\s*(.+?)\s*[（(]([^()（）]*)[)）]\s*(.*)$')
FIGHTER_NOGYM = re.compile(r'^([○◯〇◎×✕●△])\s*(\S+)\s*$')


METHOD_LINE = re.compile(r'^(?:(?:EX|ex|延長|負傷|本戦)\d?R?\s*)?(?:判定|ドロー|引き?分)|^T?KO|^反則|^失格|^無効|^ノーコンテスト|^\d+R|^ISKA判定')


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(h):
    h = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>|</td>', '\n', h or '')
    h = re.sub(r'<[^>]+>', ' ', h)
    h = H.unescape(h)
    return [re.sub(r'[ \t　\xa0]+', ' ', x).strip() for x in h.split('\n') if x.strip()]


def event_name(title):
    t = unicodedata.normalize('NFKC', H.unescape(title or '')).strip()
    t = re.sub(r'^\s*(\d{4}年)?\s*\d{1,2}月\s*\d{1,2}\s*日?\s*(\([^)]*\))?\s*', '', t)
    t = re.sub(r'^\s*\d{1,2}\.\d{1,2}\s*(\([^)]*\))?\s*', '', t)   # 「2.2(日) NJKF CHALLENGER 7 試合結果」
    t = re.sub(r'\s*日?\s*試合結果\s*', ' ', t).strip()
    t = re.sub(r'^\d\s+(?=\D)', '', t)   # 題名の日付の後ろの「2」（「2010年10月17日2 熱風 零九 Part2」）
    return re.sub(r'\s+', ' ', t)


def _ok(y, m, d):
    import datetime
    try:
        datetime.date(int(y), int(m), int(d))
        return f'{int(y)}-{int(m):02d}-{int(d):02d}'
    except ValueError:
        return ''


def find_date(lines, title, year_hint):
    """開催日。題名の「2009年02月08日」→ 本文の「日時：」→ 題名の「11月7日」「2.2(日)」と年の分類 → 本文の「2021年11月7日(日) 会場」の行（年が分類と近いもの）"""
    t = unicodedata.normalize('NFKC', H.unescape(title or ''))
    # 本文の頭の「2009年11月28日(土)　東京・後楽園ホール」（曜日が合っているもの）を題名より先に見る。
    # 題名の日付が間違っている記事がある（ROAD TO REAL KING 14 の題名は2010年11月28日、熱風 零九 は10月17日、Muay Thai Open 16 は8月21日。101回目）
    import datetime as _dt
    for x in lines[:12]:
        x = unicodedata.normalize('NFKC', x).strip()
        f = re.match(r'^(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日\s*[(（]\s*([月火水木金土日])', x)
        if f and _ok(*f.groups()[:3]):
            d = _ok(*f.groups()[:3])
            if '月火水木金土日'[_dt.date.fromisoformat(d).weekday()] == f[4]:
                return d
    m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})', t)
    if m and _ok(*m.groups()):
        return _ok(*m.groups())
    for x in lines:
        x = unicodedata.normalize('NFKC', x)
        if re.search(r'日時|開催日', x):
            m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', x)
            if m and _ok(*m.groups()):
                return _ok(*m.groups())
    m = re.search(r'(\d{1,2})月\s*(\d{1,2})日', t) or re.search(r'^(\d{1,2})\.(\d{1,2})', t.strip())
    if m:   # 題名は月日だけ：本文の「大会情報 2026 年 4 月 5 日(日)」（数字と年の間に空白）の同じ月日の年を使う（分類の年が違う記事がある。NJKF×CHALLENGER 13。98回目）
        for x in lines:
            x = unicodedata.normalize('NFKC', x)
            f = re.match(r'^(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', x)
            if f and int(f[2]) == int(m[1]) and int(f[3]) == int(m[2]) and _ok(*f.groups()):
                return _ok(*f.groups())
    for x in lines[:3]:   # 「【2025 年 3 月 16 日『NJKF 2025 west 1st』試合結果】」（119回目）
        f = re.match(r'^【?(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日『', unicodedata.normalize('NFKC', x))
        if f and _ok(*f.groups()):
            return _ok(*f.groups())
    if m and year_hint and _ok(year_hint, m[1], m[2]):
        return _ok(year_hint, m[1], m[2])
    for x in lines[:40]:
        x = unicodedata.normalize('NFKC', x)
        m = re.match(r'^(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', x)
        if m and (not year_hint or abs(int(m[1]) - int(year_hint)) <= 1) and _ok(*m.groups()):
            return _ok(*m.groups())
    return ''


def find_venue(lines):
    """会場。「場所：東京・後楽園ホール」「会場 堺市産業振興センター イベントホール 大阪府堺市…」「2009年02月08日(日) 東京・ゴールドジム…」「東京・後楽園ホール」の行"""
    for x in lines:
        x = unicodedata.normalize('NFKC', x)
        m = re.match(r'^(?:場所|会場)\s*(?:[:：]\s*|\s+)(\S.+)$', x)
        if m:
            v = re.sub(r'\s+(?:東京都|北海道|大阪府|京都府|\S{2,3}県)\S*.*$', '', m[1]).strip()   # 後ろの住所
            return re.sub(r'\s*〒.*$', '', v)
    for x in lines[:60]:
        x = unicodedata.normalize('NFKC', x)
        m = re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日\s*(?:\([^)]*\))?\s+(\S.*)$', x)
        if m and not re.search(r'OPEN|START|開場|開始|\d+:\d+', m[1]):
            return m[1].strip()
    for i, x in enumerate(lines[:-1]):   # 「大会情報」の「2026 年 2 月 8 日(日)」の次の行「東京・後楽園ホール」（98回目）
        x = unicodedata.normalize('NFKC', x)
        y = unicodedata.normalize('NFKC', lines[i + 1]).strip()
        if re.match(r'^\d{4}\s+年\s*\d{1,2}\s*月\s*\d{1,2}\s*日', x) and len(y) <= 30 and re.fullmatch(r'\S{1,4}・\S.*(ホール|センター|アリーナ|体育館|会館|ジム|FACE|ドーム|スタジオ|プラザ)\S*', y):
            return y
        # 「2020年12月6日（日）」だけの行の次の行「岡山・FIGHT CLUB拳之会」（101回目。NJKF2020 west Young Fight）
        if (i < 60 and re.fullmatch(r'\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日\s*(?:\([^)]*\))?', x.strip()) and len(y) <= 30
                and re.fullmatch(r'\S{1,4}・\S.*', y) and not re.search(r'\d|OPEN|START|開場|開始|VS|vs|[○●×〇△]', y)):
            return y
    for x in lines[:15]:
        x = unicodedata.normalize('NFKC', x)
        if len(x) <= 25 and re.fullmatch(r'\S{1,4}・\S*(ホール|センター|アリーナ|体育館|会館|ジム|FACE|ドーム)\S*', x):
            return x
    return ''


def parse_post(content, sb_id):
    import rise
    lines = []
    for raw in lines_of(content):
        # 「VS 判定0-3 (46-49、…) ○ アランチャイ (タイ) …」のように、VS・決まり手・2人目が1行につながった記事（NJKF 2015 6th。101回目）
        sm = re.match(r'^((?:VS|vs|Vs|V\.S\.)\s*\S.*?)\s+([○◯〇◎×✕●△－ー\-―])\s*(\S.*\(.*)$', unicodedata.normalize('NFKC', raw).strip())
        lines += [sm[1], sm[2] + ' ' + sm[3]] if sm else [raw]
    bouts = []
    head, f1, f2, meth, vs = '', None, None, '', False
    for raw in lines:
        x = unicodedata.normalize('NFKC', raw).strip()
        x = re.sub(r'^(\d)\s*-\s*(\d)\s*判定', r'判定\1-\2', x)   # 「0-3判定（29-30、…）」
        x = re.sub(r'(\d+)\s*R\s*(\d+)\s*秒', r'\1R0分\2秒', x)    # 「KO 1R 25秒」
        if f1 is not None and re.match(r'^▼|^第\s*\d+\s*試合', x):
            f1, f2, meth, vs = None, None, '', False   # 2人目の印が抜けているなど、読めなかった試合のまま次の見出しに来た（NJKF2022 west 3rd。前は次の試合の選手と組にしていた。119回目）
        fm = FIGHTER.match(x) or FIGHTER_NOGYM.match(x)
        if fm:
            mark = MARKS.get(fm[1], '')
            name = rise.norm_name(fm[2])
            gym = rise.gym_of(fm[3]) if fm.re is FIGHTER else ''
            if f2 is not None:   # 2人そろったのに決まり手の行が来なかった試合は捨てる
                f1, f2 = None, None
            if f1 is None or (not (vs or meth) and {f1[0], mark} not in ({'w', 'l'}, {'d'}, {'-'})):
                f1, meth, vs = (mark, name, gym), '', False
                continue
            f2 = (mark, name, gym)
            if vs and not meth or '-' in (f1[0], mark):   # エキシビション（「－」「VS」だけ）など、決まり手の無い試合は入れない
                f1, f2, vs = None, None, False
                continue
            if not meth:
                continue   # 「○A」「×B」「判定3-0」のように、決まり手が2人のあとにある記事（2022年からの拳之会 west など。119回目。前は B と次の試合の選手を組にしていた）
        elif f1 is not None and f2 is not None and not meth and METHOD_LINE.match(x):
            meth = x
        if f1 is not None and f2 is not None and meth:
            m1, n1, g1 = f1
            m2, n2, g2 = f2
            f1, f2, vs = None, None, False
            if '-' in (m1, m2) or not meth or re.search(r'エキシ|勝敗なし|中止|不戦', meth + head):
                continue
            meth = re.sub(r'^(\d+R\s*\d+分\d+秒)\s*(T?KO)', r'\2 \1', meth)   # 「1R0分45秒 TKO」
            meth = re.sub(r'^(?:ex|EX)\s*(?=判定|ドロー|引)', '延長', meth)   # 「ex判定3-0」
            meth = re.sub(r'^延長\s*(\d\s*-\s*\d)', r'延長判定\1', meth)
            sc = re.findall(r'(\d{2})\s*-\s*(\d{2})', meth) if re.fullmatch(r'\d{2}\s*-\s*\d{2}(?:\s*[、,]\s*\d{2}\s*-\s*\d{2}){1,2}', meth) else []
            if sc:   # 「VS 29-29、30-29、29-28」のように採点だけの行
                a, b = sum(int(p) > int(q) for p, q in sc), sum(int(p) < int(q) for p, q in sc)
                meth = f'判定{max(a, b)}-{min(a, b)}'
            method, rd, tm = rise.parse_method(meth, head)
            winner = ''
            if m1 == 'w' and m2 == 'l':
                winner = '1'
            elif m1 == 'l' and m2 == 'w':
                winner = '2'
            elif m1 == 'd' and m2 == 'd':
                winner = 'draw'
                if method.startswith('判定') or method == '':
                    method = method or '引き分け'
            if re.search(r'無効|ノーコンテスト', meth):
                winner, method = 'nc', '無効試合'
            if not winner:
                continue
            lab = re.match(r'^▼?\s*(\S+)', head)
            mno = re.search(r'第\s*(\d+)\s*試合', head)
            bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': lab[1] if lab else '', 'title': re.sub(r'^▼?\s*\S+\s*', '', head),
                          'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
            continue
        vm = re.match(r'^(?:VS|vs|Vs|V\.S\.)\s*(.*)$', x)
        if vm and f1 is not None:
            vs = True
            meth = vm[1].strip()
            continue
        if f1 is not None and vs and not meth:
            meth = x   # 「VS」だけの行の次の行が決まり手
            continue
        if f1 is not None and not meth and METHOD_LINE.match(x):
            meth = x   # 「VS」の行が無く、決まり手の行だけのもの（2021年の west）
            continue
        if f1 is None:
            head = x
    # 試合番号：見出しの「第N試合」が無い試合（メイン・セミなど、上に書かれる）は、いちばん大きい番号の上に順に振る
    nums = [int(b['match_no']) for b in bouts if b['match_no']]
    if len(set(nums)) < len(nums):
        for i, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - i)
    else:
        miss = [b for b in bouts if not b['match_no']]
        top = max(nums or [0])
        for i, b in enumerate(miss):
            b['match_no'] = str(top + len(miss) - i)
    return bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    cats = json.loads(get(BASE + '/wp-json/wp/v2/categories?per_page=100') or '[]')
    ids = {c['id']: c['slug'] for c in cats if re.fullmatch(r'result\d{4}|result|rb2021', c.get('slug', ''))}
    print('分類', sorted(ids.values()))
    posts = {}
    for cid, slug in ids.items():
        for page in range(1, 20):
            d = get(f'{BASE}/wp-json/wp/v2/posts?categories={cid}&per_page=100&page={page}')
            try:
                d = json.loads(d)
            except Exception:
                d = []
            if not isinstance(d, list) or not d:
                break
            for p in d:
                p['_year'] = slug[6:] if re.fullmatch(r'result\d{4}', slug) else ''
                if p['id'] not in posts or p['_year']:
                    posts[p['id']] = p
            time.sleep(1)
    print('記事', len(posts))
    evs, bs = [], []
    for pid, p in posts.items():
        lines = lines_of(p['content']['rendered'])
        year = p['_year'] or (re.search(r'/result(\d{4})/', p['link']) or [None, p['date'][:4]])[1]
        date = find_date(lines, p['title']['rendered'], year)
        b = parse_post(p['content']['rendered'], str(pid))
        if not date or not b:
            print('読めなかった記事（日付か試合が無い）', p['link'], '日付' if date else '日付なし', len(b or []))   # 見落としを見つけるため（97回目）
            continue
        evs.append({'sb_id': str(pid), 'date': date, 'name': event_name(p['title']['rendered']), 'venue': find_venue(lines), 'url': p['link']})
        bs.extend(b)
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    evs.sort(key=lambda e: (e['date'], int(e['sb_id'])))
    if common.shrank(os.path.join(FOLDER, 'events.tsv'), len(evs)):
        print('!!! 読めた大会が前より大きく少ないので書き込まない', len(evs))
        sys.exit(1)
    with open(os.path.join(FOLDER, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(FOLDER, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print('NJKF 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
