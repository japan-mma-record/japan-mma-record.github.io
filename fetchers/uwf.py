"""UWF 系（第1次UWF・第2次UWF（新生UWF）・藤原組・UWFインター）の全大会の結果を取り込む。

出典：プロレス試合結果データベース（prowrestlingdata.com）の各大会の「試合結果」の記事。
WordPress の公開 API（/wp-json/wp/v2/）でカテゴリごとに記事を読み、本文の
「①○星名浩（6分22秒　腕ひしぎ逆十字固め）×安生洋二」のような行を試合にする。
勝者は記事の ○（勝ち）× （負け）の印だけで決める。「引き分け」と書かれた試合は引き分け。推測しない。
タッグマッチ（「＆」「、」で2人以上）は個人の戦績にならないので入れない。

data/pw_<団体>/events.tsv（sb_id, date, name, venue, url）と
data/pw_<団体>/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time）に書く。
"""
import csv
import html as H
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
API = 'https://prowrestlingdata.com/wp-json/wp/v2/'
CATS = {'第1次uwf': 'uwf_1st', 'uwf': 'uwf', '藤原組': 'pwfg', 'uwfインター': 'uwf_inter', 'リングス': 'rings', 'キングダム': 'kingdom_uwf'}   # カテゴリのスラッグ → このサイトの団体
# リングス・キングダム（1997〜1998年、UWFインターの後の団体）（99回目に足した）。リングスは、build.py は、このサイトにまだ無い日のリングスの大会だけ入れる（海外の記録サイトから入った大会と二重にしない）


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception as ex:
            print('  再試行', url[:100], ex)
            time.sleep(5)
    return ''


def getj(url):
    t = get(url)
    try:
        return json.loads(t)
    except Exception:
        return []


def cat_ids(slug):
    top = getj(API + 'categories?per_page=100&slug=' + urllib.parse.quote(slug))
    if not top:
        return []
    ids, todo = [], [top[0]['id']]
    while todo:
        c = todo.pop()
        ids.append(c)
        for ch in getj(API + f'categories?per_page=100&parent={c}'):
            todo.append(ch['id'])
    return ids


CIRC = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'


def clean_name(n):
    n = re.sub(r'＜[^＞]*＞|<[^>]*>|［[^］]*］|\[[^\]]*\]|（[^）]*）', '', n)
    n = re.sub(r'\s+', '', n).strip('　 ')
    # 藤原組・UWFインターの記事の「臼田勝美D0E3」（ダウン・エスケープの数）・「田中稔D0E5注5」（注の番号）は名前に入れない
    # リングスの記事は「リー・ハスデルD0E0Y1」「山本健一D2E0Y1R1」「ウィリー・ピータースD0E1注1警1」（ダウン・エスケープ・イエローカード・レッドカード・警告の数）（99回目）
    n = re.sub(r'(?<=[ぁ-んァ-ヶー一-龥々])(?:[DEYRS]\d+|注意?\d*|警告?\d*|減点\d*)+(?:[=＝]\d+点)?$', '', n)
    n = re.sub(r'(?<=Jr)(?:[DEYRS]\d+|注意?\d*|警告?\d*|減点\d*)+(?:[=＝]\d+点)?$', '', n)   # 「ウィルキンスJrD2E2」   # 「MS1」のような英字の名前は切らない。キングダムの記事は「安生洋二D0E0=5点」（ポイント）
    return n


def is_team(n):
    """「藤原喜明　木戸修」「ビターゼ・タリエル　グロム・ザザ　ビターゼ・アミラン」のように、名前が空白で2人以上並んでいるか。
    後ろのダウン・エスケープの数（「安生洋二 D0E3」）や（ ）の中は数えない。"""
    n = re.sub(r'（[^）]*）|\([^)]*\)|＜[^＞]*＞|<[^>]*>', ' ', n)
    toks = [t for t in re.split(r'[\s　]+', n.strip()) if t and not re.fullmatch(r'(?:[DEYRS]\d+|注意?\d*|警告?\d*|減点\d*)+(?:[=＝]\d+点)?', t)]
    return len([t for t in toks if len(re.findall(r'[ぁ-んァ-ヶ一-龥々]', t)) >= 2]) >= 2   # 「ウィルキンス Jr」の Jr は数えない


def parse(title, content):
    title = H.unescape(re.sub(r'<[^>]+>', '', title)).split('|')[0].strip()
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', title)
    if not dm:
        return None, []
    date = f'{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}'
    name = re.sub(r'\s*試合結果\s*$', '', title)
    name = name[:dm.start()].strip() if dm.start() > 0 else name
    venue = re.sub(r'\s*試合結果\s*$', '', title[dm.end():]).strip('　 ')
    content = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', content, flags=re.S)
    text = H.unescape(re.sub(r'<br\s*/?>|</p>|</div>|</li>', '\n', content))
    text = re.sub(r'<[^>]+>', '', text)
    bouts, cur_title = [], ''
    for line in text.split('\n'):
        line = line.strip()
        if line.startswith('▼'):
            cur_title = line.lstrip('▼').strip()
            continue
        m = re.match('([' + CIRC + r'])\s*(.*)$', line)
        if not m:
            continue
        no = CIRC.index(m.group(1)) + 1
        body = m.group(2)
        body = re.sub('[〇◯]', '○', body).replace('✕', '×').replace('●', '×')   # 〇（漢数字のゼロ）も勝ちの印
        bm = re.match(r'(○|×|△)?\s*(.+?)\s*（(.*?)）\s*(○|×|△)?\s*(.+)$', body)
        if not bm:
            continue
        m1, a, mid, m2, b = bm.groups()
        if re.search('[○×△]', a + b):
            continue   # 印が名前の途中にある行（読み違いになるので入れない）
        if re.search(r'[＆&、・]\s*\S', a + b) and ('＆' in a + b or '&' in a + b or '、' in a + b):
            continue   # タッグマッチ
        if is_team(a) or is_team(b):
            continue   # タッグマッチ・団体戦（「藤原喜明　木戸修」のように名前が空白で並ぶ）（99回目）
        a, b = clean_name(a), clean_name(b)
        if not a or not b:
            continue
        winner = '1' if m1 == '○' or m2 == '×' else '2' if m2 == '○' or m1 == '×' else ''
        if '引き分け' in mid or (m1 == '△'):
            winner = 'draw'
        if '無効' in mid or 'ノーコンテスト' in mid:
            winner = 'nc'
        rd, tm = '', ''
        tmm = re.search(r'(?:(\d+)[R回]\s*)?(\d+)分(\d+)秒', mid)
        if tmm:
            rd = tmm.group(1) or ''
            tm = f'{int(tmm.group(2))}:{int(tmm.group(3)):02d}'
        meth = re.sub(r'(\d+[R回]\s*)?\d+分\d+秒', '', mid).strip('　 、')
        bouts.append({'match_no': str(no), 'label': f'第{no}試合', 'title': cur_title, 'fighter1': a, 'gym1': '', 'fighter2': b, 'gym2': '',
                      'winner': winner, 'method': meth, 'round': rd, 'time': tm})
    return {'date': date, 'name': name, 'venue': venue}, bouts


def main():
    # 公開 API は 403 なので、カテゴリの一覧ページ（/category/<スラッグ>/page/N/）から記事を集め、記事のページ（AMP 版）を読む
    only = [a for a in sys.argv[1:] if a]   # 「python3 fetchers/uwf.py リングス」のようにカテゴリを選べる（大会番号 sb_id は取り込むたびに振り直すので、ほかの団体を取り直さないため）
    for slug, pkey in CATS.items():
        if only and slug not in only:
            continue
        evs, bs = [], []
        links = []
        for n in range(1, 60):
            url = 'https://prowrestlingdata.com/category/' + urllib.parse.quote(slug) + '/' + (f'page/{n}/' if n > 1 else '')
            page = get(url)
            if not page:
                break
            got = []
            for h in re.findall(r'href="(https://prowrestlingdata\.com/[^"]+/)"', page):
                d = urllib.parse.unquote(h)
                # 記事の住所が長いと日付の前で切れている（「…ワールドトーナメ-4/」）ので、カテゴリの下の記事なら日付が無くても読む（日付は題名から取る）
                incat = d.lower().startswith('https://prowrestlingdata.com/' + slug.lower() + '/')
                if '/category/' in d or '/page/' in d or '/amp/' in d or not (incat or re.search(r'\d{4}年\d{1,2}月\d{1,2}日', d)):
                    continue
                if h not in links and h not in got:
                    got.append(h)
            if not got:
                break
            links += got
            time.sleep(1)
        print(slug, '記事', len(links))
        n = 0
        for h in links:
            page = get(h + 'amp/') or get(h)
            if not page:
                continue
            t = re.search(r'<title>(.*?)</title>', page, re.S)
            body = page.split('<body', 1)[-1]
            e, b = parse(t.group(1) if t else '', body)
            if not e or not b:
                continue
            sid = f'{pkey}-{len(evs) + 1}'
            evs.append({'sb_id': sid, 'date': e['date'], 'name': e['name'], 'venue': e['venue'], 'url': h})
            for x in b:
                x['sb_id'] = sid
                bs.append(x)
            n += 1
            time.sleep(1)
        print(slug, '大会', n, '試合', len(bs), '勝者あり', sum(1 for x in bs if x['winner']))
        if not evs:
            continue
        out = os.path.join(ROOT, 'data', 'pw_' + pkey)
        os.makedirs(out, exist_ok=True)
        evs.sort(key=lambda e: (e['date'], e['sb_id']))
        with open(os.path.join(out, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            w.writerows(evs)
        with open(os.path.join(out, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time'], delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows(bs)


if __name__ == '__main__':
    main()
