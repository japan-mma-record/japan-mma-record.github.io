"""HOOST CUP 公式（hoostcup.com）の試合結果を取り込む（公式サイトの「試合結果」にある2023年からの大会。名古屋・京都・大阪など）。

一覧 https://www.hoostcup.com/13fight/index.html の各大会のページ（13fight/YYYYMMDD-hoostcup.html、文字コードは Shift_JIS）を読み、
data/hoostcup/events.tsv（sb_id, date, name, venue, url）と
data/hoostcup/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id はページの名前（20260726-hoostcup）。

ページの形：
  【メインイベント第7試合】バンタム級（55Kg）3分3R
  大岩竜世
  VS
  大澤匡弘
  【勝者：大岩】判定3-0 (30-27/30-26/30-26)      ← 勝者は名字などの一部だけ。「【引き分け】判定1-0」
勝者は「勝者：」の名前が左右の片方の選手名にだけ含まれる（または一致する）ときだけ入れる（推測しない）。
ページの中のコメント（<!-- -->。次の大会の書きかけの「xxxxx」）は読まない。所属はページに無いので空。

使い方: python3 fetchers/hoostcup.py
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
BASE = 'https://www.hoostcup.com/13fight/'
FOLDER = os.path.join(ROOT, 'data', 'hoostcup')


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            b = urllib.request.urlopen(req, timeout=60).read()
            return b.decode('cp932', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(page):
    t = re.sub(r'<!--.*?-->|<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in t.split('\n') if x.strip()]


def list_links(page):
    out = []
    for u in re.findall(r'href="(\d{8}-hoostcup\.html)"', page):
        if u not in out:
            out.append(u)
    return out


def key(n):
    return re.sub(r'[\s・]', '', n or '')


def _txt(x):
    return unicodedata.normalize('NFKC', H.unescape(re.sub(r'<[^>]+>', '', x or ''))).replace('\xa0', ' ').strip()


def old_method(res):
    """2014〜2022年の古い結果ページの決まり手の行 → rise.parse_method に渡せる形。
    「1R 2’58” KO (左ボディ)」「延長(1R) 判定0-2(9-10/…) 本戦(3R)判定1-0」「本戦判定 1-1 (…)」→「延長判定 1-2」"""
    from rise import parse_method
    lines = [x.strip() for x in re.split(r'\n', res) if x.strip()]
    ext = [x for x in lines if x.startswith('延長')] or [x for x in lines if re.match(r'^\d+R\s*判定', x)][:1]
    first = re.sub(r'^延長\s*[（(]\s*\d+\s*R\s*[）)]\s*', '延長', ext[0] if ext else (lines[0] if lines else ''))
    first = re.sub(r'\s*本戦\s*[（(]?\s*\d*\s*R?\s*[）)]?\s*判定.*$', '', first)
    first = re.sub(r'^4R\s*判定', '延長判定', first)
    m = re.match(r"^(\d+)\s*R\s*(\d+)\s*['’′]\s*(\d+)\s*[\"”″]?\s*(T?KO|反則|失格)?\s*(.*)$", first)
    m2 = re.match(r'^(\d+)\s*R\s*(\d+)\s*分\s*(\d+)\s*秒.*?(T?KO)\s*$', first)
    m3 = re.match(r'^【\s*(\d+)\s*R\s*(?:(\d+)\s*[:：]\s*(\d+))?\s*】\s*(T?KO|反則|失格|一本)?', first)
    m4 = re.match(r'^(\d+)\s*R\s*[（(]\s*(\d+)分\s*(\d+)秒\s*[）)]\s*(.*?)(T?KO)\s*$', first)
    m5 = re.match(r'^【\s*(\d+)\s*R\s*】\s*(\d+)\s*分\s*(\d+)\s*秒\s*(.*?)(T?KO|反則|失格)?\s*$', first)
    if m5:   # 「【2R】2分38秒 KO」「【1R】2分40秒 右ハイキックによるKO」（2015年3月1日。前は時間と決まり手が落ちていた。作業5 2026-12-23）
        return m5[5] or '', m5[1], f'{int(m5[2])}:{int(m5[3]):02d}'
    m6 = re.match(r'^【\s*(\d+)\s*R\s*終了[^】]*】\s*(T?KO|反則|失格)', first)
    if m6:   # 「【2R 終了GONG間際】TKO(ヒジ攻撃で…)」（2016年3月20日。終了の間際で時間は書いていない。前は決まり手が「【」になっていた）
        return m6[2], m6[1], ''
    if m4:   # 「3R(1分35秒) 左ハイキックによるKO」「1R(2分2秒)KO」（2015年7月12日。前は決まり手が「3R」になっていた。作業B 14回目）
        return m4[5], m4[1], f'{int(m4[2])}:{int(m4[3]):02d}'
    if m3:   # 「【3R 2:30】TKO(パンチの連打)」「【3R】KO(ローキック)」（2015〜2016年。前は決まり手が「【」になっていた。112回目）
        return m3[4] or '', m3[1], (f'{int(m3[2])}:{int(m3[3]):02d}' if m3[2] else '')
    if m2:   # 「3R2分17秒 左ミドルによるKO」（2014年ごろ）
        return m2[4], m2[1], f'{int(m2[2])}:{int(m2[3]):02d}'
    if m:   # 「1R 2’58” KO (左ボディ)」
        return m[4] or 'TKO' if not m[4] and 'ストップ' in m[5] else (m[4] or ''), m[1], f'{int(m[2])}:{int(m[3]):02d}'
    return parse_method(first)


def draw_rt(res, title, rd, tm):
    """採点（3人分「29-29」）の書かれた引き分けは最後まで戦った判定の引き分け：見出しのルール（延長の無い「3分3R」）から最終ラウンドと時間（作業5 2026-12-23）。"""
    import unicodedata
    t = unicodedata.normalize('NFKC', title or '')
    rr = re.findall(r'(\d+)\s*分\s*(?:(\d+)\s*秒)?\s*[×xX]?\s*(\d+)\s*R', t)
    if rd or len(re.findall(r'(?<!\d)\d{2}(?:\.\d)?\s*-\s*\d{2}(?:\.\d)?(?!\d)', unicodedata.normalize('NFKC', res or ''))) != 3 or len(set(rr)) != 1 \
            or re.search(r'延長|EX|負傷|テクニカル|途中|ストップ|無効', t + (res or ''), re.I):
        return rd, tm
    return rr[0][2], f'{int(rr[0][0])}:{int(rr[0][1] or 0):02d}'


def parse_old(page, sb_id):
    """2014年〜2022年11月の公式の結果ページ（Shift_JIS、選手の枠の「win」の印・「勝者」、または「○名前 VS ×名前」）を読む（97回目）。
    勝者は印（class="… win" の画像・「勝者」の文字・○×）があるものだけ。両方に印が無ければ引き分けの決まり手のときだけ引き分けにする。"""
    from rise import norm_name
    t = re.sub(r'<!--.*?-->|<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    nm = re.search(r'<h2[^>]*>\s*<img[^>]*alt="([^"]+)"', t)
    out = []
    for blk in re.split(r'<div class="c5\d">', t)[1:]:
        h4 = re.search(r'<h4>(.*?)</h4>', blk, re.S)
        if not h4:
            continue
        m = re.match(r'^【([^】]*)】\s*(.*)$', _txt(h4[1].replace('<br class="sf" />', ' ')))
        if not m or '試合' not in m[1]:
            continue
        label, title = m[1], m[2]
        d31 = re.search(r'<div class="d31">\s*(?:<div class="d51">.*?</div>\s*)?<p[^>]*>(.*?)</p>', blk, re.S)   # 結果の前に動画の枠（d51）がある大会（2016年3月20日。作業5 2026-12-23）
        res = _txt(re.sub(r'<br\s*/?>', '\n', d31[1])) if d31 else ''
        f = []
        t12 = re.search(r'<p class="t12">(.*?)</p>', blk, re.S)
        if t12:
            for x in re.split(r'<br\s*/?>', t12[1]):
                x = _txt(x)
                if x.upper() == 'VS' or not x:
                    continue
                mk = 'w' if x[0] in '○〇◯◎' else 'l' if x[0] in '×✕●' else 'd' if x[0] == '△' else ''
                f.append((norm_name(re.sub(r'【[^】]*】', '', re.sub(r'^[○〇◯◎×✕●△]\s*', '', x))), '', mk))
        else:
            i1, i2 = blk.find('class="d11"'), blk.find('class="d12"')
            if i1 < 0 or i2 < 0:
                continue
            e2 = blk.find('class="d31"', i2)
            for seg in (blk[i1:i2], blk[i2:e2 if e2 > 0 else len(blk)]):
                ps = re.findall(r'<p class="f\d\d">(.*?)</p>', seg, re.S)
                if not ps:
                    break
                name = norm_name(re.sub(r'【[^】]*】', '', _txt(ps[0].replace('<br />', ''))))
                gym = _txt(re.split(r'<br\s*/?>', ps[1])[0]) if len(ps) > 1 and not re.search(r'身長|生年月日', ps[1]) else ''
                win = bool(re.search(r'class="p1\d win"', seg)) or '>勝者<' in seg
                f.append((name, gym, 'w' if win else ''))
        if len(f) != 2 or not f[0][0] or not f[1][0] or re.search(r'エキシ|不戦|中止', title + res):
            continue
        method, rd, tm = old_method(res)
        if f[0][2] == 'w' and f[1][2] != 'w':
            winner = '1'
        elif f[1][2] == 'w' and f[0][2] != 'w':
            winner = '2'
        elif (f[0][2] == f[1][2] == 'd') or re.search(r'引き?分|ドロー', res):
            winner, method = 'draw', '引き分け'
            rd, tm = draw_rt(res, title, rd, tm)
        else:
            continue   # 勝者の印が無い試合は入れない（推測しない）
        mno = re.search(r'第\s*(\d+)\s*試合', label)
        out.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': label, 'title': title,
                    'fighter1': f[0][0], 'gym1': f[0][1], 'fighter2': f[1][0], 'gym2': f[1][1], 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    return (nm[1].strip() if nm else ''), out


def norm_mt(mt):
    """公式の表の決まり手の欄を parse_method が読める形にする（「1R 1'33" TKO」→「TKO 1R1分33秒」）。"""
    mt = re.sub(r'^"(.*)"$', r'\1', mt.strip()).replace('""', '"')   # 公式の表に「"1R 1'33"" TKO"」と引用符ごと入っている（作業1 2026-12-20）
    mt = re.sub(r'TK0(?![\d.])|TK0(?=\d+[\'’′])', 'TKO ', mt)   # 「1R TK02'42”」「3R TK0 1'36”」（O が数字の 0。作業5 2026-12-23）
    mt = re.sub(r"^(\d+)\s*R\s*(\d+)\s*['’′]\s*(\d{1,2})\s*[\"”″]\s*$", r'\1R\2分\3秒', mt)   # 「3R 1’22”」（決まり手の字が無い。R・時間だけ）
    mt = re.sub(r"^(\d+)\s*R\s*(\d+)\s*['’′]\s*(\d{1,2})\s*[\"”″]?\s*(T?KO)", r'\4 \1R\2分\3秒', mt)   # 「1R 1'33" TKO」「2R 0'47 TKO」
    mt = re.sub(r"(\d+)\s*R\s*(T?KO)\s*(\d+)['’](\d{2})[\"”]", r'\2 \1R\3分\4秒', mt)   # 「2R KO 1’43”」
    # 「3R 判定　本戦1-0 (…)　延長1-0(…)」（2024年7月28日の【ドロー】。延長の票を本戦のR で読み「判定4-0」になっていた）→「4R 判定1-0（…）」（ルールの R より後の R の判定は延長の判定。作業5 2026-12-31・受け箱 643）
    mt = re.sub(r'^(\d+)\s*R\s*判定\s*本戦\s*[01]\s*-\s*[01]\s*(?:[(（][^)）]*[)）])?\s*延長\s*(?:\d*\s*R)?\s*(?:判定)?\s*(\d)\s*-\s*(\d)(?!\d)',
                lambda m: f'{int(m[1]) + 1}R 判定{m[2]}-{m[3]}', mt)
    mt = re.sub(r'/', '、', mt)
    return mt


def parse(page, sb_id):
    from rise import norm_name, parse_method
    lines = lines_of(page)
    ev = {'sb_id': sb_id, 'date': '', 'name': '', 'venue': ''}
    for i, x in enumerate(lines):
        if x == '日時' and i + 1 < len(lines):
            m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', lines[i + 1])
            if m:
                ev['date'] = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
        if x == '会場' and i + 1 < len(lines) and not ev['venue']:
            ev['venue'] = re.sub(r'\s+', '', lines[i + 1])
        m = re.match(r'^大会名\s*(.+)$', x)
        if m and not ev['name']:
            ev['name'] = re.sub(r'\s+', ' ', m[1]).strip()
    if not ev['date']:
        m = re.match(r'(\d{4})(\d{2})(\d{2})', sb_id)
        ev['date'] = f'{m[1]}-{m[2]}-{m[3]}' if m else ''
    bouts = []
    i = 0
    while i < len(lines):
        m = re.match(r'^【([^】]*試合[^】]*)】\s*(.*)$', lines[i])
        if not m or i + 4 >= len(lines):
            i += 1
            continue
        label, title = m[1], m[2]
        j = i + 1
        if lines[j + 1] != 'VS' and lines[j + 2] == 'VS' and re.search(r'\d+分\d*R|FINAL', lines[j]):   # 見出しが2行（「王座決定戦」「FINAL3分3R(延長2R)」。2023年3月5日の泰良拓也 vs 大樹。120回目）
            title, j = title + ' ' + lines[j], j + 1
        if lines[j + 1] != 'VS':
            i += 1
            continue
        n1, n2 = norm_name(lines[j]), norm_name(lines[j + 2])
        k = j + 3
        while k < len(lines) and k < j + 6 and not lines[k].startswith('【'):
            k += 1
        r = re.match(r'^【(勝者[:：]\s*(.+?)|引き分け|ドロー|無効試合|ノーコンテスト)】\s*(.*)$', lines[k]) if k < len(lines) else None
        i = k
        if not r or 'xxx' in n1 + n2 or re.search(r'エキシ|不戦|中止', title + (r[3] or '')):
            continue
        winner = ''
        if r[2]:
            w = key(r[2])
            hit = [s for s, n in (('1', key(n1)), ('2', key(n2))) if n == w or (w and w in n)]
            winner = hit[0] if len(hit) == 1 else ''
        elif re.match(r'引き分け|ドロー', r[1]):
            winner = 'draw'
        else:
            winner = 'nc'
        if not winner:
            continue
        mt = norm_mt(r[3])
        method, rd, tm = parse_method(mt, title)
        if re.fullmatch(r'\d+R\d+分\d+秒', method):   # R・時間だけで決まり手の字が無い（「3R 1’22”」）
            method = ''
        if winner == 'draw' and not method:
            method = '引き分け'
        if winner == 'draw':
            rd, tm = draw_rt(r[3], title, rd, tm)
        mno = re.search(r'第\s*(\d+)\s*試合', label)
        bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': label, 'title': title,
                      'fighter1': n1, 'gym1': '', 'fighter2': n2, 'gym2': '', 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    if not bouts:   # 2022年11月より前の古い形のページ（97回目）
        oname, bouts = parse_old(page, sb_id)
        ev['name'] = ev['name'] or oname
    nums = [b['match_no'] for b in bouts]
    if not all(nums) or len(set(nums)) < len(nums):   # 昼の部・夜の部で番号が重なる
        for n, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - n)
    return ev, bouts


def title_name(page):
    """「大会名」の欄が無いページ（2026年10月・12月）の大会名を、ページの題名「KINGS NAGOYA20【ホーストカップHoostCup】2026年12月13日」から読む（118回目）"""
    m = re.search(r'<title>([^<]+?)【ホーストカップ', page)
    n = re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', H.unescape(m[1]))).strip() if m else ''
    return n if 'HOOST' in n.upper() else f'HOOST CUP {n}' if n else ''


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    links = list_links(get(BASE + 'index.html'))
    print('HOOST CUP 大会のページ', len(links))
    evs, bs = [], []
    for u in links:
        page = get(BASE + u)
        if not page:
            print('読み取り失敗', u)
            continue
        e, b = parse(page, u.replace('.html', ''))
        if not (e['date'] and b):
            print('読めなかった結果ページ（日付か試合が無い）', e.get('url') or locals().get('u') or locals().get('s'), e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if e['date'] and b:
            e['url'] = BASE + u
            e['name'] = e['name'] or title_name(page) or 'HOOST CUP'
            evs.append(e)
            bs.extend(b)
        time.sleep(0.7)
    bs = [b for b in bs if b['fighter1'] and b['fighter2']]   # 名前の読めなかった試合は入れない
    evs = [e for e in evs if any(b['sb_id'] == e['sb_id'] for b in bs)]
    evs.sort(key=lambda e: (e['date'], e['sb_id']))
    if common.shrank(os.path.join(FOLDER, 'events.tsv'), len(evs), least=5):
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
    print('HOOST CUP 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
