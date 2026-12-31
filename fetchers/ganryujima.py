"""巌流島 公式（ganryujima.jp）の大会結果を全部取り込む。

一覧 https://ganryujima.jp/?post_type=grjm_event_results の全大会の結果ページを読み、
data/ganryujima/events.tsv（sb_id, date, name, venue, url）と
data/ganryujima/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time）に書く
（シュートボクシングと同じ形。build.py が同じ方法で取り込む）。
勝者は公式ページで「winner」の印が付いた側だけ（推測しない）。gym 欄には公式の「競技／国」をそのまま入れる。
"""
import csv
import html as H
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'ganryujima')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
LIST = 'https://ganryujima.jp/?post_type=grjm_event_results'


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def txt(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def rule_len(title):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from shootboxing import rule_len as f
    return f(title)


def parse(h):
    t = txt(re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S))
    m = re.search(r'(\d{4})\s+(\d{1,2})\.(\d{1,2})\s*[（(][^）)]*[）)]\s*(.+?)\s+開催場所：\s*(.*?)\s+観衆', t)
    if not m:
        return None, []
    meta = {'date': f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}', 'name': m[4].strip(), 'venue': m[5].strip()}
    bouts = []
    for blk in h.split('class="event-result-outer"')[1:]:
        title = txt((re.search(r'<p class="result-title">(.*?)</p>', blk, re.S) or [None, ''])[1])
        cells = re.split(r'<div class="vs">', blk, maxsplit=1)
        if len(cells) != 2:
            continue
        side = []
        for c in cells:
            nm = txt((re.search(r'<h3>(.*?)</h3>', c, re.S) or [None, ''])[1])
            base = txt((re.search(r'class="base">(.*?)</(?:p|div)>', c, re.S) or [None, ''])[1])
            base = re.sub(r'\s*/\s*', '／', base)
            win = bool(re.search(r'class="table\s+winner"', c))
            side.append((nm, base, win))
        (n1, b1, w1), (n2, b2, w2) = side
        if not n1 or not n2:
            continue
        how = txt((re.search(r'<div class="how-win">(.*?)</div>', blk, re.S) or [None, ''])[1])
        how = re.sub(r'^[（(]\s*([^（）()]*)\s*[）)]$', r'\1', how)   # 「（1R1分16秒、一本勝ち）」のように全体が（ ）で囲まれた書き方（2015年6月27日の大会。78回目）
        win = '1' if w1 and not w2 else '2' if w2 and not w1 else ''
        if re.search(r'引き分け|ドロー|引分', how):
            win = 'draw'
        if re.search(r'無効|ノーコンテスト', how):
            win = 'nc'
        rnd = tm = ''
        mr = re.search(r'(\d+)R\s*(?:(\d+)分)?\s*(?:(\d+)秒)?', how)
        if mr and (mr[2] or mr[3]):
            rnd, tm = mr[1], f'{int(mr[2] or 0)}:{int(mr[3] or 0):02d}'
        elif mr:
            rnd = mr[1]
        main = re.split(r'\s*[※＊]', how)[0]
        main = re.sub(r'^\s*\d+R\s*(\d+分)?\s*(\d+秒)?\s*[、,]?\s*', '', main).strip(' 、')
        main = re.sub(r'^終了時\s*[、,]\s*', '', main)   # 「1R終了時、ドクターストップ」
        # 「延長R判定3-0」・ルールの「3分2R 延長3分1R」より後の R の「3R判定3-0」は延長の判定（2015年6月27日。作業5 2026-12-31）
        nr = re.search(r'(\d+)\s*分\s*(\d+)\s*R\s*延長', title or '')
        if re.match(r'延長\s*R?\s*判定', main):
            main = re.sub(r'^延長\s*R?\s*判定', '延長判定', main)
            rnd = rnd or (str(int(nr[2]) + 1) if nr else '')
        elif re.match(r'判定', main) and nr and rnd and int(rnd) > int(nr[2]):
            main = '延長' + main
        if rnd and not tm and re.match(r'判定', main):   # 本戦の最終ラウンドの判定は、ルール（「3分3R」「5分1R」）の1ラウンドの時間（2026-12-08・61回目）
            rl = rule_len(title)
            if rl and str(rl[1]) == rnd:
                tm = f'{rl[0] // 60}:{rl[0] % 60:02d}'
        no = re.search(r'第\s*(\d+)\s*試合', title)
        bouts.append([int(no[1]) if no else 0, title, n1, b1, n2, b2, win, main or how, rnd, tm])
    if any(b[0] == 0 for b in bouts):
        for i, b in enumerate(reversed(bouts), 1):
            b[0] = i
    bouts.sort(key=lambda b: b[0])
    return meta, bouts


def run():
    h = get(LIST)
    urls = list(dict.fromkeys(H.unescape(u) for u in re.findall(r'href="(https://ganryujima\.jp/\?grjm_event_results=[^"]+)"', h)))
    os.makedirs(OUT, exist_ok=True)
    ev, bo = [], []
    seen = set()
    for u in urls:
        p = get(u)
        meta, bl = parse(p)
        if not meta or not bl:
            continue
        key = (meta['date'], meta['name'])
        if key in seen:
            continue
        seen.add(key)
        sid = meta['date'].replace('-', '')   # 大会の番号は開催日（同じ日に2大会はない）
        ev.append([sid, meta['date'], meta['name'], meta['venue'], u])
        for b in bl:
            bo.append([sid, b[0], ''] + b[1:])
        time.sleep(1)
    from common import shrank
    if shrank(os.path.join(OUT, 'events.tsv'), len(ev), least=5):
        print('!!! 読めた大会が前より大きく少ないので書き込まない（公式サイトの作りが変わったかもしれない）', len(ev)); sys.exit(1)
    with open(os.path.join(OUT, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['sb_id', 'date', 'name', 'venue', 'url'])
        w.writerows(sorted(ev, key=lambda r: r[1]))
    with open(os.path.join(OUT, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time'])
        w.writerows(bo)
    print(f'巌流島公式：{len(ev)}大会・{len(bo)}試合')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            meta, bl = parse(open(f, encoding='utf-8', errors='replace').read())
            print(meta)
            for b in bl:
                print(b)
    else:
        run()
