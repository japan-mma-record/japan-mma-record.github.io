"""IBJJF の公式の大会ページ（https://ibjjf.com/events/<大会名-年>）から、これからの大会の日付（初日・最終日）と会場を読んでためる（作業D 2026-12-16 18回目）。
公式の結果の一覧（ibjjf_gs.py が読む）には年しか無いので、日付と会場はここから入れる。大会ページは大会が終わると消える（過去の422大会を試したら2024年の
1大会しか残っていなかった）ので、開かれる前に毎週読んでためておく。GitHub Actions（ibjjf_gs.yml、毎週火曜）で ibjjf_gs.py のあとに動く。

やること：
  1. 公式の大会の予定（https://ibjjf.com/events/championships）から、大会ページの住所（/events/<大会名-年>）を集める。
  2. まだ読んでいない大会と、大会が近い（60日以内）大会を開き、「August 29th - 30th, 2024」の形の日付と、「Location」の見出しの後の会場・市・国を読む。
     住所の年と日付の年が違うときは使わない。
  3. data/auto/ibjjf_gs/pages.tsv（slug, start, end, venue, checked）に書く。一度書いた大会は、ページが消えても残す。
build.py は、結果の一覧の大会の名前と年から住所を作り（slugs）、年だけの大会の日付と、会場が空の大会の会場に使う（手で書いた data/ibjjf_gs/dates.tsv が先）。
使い方: python3 fetchers/ibjjf_pages.py
"""
import csv
import datetime
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import ibjjf_gs as G  # noqa: E402

OUT = os.path.join(G.OUT, 'pages.tsv')
COLS = ['slug', 'start', 'end', 'venue', 'checked']
# 予定のページ。大会の一覧は JavaScript で読み込まれるので、ページの中に書かれた読み込み先（/api/….json など）も開く
CAL = ['https://ibjjf.com/events/championships', 'https://ibjjf.com/events/calendar', 'https://ibjjf.com/api/v1/events/upcomings.json']
MON = {m.lower(): i for i, m in enumerate('January February March April May June July August September October November December'.split(), 1)}
MAX_MIN = 45
COUNTRY = {'United States of America': 'USA', 'United States': 'USA', 'United Kingdom': 'UK'}


def slug(name):
    t = unicodedata.normalize('NFKD', name)
    t = re.sub('[̀-ͯ]', '', t).lower().replace('’', "'")
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def slugs(name, year):
    a = slug(f'{name} {year}')
    return list(dict.fromkeys([a, a.replace('-ibjjf', '', 1)]))


def lines(page):
    t = re.sub(r'(?is)<(script|style)\b.*?</\1>', '', page)
    t = re.sub(r'(?i)<br\s*/?>|</?(p|div|li|h\d|span|section|ul|td|tr|a|strong|b)\b[^>]*>', '\n', t)
    return [x for x in (G.norm(re.sub(r'<[^>]+>', ' ', x)) for x in t.split('\n')) if x]


def dates(s):
    """「August 29th - 30th, 2024」「May 31st - June 3rd, 2018」「October 25th, 2024」→ (初日, 最終日)。"""
    m = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?(?: ?[-–] ?(?:([A-Z][a-z]+) )?(\d{1,2})(?:st|nd|rd|th)?)?, (\d{4})', s.strip())
    if not m or m.group(1).lower() not in MON or (m.group(4) and m.group(4).lower() not in MON):
        return None
    y2 = int(m.group(6))
    m1, d1 = MON[m.group(1).lower()], int(m.group(2))
    m2, d2 = MON[(m.group(4) or m.group(1)).lower()], int(m.group(5) or d1)
    y1 = int(m.group(3)) if m.group(3) else y2 - (1 if m2 < m1 else 0)
    try:
        a, b = datetime.date(y1, m1, d1), datetime.date(y2, m2, d2)
    except ValueError:
        return None
    return (a.isoformat(), b.isoformat()) if 0 <= (b - a).days <= 14 else None


def parse(page):
    """(初日, 最終日, 会場) か None。"""
    ls = lines(page)
    d = next((x for x in map(dates, ls) if x), None)
    i = next((i for i, x in enumerate(ls) if x.lower() == 'location'), None)
    if not d:
        return None
    ven = ''
    if i is not None:
        loc = []
        for x in ls[i + 1:i + 9]:
            if re.match(r'(?i)(relevant dates|registration|information|event|schedule|map|see |view |open |get |contact)', x):
                break
            loc.append(x.strip(' ,-'))
        # 会場の名前 / 住所 / 市 / 州 - 郵便番号 / 国 の順
        loc = [x for x in loc if x]
        if len(loc) >= 3 and not re.search(r'\d', loc[-1]):
            name, country = loc[0], COUNTRY.get(loc[-1], loc[-1])
            city = next((x for x in loc[2:-1] if not re.search(r'\d', x)), '')
            ven = f'{name}（{", ".join(x for x in (city, country) if x)}）'
    return d[0], d[1], ven


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)', 'Accept-Language': 'en',
                                               'Accept': 'application/json' if url.endswith('.json') else 'text/html,*/*'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'replace'), 200
    except urllib.error.HTTPError as e:
        return '', e.code
    finally:
        time.sleep(1.5)


def upcoming(page):
    """予定のページ（または読み込み先の JSON）のリンクから、大会ページの住所の最後（大会名-年）。"""
    return list(dict.fromkeys(re.findall(r'/events/([a-z0-9-]+-20\d\d)(?=[/?#"\'\s<]|$)', page.replace('\\/', '/'))))


def by_slug(path=OUT):
    return {r['slug']: r for r in G.read_tsv(path) if r.get('start')}


def find(name, year, pages):
    """結果の一覧の大会の名前と年に合う、ためてある大会ページ。"""
    return next((pages[s] for s in slugs(name, year) if s in pages), None)


def main():
    old = {r['slug']: r for r in G.read_tsv(OUT)}
    today, t0, n, bad = datetime.date.today(), time.time(), 0, 0
    cal = []
    for u in CAL:
        page, code = get(u)
        got = upcoming(page)
        cal += [x for x in got if x not in cal]
        print(u, code, len(page), len(got))
        if not got and page:   # 予定の読み込み先が変わったときに直せるように、それらしい住所を出す
            print('  ??', sorted(set(re.findall(r'["\'](/?[^"\'\s<>]*(?:api|json|upcoming|calendar|championship)[^"\'\s<>]*)["\']', page)))[:40], page[:300] if u.endswith('json') else '')
    print(len(cal), 'upcoming events')
    for s in cal:
        o = old.get(s)
        if o and o['start'] and (datetime.date.fromisoformat(o['start']) - today).days > 60:
            continue
        if time.time() - t0 > MAX_MIN * 60:
            print('time up')
            break
        url = f'https://ibjjf.com/events/{s}'
        page, code = get(url)
        if code in (403, 429):
            print('refused', code, url)   # 断られたら、無理に続けない
            break
        got = parse(page) if page else None
        if not (got and s[-4:] in (got[0][:4], got[1][:4])):
            if page and bad < 5:   # 書き方が変わったときに直せるように、はじめの5つだけ出す
                bad += 1
                print('??', url, lines(page)[:40])
            continue
        old[s] = {'slug': s, 'start': got[0], 'end': got[1], 'venue': got[2], 'checked': today.isoformat()}
        n += 1
        print(s, got)
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(old.values(), key=lambda r: (r['start'], r['slug'])))
    print('read', n, '/', len(old))


if __name__ == '__main__':
    main()
