"""K-1 アマチュア公式の大会ページ（https://img.k-1.co.jp/ama/event/番号）の「試合結果」から、K-1甲子園の試合を読む（100回目。手で一度だけ動かす）。

2020年までの大会のページには「K-1甲子園2019 トーナメント-55kg一回戦」の見出しと、
「○玉川らいと［判定3-0］横山大翔×」「×中島紀空［判定0-3］山脇飛翼○」の形の1試合1行の結果がある
（2021年からの大会は結果が PDF だけで、ページには無い。ama/result・koushien/result の一覧は優勝者だけ）。
  ・見出しに「K-1甲子園」がある試合だけ入れる（同じ大会の K-1カレッジ・K-1アマチュアのキッズなどの試合は入れない）。
  ・勝者は ○× の印だけで決める。「不戦勝」は試合が無いので入れない。
  ・判定の票は勝った選手の側を先に書く（判定0-3 で右の選手の勝ち → 判定3-0）。延長の TKO・KO は「TKO（延長R）」。R・時間はページに無いので空。
  ・所属はページに無い。

使い方: python3 fetchers/k1koshien.py 保存したページのフォルダ（probe-web の probe と同じ形：index.txt と out/N.html）
  data/k1ama_koshien/events.tsv・bouts.tsv に書く（fetchers/k1group.py と同じ形。sb_id は大会の番号）。
"""
import csv
import html as H
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video']
# このサイトにほかの出典で入っている大会・試合（二重にしない）：K-1甲子園2014（2014年7月21日、eFight の記事から eg20140721 で全試合ある）、
# K-1甲子園2018 の決勝（ページには7月29日の大会の中に並ぶが、実際は9月24日の K-1 WORLD GP の中で行い、そちらに入っている）
SKIP_EVENTS = {'25'}
FINAL_ELSEWHERE = {'41'}
LINE = re.compile(r'^([○×△])\s*(.+?)\s*[［\[](.+?)[］\]]\s*(.+?)\s*([○×△])$')


def text_lines(page):
    r = re.sub(r'<script.*?</script>|<style.*?</style>|<svg.*?</svg>', '', page, flags=re.S)
    i = r.find('<main')
    t = re.sub(r'<[^>]+>', '\n', r[i if i >= 0 else 0:])
    t = H.unescape(t)
    return [unicodedata.normalize('NFKC', x).strip() if not re.search(r'[○×△［］]', x) else x.strip() for x in t.split('\n') if x.strip()]


def method_of(m, winner):
    m = unicodedata.normalize('NFKC', m).strip()
    m = re.sub(r'[‐‑−–—]', '-', m)
    m = re.sub(r'^再延(?:長)?(?:判定)?(?=\d)', '再延長判定', m)   # 「再延2-1」
    m = re.sub(r'^延(?:長)?(?:判定)?(?=\d)', '延長判定', m)      # 「延3-0」「延長1-2」
    if re.match(r'^\d-\d$', m):   # 2016年のページは「[3-0]」だけ
        m = '判定' + m
    sc = re.match(r'^(再延長|延長)?判定\s*(\d)-(\d)$', m)
    if sc:
        a, b = int(sc[2]), int(sc[3])
        if winner == '2':
            a, b = b, a
        return f'{sc[1] or ""}判定{a}-{b}'
    if m.startswith('延長') and re.search(r'T?KO', m):
        return re.search(r'T?KO', m)[0] + '（延長R）'
    return m


def parse(page, eid, want='K-1甲子園'):
    L = text_lines(page)
    name = L[0] if L else ''
    name = re.sub(r'^[「『]|[」』]$', '', name).strip()
    date = venue = dot = ''
    for i, x in enumerate(L[:30]):
        m = re.match(r'^(\d{4})年(\d{1,2})月(\d{1,2})日', x)
        if m and not date:
            date = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
        m2 = re.match(r'^(\d{4})\.(\d{2})\.(\d{2})$', x)
        if m2 and not dot:
            dot = f'{m2[1]}-{m2[2]}-{m2[3]}'
        if x == '会場' and i + 1 < len(L) and not venue:
            venue = L[i + 1]
    date = date or dot   # 「日程」の行が無いページ（2020年）は頭の「2020.08.02」
    venue = re.sub(r'\s*※.*$', '', venue)
    # 「※決勝戦は2016年11月3日のK-1代々木大会で実施」：決勝は別の日のプロの大会の中で行ったので、この大会の試合にしない
    final_elsewhere = eid in FINAL_ELSEWHERE or any(re.search(r'決勝戦は.*実施', x) for x in L)
    bouts, head = [], ''
    for x in L:
        if x in ('実施概要', '試合結果') and bouts:
            break   # 下に同じ結果がもう一度並ぶ
        m = LINE.match(x)
        if not m:
            if re.search(r'K-1|トーナメント|ワンマッチ|決勝|回戦', x) and len(x) <= 60:
                head = re.sub(r'^[▼◆]\s*', '', unicodedata.normalize('NFKC', x))
            continue
        if want not in head or (final_elsewhere and re.search(r'(?<![準々])決勝', head)):
            continue
        k1, n1, res, n2, k2 = m.groups()
        if '不戦' in res or 'エキシ' in res:
            continue
        winner = '1' if (k1, k2) == ('○', '×') else '2' if (k1, k2) == ('×', '○') else 'draw' if (k1, k2) == ('△', '△') else ''
        if not winner:
            continue
        n1 = re.sub(r'\s+', '', unicodedata.normalize('NFKC', n1))
        n2 = re.sub(r'\s+', '', unicodedata.normalize('NFKC', n2))
        bouts.append({'sb_id': eid, 'match_no': '', 'label': '', 'title': head, 'fighter1': n1, 'gym1': '', 'fighter2': n2, 'gym2': '',
                      'winner': winner, 'method': method_of(res, winner), 'round': '', 'time': '', 'video': ''})
    for i, b in enumerate(bouts):
        b['match_no'] = str(i + 1)
    return {'sb_id': eid, 'date': date, 'name': name, 'venue': venue, 'url': f'https://img.k-1.co.jp/ama/event/{eid}'}, bouts


def main(d):
    evs, bs = [], []
    for line in open(os.path.join(d, 'index.txt'), encoding='utf-8'):
        p = line.split()
        if len(p) < 4 or p[1] != '200':
            continue
        m = re.search(r'/ama/event/(\d+)$', p[3])
        if not m or m[1] in SKIP_EVENTS:
            continue
        page = open(os.path.join(d, 'out', p[0] + '.html'), encoding='utf-8', errors='replace').read()
        e, b = parse(page, m[1])
        if not b:
            continue
        if not e['date']:
            print('!!! 日付が読めない', p[3])
            continue
        print(e['sb_id'], e['date'], e['name'], e['venue'], '試合', len(b))
        evs.append(e)
        bs += b
    out = os.path.join(ROOT, 'data', 'k1ama_koshien')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'events.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, ['sb_id', 'date', 'name', 'venue', 'url'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(evs, key=lambda e: e['date']))
    with open(os.path.join(out, 'bouts.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, F, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(bs)
    print('大会', len(evs), '試合', len(bs))


if __name__ == '__main__':
    main(sys.argv[1])
