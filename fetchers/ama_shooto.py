"""アマチュア修斗の試合結果（日本修斗協会 j-shooto.com の「アマチュア・試合結果」の記事）を自動で取り込む（作業E 9回目）。

一覧 https://j-shooto.com/category/amateur/amateur-result/ と /category/amateur/ の1ページ目（新しい約50本ずつ）の、題名に「結果」のある記事のうち、まだ読んでいないものだけを読む。
すでに手で入れた大会（data/core/events.tsv の出典に記事の住所があるもの、同じ日で組み合わせが半分以上同じもの）は入れない。
書く場所：data/ama_shooto/events.tsv・bouts.tsv（K-1・RISE と同じ形。build.py が「ama_shooto」の行で読む。大会の番号は ash＋記事の番号）、
data/ama_shooto/seen.tsv（読んだ記事と試合の数。同じ記事を読み直さない。0 は入賞者だけの速報・プロ昇格者のお知らせなど）。

記事の形（主催者によって少しずつ違う）：
  ［大会名］… ［日　程］2026年9月27日（日） ［会　場］…
  【第1試合】ビギナー修斗 フライ級  /  第一試合　ビギナー修斗　フライ級  /  ［第1試合　ビギナー修斗フライ級2分2R］
  ○名前（所属）
  判定 3-0  /  S 1R 1:09  /  TS（2R1‘33“）  /  TKO 2R 0‘26“※スタンドパンチ
  ×名前（所属）
  ※リアネイキッドチョーク
勝者は印（○＝勝ち、×＝負け、△△＝引き分け。負けた方の印を書かない記事もある）だけで決める。不戦・中止は入れない。

使い方: python3 fetchers/ama_shooto.py [保存した記事のファイル…]   （ファイルを渡すと、読めた試合を表示するだけで書き込まない）
"""
import csv
import datetime
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'ama_shooto')
LIST = 'https://j-shooto.com/category/amateur/amateur-result/'
LIST2 = 'https://j-shooto.com/category/amateur/'   # 結果の記事が「開催情報」の分類に入っていることがある（廣島フリーファイト9）
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
KAN = {c: i for i, c in enumerate('〇一二三四五六七八九')}
HEAD = re.compile(r'^[［\[【]?\s*第\s*([0-9]+|[一二三四五六七八九十]+)\s*試合\s*[】\]］]?\s*[:：]?\s*(.*?)[］\]】]?$')
MARK = {'○': 'w', '〇': 'w', '◯': 'w', '⚪': 'w', '×': 'l', '✕': 'l', '✖': 'l', '●': 'l', '△': 'd', '▲': 'd'}
METH = re.compile(r'^(?:※?\s*(?:延長|再延長)?\s*(?:判定|ドロー|引き?分け)|(?:S|TS|TKO|KO|DQ)(?=[\s(（\d※]|$)|\dR\s*(?:S|TS|TKO|KO)\b|[PＰ]\s*\d+\s*-\s*\d+|Draw|レフ[ェリ]\S*判定|一本|反則|失格|※.{0,12}反則勝ち|不戦|中止|計量失格|無効|ノーコンテスト|NC\b)')


def get(url):
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e
            time.sleep(10)
    print('読めなかった', url, err)
    return ''


def clean(x):
    x = unicodedata.normalize('NFKC', x.replace('⚪︎', '○').replace('⚪️', '○').replace('　', ' ').replace('〇', '○').replace('◯', '○'))
    x = re.sub('[︀-️​-‏⁠﻿]', '', x)
    return re.sub(r'\s+', ' ', x).strip()


def lines_of(page):
    i = page.find('<h1')
    k = page.find('twitter-share-button')
    b = page[i if i > 0 else 0:k if k > 0 else None]
    b = re.sub(r'(?s)<(script|style).*?</\1>', '', b)
    b = re.sub(r'<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>|</td>', '\n', b)
    b = H.unescape(re.sub(r'<[^>]+>', '', b))
    return [y for x in b.split('\n') if clean(x) for y in re.split(r'\s(?=第\d+試合$)', clean(x))]   # 「試合開始 11:00　第1試合」のように、前の行の終わりに続けて書いた見出しは分ける


def num(s):
    if s.isdigit():
        return int(s)
    a, t, b = s.partition('十')
    return (KAN.get(a, 1) if a else 1) * 10 + KAN.get(b, 0) if t else KAN.get(s, 0)


def fighter(x):
    """「○通事安朋(THE BLACK BELT JAPAN NAHA)」→ (印, 名前, 所属)"""
    mk = MARK.get(x[:1], '')
    if mk:
        x = x[1:].strip()
    m = re.match(r'^(.*?)\s*\((.*)\)\s*$', x)
    n, g = (m[1], m[2].strip()) if m else (x.split('(')[0], '')   # かっこが次の行へ切れている所属は入れない
    return mk, re.sub(r'\s*選手$', '', n.strip()), g


def method(x, notes, draw):
    """決まり手の行 → (決まり手, R, 時間)"""
    rd = re.search(r'(?<!\d)(\d)\s*R(?![A-Za-z])', x)
    tm = re.search(r"(\d+)\s*[’‘'′`:分]\s*(\d{1,2})", x[rd.end():] if rd else x)
    r, t = (rd[1] if rd else ''), (f'{int(tm[1])}:{int(tm[2]):02d}' if tm else '')
    det = ''
    tail = re.sub(r'''^.*?\d+\s*[’‘'′`:分]\s*\d{1,2}\s*[”“"″秒’‘'′`]*\s*''', '', x) if tm else ''   # 「S 1’03” ニーバー」のように時間の後ろに技
    for n in ([x.split('※', 1)[1]] if '※' in x else [tail] if tail and tail != x else []) + notes:
        n = re.sub(r'^[※*\s]+', '', n)
        for _ in range(3):   # 「出血によるレフェリーストップ」→「出血」
            n = re.sub(r'\(?レフ[ェリ]\S{0,2}ー?・?ストップ\)?$|(?:による)?(?:テクニカル)?(?:一本|KO|TKO)?(?:勝ち|ノックアウト)?$|による$|により$', '', n).strip(' 。、')
        n = re.sub(r'^RNC\(リアネイキッドチョーク\)$', 'RNC', n)
        if n and n.count('(') == n.count(')') and len(n) <= 25 and not re.search(r'注意|減点|ジャッジ|選手|支持|赤|青|級|試合|勝者|まで|出場|/|^本戦|[0-9]+\s*-\s*[0-9]+', n):
            det = n
            break
    if re.match(r'P\s*\d', x):
        return 'ポイント' + re.sub(r'\s', '', x[1:]).split('(')[0], '', ''
    if x.startswith('Draw'):
        return '引き分け', '', ''
    if '反則' in x or x.startswith(('DQ', '失格')):
        return '反則', '', ''
    if re.search(r'判定|ドロー|引き?分け', x):
        e = '延長' if re.search('延長|EX', x) else ''
        # 延長は「延長判定3-0(本戦1-0)」「判定1-0(延長3-0)」「判定 1-0(EX 0-3)」。延長の採点だけを書く
        s = re.findall(r'(?:延長|EX)[^\d※]{0,8}(\d)\s*-\s*(\d)(?!\d)' if e else r'(\d)\s*-\s*(\d)(?!\d)', x.split('A:')[0])
        sc = ''
        if s:
            a, b = int(s[0][0]), int(s[0][1])
            sc = f'{a}-{b}' if draw else f'{max(a, b)}-{min(a, b)}'
        return f'{e}判定{sc}', '', ''
    x = re.sub(r'^\dR\s*', '', x)
    k = re.match(r'(TKO|KO)', x)
    if k:
        return k[1] + (f'（{det}）' if det else ''), r, t
    if re.match(r'(S|TS|一本)', x):
        return '一本' + (f'（{det}）' if det else ''), r, t
    return '', '', ''


def parse(page):
    """記事 → (大会の情報, 試合の一覧, 読めなかった見出し)"""
    L = lines_of(page)
    ev = {'date': '', 'name': '', 'venue': ''}
    first = next((i for i, x in enumerate(L) if HEAD.match(x)), len(L))
    for i, x in enumerate(L[:first]):
        m = re.match(r'^[［\[【]\s*(大\s*会\s*名|日\s*程|日\s*時|開\s*催\s*日|会\s*場)\s*[］\]】]\s*[:：]?\s*(.*)$', x)
        if not m:
            continue
        k, v = re.sub(r'\s', '', m[1]), m[2].strip()
        if k == '大会名':
            ev['name'] = ev['name'] or v
        elif k == '会場':
            ev['venue'] = ev['venue'] or v
        else:
            d = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', v)
            if d and not ev['date']:
                ev['date'] = f'{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}'
                if not ev['name'] and i and not re.search(r'試合結果|結果速報', L[i - 1]):
                    ev['name'] = L[i - 1]   # 沖縄の記事は［大会名］が無く、日時の前の行に「琉球フリーファイトVol.27」
    bouts, bad, cur = [], [], None
    for x in L + ['第0試合']:
        m = HEAD.match(x)
        if not m:
            if cur:
                cur[2].append(x)
            continue
        if cur:
            b = bout(*cur)
            if b:
                bouts.append(b)
            elif b is None:
                bad.append((cur[0], cur[1], cur[2][:4]))
        cur = (num(m[1]), m[2].strip(' 　'), [])
    champ = {nn(re.sub(r'\(.*$', '', re.sub(r'^.*?優\s*勝\s*[:：]?', '', x))) for x in L if re.match(r'^[■・\s]*優\s*勝', x)}
    for i, b in enumerate(bouts):
        if b.pop('_susp'):
            later = {nn(x[k]) for x in bouts[i + 1:] for k in ('fighter1', 'fighter2')}
            a, c = nn(b['fighter1']) in later, nn(b['fighter2']) in later
            if re.search(r'決勝', b['title']) and not re.search(r'準', b['title']):   # 決勝は、記事の上の「優勝 名前」で決める
                a, c = nn(b['fighter1']) in champ, nn(b['fighter2']) in champ
            w = ('1' if a else '2') if a != c and re.search(r'回戦|決勝', b['title']) else ''   # トーナメントで次の試合に出た方が勝ち。分からなければ勝敗不明のまま
            print('印と採点が逆の試合', b['match_no'], b['title'], b['fighter1'], b['fighter2'], b['method'], '印', b['winner'], '→', w or '不明')
            b['winner'] = w
    return ev, bouts, bad


def bout(no, title, body):
    f, me, notes = [], '', []
    while body and re.search(r'級|ルール|修斗|kg|\d分', body[0]) and body[0][:1] not in MARK and not METH.match(body[0]) and (not title or not re.search(r'\)$', body[0]) or re.search(r'\dR|禁止', body[0])):
        title, body = re.sub(r'\s+', ' ', re.sub(r'[\[\]【】]', ' ', title + ' ' + body[0])).strip(), body[1:]   # 「第1試合」の次の行に「【ビギナー修斗】フライ級 …」
    if not any(x[:1] in MARK for x in body) and not any(METH.match(x) and re.search(r'(?i)draw|ドロー|引き?分け', x) for x in body):   # 引き分けの試合に印を書かない記事もある（岩手）
        return False   # 「大会ベストバウト 第14試合 A vs B」など、結果でないもの
    for x in body:
        if f and not me and re.match(r'^\d\s*-\s*\d$', x):
            x = '判定' + x   # 判定の字が無く「3-0」だけの記事（沖縄）
        if re.match(r'^[［\[【]?\s*(レフ[ェリ](?!\S*判定)|ジャッジ|審判)', x) or re.match(r'^[A-C]\s*:', x):
            if len(f) == 2:
                break
            continue
        if not me and METH.match(x) and f:
            me = x
        elif x[:1] in '※*' or (f and len(f) < 2 and not me and x.startswith('(')):
            notes.append(x)
        elif len(f) < 2 and (x[:1] in MARK or re.search(r'\(.*\)$', x)):
            f.append(fighter(x))
        elif len(f) == 2:
            break
    if re.match(r'不戦|中止|計量失格', me) or re.search(r'中止|エキシビ', title):
        return False
    if len(f) != 2 or not me or not f[0][1] or not f[1][1]:
        return None
    a, b = f[0][0], f[1][0]
    win = 'draw' if (a, b) == ('d', 'd') else '1' if a == 'w' and b != 'w' else '2' if b == 'w' and a != 'w' else ''   # 負けた方に△を付ける記事もある（岩手）
    if not win and (a, b) == ('', '') and re.search(r'(?i)draw|引き?分け|ドロー', me):
        win = 'draw'
    susp = False
    sc = re.findall(r'(\d)\s*-\s*(\d)(?!\d)', me.split('A:')[0]) if '判定' in me else []
    if win in ('1', '2') and sc and sc[-1][0] != sc[-1][1] and (int(sc[-1][0]) > int(sc[-1][1])) != (win == '1') and not re.search('延長|EX', me):
        # 印と採点の向きが逆のとき：勝者の票を先に書いた記事か、印の付け間違い。ジャッジの採点も印と逆なら、印を信じないで parse で決める
        ls = rs = 0
        for m in re.finditer(r'(?<![\d-])(\d{1,2})\s*-\s*(\d{1,2})(?![\d-])', re.sub(r'\([^)]*\)', '', me.partition('A:')[2] + ' ' + ' '.join(body[body.index(me) + 1:][:6]))):
            if 7 <= int(m[1]) <= 30 and 7 <= int(m[2]) <= 30:
                ls, rs = ls + (int(m[1]) > int(m[2])), rs + (int(m[1]) < int(m[2]))
        susp = ls != rs and (ls > rs) != (win == '1')
    if re.match(r'無効|ノーコンテスト|NC', me):
        win, mt = 'nc', ('無効試合', '', '')
    elif not win:
        return None
    else:
        mt = method(me, notes, win == 'draw')
    if not mt[1] and mt[2] and re.findall(r'(?<!\d)\d\s*分\s*[×x]?\s*(\d)\s*(?:R|ラウンド)', title) == ['1'] and '延長' not in title:
        mt = (mt[0], '1', mt[2])   # 見出しが「4分1R」なら1R
    return {'match_no': str(no), 'label': f'第{no}試合', 'title': title, 'fighter1': f[0][1], 'gym1': f[0][2], 'fighter2': f[1][1], 'gym2': f[1][2],
            '_susp': susp, 'winner': win, 'method': mt[0], 'round': mt[1], 'time': mt[2], 'video': ''}


def read(p):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)) if os.path.exists(p) else []


def write(p, cols, rows):
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', quoting=csv.QUOTE_NONE, quotechar=None)
        w.writeheader()
        w.writerows(rows)


def nn(n):
    return re.sub(r'[\s・]', '', unicodedata.normalize('NFKC', n or ''))


def run(getter=get):
    s = getter(LIST) + getter(LIST2)
    arts = []
    for m in re.finditer(r'(?s)<a href="(https://j-shooto\.com/(20\d\d)/(\d\d)/(\d\d)/(?:post-)?(\d+)/?)"[^>]*>(.*?)</a>', s):
        t = clean(H.unescape(re.sub(r'<[^>]+>', ' ', m[6])))
        if '結果' in t and '昇格者' not in t and m[1] not in [a[0] for a in arts]:
            arts.append((m[1], f'{m[2]}-{m[3]}-{m[4]}', m[5], t[:70]))
    print('記事', len(arts))
    if not arts:
        print('!!! 一覧が読めない')
        return False
    core = read(os.path.join(ROOT, 'data', 'core', 'events.tsv'))
    known = {u for e in core for u in (e.get('sources') or '').split()}
    pairs, day = {}, {}
    for e in core:
        if e.get('promotion') == 'shooto_ama':
            day.setdefault(e['date'], []).append(e['event_id'])
    for b in read(os.path.join(ROOT, 'data', 'core', 'bouts.tsv')):
        pairs.setdefault(b['event_id'], set()).add(frozenset((nn(b['fighter1']), nn(b['fighter2']))))
    evs, bts, seen = (read(os.path.join(OUT, f)) for f in ('events.tsv', 'bouts.tsv', 'seen.tsv'))
    done = {r['url'] for r in seen}
    for url, d, pid, t in sorted(arts, key=lambda a: (a[1], int(a[2]))):
        if url in known or url in done:
            continue
        page = getter(url)
        if not page:
            continue
        ev, bs, bad = parse(page)
        note = ''
        if ev['date'] and abs((datetime.date.fromisoformat(ev['date']) - datetime.date.fromisoformat(d)).days) > 120:
            # 記事の年の書き間違い（2026年の沖縄選手権の記事の「2025年4月26日」）：記事の出た年にして、それでも離れていれば入れない
            fx = d[:4] + ev['date'][4:]
            ev['date'] = fx if abs((datetime.date.fromisoformat(fx) - datetime.date.fromisoformat(d)).days) <= 120 else ''
        if bs and not ev['date']:
            note, bs = '日付が読めない', []
        mine = {frozenset((nn(b['fighter1']), nn(b['fighter2']))) for b in bs}
        for e in day.get(ev['date'], []):
            if mine and len(mine & pairs.get(e, set())) * 2 >= len(mine):
                note, bs = f'{e} と同じ大会', []
        for e in evs:   # 速報と詳しい結果の2本の記事がある大会
            if bs and e['date'] == ev['date']:
                old = {frozenset((nn(b['fighter1']), nn(b['fighter2']))) for b in bts if b['sb_id'] == e['sb_id']}
                if len(mine & old) * 2 >= len(mine):
                    note, bs = f'{e["sb_id"]} と同じ大会', []
        for x in bad:
            print('読めなかった試合', url, x)
        print(d, t, '→', ev['date'], ev['name'], ev['venue'], len(bs), note)
        seen.append({'url': url, 'date': ev['date'] or d, 'title': t, 'bouts': str(len(bs)), 'unread': str(len(bad)), 'note': note})
        if bs:
            evs.append({'sb_id': pid, 'date': ev['date'], 'name': ev['name'] or t, 'venue': ev['venue'], 'url': url})
            bts.extend({'sb_id': pid, **b} for b in bs)
        time.sleep(2)
    os.makedirs(OUT, exist_ok=True)
    write(os.path.join(OUT, 'events.tsv'), EV, evs)
    write(os.path.join(OUT, 'bouts.tsv'), BT, bts)
    write(os.path.join(OUT, 'seen.tsv'), ['url', 'date', 'title', 'bouts', 'unread', 'note'], seen)
    print('大会', len(evs), '試合', len(bts))
    return True


if __name__ == '__main__':
    if sys.argv[1:]:
        for p in sys.argv[1:]:
            ev, bs, bad = parse(open(p, encoding='utf-8').read())
            print('##', p, ev, len(bs), 'bad', bad)
            for b in bs:
                print('  ', b['match_no'], b['title'], '|', b['fighter1'], f"({b['gym1']})", b['fighter2'], f"({b['gym2']})", b['winner'], b['method'], b['round'], b['time'])
        sys.exit(0)
    sys.exit(0 if run() else 1)
