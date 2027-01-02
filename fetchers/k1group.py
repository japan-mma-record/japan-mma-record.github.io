"""K-1 JAPAN GROUP 公式（img.k-1.co.jp）の試合結果を全部取り込む（K-1 WGP・Krush・Krush-EX）。

一覧 https://img.k-1.co.jp/<ブランド>/result?page=N の全大会の結果ページを読み、ブランドごとに
data/<ブランドのフォルダ>/events.tsv（sb_id, date, name, venue, url）と
data/<ブランドのフォルダ>/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（シュートボクシング・巌流島と同じ形。build.py が同じ方法で取り込む）。

勝者は公式ページの印（fighter__figure の --lose の反対側。--draw は引き分け）だけで決める（推測しない）。
決まり手・ラウンド・時間は公式の表示（「KO 2R 0分54秒」「判定 3-0」）から。所属は一覧に無いので空。
video 列は公式の「movie」ボタンの YouTube（K-1 公式チャンネル）。

使い方: python3 fetchers/k1group.py [k-1wgp|krush|krush-ex ...]
"""
import csv
import html as H
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BRANDS = {'k-1wgp': 'k1wgp', 'krush': 'krush', 'krush-ex': 'krush_ex'}   # ブランド → data/ のフォルダ
BASE = 'https://img.k-1.co.jp'


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s or '')
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def dd(page, label):
    m = re.search(r'<dt[^>]*>\s*' + label + r'\s*</dt>\s*<dd[^>]*>(.*?)</dd>', page, re.S)
    return txt(m.group(1)) if m else ''


def judge_scores(detail, winner, hi, lo):
    """公式の「判定」の行の次の採点（例「30:27/30:27/30:28」。選手1:選手2 の向き）を、勝者の側からの「（30-27・30-27・30-28）」にする。
    採点が3つ（か5つ）で、勝者がいて、勝者の上の数・下の数が票（hi-lo）と合うときだけ。合わなければ空（票だけ）。
    （作業3 の受け箱 873。向きの逆なページが 10 ほどあるので、合うときだけ。作業5 2027-01-02）"""
    if winner not in ('1', '2'):
        return ''
    sc = re.findall(r'(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)', detail or '')
    if len(sc) not in (3, 5):
        return ''
    pairs = [(x, y) if winner == '1' else (y, x) for x, y in sc]
    up = sum(1 for x, y in pairs if float(x) > float(y))
    down = sum(1 for x, y in pairs if float(x) < float(y))
    if (up, down) != (hi, lo):
        return ''
    return '（' + '・'.join(f'{x}-{y}' for x, y in pairs) + '）'


def parse_event(page, eid, url):
    t = re.search(r'<title>([^<|]+)', page)
    name = H.unescape(t.group(1)).strip() if t else ''
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', dd(page, '日程'))
    date = f'{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}' if dm else ''
    venue = dd(page, '会場')
    bouts = []
    parts = re.split(r'<h4 class="c-match-card-headline">', page)[1:]
    for i, p in enumerate(parts, 1):
        head = txt(p.split('</h4>')[0])
        card = p.split('</h4>', 1)[1] if '</h4>' in p else ''
        fs = re.findall(r'<div class="fighter__figure\s*([^"]*)".*?<p class="fighter__name">(.*?)</p>', card, re.S)
        if len(fs) < 2:
            continue
        (c1, n1), (c2, n2) = fs[0], fs[1]
        n1, n2 = txt(n1), txt(n2)
        # 名前のリンク先の公式の選手番号（https://img.k-1.co.jp/<ブランド>/fighter/<番号>。www.k-1.co.jp/fighter/<番号> と同じ番号）。
        # 結果ページと選手ページで書き方の違う名前（「デ・トフォル」と「デ・トッフォル」など）を同じ人と確かめるのに使う（作業3 2026-12-25）
        fid = [m.group(1) if m else '' for m in (re.search(r'<a href="[^"]*/fighter/(\d+)"[^>]*>\s*<div class="fighter__figure', a, re.S) for a in re.split(r'</a>', card)[:2])]
        info = re.search(r'<p class="info__text">(.*?)</p>', card, re.S)
        meth_main, detail = '', ''
        if info:
            inner = info.group(1)
            dm2 = re.search(r'<span[^>]*class="info__detail"[^>]*>(.*?)</span>', inner, re.S)
            detail = txt(dm2.group(1)) if dm2 else ''
            meth_main = txt(re.sub(r'<span.*', '', inner, flags=re.S))
        # 公式の票は「判定3‐0」と U+2010 などの別のダッシュのことがある（Krush 2012〜2013。作業3 の受け箱 723）。数字の間なら - に
        detail = re.sub(r'(?<=\d)\s*[\u2010\u2011\u2012\u2013\u2212\uff0d]\s*(?=\d)', '-', detail)
        meth_main = re.sub(r'(?<=\d)\s*[\u2010\u2011\u2012\u2013\u2212\uff0d]\s*(?=\d)', '-', meth_main)
        l1, l2 = '--lose' in c1, '--lose' in c2
        winner = ''
        if l1 and not l2:
            winner = '2'
        elif l2 and not l1:
            winner = '1'
        elif '--draw' in c1 and '--draw' in c2 or '引き分け' in meth_main or 'ドロー' in meth_main:
            winner = 'draw'
        elif '無効' in meth_main or 'ノーコンテスト' in meth_main:
            winner = 'nc'
        rd, tm = '', ''
        m = re.search(r'(\d+)R\s*(\d+)分(\d+)秒', detail)
        if m:
            rd, tm = m.group(1), f'{int(m.group(2))}:{int(m.group(3)):02d}'
        method = meth_main
        if meth_main.startswith('判定') or meth_main.replace(' ', '') == '延長判定':
            head_m = '延長判定' if meth_main.startswith('延長') else '判定'
            sm = re.search(r'(\d-\d)', detail) or re.search(r'(\d-\d)', meth_main)
            if sm:
                a, b = sm.group(1).split('-')
                js = judge_scores(detail, winner, int(max(a, b)), int(min(a, b)))
                if head_m == '判定' or js:
                    method = head_m + (f'{max(a, b)}-{min(a, b)}') + js
                else:
                    method = (meth_main + '（' + detail + '）').strip()   # 延長判定で採点が合わないときは今までどおり公式の字のまま
        elif detail and not m:
            method = (meth_main + '（' + detail + '）').strip()
        if not winner and not method:
            continue   # 結果がまだ出ていない試合
        hp = head.split('/')
        label = hp[0].strip()
        title = '/'.join(hp[1:]).strip()
        mno = re.search(r'第(\d+)試合', label)
        vid = re.search(r'href="(https://(?:youtu\.be|www\.youtube\.com)/[^"]+)"[^>]*>\s*movie', card)
        bouts.append({'sb_id': eid, 'match_no': str(i), 'label': label, 'title': title, 'fighter1': n1, 'gym1': '', 'fighter2': n2, 'gym2': '',
                      'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': vid.group(1) if vid else '',
                      'k1_id1': fid[0] if len(fid) > 0 else '', 'k1_id2': fid[1] if len(fid) > 1 else ''})
    return {'sb_id': eid, 'date': date, 'name': name, 'venue': venue, 'url': url}, bouts


def run(brand):
    folder = os.path.join(ROOT, 'data', BRANDS[brand])
    os.makedirs(folder, exist_ok=True)
    ids = []
    seen = set()
    for n in range(1, 60):
        page = get(f'{BASE}/{brand}/result' + (f'?page={n}' if n > 1 else ''))
        got = [x for x in dict.fromkeys(re.findall(rf'{re.escape(BASE)}/{re.escape(brand)}/result/(\d+)"', page)) if x not in seen]   # 同じページに同じ大会が2回出ても1回だけ
        if not got:
            break
        for x in got:
            seen.add(x)
            ids.append(x)
        time.sleep(1)
    print(brand, '大会', len(ids))
    evs, bs = [], []
    for eid in ids:
        url = f'{BASE}/{brand}/result/{eid}'
        page = get(url)
        if not page:
            continue
        e, b = parse_event(page, eid, url)
        if not e['date'] or not b:
            print('読めなかった結果ページ（日付か試合が無い）', url, e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if not e['date']:
            continue
        evs.append(e)
        bs.extend(b)
        time.sleep(1)
    evs.sort(key=lambda e: e['date'])
    with open(os.path.join(folder, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(evs)
    with open(os.path.join(folder, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows([{k: v for k, v in b.items() if not k.startswith('k1_id')} for b in bs])
    # 公式の選手番号と、結果ページでの名前（data/<フォルダ>/fighter_ids.tsv：k1_id, name, sb_id, match_no）
    with open(os.path.join(folder, 'fighter_ids.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['k1_id', 'name', 'sb_id', 'match_no'])
        for b in bs:
            for k in ('1', '2'):
                if b.get('k1_id' + k):
                    w.writerow([b['k1_id' + k], b['fighter' + k], b['sb_id'], b['match_no']])
    print(brand, '大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    for b in (sys.argv[1:] or list(BRANDS)):
        run(b)
