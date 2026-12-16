"""WINDY SUPER FIGHT の公式サイト（windysuperfight.com/result/）の「試合結果」から、プロの大会「IMSA+SUKWANCHAI」（2024年〜）の試合を自動で取り込む（作業A 125回目）。

1つのページに全部の大会が新しい順に並ぶ。「2025.12.14」の行が大会の区切り。「VS」のある大会だけ読む（アマチュア大会はトーナメントの優勝者の名前だけなので読まない）。
試合の形：見出しの行（「第七試合 IMSA バンタム級タイトルマッチ 3分5Ｒ」）／「🟥🇹🇭 ●ヌアシラーS.R.K（TeamS.R.K）」／「VS」／「🟦🇯🇵 ○桂 英慈（クレイン）」。勝ち負けの印だけで、決まり手は書かれていない。
書く所：data/mh_imsa/（mh_* と同じ形。団体 imsa）。エキシビション・欠場・不成立は入れない。

使い方: python3 fetchers/windy.py [保存した HTML]
"""
import html
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tempest as T

URL = 'https://www.windysuperfight.com/result/'
DAY = re.compile(r'^(20\d\d)\.(\d{1,2})\.(\d{1,2})$')


def side(x):
    """「🟥🇹🇭 ●ヌアシラーS.R.K（TeamS.R.K）」→（印, 名前, 所属）"""
    x = re.sub('[⭕◯〇○]️?', '○', x)
    x = re.sub('[🔺△▲]', '△', x)
    k = '○' if '○' in x else '△' if '△' in x else '●' if '●' in x else ''
    x = re.sub(r'[\U0001F000-\U0001FFFF️○△●]', '', x)
    m = re.match(r'^\s*([^(（]+?)\s*[(（]\s*([^)）]*?)\s*[)）]', x)
    return (k, T.name(T.norm(m[1])), T.gym(T.norm(m[2]))) if m else (k, T.name(T.norm(x)), '')


def parse(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page, flags=re.S)
    t = re.sub(r'<(br|/p|/div|/li|/td|/tr|/h\d|/dd|/dt)[^>]*>', '\n', t)
    L = [re.sub(r'\s+', ' ', html.unescape(x)).strip() for x in re.sub(r'<[^>]+>', '', t).split('\n')]
    L = [x for x in L if x]
    ev, out = None, []
    for i, x in enumerate(L):
        m = DAY.match(x)
        if m:
            d = '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3]))
            top = ' '.join(L[i + 1:i + 5])
            n = re.search(r'(?:vol\.?\s*(\d+)|第(\d+)回)', top)
            ev = ({'sb_id': d.replace('-', ''), 'date': d, 'name': 'IMSA+SUKWANCHAI' + (f' vol.{n[1] or n[2]}' if n else ''), 'venue': '', 'url': URL}, [])
            if 'SUKWANCHAI' in top:
                out.append(ev)
            continue
        if x != 'VS' or not ev or i + 1 >= len(L):
            continue
        a, b = L[i - 1], L[i + 1]
        h = next((y for y in (L[j] for j in range(i - 2, max(i - 6, 0), -1)) if '🟥' not in y and '🟦' not in y and y not in ('VS', 'WINDY代表', 'TEMPEST代表') and not y.startswith('※')), '')
        if 'TEMPEST代表' in b and i + 2 < len(L):
            b = L[i + 2]
        near = ' '.join(L[max(i - 3, 0):i + 2])
        if '🟥' not in a or '🟦' not in b or re.search('エキシ', h) or re.search('欠場|不成立', near):
            continue
        (k1, n1, g1), (k2, n2, g2) = side(a), side(b)
        w = 'draw' if k1 == k2 == '△' else '1' if k1 == '○' and k2 != '○' else '2' if k2 == '○' and k1 != '○' else ''
        if not w:
            print('印が合わない', a, b)
            continue
        h = re.sub(r'\s*(?:🌟\S*🌟|⭐)\s*', ' ', T.norm(h)).strip()
        h = '' if h in ('試合結果',) or re.match(r'^[“"『]', h) else h
        n = len(ev[1]) + 1
        ev[1].append({'match_no': str(n), 'label': '', 'title': re.sub(r'^第.{1,3}試合\s*', '', h), 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': '引き分け' if w == 'draw' else '',
                      'round': '', 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）' if 'アマチュア' in h or '対抗戦' in h else 'キック'})
    return [(e, r) for e, r in out if r]


def main():
    f = [a for a in sys.argv[1:] if not a.startswith('--')]
    page = open(f[0], encoding='utf-8').read() if f else T.get(URL).decode('utf-8', 'replace')
    got = parse(page)
    if not got:
        sys.exit('大会が読めない')
    T.OUT = os.path.join(T.ROOT, 'data', 'mh_imsa')
    T.save(got)


if __name__ == '__main__':
    main()
