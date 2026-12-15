"""35歳以上のオヤジのキックボクシング大会「NICE MIDDLE」（東京・新宿FACE など、2008年〜）の公式サイトの試合結果を自動で取り込む（作業E 14回目）。

読む所：https://nicemiddle.jp/?page_id=27 （左の一覧に全部の回のリンク ?page_id=27&ev=番号）
書く所：data/mh_nice_middle/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は ev の番号。毎週、新しい3回だけ読む。
ページの形：NICE MIDDLE 81 ／ (2026.11.08 新木場ファーストリング) ／ ▼第2試合 ウェルター級 2分2R ／ 〝あだ名〟 ／ △NOBU（37才/所属/職業） ／ 判定1-0 ※20-19（NOBU）… ／ 〝あだ名〟 ／ △山本隆之（50才/所属/職業）
最初の2回（ev=45・46）だけ「年齢／職業／所属」の順。年齢・職業・あだ名は取り込まない。点は「負けた数」の書き間違いもあるので、勝者は印だけで決め、点は大きい方を先に書く。

使い方: python3 fetchers/nicemiddle.py [--all] [保存したページ…]
"""
import html as H
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save

OUT = os.path.join(S.ROOT, 'data', 'mh_nice_middle')
TOP = 'https://nicemiddle.jp/?page_id=27'
FI = re.compile(r'^([○〇◯●△])\s*(.+?)\s*[（(]\s*(?:＝?([^/／（）()]*)[/／])?\s*(\d+\s*[才歳].*)$')
ALT = re.compile(r'^([○〇◯●△])\s*(.+)$')
RES = re.compile(r'^(?:延長|再延長|本戦)?\s*(?:判定|T?KO|ドロー|反則|失格|負傷|無効|ノーコンテスト|棄権|\dR)')


def parse(ls, ev):
    ls = [re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x).strip() for x in ls]
    k = next((i for i, x in enumerate(ls) if re.match(r'^\(\d{4}\.\d+\.\d+ ', x)), None)
    if k is None:
        return None, []
    d = re.match(r'^\((\d{4})\.(\d+)\.(\d+)\s+(.+)\)$', ls[k])
    e = {'sb_id': str(ev), 'date': '%04d-%02d-%02d' % tuple(int(d[i]) for i in (1, 2, 3)), 'name': ls[k - 1], 'venue': '東京・' + d[4], 'url': TOP + '&ev=%d' % ev}
    rows, cur, n = [], None, 0

    def flush():
        if not cur or len(cur['f']) != 2:
            if cur and cur['f']:
                print('読めない試合', e['name'], cur)
            return
        (m1, n1, g1), (m2, n2, g2) = cur['f']
        W = '○〇◯'
        w = 'draw' if m1 == m2 == '△' else '1' if m1 in W and m2 == '●' else '2' if m2 in W and m1 == '●' else ''
        r = unicodedata.normalize('NFKC', cur['r'])
        if re.search('不戦|エキシビ', r + cur['t']):
            return
        if not w:
            print('勝敗の印が合わない', e['name'], cur)
            return
        head = r.split('※')[0]
        p = re.search(r'(?<!\d)([0-3])\s*[-ー―–]\s*([0-3])(?!\d)', head)
        pt = '%d-%d' % (max(int(p[1]), int(p[2])), min(int(p[1]), int(p[2]))) if p else ''
        ext = '延長' if '延長' in head else ''
        q = re.search(r'(\d)\s*R\s*(?:(\d+)\s*分)?\s*(?:(\d+)\s*秒)?', head)
        ko = re.search('TKO|KO|反則|失格|棄権', head)
        rd = tm = ''
        if ko:
            meth = ext + ko[0]
            if q:
                rd = q[1]
                tm = '%d:%02d' % (int(q[2] or 0), int(q[3] or 0)) if q[2] or q[3] else ''
        elif w == 'draw':
            meth = '引き分け' + ('（%s判定%s）' % (ext, pt) if pt else '')
        else:
            meth = ext + ('負傷' if '負傷' in head else '') + '判定' + pt
            if not ('判定' in head or pt):
                print('決まり手が読めない', e['name'], cur)
                meth = ''
        t = re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', cur['t'])).strip(' 〜~').replace('ウエルター', 'ウェルター').replace('級級', '級').replace(' ~', ' ')
        rows.append({'sb_id': str(ev), 'match_no': str(cur['no']), 'label': '', 'title': t, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': meth, 'round': rd, 'time': tm, 'video': '',
                     'rule': 'アマチュア（立ち技）'})

    for x in ls[k + 1:]:
        h = re.match(r'^[▼■]?\s*(?:.{0,24}?)第\s*([0-9０-９]+)\s*試合\s*(.*)$', x) if not re.match('[○〇◯●△]', x) else None
        if h or re.match(r'^[▼■]', x):
            flush()
            n += 1
            cur = {'no': n, 't': re.sub(r'第\s*[0-9０-９]+\s*試合\s*', '', re.sub(r'^[▼■]\s*', '', x)), 'f': [], 'r': ''}
            continue
        if not cur:
            continue
        if ALT.match(x) and len(cur['f']) < 2:
            m = FI.match(x)
            if m:
                nm = m[2]
                seg = [re.sub(r'[）)]\s*$', '', s).strip() for s in re.split('[/／]', m[4])]
                g = (seg[-1] if ev < 47 else seg[1]) if len(seg) > 2 else ''
            else:
                y = ALT.match(x)
                nm, g = re.split('[（(]', y[2])[0], ''
            nm = re.sub(r'^(?:第?\d*代?|暫定|正規|前|元|初代)?(?:王者|挑戦者|チャンピオン)[^\wぁ-んァ-ヶ一-龥“〝]+', '', re.sub(r'[（(][^）)]*[）)]?$', '', nm))
            cur['f'].append((ALT.match(x)[1], S.name(re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', nm.replace('〜', '~'))).replace('~', '〜')), re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', g)).strip()))
        elif len(cur['f']) == 1 and not cur['r'] and RES.match(unicodedata.normalize('NFKC', x)):
            cur['r'] = x
    flush()
    return e, rows


def lines(page):
    return S.lines(page)


def main():
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    got = []
    if files:
        for p in files:
            ev = int(re.search(r'ev_(\d+)', p)[1])
            e, rows = parse(open(p, encoding='utf-8').read().split('\n'), ev)
            if rows:
                got.append((e, rows))
    else:
        evs = sorted({int(x) for x in re.findall(r'page_id=27&(?:amp;|#038;)?ev=(\d+)', S.get(TOP))})
        for ev in evs if '--all' in sys.argv else evs[-3:]:
            e, rows = parse(lines(S.get(TOP + '&ev=%d' % ev)), ev)
            if rows:   # 中止の大会は試合が無い
                got.append((e, rows))
            time.sleep(1)
    save(OUT, got)


if __name__ == '__main__':
    main()
