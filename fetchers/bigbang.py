"""Bigbang 公式（bigbang-kick.com）の試合結果を全部取り込む（2010年の Bigbang1 から。Bigbang・Super Bigbang・いせはら・BLADE）。

試合結果の一覧 https://bigbang-kick.com/result/ にある各大会の結果ページを読み、
data/bigbang/events.tsv（sb_id, date, name, venue, url）と
data/bigbang/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は結果ページの名前（bigbang20-result など）。

結果ページの形（2010年から同じ）：
  Bigbang20 / 2015年2月15日 / ディファ有明
  第14試合 笹谷淳 vs J
  ウェルター級王座決定トーナメント準決勝 / 3分3R（延長1R）
  勝者 笹谷淳 / 2R 1:05 TKO / タオル投入        ← 「引き分け / 判定1−0」「勝敗なし」（エキシビション）
勝者は「勝者 名前」の名前が対戦の左右どちらかと同じときだけ入れる（推測しない）。所属はページに無いので空。不戦勝・アマチュア大会は入れない。

使い方: python3 fetchers/bigbang.py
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
BASE = 'https://bigbang-kick.com'
FOLDER = os.path.join(ROOT, 'data', 'bigbang')


def get(url):
    for i in range(3):
        try:
            # 住所に日本語がそのまま書かれた結果ページ（「super-bigbang-2022-2022年11月13日-横浜武道館」）は % の形に直さないと読めない（103回目）
            req = urllib.request.Request(urllib.parse.quote(url, safe=':/?&=%#'), headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def list_links(page):
    out = []
    for u in re.findall(r'href="(https://bigbang-kick\.com/[^"]*result[^"]*)"', page):
        u = urllib.parse.unquote(u).rstrip('/') + '/'
        slug = u.rstrip('/').split('/')[-1]
        if u == BASE + '/result/' or 'wp-json' in u or 'ama' in slug or slug in [x.rstrip('/').split('/')[-1] for x in out]:
            continue
        out.append(u)
    return out


def lines_of(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    i = t.find('class="entry')
    t = t[i:] if i >= 0 else t
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in t.split('\n') if x.strip()]


def key(n):
    return re.sub(r'[\s・"“”]', '', n or '')


def parse(page, sb_id):
    from rise import norm_name, parse_method
    lines = lines_of(page)
    ev = {'sb_id': sb_id, 'date': '', 'name': '', 'venue': ''}
    for x in lines[:5]:
        m = re.match(r'^(.+?)\s*/\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*(?:/\s*(.+))?$', x)
        if m:
            ev.update(name=m[1].strip(), date=f'{m[2]}-{int(m[3]):02d}-{int(m[4]):02d}', venue=(m[5] or '').strip())
            break
    bouts = []
    cur = None
    for x in lines:
        m = re.match(r'^(第\s*\d+\s*試合|オープニング\s*\d*|OP\s*\d*|プレリム\S*|メイン\S*|セミ\S*)\s*(.+?)\s+vs\s+(.+)$', x)
        if m:
            cur = {'label': m[1], 'f1': re.sub(r'^第\s*\d*\s*試合\s*', '', m[2].strip()), 'f2': m[3].strip(), 'title': ''}   # 「オープニング 第1試合 曽我好健 vs 大久保祐」の「第1試合」を名前に入れない（118回目）
            continue
        if cur is None:
            continue
        if x == 'vs':
            continue
        r = re.match(r'^(勝者\s*(.+?)|引[きけ]分け|ドロー|勝敗なし|無効試合|ノーコンテスト)\s*(?:\([^)]*\)\s*)?(?:/\s*(.*))?$', x)   # 「引き分け(増井王者初防衛) / 判定0-1」（120回目）
        if not r:
            if not cur['title'] and '/' in x and re.search(r'\d+分|kg|級|契約|エキシ', x):
                cur['title'] = x
            continue
        b, cur = cur, None
        rest = (r[3] or '').strip()
        if re.search(r'勝敗なし|エキシ|不戦|中止', x + b['title']):
            continue
        n1, n2 = norm_name(b['f1']), norm_name(b['f2'])
        winner = ''
        if r[2]:
            w = key(norm_name(re.sub(r'\s*\([^)]*\)\s*$|\s*[○〇◯]\s*$', '', r[2])))   # 「勝者 城戸康裕（防衛1）」
            winner = '1' if w == key(n1) else '2' if w == key(n2) else ''
        elif re.match(r'引[きけ]分け|ドロー', r[1]):
            winner = 'draw'
        elif re.match(r'無効|ノーコンテスト', r[1]):
            winner = 'nc'
        if not winner:
            continue
        parts = [p.strip() for p in rest.split('/')]
        mt = parts[0] if parts else ''
        mm = re.match(r'^(\d+)\s*R\s*(\d+)[:;：](\d{2})\s*(.+)$', mt)   # 「1R 2;34 TKO」と書き間違えたものも（作業1 2026-12-20）
        if mm:
            method, rd, tm = parse_method(mm[4], b['title'])
            rd, tm = mm[1], f'{int(mm[2])}:{mm[3]}'
            if method in ('KO', 'TKO') and len(parts) > 1 and parts[1] and not re.search(r'タオル|ストップ|ダウン', parts[1]):
                method += '（' + parts[1] + '）'
        else:
            method, rd, tm = parse_method(mt, b['title'])
        if winner == 'draw' and not method:
            method = '引き分け'
        mno = re.search(r'第\s*(\d+)\s*試合', b['label'])
        bouts.append({'sb_id': sb_id, 'match_no': mno[1] if mno else '', 'label': b['label'], 'title': b['title'],
                      'fighter1': n1, 'gym1': '', 'fighter2': n2, 'gym2': '', 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    nums = [b['match_no'] for b in bouts]
    if not all(nums) or len(set(nums)) < len(nums):
        for i, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - i)
    return ev, bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    links = list_links(get(BASE + '/result/'))
    print('Bigbang 結果ページ', len(links))
    evs, bs, seen = [], [], set()
    for u in links:
        slug = u.rstrip('/').split('/')[-1]
        page = get(u)
        if not page:
            print('読み取り失敗', u)
            continue
        e, b = parse(page, slug)
        if not e['date'] or not b:
            print('読めなかった結果ページ（日付か試合が無い）', u, e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if not e['date'] or not b or (e['date'], e['name']) in seen:
            continue
        seen.add((e['date'], e['name']))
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
    print('Bigbang 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
