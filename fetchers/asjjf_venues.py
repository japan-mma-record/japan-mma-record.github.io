"""ASJJF・SJJJF の大会の会場を、大会の案内ページ（asjjf.org/main/eventInfo/<番号>）の「Venue」の欄から読む（作業8 2026-12-27）。

ASJJF の新しい大会（BJJ MATCH LOG の一覧 data/matchlog/tournaments.tsv から毎週入る m… の大会）は会場が空のまま入っていた
（2026-12-20 の九州国際オープン・徳島オープンの4大会など）。案内ページの「Venue」の欄の1行目（<strong> の中）が会場名。
古い大会（2024年ごろより前）は欄が空のことが多い。

  python3 fetchers/asjjf_venues.py          … まだ読んでいない大会番号（会場が空で30日以上前に読んだものも）を読み、data/matchlog/asjjf_venues.tsv に書く
  ASJJF_VENUE_BUDGET_MIN（ふだん15分）で切り上げる。matchlog.yml が日付の補いのあとに動かす。

build.py は、出典に asjjf.org/main/eventResults/<番号>（または eventInfo）がある大会で会場が空のものに、この表の会場を入れる。
会場名が「基山町総合体育館　Kiyama Taikukan」のように日本語のあとに全角の空白と英字が続くときは日本語の部分だけ使う。
"""
import csv
import datetime
import html as H
import http.cookiejar
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HERE, 'data', 'matchlog')
OUT = os.path.join(D, 'asjjf_venues.tsv')
COLS = ['asjjf_id', 'venue', 'address', 'source', 'checked']
TODAY = datetime.date.today()


def parse(t):
    """案内ページの HTML から（会場名, 住所）。欄が空なら ('', '')。"""
    m = re.search(r'(?is)<h3>\s*Venue\s*</h3>(.*?)</section>', t or '')
    if not m:
        return '', ''
    b = m.group(1)
    s = re.search(r'(?is)<strong>(.*?)</strong>', b)
    name = H.unescape(re.sub(r'<[^>]+>', '', s.group(1))).strip() if s else ''
    if re.search(r'(?i)postal|homepage', name):
        name = ''
    a = re.search(r'(?is)<address>(.*?)(?:<strong>|</address>)', b)
    addr = ''
    if a:
        lines = [H.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.split(r'(?i)<br\s*/?>', a.group(1))]
        addr = ' '.join(x for x in lines if x and x != 'Japan')
    return name, addr


def show(name):
    """サイトに出す会場名（日本語のあとの全角の空白と英字の読みは外す）。"""
    n = re.sub(r'\s+', ' ', (name or '').replace('\u3000', '\u3000')).strip()
    m = re.match(r'^(.*[ぁ-んァ-ヶー一-龥々].*?)[\u3000 ]+[A-Za-z][A-Za-z .\'’\-()]*$', n)
    return (m.group(1) if m else n).strip()


# 「Mozilla/5.0」だけの名乗りだと Actions から 403 だった（2026-12-27 の1回目）。fetchers/asjjf_bracket.py と同じ名乗りとクッキーで読む。
# 403・429 は読み直さず、5回続いたらその回はやめる
OP = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
UA = 'Mozilla/5.0 (compatible; JapanMMARecordBot/1.0; +https://japan-mma-record.github.io/)'


def get(url):
    for i in range(2):
        try:
            with OP.open(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            print('読めなかった', url, e)
            if getattr(e, 'code', 0) in (403, 429):
                return None
            time.sleep(3)
    return None


def main():
    budget = float(os.environ.get('ASJJF_VENUE_BUDGET_MIN', '15')) * 60
    t0 = time.time()
    old = {}
    if os.path.exists(OUT):
        old = {r['asjjf_id']: r for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t')}
    ids = []
    for r in csv.DictReader(open(os.path.join(D, 'tournaments.tsv'), encoding='utf-8'), delimiter='\t'):
        m = re.search(r'asjjf\.org/main/event(?:Results|Info)/(\d+)', r.get('official_url') or '')
        if m and m.group(1) not in ids:
            ids.append(m.group(1))
    ids.sort(key=int, reverse=True)   # 新しい大会から
    n = nfail = 0
    for i in ids:
        o = old.get(i)
        if o and (o.get('venue') or (o.get('checked') and (TODAY - datetime.date.fromisoformat(o['checked'])).days < 30)):
            continue
        if time.time() - t0 > budget:
            print('時間切れ：続きは次の回')
            break
        u = f'https://www.asjjf.org/main/eventInfo/{i}'
        t = get(u)
        time.sleep(1)
        if t is None:
            nfail += 1
            if nfail >= 5:   # 続けて読めないときはその回はやめる（断られたサイトに何度も行かない）
                print('5回続けて読めなかったのでやめる')
                break
            continue
        nfail = 0
        name, addr = parse(t)
        old[i] = {'asjjf_id': i, 'venue': show(name), 'address': addr, 'source': u, 'checked': TODAY.isoformat()}
        n += 1
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for k in sorted(old, key=int):
            w.writerow({c: old[k].get(c, '') for c in COLS})
    print(f'ASJJF の案内ページを読んだ大会: {n}・会場が分かった大会（全部で）: {sum(1 for v in old.values() if v.get("venue"))}')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'parse':
        print(parse(open(sys.argv[2], encoding='utf-8').read()))
    else:
        main()
