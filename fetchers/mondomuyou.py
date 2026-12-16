"""大阪のアマチュアキックボクシング大会「問答無用」（NKB 日本キックボクシング連盟のアマチュア大会）の公式サイトの試合結果を自動で取り込む（作業E 14回目）。

読む所：https://mondomuyou.com/result/ （第76回から今まで）・/result/index02.html（第73〜75回）。どちらも1ページに全部の試合が載っている
書く所：data/mh_mondo_muyou/events.tsv・bouts.tsv（mh_* と同じ形）。大会の番号は日付。
ページの形（1行ずつ）：
  第50試合一般 ミドル ／ × ／ 大林　寛仁 ／ （フリー） ／ 1R TKO ／ ◎ ／ 井手本　孟 ／ （ファーストクラス ／ トレーナーズ）
  第4試合キッズ スーパーフェザー ／ 3 ／ ○ ／ 元谷　飛馬 ／ （SRKジム） ／ 0 ／ × ／ 田中こうだい ／ （エスペランサ）
  数字はその選手を勝ちとした審判の数。◎＝KO・TKO勝ち ○＝判定勝ち △＝引き分け ×＝負け
王者決定戦・1dayトーナメントの結果は別の PDF（絵のトーナメント表）なので、ここでは読まない。

使い方: python3 fetchers/mondomuyou.py [保存したページのファイル…]
"""
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seiiki as S

OUT = os.path.join(S.ROOT, 'data', 'mh_mondo_muyou')
URLS = ['https://mondomuyou.com/result/', 'https://mondomuyou.com/result/index02.html']
HEAD = re.compile(r'^第\s*(\d+)\s*[試合]+\s*(.*)$')


def parse(ls, url):
    """1ページの行を読み、[(大会, 試合の一覧)] を返す"""
    ls = [re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x).strip() for x in ls]
    ls = [x for x in ls if x]
    ds = [i for i, x in enumerate(ls) if x.startswith('［開催日］')]
    out = []
    for n, i in enumerate(ds):
        d = re.search(r'(\d{4})年(\d+)月(\d+)日', unicodedata.normalize('NFKC', ls[i]))
        if not d:
            continue
        j = i
        while j > 0 and ls[j - 1] != '試合結果' and i - j < 5 and not re.match(r'^（|^[◎○×△]', ls[j - 1]):
            j -= 1
        nm = re.sub(r'\s+', ' ', ' '.join(ls[j:i])).strip()
        nm = re.sub(r'-?問答無用 ?THE ?WARS ?(\d*)-?', r'問答無用 THE WARS \1 ', nm)
        if re.fullmatch(r'第\d+回問答無用', nm):
            nm = '問答無用 ' + nm[:-4]
        end = ds[n + 1] if n + 1 < len(ds) else len(ls)
        day = '%04d-%02d-%02d' % tuple(int(v) for v in d.groups())
        ven = next((re.sub(r'^［場所］\s*(?:大阪\s*)?', '', x) for x in ls[i:i + 4] if x.startswith('［場所］')), '')
        ven = '大阪・' + re.sub(r'(?i)^176 ?box$', '176BOX', re.sub(r'\s+', ' ', ven)) if ven else ''
        rows, cur = [], None
        for x in ls[i + 1:end] + ['第0試合']:
            if x in ('RESULT', '試合結果'):
                x = '第0試合'
            h = HEAD.match(x)
            if h:
                if cur and cur['f']:
                    rows.append(cur)
                cur = {'no': h[1], 't': [h[2]] if h[2] else [], 'f': [], 'sc': None, 'ko': ''}
                if h[1] == '0':
                    cur = None
                continue
            if not cur:
                continue
            f = cur['f']
            y = unicodedata.normalize('NFKC', x)
            if re.fullmatch(r'[0-3]|-', y):
                cur['sc'] = y
            elif re.match(r'^(?:延長)?\d?\s*R?\s*T?KO|^\d\s*R\b|反則|失格|棄権|ドクター', y):
                cur['ko'] = y
            elif re.fullmatch(r'[◎○〇×△]', x):
                f.append([x, '', None, cur['sc']])
                cur['sc'] = None
            elif f and f[-1][2] is None and x[0] in '（(':
                f[-1][2] = x[1:]
            elif f and f[-1][1] == '':
                m = re.match(r'^([^（(]+)[（(](.+)$', x)
                f[-1][1] = m[1] if m else x
                if m:
                    f[-1][2] = m[2]
            elif f and f[-1][2] is not None and not re.search(r'[）)]$', f[-1][2]):
                f[-1][2] += (' ' if re.search(r'[A-Za-z]$', f[-1][2]) and re.match('[A-Za-z]', x) else '') + x
            elif f and f[-1][2] is None:   # 2行に分かれた名前（「ニヤウト」「タイン」）
                f[-1][1] += ' ' + x
            elif not f:
                cur['t'].append(x)
        res = []
        for c in rows:
            if len(c['f']) != 2:
                print('読めない試合', day, c)
                continue
            (m1, n1, g1, s1), (m2, n2, g2, s2) = c['f']
            W = '◎○〇'
            w = 'draw' if m1 == m2 == '△' else '1' if m1 in W and m2 == '×' else '2' if m2 in W and m1 == '×' else ''
            if not w:
                print('勝敗の印が合わない', day, c)
                continue
            p = None
            if s1 and s2 and '-' not in (s1, s2):
                a, b = int(s1), int(s2)
                if w == '1' and a < b or w == '2' and b < a:
                    print('印と点が合わない（勝者を空にする）', day, c)
                    w = ''
                p = '%d-%d' % (max(a, b), min(a, b))
            k = c['ko']
            rd = ''
            if k:
                q = re.search(r'(\d)\s*R', k)
                rd = q[1] if q else ''
                q = re.search('TKO|KO|反則|失格|棄権', k)
                meth = ('延長' if '延長' in k else '') + (q[0] if q else '')
            elif w == 'draw':
                meth = '引き分け' + ('（判定%s）' % p if p else '')
            else:
                meth = '判定' + (p or '')
            t = re.sub(r'\s+', ' ', ' '.join(c['t'])).strip()
            t = re.sub(r'(フライ|バンタム|フェザー|ライト|ウェルター|ミドル|クルーザー|ヘビー|ミニマム|アトム|ピン|ストロー)(?=\s|$)', r'\1級', t).replace('級級', '級')
            t = re.sub(r'級\s*―?\s*(?=\d)', '級 ', t)
            g = lambda s: re.sub(r'(?i)(boxing)(gym)', r'\1 \2', re.sub(r'(?<=[ァ-ヶー]) (?=[ァ-ヶ])', '', re.sub(r'[）)]$', '', re.sub(r'\s+', ' ', s or '')))).strip()
            res.append({'match_no': c['no'], 'label': '', 'title': ('' if 'プロテスト' in t else 'アマチュア ') + t, 'fighter1': S.name(re.sub(r'\s+', ' ', n1)), 'gym1': g(g1), 'fighter2': S.name(re.sub(r'\s+', ' ', n2)),
                        'gym2': g(g2), 'winner': w, 'method': meth, 'round': rd, 'time': '', 'video': '', 'rule': 'アマチュア（立ち技）'})
        sid = day.replace('-', '')
        out.append(({'sb_id': sid, 'date': day, 'name': re.sub(r'\s+', ' ', nm).strip(), 'venue': ven, 'url': url + '#' + sid}, [dict(r, sb_id=sid) for r in res]))
    return out


# 大会の案内の PDF（https://mondomuyou.com/pdf/mondomuyou番号.pdf）の試合時間の表で、ワンマッチが全クラス 2R の大会と、一緒に行われたトーナメントのキッズの階級（決勝に延長があるか、予選が1R なので、その階級には R を入れない）
TWO = {'20230827': '', '20231126': '', '20240212': '', '20240429': '', '20240623': '', '20240922': '', '20241222': 'バンタム スーパーバンタム フェザー スーパーフェザー ライト ウェルター', '20250223': 'フライ バンタム スーパーバンタム フェザー スーパーフェザー',
       '20250629': 'フェザー スーパーフェザー ライト ウェルター スーパーウェルター ミドル', '20250921': 'バンタム スーパーバンタム', '20251221': 'フェザー ウェルター', '20260222': 'スーパーフェザー', '20260419': 'バンタム スーパーバンタム フェザー スーパーフェザー ライト ウェルター',
       '20260621': 'フェザー スーパーフェザー ライト ウェルター スーパーウェルター ミドル'}


def full_round(sid, title, method):
    """判定・引き分けの R（作業B 19回目）。ルール（kactive.jp の「問答無用ルール.pdf」）に「ドローの場合でも延長戦は行わない」とある。時間はクラスごとに違い、結果にクラスが無いので入れない"""
    if sid not in TWO or not re.match('判定|引き分け', method):
        return ''
    if TWO[sid]:
        w = re.search(r'(\S+)級', title)
        if re.search('トーナメント|決勝', title) or not re.search('キッズ|一般|プロテスト', title) or not w and 'キッズ' in title or w and w[1] in TWO[sid].split() and 'キッズ' in title or (sid, w and w[1]) == ('20250921', 'バンタム'):
            return ''
    return '2'


def save(out, got):
    """読んだ大会を前の分と合わせて書く。試合が8割より減った大会は前のままにする"""
    evs = {r['sb_id']: r for r in S.read(os.path.join(out, 'events.tsv'))}
    bts = {}
    for r in S.read(os.path.join(out, 'bouts.tsv')):
        bts.setdefault(r['sb_id'], []).append(r)
    n = 0
    for ev, rows in got:
        if not rows or len(rows) < len(bts.get(ev['sb_id'], [])) * 0.8:
            print('試合が読めない', ev)
            continue
        for r in rows if out == OUT else ():
            r['round'] = r['round'] or full_round(ev['sb_id'], r['title'], r['method'])
        old = evs.get(ev['sb_id']) or {}
        if not ev['venue']:   # 手で足した会場を消さない
            ev['venue'] = old.get('venue') or ''
        evs[ev['sb_id']], bts[ev['sb_id']] = ev, rows
        n += 1
        print(ev['date'], ev['name'], ev['venue'], len(rows))
    if not n:
        sys.exit('1つも読めなかった')
    os.makedirs(out, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: (e['date'], e['sb_id']))
    for p, cols, rs in (('events.tsv', S.EV, order), ('bouts.tsv', S.BT, [r for e in order for r in bts.get(e['sb_id'], [])])):
        with open(os.path.join(out, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rs:
                f.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')


def main():
    if len(sys.argv) > 1:
        got = [x for p in sys.argv[1:] for x in parse(open(p, encoding='utf-8').read().split('\n'), URLS['index02' in p])]
    else:
        got = [x for u in URLS for x in parse(S.lines(S.get(u)), u)]
    save(OUT, got)


if __name__ == '__main__':
    main()
