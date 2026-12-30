"""DEEP☆KICK 公式（deep-kick.com）の試合結果を全部取り込む（2009年の旗揚げから。DEEP☆KICK・ZERO・特別大会）。

一覧 https://www.deep-kick.com/result/?dk_series=all&dk_page=N の「試合結果を読む」の記事を読み、
data/deepkick/events.tsv（sb_id, date, name, venue, url）と
data/deepkick/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は記事の URL の日付と名前（2026/10/01/deepkick80-result → 20261001_deepkick80-result）。

記事の形（2009年から同じ）：
  ▼第2試合 DEEP☆KICK-53kg契約 3分3R
  ○須々田蓮（team Bonds）
  ×勝部晴大（VALIENTE）
  判定 3-0（20-19、20-18、20-19）
勝者は印（○◎⚪︎＝勝ち、×＝負け、△＝引き分け）だけで決める（推測しない）。所属は（ ）の中（国名・肩書きは外す）。
開催日は本文の「2010年 4月4日（日）」、無ければ題名の「9.20」と記事の年。

使い方: python3 fetchers/deepkick.py
"""
import csv
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://www.deep-kick.com'
FOLDER = os.path.join(ROOT, 'data', 'deepkick')
WIN, LOSE, DRAW = '○◯〇◎⚪', '×✕●', '△'


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    i = t.find('<article')
    t = t[i:] if i >= 0 else t
    t = t.split('</article>')[0]
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t))
    return [re.sub(r'[ \t　\xa0]+', ' ', x).strip() for x in t.split('\n') if x.strip()]


def list_links(page):
    out = []
    for u in re.findall(r'class="results-list-card" href="([^"]+)"', page):
        if u not in out:
            out.append(u)
    return out


def gym(s):
    import shootboxing
    s = unicodedata.normalize('NFKC', s or '')
    parts = [x.strip() for x in re.split(r'[/／]', s) if x.strip() and not re.fullmatch(r'[ぁ-んー\s]+', x.strip())]
    g = shootboxing.gym('/'.join(parts)) if parts else ''
    return '' if re.search(r'級|王者|優勝|位$|メダル|選手権|改名', g) else g


def fighter(line):
    x = unicodedata.normalize('NFKC', line).replace('︎', '').replace('️', '').strip()
    nc = bool(re.match(r'^[-－―ー]\s*[^\s\d-].*\(.*\)$', x)) and len(x) <= 60   # 無効試合は名前の前に「-」（120回目）
    if not x or not (nc or x[0] in WIN or x[0] in LOSE or x[0] in DRAW):
        return None
    mark = 'n' if nc else 'w' if x[0] in WIN else 'l' if x[0] in LOSE else 'd'
    x = x[1:].strip()
    x = re.sub(r'\s*※.*$', '', x)
    m = re.match(r'^(.+?)\s*\((.*)\)\s*$', x)
    from rise import norm_name
    if m:
        return mark, norm_name(m[1]), gym(m[2])
    return mark, norm_name(x), ''


def method_of(s, title=''):
    import rise
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r"(\d+)'(\d{2})\"", r'\1分\2秒', s)   # 「KO 2R 0'28"」
    m = re.match(r'^(\d+)\s*R\s*(\d+分\d+秒)\s*(T?KO)(.*)$', s)   # 「1R 0'46" KO ※パンチ」
    if m:
        s = f'{m[3]} {m[1]}R{m[2]}{m[4]}'
    s = re.sub(r'^(T?KO)\s*(\d+)\s*R\s*(\d+)秒', r'\1 \2R0分\3秒', s)   # 「KO 2R20秒」（DEEP☆KICK 40。103回目）
    s = re.sub(r'\s*※.*$', '', s)
    s = re.sub(r'\s*レフェリーストップ|\s*ドクターストップ', '', s) if re.match(r'T?KO', s) else s
    return rise.parse_method(s, title)


def parse(page, sb_id, year=''):
    lines = lines_of(page)
    bouts = []
    head, fs, pend = '', [], None

    ama = [False]   # 「〈オープニングイベント〉」「NEXT☆LEVEL提供試合」の行より下の OP の試合（アマチュア。決め事(w)・作業5 2026-12-30）

    def add(t):
        (m1, n1, g1), (m2, n2, g2) = fs
        if re.search(r'不戦|中止|エキシ|空手', t + head):   # フルコンタクト空手の試合はキックではないので入れない
            return
        if ama[0] or re.search(r'NEXT\s*[☆・]?\s*LEVEL', head):   # NEXT☆LEVEL（アマチュア）の提供試合は入れない（キックのアマチュアは載せない）
            return
        method, rd, tm = method_of(t, head)
        if re.match(r'\d+:', tm or '') and int(tm.split(':')[0]) >= 6:   # ありえない時間（ZERO 32 駿希 vs 和美 の公式の「3R 51:00」。書き違い）は入れない（作業5 2026-12-25）
            tm = ''
        winner = '1' if (m1, m2) == ('w', 'l') else '2' if (m1, m2) == ('l', 'w') else 'draw' if (m1, m2) == ('d', 'd') else ''
        if re.search(r'無効|ノーコンテスト', t):
            winner, method = 'nc', '無効試合'
        if not winner:
            return
        mno = re.search(r'第\s*(\d+)\s*試合', head)
        op = bool(re.search(r'OP|オープニング', head))
        lab = re.match(r'^▼?\s*(\S+)', head)
        bouts.append({'sb_id': sb_id, 'match_no': ('' if op or not mno else mno[1]), 'label': lab[1] if lab else '',
                      'title': re.sub(r'^▼?\s*\S+\s*', '', head), 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2,
                      'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})

    dec = None   # 直前に入れた試合の決まり手が「判定1-0」「判定1-1」「判定0-0」（勝ちの付かない本戦の判定）なら、その試合と決まり手の行
    for x in lines:
        if dec and not fs and re.match(r'^延長', unicodedata.normalize('NFKC', x)):   # 次の行の「延長3-0（三者とも10-9）」（作業B 14回目。前は本戦の判定のままだった）
            b, t0 = dec
            ext = method_of(t0 + ' ' + unicodedata.normalize('NFKC', x), b['title'])
            if ext[0] and not re.match(r'^(本戦)?(判定)?\d-\d', ext[0]):
                b.update(method=ext[0], round=ext[1], time=ext[2])
            dec = None
            continue
        dec = None
        f = fighter(x)
        if f:
            fs.append(f)
            if len(fs) == 2 and pend is not None:   # 「〇名前（所属）」・決まり手の行・「×名前（所属）」の形（DEEP☆KICK 40、2019年。103回目）
                add(pend)
                fs, pend = [], None
            continue
        if len(fs) == 1 and pend is None:
            t = unicodedata.normalize('NFKC', x)
            if re.match(r'^(判定|延長|KO|TKO|ドロー|引き?分|不戦|無効|ノーコンテスト|\d+R)', t):
                pend = t
                continue
        if len(fs) == 2:
            t = unicodedata.normalize('NFKC', x)
            if t.startswith('※'):
                if re.search(r'不戦|中止', t):   # 「※Seroが体調不良により計量を行えず中止」：試合は無かった（入れない。112回目）
                    add(t)
                    fs = []
                elif re.search(r'ノーコンテスト|無効試合', t):   # 「※1R1分54秒に…ノーコンテストとする」（決まり手の行が無い。120回目）
                    add(t)
                    rm = re.search(r'(\d+)\s*R\s*(\d+)分\s*(\d+)秒', t)
                    if rm and bouts and bouts[-1]['winner'] == 'nc':
                        bouts[-1].update(round=rm[1], time=f'{int(rm[2])}:{int(rm[3]):02d}')
                    fs = []
                elif '反則負け' in t:   # 「※2R途中、…赤坂の反則負けとする」（決まり手の行が無い。112回目）
                    add('反則')
                    fs = []
                continue
            if not (t.startswith('▼') or re.match(r'^第\s*\d+\s*試合', t)):
                n0 = len(bouts)
                add(t)
                if len(bouts) > n0 and bouts[-1]['winner'] in ('1', '2') and re.match(r'^(本戦|判定|ドロー)?\s*(判定)?\s*[01]\s*-\s*[01](?!\d)', t):
                    dec = (bouts[-1], re.sub(r'^ドロー', '判定', t))
                fs = []
                continue
            add('')   # 決まり手の行が無いまま次の試合の見出し（勝敗は印で分かる。TOP☆RUN の王座決定戦など）
            fs = []   # 決まり手の行が無いまま次の試合の見出し（「▼第4試合 …」「第1試合 山本竜輝 vs 高橋颯汰」）：見出しを決まり手にしない（112回目）
        fs, pend = [], None
        _nx = unicodedata.normalize('NFKC', x)
        if not x.startswith('▼') and len(_nx) < 40 and re.search(r'オープニングイベント|NEXT\s*[☆・]?\s*LEVEL\s*提供', _nx):
            ama[0] = True
        elif x.startswith('▼') and not re.search(r'OP|オープニング', _nx):
            ama[0] = False
        if x.startswith('▼'):
            head = unicodedata.normalize('NFKC', x).lstrip('▼').strip()
        elif head and len(x) < 60 and re.search(r'\d+分\d*R|タイトルマッチ|kg|契約', x) and not re.search(r'[。、]', x):
            head = (head + ' ' + unicodedata.normalize('NFKC', x)).strip()   # 「▼ダブルメインイベント2」の次の行のルール
    # 試合番号：見出しに番号の無い試合（メイン・オープニングファイト）は、出てきた順に下から振り直す
    nums = [b['match_no'] for b in bouts]
    if not all(nums) or len(set(nums)) < len(nums):
        for i, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - i)
    # 開催日・会場・大会名
    t = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
    title = unicodedata.normalize('NFKC', H.unescape(re.sub(r'<[^>]+>', '', t[1])).strip()) if t else ''
    date, venue = '', ''
    for i, x in enumerate(lines[:30]):
        x = unicodedata.normalize('NFKC', x)
        m = re.match(r'^(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', x)
        if m:
            date = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            if i + 1 < len(lines) and re.search(r'・', lines[i + 1]) and not re.search(r'OPEN|START|\d+:\d+|▼', lines[i + 1]):
                venue = unicodedata.normalize('NFKC', lines[i + 1])
            break
    if not date:
        m = re.match(r'^(\d{1,2})\.(\d{1,2})\s', title)
        if m and year:
            y, pm = int(year[:4]), int(year[4:6] or 0)
            y = y - 1 if pm and int(m[1]) > pm + 1 else y   # 12月の大会の記事が1月に出たとき
            date = f'{y}-{int(m[1]):02d}-{int(m[2]):02d}'
    if not date and year:   # 2019〜2021年の記事：本文の頭の「9月23日（木・祝）、泉大津市・テクスピア大阪において」「4月7日テクスピア大阪で行われた」（97回目）
        for x in lines[:8]:
            x = unicodedata.normalize('NFKC', x)
            m = re.search(r'(?<!\d)(\d{1,2})月(\d{1,2})日\s*(?:[(（][^)）]*[)）])?\s*[、,]?\s*([^、。]{2,25}?)\s*(?:において|で行われ|で開催)', x)
            if m:
                y, pm = int(year[:4]), int(year[4:6] or 0)
                y = y - 1 if pm and int(m[1]) > pm + 1 else y
                date = f'{y}-{int(m[1]):02d}-{int(m[2]):02d}'
                venue = venue or m[3].strip()
                break
    if not date:   # ページの下の「大会情報」：「◎DEEP☆KICK 44」「2020年 7月26日（日）」…「◎DEEP☆KICK 45」「同日開催」（題名の大会の行の次の日付。「同日開催」なら前の大会の日付。101回目）
        key = re.sub(r'\s|結果', '', title)
        last = ''
        for i, x in enumerate(lines[:-1]):
            x = unicodedata.normalize('NFKC', x).strip()
            y = unicodedata.normalize('NFKC', lines[i + 1]).strip()
            dm = re.match(r'^(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', y)
            if x.startswith('◎') and dm:
                last = f'{dm[1]}-{int(dm[2]):02d}-{int(dm[3]):02d}'
            if x.startswith('◎') and key and re.sub(r'\s', '', x[1:]) == key:
                if dm:
                    date = f'{dm[1]}-{int(dm[2]):02d}-{int(dm[3]):02d}'
                elif '同日開催' in y and last:
                    date = last
                break
    if not date:   # ページの下の大会情報が「DEEP☆KICK 40」「〜10周年40回記念大会〜」「2019年 9月15日（日）」の形（◎が無い。103回目）
        key = re.sub(r'\s|結果', '', title)
        for i, x in enumerate(lines):
            if key and re.sub(r'\s', '', unicodedata.normalize('NFKC', x)) == key:
                for y in lines[i + 1:i + 3]:
                    dm = re.match(r'^(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', unicodedata.normalize('NFKC', y).strip())
                    if dm:
                        date = f'{dm[1]}-{int(dm[2]):02d}-{int(dm[3]):02d}'
                        break
                if date:
                    break
    if not venue and date:   # ページの下の「大会情報 ◎DEEP☆KICK 81」「2026年12月6日（日）」「泉大津市・テクスピア大阪」（開催日が同じものだけ。次の大会の案内もあるので。98回目）
        for i, x in enumerate(lines[:-1]):
            x = unicodedata.normalize('NFKC', x)
            m = re.match(r'^(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日', x)
            y = unicodedata.normalize('NFKC', lines[i + 1]).strip()
            if m and f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}' == date and '・' in y and len(y) <= 30 and not re.search(r'OPEN|START|\d+:\d+|▼|〒', y):
                venue = y
                break
    if not venue:   # 「株式会社アドバンス presents DEEP☆KICK 80（9月20日･テクスピア大阪）」
        vm = re.search(r'[（(]\d{1,2}月\d{1,2}日\s*[･・、]\s*([^）)、]{2,25})[）)]', '\n'.join(lines[:40]))
        venue = unicodedata.normalize('NFKC', vm[1]).strip() if vm else ''
    venue = re.sub(r'\s*[(（][^()（）]*[都道府県市町村][^()（）]*\d[^()（）]*[)）]\s*$', '', venue)   # 会場の後ろの住所「(大阪府泉大津市旭町22-45)」は外す（103回目）
    name = re.sub(r'^\d{1,2}\.\d{1,2}\s+\S+\s+', '', title)
    name = re.sub(r'\s*(試合)?結果\s*$', '', name).strip()
    name = re.sub(r'^\d{1,2}\.\d{1,2}\s*(大阪|東京|徳島|石川|金沢|名古屋|福岡)?\s*(?=DEEP)', '', name)   # 「6.9大阪DEEP☆KICK ZERO試合結果」（97回目）
    return {'sb_id': sb_id, 'date': date, 'name': name, 'venue': venue}, bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    links, last, n = [], 1, 0
    while n < min(last, 60):
        n += 1
        page = get(f'{BASE}/result/?dk_series=all&dk_page={n}')
        last = max([last] + [int(x) for x in re.findall(r'dk_page=(\d+)', page)])
        links.extend(u for u in list_links(page) if u not in links)
        time.sleep(1)
    print('DEEP☆KICK 試合結果の記事', len(links))
    evs, bs = [], []
    for u in links:
        m = re.search(r'/(\d{4})/(\d{2})/(\d{2})/([^/]+)/?$', u)
        if not m:
            continue
        sb_id = f'{m[1]}{m[2]}{m[3]}_{m[4]}'
        page = get(u)
        if not page:
            print('読み取り失敗', u)
            continue
        e, b = parse(page, sb_id, m[1] + m[2])
        if not (e['date'] and b):
            print('読めなかった結果ページ（日付か試合が無い）', e.get('url') or locals().get('u') or locals().get('s'), e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if e['date'] and b:
            e['url'] = u
            evs.append(e)
            bs.extend(b)
        time.sleep(0.7)
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    evs.sort(key=lambda e: (e['date'], e['sb_id']))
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
    print('DEEP☆KICK 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
