"""ジャパンキックボクシング協会（JKA）公式（jka-japan-kickboxing-association.jp）の試合結果を取り込む（KICK Insist・CHALLENGER・スック・ワンキントーン など）。

一覧 https://jka-japan-kickboxing-association.jp/result/ にある各大会の結果ページを読み、
data/jka/events.tsv（sb_id, date, name, venue, url）と
data/jka/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は結果ページの名前。

結果ページの形（1試合が1行）：
  １４・メインイベント３　日泰国際戦５7.２㎏契約３分３R
  ●瀧澤博人（WMO世界フェザー級王者／ビクトリージム）【判定０－３　２者２７－３０、２８－３０】 モンコンレック・プンナコーン（…／タイ）〇
勝者は印（〇◎＝勝ち、●×＝負け、△＝引き分け）だけで決める（推測しない）。所属は（ ）の中の肩書きと国名を外したもの。
「OF・オープニングファイト」（JKA アマチュア）・中止・不戦勝の試合は入れない。

使い方: python3 fetchers/jka.py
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
BASE = 'https://jka-japan-kickboxing-association.jp'
FOLDER = os.path.join(ROOT, 'data', 'jka')
MK = {'〇': 'w', '○': 'w', '◯': 'w', '◎': 'w', '●': 'l', '×': 'l', '✕': 'l', '△': 'd'}
LINE = re.compile(r'^([〇○◯◎●×✕△])?\s*(.+?)\s*\(([^()]*)\)\s*【(.+?)】\s*(.+?)\s*\(([^()]*)\)\s*([〇○◯◎●×✕△])?\s*$')


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def lines_of(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    t = re.sub(r'<br\s*/?>|</p>|</div>|</h\d>|</li>|</td>|</tr>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return [unicodedata.normalize('NFKC', re.sub(r'[ \t　]+', ' ', x)).strip() for x in t.split('\n') if x.strip()]


def list_links(page):
    out = []
    for u in re.findall(r'href="(https://jka-japan-kickboxing-association\.jp/result/[^"]+/)"', page):
        if u not in out:
            out.append(u)
    return out


def method_of(s):
    from rise import parse_method
    s = re.sub(r'\s+', ' ', s).strip()
    m = re.match(r'^(\d+)\s*R\s*(\d+):(\d{2})\s*(T?KO)(.*)$', s)   # 「1R2:18KO」
    if m:
        return m[4] + (('（' + m[5].strip(' ()') + '）') if m[5].strip(' ()') else ''), m[1], f'{int(m[2])}:{m[3]}'
    m = re.match(r'^(\d+)\s*R\s*(\d+)\s*分\s*(\d+)\s*秒\s*(T?KO)(.*)$', s)   # 「2R1分19秒TKO」（Challenger6。101回目）
    if m:
        return m[4] + (('（' + m[5].strip(' ()') + '）') if m[5].strip(' ()') else ''), m[1], f'{int(m[2])}:{int(m[3]):02d}'
    m = re.match(r"^(\d+)\s*R\s*(\d+)\s*['’′]\s*(\d{1,2})\s*[\"”″]?\s*(T?KO)(.*)$", s)   # 「1R 1’41” KO」（KICK Insist など。作業1 2026-12-20）
    if m:
        return m[4] + (('（' + m[5].strip(' ()') + '）') if m[5].strip(' ()') else ''), m[1], f'{int(m[2])}:{int(m[3]):02d}'
    m = re.match(r'^(\d+)\s*R\s*(\d+)\s*秒\s*(T?KO)(.*)$', s)   # 「3R 21秒 TKO」（KICK Insist13。101回目）
    if m:
        return m[3] + (('（' + m[4].strip(' ()') + '）') if m[4].strip(' ()') else ''), m[1], f'0:{int(m[2]):02d}'
    m = re.match(r'^(T?KO)\s*(\d+)\s*R\s*(\d+):(\d{2})', s)   # 「TKO 2R2:36 レフェリーストップ(パンチ連打)」
    if m:
        return m[1], m[2], f'{int(m[3])}:{m[4]}'
    m = re.match(r'^(\d+)\s*R\s*(T?KO)\s*(?:(\d+)\s*分\s*)?(\d+)\s*秒', s)   # 「2RTKO 46秒」（2024年ごろ。作業5 2026-12-23）
    if m:
        return m[2], m[1], f'{int(m[3] or 0)}:{int(m[4]):02d}'
    m = re.match(r'^(\d+)\s*R\s*(T?KO)', s)
    if m:
        return m[2], m[1], ''
    s = re.sub(r'^(\d)\s*-\s*(\d)\s*判定', r'判定\1-\2', s)   # 「2-0判定 29-29.30-28.30-29」（票が先。KICK Insist22。作業5 2026-12-31）
    if re.match(r'^(延長)?判定|^ドロー|^引き?分', s):
        ex = re.match(r'^(延長)?判定\s*(\d)\s*-\s*(\d)', s)
        if ex:
            return (ex[1] or '') + f'判定{max(ex[2], ex[3])}-{min(ex[2], ex[3])}', '', ''
        if re.search(r'3者とも', s):
            sc = re.search(r'(\d+)\s*-\s*(\d+)', s)
            if sc and sc[1] != sc[2]:
                return '判定3-0', '', ''
            if sc:
                return '判定0-0', '', ''
        return ('判定' if s.startswith(('判定', '延長')) else '引き分け'), '', ''
    return parse_method(s, '')


def parse(page, sb_id):
    import shootboxing
    from rise import norm_name
    lines = lines_of(page)
    ev = {'sb_id': sb_id, 'date': '', 'name': '', 'venue': ''}
    t = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
    for x in lines:   # 開催日は会場が後ろに書かれた行（「2026年3月15日（日）後楽園ホール」）。無ければ最初の日付（記事の日付）
        m = re.match(r'^(\d{4})[年・.](\d{1,2})[月・.](\d{1,2})日?\s*(?:\([^)]*\))?\s*(.*)$', x)
        if m and (not ev['date'] or (not ev['venue'] and m[4].strip())):
            ev['date'] = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
            ev['venue'] = m[4].strip()
    i = next((k for k, x in enumerate(lines) if x.startswith('試合結果 >')), -1)
    if i >= 0:
        ev['name'] = re.sub(r'^試合結果\s*>\s*', '', lines[i]).strip()
    def one(HD):
        bouts, head = [], ''
        for x in lines:
            h = re.match(HD, x)
            if h and '【' not in x:
                head = x
                continue
            m = LINE.match(x)
            if not m or not head:
                continue
            hh = re.match(HD, head)
            if not hh or hh[1] == 'OF' or re.search(r'アマチュア|エキシ', head):
                continue
            meth = m[4]
            if re.search(r'中止|不戦|無効試合扱い', meth):
                continue
            k1, k2 = MK.get(m[1] or '', ''), MK.get(m[7] or '', '')
            winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
            if re.search(r'ノーコンテスト|無効', meth):
                winner = 'nc'
            if not winner:
                continue
            method, rd, tm = method_of(meth)
            if winner == 'draw' and method in ('判定', '引き分け', ''):
                method = '引き分け'
            lab = re.split(r'\s', hh[2])[0]
            bouts.append({'sb_id': sb_id, 'match_no': hh[1], 'label': lab, 'title': hh[2][len(lab):].strip(),
                          'fighter1': norm_name(m[2]), 'gym1': shootboxing.gym(m[3]), 'fighter2': norm_name(m[5]), 'gym2': shootboxing.gym(m[6]),
                          'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
        return bouts
    # 見出しは「9・メインイベント」。それで読めないときだけ「9.ダブルメインイベント2」（Challenger6。101回目）も見出しにする
    bouts = one(r'^(\d+|OF)\s*・\s*(.*)$') or one(r'^(\d{1,2}|OF)\s*[・.．]\s*(.*)$')
    if not bouts:
        bouts = parse_multi(lines, sb_id)
    if not bouts:
        bouts = parse_angle(lines, sb_id)
    if not bouts:   # 見出しが「9.メインイベント …」で、選手の行・「(決まり手)」の行・選手の行が別々の形（Road to KING、2023年5月21日。103回目）
        bouts = parse_angle(lines, sb_id, r'^(\d{1,2})\s*[.．]\s*(.+?)\s*$')
    if len({b['match_no'] for b in bouts}) < len(bouts):
        for n, b in enumerate(bouts):
            b['match_no'] = str(len(bouts) - n)
    return ev, bouts


def parse_multi(lines, sb_id):
    """2020〜2021年ごろの書き方（見出しの行・印の付いた選手の行が2つ・「vs」・決まり手の行）"""
    import shootboxing
    from rise import norm_name
    bouts, head, fs = [], '', []
    for x in lines:
        if re.match(r'^第\s*\d+\s*試合', x):
            head, fs = x, []
            continue
        m = re.match(r'^([〇○◯◎●×✕△])\s*(.+?)\s*(?:\(([^()]*)\))?\s*(?:[\d.]+\s*kg)?\s*$', x)
        if m and head:
            fs.append((MK[m[1]], norm_name(m[2]), shootboxing.gym(m[3] or '')))
            continue
        if len(fs) == 2 and x.lower() != 'vs':
            (k1, n1, g1), (k2, n2, g2) = fs
            fs = []
            if re.search(r'中止|不戦|エキシ|アマチュア', x + head):
                continue
            winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
            if not winner:
                continue
            method, rd, tm = method_of(x)
            if winner == 'draw' and method in ('判定', '引き分け', ''):
                method = '引き分け'
            mno = re.match(r'^第\s*(\d+)\s*試合\s*(\S*)\s*(.*)$', head)
            bouts.append({'sb_id': sb_id, 'match_no': mno[1], 'label': f'第{mno[1]}試合', 'title': (mno[2] + ' ' + mno[3]).strip(),
                          'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
    return bouts


def parse_angle(lines, sb_id, HD=None):
    """2019〜2023年ごろの書き方（97回目）：「<7・ダブルメインイベント2 日泰国際戦 62.5kg契約3分5R>」「<第11試合ダブルメインイベント …>」の見出し、
    「○名前(肩書き/所属)」・決まり手の行・「●名前(…)」。勝者は印（○●△）だけで決める"""
    import shootboxing
    from rise import norm_name
    bouts, head, fs, meth = [], '', [], ''
    for x in lines:
        h = re.match(HD or r'^[<＜]\s*(?:第\s*)?(\d+|OF)\s*(?:試合)?\s*[・･]?\s*(.*?)\s*[>＞]$', x)
        if h:
            head, fs, meth = h, [], ''
            continue
        m = re.match(r'^([〇○◯◎●×✕△])\s*(.+?)\s*(?:[(（](.*)[)）])?\s*$', x)
        if m and head:
            fs.append((MK[m[1]], norm_name(re.sub(r'/[ぁ-んー]+$', '', m[2])), shootboxing.gym(m[3] or '')))
            if len(fs) == 2:
                (k1, n1, g1), (k2, n2, g2) = fs
                fs, h0, head = [], head, ''
                if h0[1] == 'OF' or re.search(r'中止|不戦|エキシ|アマチュア|ジュニア', h0[2] + meth):
                    continue
                winner = '1' if (k1, k2) == ('w', 'l') else '2' if (k1, k2) == ('l', 'w') else 'draw' if (k1, k2) == ('d', 'd') else ''
                if not winner:
                    continue
                mt = re.sub(r'[‐‑–−]', '-', meth.split('※')[0].strip())
                if HD and re.fullmatch(r'\(.*\)', mt):   # 「(1RTKO/肘による出血の為、…)」「(判定3‐0)」（Road to KING。103回目）
                    mt = re.sub(r'^(\d+)\s*R\s*(T?KO)\s*/\s*(.*)$', r'\1R\2（\3）', mt[1:-1].strip())
                method, rd, tm = method_of(re.sub(r'([TK]?KO)\s*(\d+)分(\d+)秒', r'\1 \2:\3', re.sub(r'^(\d+)\s*R\s*(T?KO)\s*(\d+)\s*分\s*(\d+)\s*秒', r'\1R\3:\4\2', mt)))
                if winner == 'draw' and method in ('判定', '引き分け', ''):
                    method = '引き分け'
                bouts.append({'sb_id': sb_id, 'match_no': h0[1], 'label': f'第{h0[1]}試合', 'title': h0[2],
                              'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': winner, 'method': method, 'round': rd, 'time': tm, 'video': ''})
            continue
        if len(fs) == 1 and not meth:
            meth = x
    return bouts


def run():
    import common
    os.makedirs(FOLDER, exist_ok=True)
    links = list_links(get(BASE + '/result/'))
    for n in range(2, 30):
        more = [u for u in list_links(get(f'{BASE}/result/page/{n}/')) if u not in links]
        if not more:
            break
        links.extend(more)
        time.sleep(1)
    print('JKA 結果ページ', len(links))
    evs, bs = [], []
    for u in links:
        slug = urllib.parse.unquote(u.rstrip('/').split('/')[-1])
        sb_id = re.sub(r'\s+', '', unicodedata.normalize('NFKC', slug))[:60]
        page = get(u)
        if not page:
            print('読み取り失敗', u)
            continue
        e, b = parse(page, sb_id)
        if not (e['date'] and b):
            print('読めなかった結果ページ（日付か試合が無い）', u, e['date'], len(b or []))   # 見落としを見つけるため（97回目）
        if e['date'] and b:
            e['url'] = u
            e['name'] = e['name'] or 'ジャパンキックボクシング協会'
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
    print('JKA 大会', len(evs), '試合', len(bs), '勝者あり', sum(1 for b in bs if b['winner']))


if __name__ == '__main__':
    run()
