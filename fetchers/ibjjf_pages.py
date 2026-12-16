"""IBJJF の公式の大会ページ（https://ibjjf.com/events/<大会名-年>）から、これからの大会の日付（初日・最終日）と会場を読んでためる（作業D 2026-12-16 18回目）。
公式の結果の一覧（ibjjf_gs.py が読む）には年しか無いので、日付と会場はここから入れる。大会ページは大会が終わると消える（過去の422大会を試したら2024年の
1大会しか残っていなかった）ので、開かれる前に毎週読んでためておく。GitHub Actions（ibjjf_gs.yml、毎週火曜）で ibjjf_gs.py のあとに動く。

やること：
  1. 予定のページ（/events/championships）の一覧は JavaScript でしか読めないので、この5年に日本の選手の入賞があった大会と
     日本の大会の名前に、今年と来年を付けて住所を作る。結果がもう出ている大会はとばす。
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
MON = {m.lower(): i for i, m in enumerate('January February March April May June July August September October November December'.split(), 1)}
MAX_MIN = 45
COUNTRIES = set('''United States of America|United States|United Kingdom|Brazil|Portugal|Spain|France|Germany|Italy|Switzerland|Austria|Netherlands|Belgium|Sweden|Norway|Denmark|
Finland|Poland|Ireland|Greece|Hungary|Czech Republic|Canada|Mexico|Chile|Argentina|Colombia|Peru|Australia|New Zealand|Japan|South Korea|Korea, Republic of|Korea|Philippines|
Malaysia|Singapore|Thailand|Indonesia|Vietnam|Taiwan|China|Hong Kong|India|United Arab Emirates|South Africa|Israel|Turkey|Guam'''.replace('\n', '').split('|'))
COUNTRY = {'United States of America': 'USA', 'United States': 'USA', 'United Kingdom': 'UK'}


def slug(name):
    t = unicodedata.normalize('NFKD', name)
    t = re.sub('[̀-ͯ]', '', t).lower().replace('’', "'")
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def slugs(name, year):
    a = slug(f'{name} {year}')
    # 公式の名前は「IBJJF Jiu-Jitsu」と「Jiu-Jitsu IBJJF」の両方の順番がある
    b = a.replace('ibjjf-jiu-jitsu', 'jiu-jitsu-ibjjf') if 'ibjjf-jiu-jitsu' in a else a.replace('jiu-jitsu-no-gi-ibjjf', 'ibjjf-jiu-jitsu-no-gi').replace('jiu-jitsu-ibjjf', 'ibjjf-jiu-jitsu')
    return list(dict.fromkeys([a, b, a.replace('-ibjjf', '', 1)]))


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
        # 会場の名前 / 住所 / 市 / 州 - 郵便番号 / 国 の順。国の名前のある行までを読む
        loc = [x.strip(' ,-') for x in ls[i + 1:i + 14]]
        k = next((j for j, x in enumerate(loc) if x in COUNTRIES), None)
        if k and k >= 2:
            city = next((x for x in loc[2:k] if not re.search(r'\d', x)), '')
            ven = f'{loc[0]}（{", ".join(x for x in (city, COUNTRY.get(loc[k], loc[k])) if x)}）'
    return d[0], d[1], ven


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)', 'Accept-Language': 'en',
                                               'Accept': 'text/html,*/*'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'replace'), 200
    except urllib.error.HTTPError as e:
        return '', e.code
    finally:
        time.sleep(1.5)


def targets(lst, japan, year):
    """これからの大会かもしれない (大会名, 年)。lst は結果の一覧の (番号, 名前, 年)、japan は日本の選手の入賞があった大会の番号。"""
    done = {(n, y) for _, n, y in lst}
    names = list(dict.fromkeys(n for e, n, y in lst if int(y) >= year - 5 and (e in japan or re.search(r'\b(Asian?|Japan|Japanese|Tokyo|Nagoya|Osaka)\b', n))))
    return [(n, str(y)) for n in names for y in (year, year + 1) if (n, str(y)) not in done]


def by_slug(path=OUT):
    return {r['slug']: r for r in G.read_tsv(path) if r.get('start')}


def find(name, year, pages):
    """結果の一覧の大会の名前と年に合う、ためてある大会ページ。"""
    return next((pages[s] for s in slugs(name, year) if s in pages), None)


def main():
    old = {r['slug']: r for r in G.read_tsv(OUT)}
    today, t0, n, bad = datetime.date.today(), time.time(), 0, 0
    japan = {m.group(1) for p in (os.path.join(G.DATA, 'podium.tsv'), os.path.join(G.OUT, 'podium.tsv')) for r in G.read_tsv(p)
             for m in [re.search(r'ibjjf\.com/events/(\d+)/results', r.get('source_url') or '')] if m}
    page, code = get(G.LIST)
    tg = targets(list(re_events(page)), japan, today.year)
    print(len(tg), 'names to look for')
    for name, year in tg:
        ss = slugs(name, year)
        o = next((old[s] for s in ss if s in old), None)
        if o and o['venue'] and (datetime.date.fromisoformat(o['start']) - today).days > 60 or o and o['end'] < today.isoformat():
            continue
        if time.time() - t0 > MAX_MIN * 60:
            print('time up')
            break
        for s in ss:
            url = f'https://ibjjf.com/events/{s}'
            page, code = get(url)
            if page or code in (403, 429):
                break
        if code in (403, 429):
            print('refused', code, url)   # 断られたら、無理に続けない
            break
        if not page:
            continue
        got = parse(page)
        if not (got and year in (got[0][:4], got[1][:4])):
            if bad < 5:   # 書き方が変わったときに直せるように、はじめの5つだけ出す
                bad += 1
                print('??', url, lines(page)[:40])
            continue
        old[s] = {'slug': s, 'start': got[0], 'end': got[1], 'venue': got[2], 'checked': today.isoformat()}
        n += 1
        print(s, got)
        if not got[2] and bad < 5:
            bad += 1
            ls = lines(page)
            i = next((i for i, x in enumerate(ls) if 'location' in x.lower()), 0)
            print('  ?? venue', ls[i:i + 16])
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(old.values(), key=lambda r: (r['start'], r['slug'])))
    print('read', n, '/', len(old))


def re_events(page):
    """結果の一覧の全部の大会の (番号, 名前, 年)。"""
    for a in re.findall(r'<a[^>]*class="event-year-result"[^>]*>', page):
        n, y, u = re.search(r'data-n="([^"]*)"', a), re.search(r'data-y="(\d{4})"', a), re.search(r'/events/(\d+)/results"', a)
        if n and y and u:
            yield u.group(1), G.norm(n.group(1)), y.group(1)


if __name__ == '__main__':
    main()
