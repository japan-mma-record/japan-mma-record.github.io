"""POUND 4 POUND FC（PFC、札幌）公式（www.p4pfc.com）の試合結果を取り込む（プロとアマチュア〔STONES＆ROOKIES〕、組技の G-FIGHT も。作業A 125回目）。

一覧 https://www.p4pfc.com/results/ の「日付 題名」のページを読み、data/mh_pfc/events.tsv・bouts.tsv に書く（mh_* と同じ形：rule の列がルール。団体 pound_4_pound_fighting_championship）。
2026年9月までの大会は手で入れてあるので、新しい大会（START より後）と、抜けていた2つ（OLD：G-FIGHT.44 の組技の部、2024年5月26日の STONES＆ROOKIES）だけを書く。
大会の番号は日付（YYYYMMDD）。PFC の BOUTREVIEW の記事（fetchers/boutreview_mma.py。プロの試合だけ）と同じ日の大会は、build.py がまとめる。

記事の形：「◆第16試合 MMAフェザー級 Aクラス 3分2R」→「〇松田 空（アルバトロス）」「✕田森 公貴（POD GYM）」→「1R 0:54 TKO」「フルタイムドロー」「2R判定3-0」「延長判定0-3」「2R 2:24 三角絞め」。
勝者は〇✕△の印だけで決める（推測しない）。日付は記事の中の「2026年10月11日（日）」。無ければ一覧の日付（大会の次の日のことがある。build.py が前後5日の大会と選手名で確かめる）。

使い方: python3 fetchers/pfc.py [保存したページ…（表示だけ）]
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
SITE = 'https://www.p4pfc.com'
FOLDER = os.path.join(ROOT, 'data', 'mh_pfc')
START = '2026-10-01'
# 手で入れた中で抜けていた大会：住所 → 日付・大会名・会場
OLD = {'/post/g-fight-44-stones-rookies-match-result/': ('2026-01-25', 'G-FIGHT.44 / アマチュアPFC STONES＆ROOKIES', '北海道・札幌PODアリーナ'),
       '/post/5-26-%E3%82%A2%E3%83%9E%E3%83%81%E3%83%A5%E3%82%A2pfc-stones%EF%BC%86rookies/': ('2024-05-26', 'アマチュアPFC STONES＆ROOKIES', '北海道・札幌PODアリーナ')}
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
W, L_, D = '〇○◯◎⭕', '✕×✖✗❌xXｘ', '△▲'
TECH = re.compile(r'絞め|固め|ロック|チョーク|バー$|ホールド|ストレッチ|スライサー|十字|一本|トライアングル|ネック|クランク|ツイスター|キムラ|アメリカーナ|タップ')


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    t = re.sub(r'<(?:br|/p|/div|/li|/td|/tr|/h\d|/a|/section)[^>]*>', '\n', t)
    t = unicodedata.normalize('NFKC', H.unescape(re.sub(r'<[^>]+>', '', t)).replace('〇', '○').replace('✕', '×')).replace('&amp;', '&')
    return [x for x in (re.sub(r'\s+', ' ', y).strip() for y in t.split('\n')) if x]


def name(n):
    n = re.sub(r'(?<=[ァ-ヶー])\s+(?=[ァ-ヶ])', '・', n.strip())
    return re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-んァ-ヶ々])', '', n).replace('･', '・')


def method_of(s, rule, dr):
    """「1R 0:54 TKO」「フルタイムドロー」「2R判定3-0」「延長判定0-3」「2:09 三角絞め」「延長R終了 ジャンケン」→（決まり手, R, 時間）"""
    m = re.match(r'^(延長\s*R?)?\s*(?:(\d)\s*R)?\s*(?:(\d{1,2}):(\d\d))?\s*(終了)?\s*(.*)$', s)
    ext, rd, tm, rest = m[1], m[2] or '', f'{int(m[3])}:{m[4]}' if m[3] else '', m[6].strip()
    if dr or re.search(r'ドロー', s):
        q = re.search(r'判定\s*(\d)\s*-\s*(\d)', s)
        return (f'判定{max(q[1], q[2])}-{min(q[1], q[2])}' if q else '引き分け（時間切れ）' if re.search('フルタイム|タイムアップ', s) else '引き分け'), '', ''
    if '判定' in s:
        q = re.search(r'(\d)\s*-\s*(\d)', s)
        return ('延長' if '延長' in s else '') + '判定' + (f'{max(q[1], q[2])}-{min(q[1], q[2])}' if q else ''), '', ''
    if 'ジャンケン' in s or 'ポイント' in s:
        return s, '', ''
    if re.match(r'フルタイム|タイムアップ', s):
        return '判定', '', ''
    k = re.search(r'T?KO', rest)
    if k:
        d = re.search(r'\(([^()]+)\)', rest)
        return k[0] + (f'（{d[1]}）' if d else ''), rd, tm
    if '反則' in rest or '失格' in rest:
        return '反則' if '反則' in rest else '失格', rd, tm
    if TECH.search(rest):
        return f'一本（{rest}）' if rest != '一本' else '一本', rd or ('延長' if ext else ''), tm
    return rest, rd, tm


def parse(page):
    """ページ →（日付, 大会名, 会場, 試合のリスト）"""
    L = lines_of(page)
    txt = '\n'.join(L)
    d = re.search(r'(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日\s*\([月火水木金土日祝・]+\)\s*[|｜]?\s*(\S*)', txt)
    date = f'{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}' if d else ''
    venue = '北海道・札幌PODアリーナ' if 'PODアリーナ' in txt else ''
    h = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
    nm = re.sub(r'\s*(?:全\d*)?\s*(?:全?試合結果|試合結果).*$', '', re.sub(r'\s+', ' ', unicodedata.normalize('NFC', H.unescape(re.sub(r'<[^>]+>', '', h[1]))))).strip() if h else ''
    out, i, sec = [], 0, ''
    while i < len(L):
        x = L[i]
        if re.match(r'^☆', x):
            sec = x
        if not re.match(r'^[◆◇▽▼]|^第\d+試合', x):
            i += 1
            continue
        j = i + 1
        while j < len(L) and not re.match(r'^[◆◇▽▼☆]|^第\d+試合|^旧公式サイト|^ページ上部', L[j]):
            j += 1
        blk = L[i + 1:j]
        f = []
        head = [re.sub(r'^[◆◇▽▼]\s*', '', x)]
        res = ''
        for y in blk:
            m = re.match(rf'^([{W}{L_}{D}])\s*(.+?)\s*\((.*?)\)?$', y)
            if m and len(f) < 2 and not re.search(r'絞め|TKO', y):
                f.append(('w' if m[1] in W else 'd' if m[1] in D else 'l', name(m[2]), m[3]))
            elif len(f) == 0:
                head.append(y)
            elif len(f) == 2 and not res:
                res = y
        hd = ' '.join(head)
        i = j
        if len(f) != 2 or re.search(r'エキシ|団体', hd) or re.search(r'不戦|中止|欠場', res):
            continue
        s1, s2 = f[0][0], f[1][0]
        w = '1' if (s1, s2) == ('w', 'l') else '2' if (s1, s2) == ('l', 'w') else 'draw' if s1 == s2 == 'd' else ''
        if not w:
            continue
        grap = 'G-FIGHT' in sec or re.search(r'GRAPPLING|グラップリング|アドバンス|ビギナー', hd, re.I)
        ama = bool(re.search(r'[ABC]クラス', hd)) or 'アマチュア' in sec
        rule = 'グラップリング' if grap else 'ボクシング' if 'BOXING' in hd and 'KICK' not in hd else ('アマチュア（立ち技）' if ama else 'キック') if re.search('KICK|キック', hd) else 'MMA'
        me, rd, tm = method_of(res, rule, w == 'draw')
        gy = [next((p.strip() for p in re.split(r'/', g) if p.strip() and not re.search(r'\d位|王者|挑戦者|初参戦|デビュー|^フリー$', p)), '') for g in (f[0][2], f[1][2])]
        lm = re.match(r'^第\s*(\d+)\s*試合\s*(?:メインイベント|セミファイナル)?\s*(.*)$', hd)
        out.append({'no': int(lm[1]) if lm else 0, 'label': f'第{lm[1]}試合' if lm else '', 'title': ('アマチュア ' if ama and rule == 'MMA' else '') + (lm[2] if lm else hd), 'fighter1': f[0][1], 'gym1': gy[0],
                    'fighter2': f[1][1], 'gym2': gy[1], 'winner': w, 'method': me, 'round': rd, 'time': tm, 'video': '', 'rule': rule})
    out.reverse()   # ページは後ろの試合から
    for n, b in enumerate(out, 1):
        b['match_no'] = str(n)
    return date, nm, venue, out


def main():
    if len(sys.argv) > 1:
        for p in sys.argv[1:]:
            with open(p, encoding='utf-8', errors='replace') as fp:
                d, n, v, bs = parse(fp.read())
            print(d, n, v, len(bs))
            for b in bs:
                print('  ', b['match_no'], b['label'], b['title'], '|', b['fighter1'], f"<{b['gym1']}>", b['winner'], b['fighter2'], f"<{b['gym2']}>", '|', b['method'], b['round'], b['time'], b['rule'])
        return
    page = get(SITE + '/results/')
    items = []
    for m in re.finditer(r'<a[^>]+href="(?:https://www\.p4pfc\.com)?(/post/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
        t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', m[2]))
        d = re.search(r'(20\d\d)\.(\d\d)\.(\d\d)', t)
        u = urllib.parse.quote(urllib.parse.unquote(H.unescape(m[1])), safe='/')
        if d and u not in [x[0] for x in items]:
            items.append((u, '-'.join(d.groups())))
    if len(items) < 10:
        print('公式の一覧が読めないので、何も書かない', len(items))
        return
    evs, bts = [], []
    for u, (d, n, v) in OLD.items():
        items = [x for x in items if x[0] != u]
        _, _, _, bs = parse(get(SITE + u))
        if not bs:
            print('読めないページ', u)
            return
        evs.append({'sb_id': d.replace('-', ''), 'date': d, 'name': n, 'venue': v, 'url': SITE + u})
        bts += [dict(b, sb_id=d.replace('-', '')) for b in bs]
    for u, d0 in items:
        if d0 < START:
            continue
        d, n, v, bs = parse(get(SITE + u))
        d = d or d0
        if not bs:
            print('読めないページ', u, d, n)
            continue
        evs.append({'sb_id': d.replace('-', ''), 'date': d, 'name': n, 'venue': v, 'url': SITE + u})
        bts += [dict(b, sb_id=d.replace('-', '')) for b in bs]
        time.sleep(1)
    write(evs, bts)


def write(evs, bts):
    evs.sort(key=lambda e: e['date'])
    print('PFC 公式 大会', len(evs), '試合', len(bts))
    os.makedirs(FOLDER, exist_ok=True)
    for fn, cols, rows in (('events.tsv', EV, evs), ('bouts.tsv', BT, bts)):
        with open(os.path.join(FOLDER, fn), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)


if __name__ == '__main__':
    main()
