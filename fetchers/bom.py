"""BOM（The Battle of Muaythai）公式（bom.tokyo）の試合結果を全部取り込む（2011年の BOM I から。作業A 125回目）。

一覧 https://bom.tokyo/resultlist/ から結果のページ（https://bom.tokyo/result/…/）を全部読み、
data/bom/events.tsv（sb_id, date, name, venue, url）と
data/bom/bouts.tsv（sb_id, match_no, label, title, fighter1, gym1, fighter2, gym2, winner, method, round, time, video）に書く
（K-1・RISE と同じ形。build.py が同じ方法で取り込む）。sb_id は「日付（YYYYMMDD）＋同じ日の2つ目から a・b」。

ページの形：<div class="fight-card"> の <li> が1試合。左右の枠に、選手名・「所属：」・WIN／LOSE の印と決まり手（「KO 3R 2'00" 右フック<br>BOM ライト級王座奪取」）。
まん中の <p class="tournament"> が「【第２試合】WMC 日本 スーパーフェザー級（58.97kg）契約　3分3R」のような見出し。
勝者は WIN の印が片方にだけあるときだけ（推測しない）。両方に印が無ければ、決まり手に「引き分け」「ドロー」「無効」があるときだけ引き分け・無効試合。
結果の書かれていない試合（まだ行われていない大会）は入れない。途中の大会は、印が1つも無ければ大会ごと書かない。

使い方: python3 fetchers/bom.py [保存したページのフォルダ（調べもの用。表示だけ）]
"""
import csv
import glob
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rise import norm_name   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
LIST = 'https://bom.tokyo/resultlist/'
FOLDER = os.path.join(ROOT, 'data', 'bom')
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ja'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(5)
    return ''


def txt(s):
    s = re.sub(r'<[^>]+>', ' ', re.sub(r'<br\s*/?>', ' ', s or ''))
    return re.sub(r'\s+', ' ', H.unescape(s)).strip()


def links(page):
    return list(dict.fromkeys(re.findall(r'href="(https://bom\.tokyo/result/[^"/]+/)"', page)))


def method_of(s):
    """「KO 3R 2'00" 右フック」「TKO　3R」「KO　3R 20秒　※ヒザ蹴り」「判定 3-0（49-46,…）」「判定 延長1R 判定 0-3 (…)」「ドロー 判定0-1」→ (そろえた文, 決まり手, R, 時間)"""
    s = re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', H.unescape(s or ''))).strip()
    s = re.sub(r'ド\s*ロ\s*[ー-]', 'ドロー', s)
    s = re.sub(r'(?<!ロ)[‐‑−–—ー－](?=\s*\d)', '-', s)
    s = re.sub(r'^判定\s*(?=T?KO)', '', s)   # 「判定 KO 1R 1分31秒」（KO の試合に判定の印が残っているページ）
    main = re.split(r'\(\s*\d\d\s*-|※', s)[0]
    rd = tm = ''
    m = re.search(r'(延長)?\s*(\d)\s*(?:R|ラウンド)(?!\d)', main) or re.search(r'(延長)?\s*(\d)\s*R(?=\d{1,2}\s*[分秒:.])', main)
    if m and not m[1] and '判定' not in main:
        rd = m[2]
    m = re.search(r'''(?<![\d.])(\d{1,2})\s*(?:分|[:'’‘′´`]|,(?=\d\d\D))\s*(\d{1,2})\s*(?:秒|["”″〃“]|['’′´`]{1,2}|$|\s|\()''', main)
    if m and '判定' not in main:
        tm = f'{int(m[1])}:{int(m[2]):02d}'
    elif '判定' not in main:
        m, m2 = re.search(r'(?:R|\s)(\d{1,2})\s*秒', main), re.search(r'R\s*(\d)\s*分(?!\s*\d)', main)
        tm = f'0:{int(m[1]):02d}' if m else f'{m2[1]}:00' if m2 else ''
    if not rd:
        tm = ''   # R の分からない時間（「延長R20秒」など）は入れない
    if re.search(r'無効|ノーコンテスト', s):
        return s, '無効試合', rd, ''
    if re.search(r'反則|失格', main):
        return s, '反則' if '反則' in main else '失格', rd, tm
    if re.search(r'一本', main):
        d = re.search(r'\(([^()\d]+)\)', s)
        return s, '一本' + (f'（{d[1]}）' if d else ''), rd, tm
    k = re.search(r'T?KO', s)
    if k or re.search(r'ドクターストップ|Dr\.?\s*STOP|ノックダウン|タオル投入|レフ[ェリ]', s):
        dr = re.search(r'ドクターストップ|Dr\.?\s*STOP', s, re.I)
        k = re.search(r'TKO', s) or k
        return s, 'TKO（ドクターストップ）' if dr else k[0] if k else 'KO' if 'ノックダウン' in s else 'TKO', rd, tm
    if '判定' in s or re.match(r'\d\s*-\s*\d\s*\(', s):
        m = re.search(r'(?<!\d)([0-3])\s*-\s*([0-3])(?!\d)', re.sub(r'\(.*', '', main) or main) or re.match(r'\(?判定\s*([0-3])-([0-3])(?!\d)', s)
        if m:
            x, y = int(m[1]), int(m[2])
        else:   # 採点から数える
            ps = [(int(p), int(q)) for p, q in re.findall(r'(?<!\d)([1-5]\d)\s*-\s*([1-5]\d)(?!\d)', s)][-3:]
            x, y = (sum(p > q for p, q in ps), sum(q > p for p, q in ps)) if len(ps) == 3 else (0, 0)
            m = len(ps) == 3
        if x + y > 3:
            m = None
        return s, ('延長' if '延長' in s else '') + '判定' + (f'{max(x, y)}-{min(x, y)}' if m else ''), '', ''
    if re.search(r'ドロー|引き?分', s):
        return s, '引き分け', '', ''
    return s, '', rd, tm   # 「2R 0分47秒」だけ（決まり手が書かれていない）


def side(seg):
    """片方の枠 → (名前, 所属, 'win'・'lose'・'draw'・'', 決まり手の行のリスト)"""
    nm = re.search(r'<p>(.*?)</p>', seg, re.S)
    gy = re.search(r'<span>\s*所属[:：](.*?)</span>', seg, re.S)
    wl = re.search(r'<div class="win-or-lose">(.*?)</div>', seg, re.S)
    mark, res = '', []
    if wl:
        m = re.search(r'<p class="([^"]*)">(.*?)</p>', wl[1], re.S)
        mark = {'WIN': 'win', 'LOSE': 'lose', 'DRAW': 'draw'}.get(txt(m[2]).upper(), '') if m else ''
        sp = re.search(r'<span>(.*?)</span>', wl[1], re.S)
        res = [x for x in (txt(y) for y in re.split(r'<br\s*/?>', sp[1])) if x] if sp else []
    return (txt(nm[1]) if nm else ''), (txt(gy[1]) if gy else ''), mark, res


def parse(page):
    """結果のページ → ({date, name, venue}, 試合のリスト)"""
    h = re.sub(r'<!--.*?-->|<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    dm = re.search(r'DATE:.*?(\d{4})\.(\d{1,2})\.(\d{1,2})', h, re.S)
    date = f'{dm[1]}-{int(dm[2]):02d}-{int(dm[3]):02d}' if dm else ''

    def field(label):
        m = re.search(r'興\s*行\s*名' if label == 'name' else r'開\s*催\s*場\s*所', h)
        if not m:
            return ''
        v = [x for x in (txt(y) for y in re.split(r'<br\s*/?>|</?[a-z][^>]*>', h[m.end():m.end() + 1500])) if x]
        return v[0] if v else ''
    ev = {'date': date, 'name': field('name'), 'venue': field('venue')}
    if re.match(r'チケット|主\s*催|お問|FIGHT|https?:', ev['venue']):
        ev['venue'] = ''
    i = h.find('class="fight-card"')
    out = []
    for li in re.split(r'<li>', h[i:])[1:] if i >= 0 else []:
        if 'card-left' not in li or 'card-right' not in li:
            continue
        a, b = li.split('card-right', 1)
        a, _, c = a.partition('card-center')
        tm = re.search(r'<p class="tournament">(.*?)</p>', c, re.S)
        head = unicodedata.normalize('NFKC', txt(tm[1])) if tm else ''
        n1, g1, m1, r1 = side(a)
        n2, g2, m2, r2 = side(b)
        f1, f2 = norm_name(n1), norm_name(n2)
        if not f1 or not f2:
            continue
        res = r1 or r2
        line = next((x for x in res if re.search(r'判定|KO|Ｋ|反則|失格|ストップ|分け|ドロー|無効|ノーコンテスト|棄権|没収', x)), res[0] if res else '')
        raw, method, rd, tmm = method_of(line)
        if re.search(r'不戦|中止|欠場|計量', raw + head) and not re.search(r'判定|KO', raw):
            continue
        if m1 == 'win' and m2 != 'win':
            winner = '1'
        elif m2 == 'win' and m1 != 'win':
            winner = '2'
        elif re.search(r'無効|ノーコンテスト', raw):
            winner = 'nc'
        elif m1 == m2 == 'draw' or (not m1 and not m2 or m1 == m2 == 'draw') and re.search(r'引き?分|ドロー|DRAW', raw + m1, re.I):
            winner, method = 'draw', method or '引き分け'
        else:
            continue   # 印の無い試合（まだ行われていない・エキシビションなど）は入れない
        lm = re.match(r'^【?\s*((?:第\s*\d+\s*試合|(?:ダブル|トリプル)?メインイベント|セミファイナル|セミメイン|オープニング(?:ファイト|マッチ)?|第\d部\s*第\d+試合)(?:\s*第\s*\d+\s*試合)?)\s*】?\s*(.*)$', head)
        label, title = (re.sub(r'\s', '', lm[1]), lm[2]) if lm else ('', head)
        if re.search(r'Public\s*Viewing|パブリック\s*ビューイング', head, re.I):
            continue   # ほかの会場の試合を映しただけの行（BOM 40 の「WORLD CUP国際戦 … 3分5R(Public Viewing)」＝東京の KICKBOXING WORLD CUP の試合）は、この大会の試合ではない（作業5 2026-12-25）
        out.append({'match_no': '', 'label': label, 'title': title.strip(), 'fighter1': f1, 'gym1': unicodedata.normalize('NFKC', g1), 'fighter2': f2,
                    'gym2': unicodedata.normalize('NFKC', g2), 'winner': winner, 'method': method, 'round': rd, 'time': tmm, 'video': '', '_raw': raw})
    # 公式のページは後ろの試合（メイン）から並ぶ大会と、第1試合から並ぶ大会がある。見出しの番号が増えていく順でなければ逆にする
    nos = [int(m[1]) for m in (re.search(r'第(\d+)試合', x['label']) for x in out) if m]
    if not (len(nos) >= 2 and nos[0] < nos[-1]):
        out.reverse()
    for k, x in enumerate(out, 1):
        x['match_no'] = str(k)
    return ev, out


def collect(pages):
    evs, bts, n = [], [], {}
    for url, page in pages:
        ev, b = parse(page)
        if not ev['date'] or not b:
            print('入れないページ（日付か結果が無い）', urllib.parse.unquote(url), ev['date'], len(b))
            continue
        k = n[ev['date']] = n.get(ev['date'], 0) + 1
        sid = ev['date'].replace('-', '') + ('' if k == 1 else chr(95 + k))
        evs.append({'sb_id': sid, 'date': ev['date'], 'name': ev['name'], 'venue': ev['venue'], 'url': url})
        bts += [dict(x, sb_id=sid) for x in b]
    return evs, bts


def main():
    if len(sys.argv) > 1:
        pages = []
        for f in sorted(glob.glob(os.path.join(sys.argv[1], '*.html'))):
            t = open(f, encoding='utf-8', errors='replace').read()
            m = re.search(r'<link rel="canonical" href="(https://bom\.tokyo/result/[^"]+)"', t)
            if m:
                pages.append((m[1], t))
    else:
        us = links(get(LIST))
        pages = [(u, get(u)) for u in us if not time.sleep(1)]
        if len(us) < 50 or sum(1 for _, p in pages if 'fight-card' in p) < len(us) * 0.9:
            print('公式の一覧・ページが読めないので、何も書かない', len(us))
            return
    evs, bts = collect(sorted(pages))
    evs.sort(key=lambda e: e['sb_id'])
    order = {e['sb_id']: i for i, e in enumerate(evs)}
    bts.sort(key=lambda b: (order[b['sb_id']], int(b['match_no'])))
    print('BOM 公式 大会', len(evs), '試合', len(bts))
    if len(sys.argv) > 1 and '--write' not in sys.argv:
        for e in evs:
            print(e['sb_id'], e['name'], '｜', e['venue'])
            for b in bts:
                if b['sb_id'] == e['sb_id']:
                    print('   ', b['match_no'], b['label'], '｜', b['title'], '｜', b['fighter1'], '（', b['gym1'], '）', b['winner'], b['fighter2'], '（', b['gym2'], '）', b['method'], b['round'], b['time'], '←', b['_raw'])
        return
    os.makedirs(FOLDER, exist_ok=True)
    for fn, cols, rows in (('events.tsv', EV, evs), ('bouts.tsv', BT, bts)):
        with open(os.path.join(FOLDER, fn), 'w', encoding='utf-8', newline='') as fp:
            w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)


if __name__ == '__main__':
    main()
