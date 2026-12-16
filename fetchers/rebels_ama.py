"""アマチュアREBELS（BLOW-CUP）の旧公式サイトの試合結果（2015年5月〜2019年7月。作業A 126回目。一度だけ）。

読む所：http://www.rebels.jp/detail.php?category=NEWS&s=0&e=600 （ニュース559件が1ページに全部出る。2015年5月より前は無い）
書く所：data/mh_rebels_ama/events.tsv・bouts.tsv（団体 rebels_ama）
記事の形：アマチュアREBELS／[7.21]AMATEUR REBELS／公開日：…／2019年7月21日(日)に新木場Studio Coastで行われました…／会場：…／
  第１試合／アダルト67㎏契約 クラスC／× 宮崎 暁夢（クロスポイント吉祥寺）／○ 本山 恭平（スクランブル渋谷）／判定0-3（「判定0-0 延長0-3」「KO 2R 1'16」）
使い方: python3 fetchers/rebels_ama.py 保存したページ
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S
from mondomuyou import save
from rise_nova import fighter, z

OUT = os.path.join(S.ROOT, 'data', 'mh_rebels_ama')
URL = 'http://www.rebels.jp/detail.php?category=NEWS'
WIN1 = {'2015-05-10'}   # 点をいつも勝った方から書いているページ（印は正しい。どの試合も「判定3-0」で、右の選手が勝っている試合も同じ）
VEN = [('新木場', '東京・新木場Studio Coast'), ('ディファ', '東京・ディファ有明'), ('新宿FACE', '東京・新宿FACE'), ('吉祥寺', '東京都武蔵野市・クロスポイント吉祥寺'), ('日比谷', '東京・日比谷公園')]


def result(r, w):
    r = z(r).replace('−', '-').replace('ー', '-')
    if re.search('無効|ノーコンテスト', r):
        return 'nc', 'ノーコンテスト', '', ''
    ko = re.search('TKO|KO|反則|失格|棄権', r)
    ext = '延長' if '延長' in r else ''
    ps = re.findall(r'(\d)\s*-\s*(\d)', r)
    if ko:
        q = re.search(r"(\d)\s*R\s*(?:(\d+)\s*['’′分]\s*(\d+)?)?", r)
        return w, ext + ('TKO（棄権）' if ko[0] == '棄権' else ko[0]), q[1] if q else '', '%d:%02d' % (int(q[2]), int(q[3] or 0)) if q and q[2] and int(q[3] or 0) < 60 else ''
    if not ps:
        return w, '引き分け' if w == 'draw' else '判定' if '判定' in r else '', '', ''
    a, b = sorted(map(int, ps[-1]), reverse=True)
    p = '%d-%d' % (a, b)
    return w, '引き分け（%s判定%s）' % (ext, p) if w == 'draw' else ext + '判定' + p, '', ''


def parse(ls):
    at = [i for i, x in enumerate(ls) if x.startswith('公開日')]
    out = []
    for n, i in enumerate(at):
        body = ls[i:at[n + 1] - 2 if n + 1 < len(at) else len(ls)]
        if not re.search('AMATEUR|アマチュア|BLOW-CUP', ls[i - 1] + ls[i - 2]) or sum(bool(re.match('^[○×△◎●]', x)) for x in body) < 4:
            continue
        d = re.search(r'開催日\s*[:：]\s*(20\d\d)年(\d+)月(\d+)日', ' '.join(body[:12]))
        v = next((x for x in body[:14] if re.match('^会場', x)), '')
        no = re.search(r'BLOW-CUP\.(\d+)', ls[i - 1])
        date = '%s-%02d-%02d' % (d[1], int(d[2]), int(d[3]))
        e = {'sb_id': date.replace('-', ''), 'date': date, 'name': 'アマチュアREBELS' + ('「BLOW-CUP.%s」' % no[1] if no else ''), 'venue': next((b for a, b in VEN if a in v), ''), 'url': URL}
        rows, k = [], 0
        while k < len(body):
            m = re.match(r'^第\s*(\d+)\s*試合\s*(.*)$', z(body[k]))
            k += 1
            if not m:
                continue
            seg = []
            while k < len(body) and not re.match(r'^第\s*\d+\s*試合', z(body[k])) and len(seg) < 6:
                seg.append(body[k])
                k += 1
            f = [x for x in (fighter(re.sub('^◎', '○', z(re.sub(r'\s*※.*$', '', x)))) for x in seg if re.match('^[○×△◎●〇◯]', x)) if x]
            if len(f) < 2 and 'ノーコンテスト' in ' '.join(seg):
                g = [fighter('△' + z(re.sub(r'\s*※.*$', '', x))) for x in seg if re.search(r'（.+）', x)]
                f = [('△',) + tuple(x[1:]) for x in g if x][:2]
            if re.search('中止|不戦|エキシ', ' '.join(seg)) or len(f) < 2:
                if not re.search('中止|不戦|エキシ', ' '.join(seg)):
                    print('読めない', date, m[0], seg)
                continue
            t = z(next((x for x in seg if not re.match('^[○×△◎●〇◯]', x)), '') if not re.match('^[○×△◎●〇◯]', seg[0]) else m[2])
            li = max(j for j, x in enumerate(seg) if re.match('^[○×△◎●〇◯]', x) or re.search('（.+）', x))
            r = seg[li + 1] if len(seg) > li + 1 else ''
            (m1, n1, g1), (m2, n2, g2) = f[:2]
            w = 'draw' if m1 == m2 == '△' else '1' if (m1, m2) == ('○', '×') else '2' if (m1, m2) == ('×', '○') else ''
            if not w:
                print('印が合わない', date, m[0], seg)
                continue
            w, me, rd, tm = result(r, w)
            q = re.findall(r'(\d)\s*-\s*(\d)', z(r))
            if q and w in ('1', '2') and date not in WIN1 and q[-1][0] != q[-1][1] and (q[-1][0] > q[-1][1]) != (w == '1'):
                print('印と点が合わない（勝者を空に）', date, m[0], seg)
                w, me = '', '判定'
            rows.append({'sb_id': e['sb_id'], 'match_no': m[1], 'label': '', 'title': t, 'fighter1': n1, 'gym1': g1, 'fighter2': n2, 'gym2': g2, 'winner': w, 'method': me, 'round': rd, 'time': tm, 'video': '', 'rule': 'アマチュア（立ち技）'})
        print(date, e['name'], e['venue'], len(rows))
        if rows:
            out.append((e, rows))
    return out


if __name__ == '__main__':
    save(OUT, parse(S.lines(open(sys.argv[1], encoding='utf-8', errors='replace').read())))
