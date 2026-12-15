"""ONE Championship の大会の全試合結果を、公式の日本語の大会ページから自動で取り込む（作業E 10回目）。

一覧（https://www.onefc.com/jp/events/ の1・2ページ目）から終わった大会の住所を集め、まだ読んでいない大会（seen.tsv に無く、data/core/events.tsv の出典にも無いもの）の
ページを読んで data/one/events.tsv（sb_id, date, name, venue, url）・bouts.tsv（K-1・RISE と同じ形）に足す。build.py が取り込む（大会の番号は oc＋日付＋住所の終わり）。
手で入れた大会（2026年12月11日の ONE Friday Fights 182 まで）は data/core にある。

大会のページの形：
  <div class="event-matchup"> <div class="title">フェザー級 キックボクシング</div> … <a class="face face1" …> … sticker is-win … ユナニマス判定 (R3) …
  <a class="face face2" …> … <a href="…/athletes/…/" title="和島大海"> …
  勝者は face1・face2 のどちらに「sticker is-win」があるかだけで決める。試合は上がメインなので下から番号を付ける。
大会のページに時間は無いので、勝った選手（いなければ左の選手）のページの戦績の表（「3R (3:00)」）から、同じ大会の住所の行の時間を入れる。
選手名は data/one/names.tsv（slug＝選手のページの住所の終わり, name＝このサイトの書き方）にあればそれにする（公式が「KANA」、サイトが「モリモト・カナ」など）。
結果がまだ全部出ていない大会（勝者の無い試合が半分以上）は書かず、次の回にまた読む。

使い方: python3 fetchers/one.py [--file 保存したページ]   （--file は表示だけ）
"""
import csv
import datetime
import html as H
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'one')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://www.onefc.com/jp/events/'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
JST = datetime.timezone(datetime.timedelta(hours=9))


def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'}), timeout=60) as r:
                time.sleep(1)
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            if '404' in str(e):
                return ''
            print('読めない', url, e)
            time.sleep(6)
    return ''


def txt(h):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


def name(x):
    x = re.sub(r'\s+', ' ', H.unescape(x)).strip(' ・')
    if len(x) > 6:
        x = re.sub(r'(?<=[a-zà-ÿā-ž])(?=[A-Z][a-z])(?<!Mc)(?<!Mac)(?<!De)', ' ', x)   # 「RanLongshu」「DaviBrandāo」（公式のページは空白が落ちていることがある）
    x = re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-んァ-ヶ々])', '', x)
    return x


def rotate(n, known):
    """公式のページは日本の選手の名前が「名・姓」の順のことがある（「拓髙岩」「公貴市川」）。そのままではこのサイトに無く、途中で前後を入れ替えると
    このサイトの選手の名前に1つだけ合うときは、その名前にする"""
    if n in known or not re.search('[一-龥]', n) or len(n) < 3:
        return n
    hit = {n[k:] + n[:k] for k in range(1, len(n))} & known
    return hit.pop() if len(hit) == 1 else n


def known_names():
    out = set()
    for d, _, fs in os.walk(os.path.join(ROOT, 'data')):
        if 'bouts.tsv' in fs and not d.endswith('/one'):
            for r in rows(os.path.join(d, 'bouts.tsv')):
                for k in ('fighter1', 'fighter2'):
                    if r.get(k) and re.search('[一-龥]', r[k]):
                        out.add(re.sub(r'\s', '', r[k]))
    return out


def method(m):
    """「ユナニマス判定 (R3)」→ ('判定3-0', '3')、「TKO (R2)」→ ('TKO', '2')、「サブミッション (R1)」→ ('一本', '1')"""
    r = re.search(r'\(\s*R\s*(\d+)\s*\)', m)
    rd = r[1] if r else ''
    k = re.sub(r'\(.*$', '', m).strip()
    det = ''
    for pat, out in ((r'ユナニマス|満場一致', '判定3-0'), (r'スプリット', '判定2-1'), (r'マジョリティ', '判定2-0'), (r'^TKO|テクニカルノックアウト', 'TKO'), (r'^KO|ノックアウト', 'KO'),
                     (r'サブミッション|一本', '一本'), (r'反則|失格', '反則'), (r'ノーコンテスト|無効', '無効試合'), (r'ドロー|引き?分', '引き分け'), (r'判定', '判定')):
        if re.search(pat, k, re.I):
            det = out
            break
    return det, rd


def weight(t):
    """「フライ級 ムエタイ」→「フライ級・キック（ONEムエタイ）」（手で入れた大会と同じ書き方。build.py はこの「キック」「グラップリング」でルールを決める）"""
    t = re.sub(r'\s+', ' ', t).strip()
    title = bool(re.search(r'世界王座|世界タイトル|王座|タイトル|World Championship', t))
    trn = re.search(r'(?:ワールド)?(?:GP|グランプリ|トーナメント)\S*(?:\s*(?:準決勝|決勝|準々決勝))?', t)
    kg = re.search(r'\d+(?:\.\d+)?\s*(?:LBS|lbs|ポンド|kg)', t)
    w = re.search(r'(アトム|ストロー|フライ|バンタム|フェザー|ライト|ウェルター|ミドル|ライトヘビー|ヘビー|無差別|オープン)級?', t)
    base = (w[1] + '級') if w else ('キャッチウェイト' + (f'（{kg[0]}）' if kg else '') if re.search(r'キャッチ', t) or kg else '')
    rule = 'キック（ONEムエタイ）' if re.search(r'ムエタイ|Muay', t, re.I) else 'キック（ONEキックボクシング）' if re.search(r'キック|Kick', t, re.I) \
        else 'グラップリング（ONEサブミッション・グラップリング）' if re.search(r'グラップリング|Grappling', t, re.I) else 'キック（特別ルール）' if re.search(r'スペシャルルール|特別ルール|ミックスルール', t) else ''
    return '・'.join(x for x in (base, rule, 'タイトルマッチ' if title else '', trn[0] if trn else '') if x)


def parse(h, url=''):
    """大会のページ → (大会, 試合の一覧)。試合の w1・w2 は選手のページの住所"""
    ev = {'date': '', 'name': '', 'venue': '', 'url': url}
    m = re.search(r'"@type":"Event","name":("(?:[^"\\]|\\.)*"),"startDate":"([^"]+)"', h)
    if m:
        ev['name'] = re.sub(r'\s+', ' ', H.unescape(json.loads(m[1]))).strip()
        ev['date'] = datetime.datetime.fromisoformat(m[2]).astimezone(JST).date().isoformat()
    m = re.search(r'class="event-location"[^>]*>(.*?)</div>', h, re.S)
    if m:
        ev['venue'] = txt(m[1]).split(',')[0].strip()   # 「ルンピニー・スタジアム, バンコク」
    out = []
    for b in re.split(r'<div class="event-matchup[^"]*"[^>]*>', h)[1:]:
        t = re.search(r'<div class="title">(.*?)</div>', b, re.S)
        st = re.search(r'<tr class="vs">(.*?)</tr>', b, re.S)
        faces = re.split(r'class="face face[12]"', b)
        if not st or len(faces) != 3:
            continue
        ns = re.findall(r'title="([^"]*)"', st[1])
        if len(ns) != 2 or not all(x.strip() for x in ns):
            continue
        faces[2] = faces[2].split('class="stats"')[0]
        res, meths = [], []
        for f in faces[1:]:
            s = re.search(r'class="sticker([^"]*)">(.*)', f, re.S)
            res.append(s[1] if s else '')
            x = re.search(r'<span class="opacity-50[^"]*">(.*?)</span>', s[2], re.S) if s else None
            meths.append(txt(x[1]) if x else '')
        links = [re.match(r'\s*href="([^"]+)"', f) for f in faces[1:]]
        win = [bool(re.search(r'\bis-win\b', r)) for r in res]
        m1 = next((x for x in meths if x), '')
        meth, rd = method(m1)
        winner = '1' if win == [True, False] else '2' if win == [False, True] else ''
        if not winner and win == [False, False]:
            lab = ' '.join(res) + ' ' + m1 + ' ' + ' '.join(txt(x) for x in re.findall(r'<em>(.*?)</em>', b))
            if re.search(r'is-draw|ドロー|引き?分|\bDRAW\b', lab, re.I):
                winner, meth = 'draw', '引き分け'
            elif re.search(r'is-no-?contest|ノーコンテスト|無効|\bNC\b|NO CONTEST', lab, re.I):
                winner, meth = 'nc', '無効試合'
        out.append({'title': weight(txt(t[1]) if t else ''), 'rawtitle': txt(t[1]) if t else '', 'fighter1': name(ns[0]), 'fighter2': name(ns[1]), 'winner': winner, 'method': meth, 'round': rd, 'time': '',
                    'raw': m1, 'links': [x[1] if x else '' for x in links]})
    out.reverse()   # 上がメインなので下から
    for i, x in enumerate(out, 1):
        x['match_no'] = str(i)
    return ev, out


def times(h, evurl):
    """選手のページの戦績の表から、大会 evurl の行の (R, 時間) の一覧"""
    out = []
    for row in re.split(r'<tr class="is-data-row">', h)[1:]:
        if evurl.rstrip('/') + '/' not in row and evurl.rstrip('/') + '"' not in row:
            continue
        m = re.search(r'<td class="round[^"]*">\s*(\d+)\s*R\s*\(\s*(\d+):(\d{2})\s*\)', row)
        if m:
            opp = re.search(r'<td class="opponent">\s*<a[^>]*href="([^"]+)"', row)
            out.append((opp[1] if opp else '', m[1], f'{int(m[2])}:{m[3]}'))
    return out


def outcome(h, evurl, opp):
    """選手のページの戦績の、大会 evurl・相手 opp の行が無効試合・引き分けなら ('nc', '無効試合')・('draw', '引き分け')。それ以外は None"""
    for row in re.split(r'<tr class="is-data-row">', h)[1:]:
        m = re.search(r'<td class="result[^"]*">(.*?)</td>', row, re.S)
        if evurl in row and opp.rstrip('/') + '/' in row and m:
            t = txt(m[1])
            if 'ノーコンテスト' in t:
                return 'nc', '無効試合'
            if re.match(r'DRAW|ドロー|引き?分', t, re.I):
                return 'draw', '引き分け'
    return None


def rows(p):
    if not os.path.exists(p):
        return []
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))


def save(p, cols, rs):
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rs)


def run():
    os.makedirs(OUT, exist_ok=True)
    evs, bts = rows(os.path.join(OUT, 'events.tsv')), rows(os.path.join(OUT, 'bouts.tsv'))
    known = {u.rstrip('/') for r in rows(os.path.join(ROOT, 'data', 'core', 'events.tsv')) if r['promotion'] == 'one' for u in (r['sources'] or '').split()}
    known |= {r['url'].rstrip('/') for r in evs}
    urls = []
    for p in (BASE, BASE + 'page/2/'):
        for u in re.findall(r'href="(https://www\.onefc\.com/jp/events/[a-z0-9-]+/)"', get(p)):
            if u not in urls:
                urls.append(u)
    if len(urls) < 5:
        print('!!! 大会の一覧が読めない', len(urls))
        return False
    today = datetime.datetime.now(JST).date()
    n, known_n, table = 0, None, {}
    for u in urls:
        if u.rstrip('/') in known:
            continue
        ev, bs = parse(get(u), u)
        if not ev['date'] or not bs:
            print('読めない大会', u, ev)
            continue
        d = datetime.date.fromisoformat(ev['date'])
        if d >= today or (today - d).days > 150:   # これからの大会・昔の大会（一覧の外へずれて入った古い大会は手で入れてある）
            continue
        dec = sum(1 for x in bs if x['winner'])
        if dec * 2 < len(bs):
            print('結果がまだ出ていない大会', ev['date'], ev['name'], dec, '/', len(bs))
            continue
        for x in bs:
            if not x['winner'] and not x['raw'] and x['links'][0]:   # 大会のページに何も出ていない試合は、選手のページの戦績の行で無効試合・引き分けか確かめる
                r = outcome(get(x['links'][0]), u, x['links'][1])
                if r:
                    x['winner'], x['method'] = r
        for x in bs:
            if not x['winner']:
                print('勝者の分からない試合（入れない）', ev['name'], x['fighter1'], x['fighter2'], x['raw'])
        bs = [x for x in bs if x['winner']]
        if known_n is None:
            known_n = known_names()
            table = {r['slug']: r['name'] for r in rows(os.path.join(OUT, 'names.tsv'))}
        for x in bs:
            for k, me in (('fighter1', 0), ('fighter2', 1)):
                slug = x['links'][me].rstrip('/').rsplit('/', 1)[-1]
                x[k] = table.get(slug) or rotate(x[k], known_n)
            if 'タイトルマッチ' in x['title'] and '判定' in x['method'] and x['round'] == '3' and '総合' not in x['rawtitle']:
                x['round'] = ''   # 世界タイトルマッチは5回戦なのに公式のページに「判定 (R3)」と書いてあることがある（ONE Friday Fights 179 の第1試合）
        for x in bs:
            k = 1 if x['winner'] == '2' else 0
            for me in (k, 1 - k):
                if not x['links'][me]:
                    continue
                hit = [t for t in times(get(x['links'][me]), u) if t[0].rstrip('/') == x['links'][1 - me].rstrip('/')]
                if len(hit) == 1 and hit[0][1] == x['round']:
                    x['round'], x['time'] = hit[0][1], hit[0][2]
                    break
        sid = d.strftime('%Y%m%d') + '-' + u.rstrip('/').rsplit('/', 1)[1]
        evs.append({'sb_id': sid, 'date': ev['date'], 'name': ev['name'], 'venue': ev['venue'], 'url': u})
        for x in bs:
            bts.append({c: '' for c in BT} | {c: x.get(c, '') for c in BT} | {'sb_id': sid})
        n += 1
        print('入れた大会', ev['date'], ev['name'], len(bs), '試合、時間あり', sum(1 for x in bs if x['time']))
    if n:
        evs.sort(key=lambda r: (r['date'], r['sb_id']))
        order = {r['sb_id']: i for i, r in enumerate(evs)}
        bts.sort(key=lambda r: (order.get(r['sb_id'], 0), int(r['match_no'])))
    save(os.path.join(OUT, 'events.tsv'), EV, evs)
    save(os.path.join(OUT, 'bouts.tsv'), BT, bts)
    print('足した大会', n)
    return True


if __name__ == '__main__':
    if sys.argv[1:2] == ['--file']:
        e, b = parse(open(sys.argv[2], encoding='utf-8').read())
        print(e)
        for x in b:
            print(x)
    else:
        sys.exit(0 if run() else 1)
