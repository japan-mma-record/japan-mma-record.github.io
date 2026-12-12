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
        mt = r[3]
        mt = re.sub(r"(\d+)\s*R\s*(T?KO)\s*(\d+)['’](\d{2})[\"”]", r'\2 \1R\3分\4秒', mt)   # 「2R KO 1’43”」
        mt = re.sub(r'/', '、', mt)
        method, rd, tm = parse_method(mt, title)
        if winner == 'draw' and not method:
            method = '引き分け'
        mno = re.search(r'第\s*(\d+)\s*試合', label)
        bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': label, 'title': title,
                      'fighter1': n1, 'gym1': '', 'fighter2': n2, 'gym2': '', 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    nums = [b['match_no'] for b in bouts]
    if not all(nums) or len(set(nums)) < len(nums):   # 昼の部・夜の部で番号が重なる
        for n, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - n)
    return ev, bouts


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
            e['name'] = e['name'] or 'HOOST CUP'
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
