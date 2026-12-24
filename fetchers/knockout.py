"""KNOCK OUT 公式（knockoutkb.com）の大会結果を全部取り込む（KNOCK OUT・KNOCK OUT-EX・KNOCK OUT REBELS SERIES・MX LIVE など。公式サイトにあるのは2021年から）。

一覧 https://knockoutkb.com/events?page=N の全大会のページ（/events/<名前>）の「試合一覧」を読み、
data/knockout/events.tsv（sb_id, date, name, venue, url）と
data/knockout/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は大会のページの名前（/events/ の後ろ）。

大会のページの形：<h2 class="event-detail__title">大会名</h2>、<time datetime="2026-11-15">、「開催場所」の <dd>。
試合は <article id="fight-NNN" class="fight-card"> ごとに、見出し（メインイベント(第11試合)）、ルール（KNOCK OUT-UNLIMITED -72.0kg契約／3分3R）、
選手名（font-extrabold）、勝敗の印（result-mark is-win / is-lose / is-draw）、決まり手（KO・TKO・判定・引き分け）と「1R 1:08」または採点「29-28｜30-28｜30-28」。
勝者は印だけで決める（推測しない）。判定の「3-0」などは採点の表から数える（左の選手の点が先）。所属はページに無いので空。
まだ終わっていない大会（印が無い試合）は入れない。

使い方: python3 fetchers/knockout.py
"""
import csv
import html as H
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://knockoutkb.com'
FOLDER = os.path.join(ROOT, 'data', 'knockout')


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


def event_links(page):
    out = []
    for u in re.findall(r'href="https://knockoutkb\.com/events/([^"#?/]+)"', page):
        if u not in out:
            out.append(u)
    return out


def judge(scores):
    """「29-28｜28-29｜30-28」→ (左の勝ちの数, 右の勝ちの数)"""
    a = b = 0
    for x, y in re.findall(r'(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)', scores or ''):
        if float(x) > float(y):
            a += 1
        elif float(y) > float(x):
            b += 1
    return a, b


def parse_event(page, slug):
    from rise import norm_name
    t = re.search(r'<h2 class="event-detail__title">(.*?)</h2>', page, re.S)
    name = txt(t[1]) if t else ''
    d = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"', page[page.find('event-detail__meta'):] if 'event-detail__meta' in page else page)
    v = re.search(r'<dt>開催場所</dt>\s*<dd>(.*?)</dd>', page, re.S)
    ev = {'sb_id': slug, 'date': d[1] if d else '', 'name': name, 'venue': txt(v[1]) if v else '', 'url': f'{BASE}/events/{slug}'}
    bouts = []
    arts = re.split(r'<article id="fight-\d+" class="fight-card', page)[1:]
    for i, a in enumerate(arts, 1):
        a = a.split('</article>')[0]
        h3 = re.search(r'<h3[^>]*>(.*?)</h3>', a, re.S)
        label = txt(h3[1]) if h3 else ''
        cp = a.split('<section class="center-panel', 1)[-1]
        rules = [txt(x) for x in re.findall(r'<p class="(?:font-medium|text-gray-600)">(.*?)</p>', cp.split('border-t"></div>')[0], re.S)]
        names = [norm_name(txt(x)) for x in re.findall(r'<div class="text-base md:text-2xl font-extrabold[^"]*">(.*?)</div>', cp, re.S)]
        marks = re.findall(r'result-mark result-mark--lg is-(\w+)', cp)
        if len(names) == 2 and not marks and re.search(r'<span class="font-medium">\s*(?:ノーコンテスト|無効試合)\s*</span>', cp):
            marks = ['nc', 'nc']   # 無効試合には○×△の印が無い（REBLS SERIES.15 の竜雅 vs 唯斗。120回目）
        if len(names) < 2 or len(marks) < 2:
            continue
        m = re.search(r'<div class="justify-self-center[^"]*">\s*<span class="font-medium">(.*?)</span>', cp, re.S)
        meth = txt(m[1]) if m else ''
        det = re.findall(r'<p class="text-gray-700">(.*?)</p>', cp.split('justify-self-end', 1)[-1], re.S)
        det = ' '.join(txt(x) for x in det)
        winner = ''
        if marks[0] == 'win' and marks[1] == 'lose':
            winner = '1'
        elif marks[0] == 'lose' and marks[1] == 'win':
            winner = '2'
        elif marks[0] == 'draw' and marks[1] == 'draw':
            winner = 'draw'
        elif re.search(r'無効|ノーコンテスト', meth):
            winner = 'nc'
        if not winner or re.search(r'不戦', meth):
            continue
        rd, tm = '', ''
        rm = re.search(r'(\d+)\s*R\s*(\d+):(\d{2})', det)
        if rm:
            rd, tm = rm[1], f'{int(rm[2])}:{rm[3]}'
        else:
            rm = re.search(r'(?:延長)?(\d+)\s*R', det)
            rd = rm[1] if rm and not re.search(r'\d+-\d+', det) else ''
            # 「2R 終了時」：ラウンドの終わり＝見出しのルール（「3分3R」）の1ラウンドの長さ。長さが1つだけ書かれているときだけ（作業5 2026-12-23）
            ln = {int(a) * 60 + int(b or 0) for a, b in re.findall(r'(\d+)\s*分\s*(?:(\d+)\s*秒)?\s*[×xX]?\s*\d+\s*R', ' '.join(rules))}
            if rd and re.search(r'\d+\s*R\s*終了', det) and len(ln) == 1:
                x = ln.pop()
                tm = f'{x // 60}:{x % 60:02d}'
        method = meth
        if meth.startswith('判定') or meth.startswith('延長判定'):
            if '延長' in det:   # 「30 - 29 | 29 - 29 | 29 - 29 延長判定 9 - 10 | …」「延長 9-10 | …」「（延長 10-9 | …）」：延長の採点だけを使う（作業B 14回目。前は本戦の採点と足して「判定3-1」になっていた）
                det = det[det.rindex('延長'):]
                meth = '延長判定'
            x, y = judge(det)
            tot = re.fullmatch(r'\s*([0-3])\s*-\s*([0-3])\s*', det)
            if tot:   # 採点でなく票の数だけ「2-1」（KNOCK OUT REBELS SERIES.2。作業B 14回目。前は1人の採点とみなして「判定1-0」になっていた）
                x, y = int(tot[1]), int(tot[2])
            if x + y:
                method = re.match(r'(延長)?判定', meth)[0] + f'{max(x, y)}-{min(x, y)}'
            # UNLIMITED ルール「1R3分・2R2分・3R1分」「1R目3分・2R目2分・3R目1分」：ラウンドごとに長さが違う。本戦の判定は最終ラウンドの終わり（作業5 2026-12-25）
            per = re.findall(r'(\d+)\s*R\s*目?\s*(\d+)\s*分', ' '.join(rules))
            if not rd and not tm and per and meth.startswith('判定') and not re.search(r'延長|負傷|テクニカル|途中', ' '.join(rules) + det + meth):
                last = max(per, key=lambda p: int(p[0]))
                rd, tm = last[0], f'{int(last[1])}:00'
        elif meth in ('引き分け', 'ドロー'):
            method = '引き分け'
            x, y = judge(det)
            # 採点（3人分）のある引き分けは最後まで戦った判定の引き分け：見出しのルール（延長の無い「3分3R」）から最終ラウンドと時間（作業5 2026-12-23）
            rr = re.findall(r'(\d+)\s*分\s*(?:(\d+)\s*秒)?\s*[×xX]?\s*(\d+)\s*R', ' '.join(rules))
            if not rd and len(re.findall(r'\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?', det)) == 3 and len(set(rr)) == 1 and not re.search(r'延長|EX|負傷|テクニカル|途中|ストップ', ' '.join(rules) + det + meth, re.I):
                rd, tm = rr[0][2], f'{int(rr[0][0])}:{int(rr[0][1] or 0):02d}'
        mno = re.search(r'第\s*(\d+)\s*試合', label)
        bouts.append({'sb_id': slug, 'match_no': mno[1] if mno else str(i), 'label': label, 'title': ' '.join(rules),
                      'fighter1': names[0], 'gym1': '', 'fighter2': names[1], 'gym2': '', 'winner': winner, 'method': method,
                      'round': rd, 'time': tm, 'video': ''})
    if len({b['match_no'] for b in bouts}) < len(bouts):
        for i, b in enumerate(bouts, 1):
            b['match_no'] = str(i)
    return ev, bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    slugs = []
    last, n = 1, 0
    while n < min(last, 60):   # 一覧の各ページには「最近の大会」の欄もあるので、新しいものが無いページがあっても最後のページまで見る
        n += 1
        page = get(f'{BASE}/events?page={n}')
        last = max([last] + [int(x) for x in re.findall(r'events\?page=(\d+)', page)])
        slugs.extend(x for x in event_links(page) if x not in slugs)
        time.sleep(1)
    print('KNOCK OUT 大会のページ', len(slugs))
    evs, bs = [], []
    for s in slugs:
        page = get(f'{BASE}/events/{s}')
        if not page:
            print('読み取り失敗', s)
            continue
        e, b = parse_event(page, s)
        if not (e['date'] and b):
            print('読めなかった結果ページ（日付か試合が無い）', e.get('url') or locals().get('u') or locals().get('s'), e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if e['date'] and b:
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
    print('KNOCK OUT 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
