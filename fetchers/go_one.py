"""大阪のアマチュアキックボクシング大会「剛腕（GO-ONE）」の公式サイトの試合結果を自動で取り込む（作業E 14回目）。

読む所：https://go-1.jp/result/（一番新しい大会の結果だけが載る。次の大会で書き換わるので、毎週読んでためる）・/match-table/（回の番号）・/schedule/（会場）
書く所：data/mh_go_one/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。
結果のページの形：かな ／ 「〇　保　悠陽」 ／ 「（ジム）」 ／ 第2試合 ／ Dクラス　25kg契約 ／ 3-0（または「１RTKO」「ドロー」） ／ かな ／ 「×　髙橋　輝樹」 ／ 「（ジム）」
大会の日付は、結果の PDF の名前（GO-ONE_ScoresMemories_2026_0329-1.pdf）。点は赤コーナー（上の選手）から見た点なので、勝者から見た点に直す。

使い方: python3 fetchers/go_one.py [結果のページの文字のファイル]
"""
import re
import sys
import os
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_go_one')
PAT = re.compile(r'(?:^|\n)([◎〇○×△]?)[　 ]*([^\n（(]+)\n[（(]([^\n]+)[）)]\n第(\d+)試合\n([^\n]+)\n((?:(?!第\d).)*?)\n([◎〇○×△]?)[　 ]*([^\n（(]+)\n[（(]([^\n]+)[）)](?=\n|$)', re.S)


def parse(page):
    """結果のページ（文字）を読み、(日付, 試合の一覧) を返す"""
    d = re.search(r'ScoresMemories_(\d{4})_(\d\d)(\d\d)', page)
    if not d:
        return None, []
    txt = '\n'.join(x.strip() for x in page.split('\n') if x.strip() and x.strip() not in ('赤コーナー', '青コーナー') and not re.fullmatch(r'\d+:\d\d', x.strip()))
    rows = []
    for m in PAT.finditer(txt):
        m1, n1, g1, no, cls, res, m2, n2, g2 = m.groups()
        r = unicodedata.normalize('NFKC', res.split('\n')[0])
        W = '◎〇○'
        if 'ドロー' in r or '引' in r:
            w, meth = 'draw', '引き分け'
        else:
            w = '1' if m1 and m1 in W and m2 == '×' else '2' if m2 and m2 in W and m1 == '×' else ''
            p = re.search(r'(\d)-(\d)', r)
            if p:
                a, b = int(p[1]), int(p[2])
                if not w or (a > b) != (w == '1'):
                    print('印と点が合わない', no, n1, n2, r)
                    w = ''
                meth = '判定%d-%d' % (max(a, b), min(a, b))
            else:
                k = re.search('TKO|KO', r)
                meth = k[0] if k else ''
        if not w:
            print('勝敗が分からない', no, n1, n2, r)
            continue
        rd = re.match(r'(\d)\s*R', r)
        g = lambda s: re.sub(r'[ 　]+', ' ', s).strip()
        rows.append({'match_no': no, 'label': '', 'title': 'アマチュア ' + g(cls), 'fighter1': S.name(g(n1)), 'gym1': g(g1), 'fighter2': S.name(g(n2)), 'gym2': g(g2), 'winner': w,
                     'method': meth, 'round': rd[1] if rd else '', 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）'})
    return '%s-%s-%s' % d.groups(), rows


def text(page):
    page = re.sub(r'(?is)<a\b[^>]*?href=["\']?([^"\' >]+)[^>]*>(.*?)</a>', r'\2 \1 ', page)
    return '\n'.join(S.lines(page))


def main():
    if len(sys.argv) > 1:
        page, table, sch = open(sys.argv[1], encoding='utf-8').read(), '', ''
    else:
        page, table, sch = (text(S.get('https://go-1.jp/%s/' % u)) for u in ('result', 'match-table', 'schedule'))
    d, rows = parse(page)
    evs, bts = S.read(os.path.join(OUT, 'events.tsv')), S.read(os.path.join(OUT, 'bouts.tsv'))
    if not rows:
        sys.exit('1つも読めなかった')
    i = d.replace('-', '')
    if len(rows) < 0.8 * sum(r['sb_id'] == i for r in bts):
        sys.exit('試合が減った')
    old = next((e for e in evs if e['sb_id'] == i), None)
    if not old:
        v = re.search(r'Vol\.?(\d+)', table)
        dd = '%d月%d日' % (int(d[5:7]), int(d[8:]))
        ve = re.search(r'会場\s*[:：]\s*(\S+)', sch) if dd in unicodedata.normalize('NFKC', sch) else None
        old = {'sb_id': i, 'date': d, 'name': '剛腕（GO-ONE）アマチュアキックボクシング大会' + (' Vol.' + v[1] if v else ''), 'venue': ve[1] if ve else '', 'url': 'https://go-1.jp/result/#' + i}
        evs.append(old)
    bts = [r for r in bts if r['sb_id'] != i] + [dict(r, sb_id=i) for r in rows]
    evs.sort(key=lambda e: e['date'])
    bts.sort(key=lambda r: (r['sb_id'], int(r['match_no'])))
    os.makedirs(OUT, exist_ok=True)
    for p, cols, rs in (('events.tsv', S.EV, evs), ('bouts.tsv', S.BT, bts)):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rs:
                f.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')
    print(d, old['name'], len(rows))


if __name__ == '__main__':
    main()
