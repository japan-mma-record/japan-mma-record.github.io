"""T.B.NATION CUP（大阪・大東のアマチュアキック）の公式サイトの昔の結果の PDF（第3・4・6〜12回、2017〜2019年）を一度だけ取り込む（作業A 127回目）。

第15回（2020年）からは週刊ファイトの記事で入っている（data/mh_fs_tbnation。fetchers/miruhon.py）。公式の一覧は https://tb-na.com/tbnc.html（Shift_JIS）。
第5回（2017年11月26日）は結果が画像（/img/20171126_2.jpg）、第1・2回は結果が無い、第13・14・19回は中止。
形は3つ：①表（「１試合目 -20kg D １分 2R 名前 かな ☆1（ジム）VS 名前 かな（ジム）」の次の行に「3-0」「赤KO勝利」「○3-0×」）、②縦（「第1試合」「×名前(ジム)」「○名前(ジム)★1」「(0-3)」）、③タイトルマッチの行。
点は「赤-青」の順。1-0・0-1・1-1・0-0 は引き分け（○×の書かれた回で確かめた）。○×と点が合わない試合は勝者を空にする。
使い方: python3 fetchers/tbnation_off.py フォルダ（index.txt と 番号.html＝PDF）→ data/mh_tbnation_off/
"""
import os
import re
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_tbnation_off')
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
FILES = {'12th_tbc_result.pdf': (12, '2019-12-29', '大阪・アクティブスクウェア大東'), '20190825_tbc_match_result.pdf': (11, '2019-08-25', '大阪・アクティブスクウェア大東'),
         '20190526_tbc_result.pdf': (10, '2019-05-26', '大阪・アクティブスクウェア大東'), '20170127_tbc_result.pdf': (9, '2019-01-27', '大阪・アクティブスクウェア大東'),
         '20180916_winner.pdf': (8, '2018-09-16', '大阪・大東市 いいもりぷらざ'), '20180624_result.pdf': (7, '2018-06-24', '大阪・大東市 いいもりぷらざ'),
         '201804015_result.pdf': (6, '2018-04-15', '大阪・大東市 いいもりぷらざ'), 'result.pdf': (4, '2017-06-04', '大阪・大東市 いいもりぷらざ'),
         'match-result.pdf': (3, '2017-02-26', '大阪・T.B.NATIONジム内特設リング')}
K = r'[ぁ-ゖー゛]+'


def fighter(s, kana):
    """「○ 永田奨栞 ながたそうし ★1 ( T.B.NATION )」→ (印, 名前, ジム)"""
    s = re.sub(r'\d?[☆★]\s*\d?', ' ', s).strip()
    m = re.match(r'^([○×△]?)\s*(.+?)\s*\(\s*(.*?)\s*(?:\)\s*\S*.*)?$', s)
    if not m or not m[3]:
        return None
    n = m[2].strip()
    if kana:
        x = re.match(r'^(.*\S)\s+%s(?:\s+%s)?$' % (K, K), n)
        n = x[1] if x else n
    n = re.sub(r'\s+', '', n)
    if re.search(r'試合無|調整中|未定', n) or not n:
        return None
    g = re.sub(r'\s+', ' ', m[3]).strip()
    return m[1], n, '' if g in ('NO NAME',) else g


def result(x):
    """→ (決まり手, R, 点赤, 点青, 勝った角)"""
    t = x.replace(' ', '').replace('ー', '-').replace('‐', '-').replace('−', '-')
    c = '1' if t.startswith('赤') else '2' if t.startswith('青') else ''
    m = re.search(r'(\d)R(T?KO)', t)
    if m:
        return m[2], m[1], None, None, c
    m = re.search(r'T?KO', t)
    if m:
        return m[0], '', None, None, c
    m = re.search(r'(\d)-(\d)', t)
    if m:
        return 'S', '', int(m[1]), int(m[2]), ''
    if re.search(r'ドロー|引き?分', t):
        return '引き分け', '', None, None, 'draw'
    if c and '勝' in t:
        return '', '', None, None, c
    return None


def bout(no, label, f1, f2, res, dur):
    if not f1 or not f2 or f1[1] == f2[1]:
        return None
    if not res:                                            # 第9回（2019年1月27日）の9試合目からは点が書かれていない（○×だけ）
        if (f1[0], f2[0]) not in (('○', '×'), ('×', '○'), ('△', '△')):
            return None
        res = ('引き分け' if f1[0] == '△' else '', '', None, None, 'draw' if f1[0] == '△' else '')
    meth, r, a, b, c = res
    mk = {('○', '×'): '1', ('×', '○'): '2', ('△', '△'): 'draw', ('○', ''): '1', ('×', ''): '2', ('', '○'): '2', ('', '×'): '1'}.get((f1[0], f2[0]), '' if not f1[0] and not f2[0] else '?')
    tm = ''
    if meth == 'S':
        hi = max(a, b)
        w = 'draw' if hi < 2 else '1' if a > b else '2'
        meth = '判定%d-%d' % (hi, min(a, b))
        if w == 'draw':
            meth = '引き分け（%s）' % meth
        if dur:
            r, tm = dur
    else:
        w = c or mk
    if mk and w != mk:
        w = '?'
    return [no, label, '', f1[1], f1[2], f2[1], f2[2], '' if w == '?' else w, meth, r, tm, '', 'アマチュア（立ち技）']


def dur(s):
    m = re.search(r'(\d)分(半|30秒)?\s*(\d)\s*(?:R|ラウンド)(?!.*延長)', s)
    return (m[3], '%s:%s' % (m[1], '30' if m[2] else '00')) if m else None


def parse(txt, kana):
    ls = [re.sub(r'\s+', ' ', x).strip() for x in unicodedata.normalize('NFKC', txt).replace('◎', '○').replace('〇', '○').replace('◯', '○').split('\n')]
    ls = [x for x in ls if x]
    out, bad, title = [], [], 900
    for i, x in enumerate(ls):
        nx = ls[i + 1] if i + 1 < len(ls) else ''
        m = re.match(r'^(?:\S+ )?(?:\S*\d+オンス )?(\d+(?:\.\d)?)試合目 (.*?)(\d分 ?半? ?\d ?R) ?(.*)$', x)
        if m and re.search(r'VS', m[4]):
            a, b = re.split(r'\s*VS\s*', m[4], maxsplit=1)
            no = m[1] if '.' not in m[1] else '800'
            r = bout(no, m[2].strip(), fighter(a, kana), fighter(b, kana), result(nx), dur(m[3]))
        elif re.match(r'^(?:\S+ )?(?:\d+オンス )?\S*級 ', x) and x.count('(') == 2:
            m = re.match(r'^(?:ヘッドギア )?(?:\d+オンス )?(\S*級) (?:(\d分\dR)(?:延長\d分)? )?(.*)$', x)
            if not m:
                continue
            q = re.sub(r'(?:^| )[小中高]\d(?= )', ' ', m[3])
            s = re.split(r'\s*VS\s*|(?<=\))\s+(?=[○×△])', q, maxsplit=1)
            if len(s) != 2:
                bad.append(x)
                continue
            title += 1
            r = bout(str(title), m[1] + 'タイトルマッチ', fighter(s[0], kana), fighter(s[1], kana), result(nx), None)
        elif re.match(r'^第\d+試合', x):
            m = re.match(r'^第(\d+)試合 ?(?:\d+:\d+~\d+:\d+ )?(.*?)(\d分.*)?$', x)
            fs, res = [], None
            for y in ls[i + 1:i + 5]:
                if re.match(r'^第\d+試合', y):
                    break
                if y[0] in '○×△' and len(fs) < 2:
                    fs.append(fighter(y, kana))
                elif len(fs) == 2 and res is None:
                    res = result(y)
            r = bout(m[1], m[2].strip(), fs[0], fs[1], res, dur(m[3] or '')) if len(fs) == 2 else None
        else:
            continue
        if r:
            out.append(r)
        else:
            bad.append(x + ' / ' + nx)
    return out, bad


def main(d):
    E, B = [], []
    for l in open(os.path.join(d, 'index.txt')):
        n, code, _, u = l.split()
        f = u.split('/')[-1]
        if code != '200' or f not in FILES:
            continue
        no, date, venue = FILES[f]
        txt = subprocess.run(['pdftotext', '-layout', os.path.join(d, n + '.html'), '-'], capture_output=True, text=True).stdout
        bs, bad = parse(txt, no not in (3, 4, 6))
        sid = date.replace('-', '')
        E.append([sid, date, '第%d回T.B.NATION CUP！アマチュアキックボクシング大会' % no, venue, u])
        B += [[sid] + b for b in bs]
        print(no, date, len(bs), '読めない', len(bad))
        for x in bad[:12]:
            print('   ', x[:170])
    os.makedirs(OUT, exist_ok=True)
    for fn, c, rows in (('events.tsv', EV, sorted(E)), ('bouts.tsv', BT, sorted(B, key=lambda b: (b[0], int(b[1]))))):
        open(os.path.join(OUT, fn), 'w', encoding='utf-8').write(''.join('\t'.join(r) + '\n' for r in [c] + rows))


if __name__ == '__main__':
    main(sys.argv[1])
