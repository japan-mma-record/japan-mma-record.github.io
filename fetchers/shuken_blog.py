"""蹴拳（エスジムの蹴拳プロモーション、2011〜2018年）の主催者の公式ブログ（ameblo.jp/sgymstaff）の「試合結果」の記事を読む（作業A 125回目。手で一度だけ）。

プロの大会 → data/mh_shuken/（団体 shuken）、アマチュア大会 → data/mh_shuken_ama/（団体 shuken_ama）、ほかの主催の大会（FG・NJKF EXPLOSION.31 など）は BOOK の団体へ。
記事の形：「第1試合 54kg Bクラス」のあとに「×山口 真司」「（エスジム小杉）」「判定 0-3」「◯阿部 芳昭」「（レンジャー品川）」。勝者は○×の印だけで決める（印が合わない試合は入れない）。

使い方: python3 fetchers/shuken_blog.py <記事の本文（番号.txt。1行目は記事の日付）のフォルダ> [--write]
"""
import csv
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G, D, K, N, O = '東京・ゴールドジムサウス東京アネックス', '東京・ディファ有明', '東京・後楽園ホール', '静岡・プラサヴェルデ沼津', '東京・大森ゴールドジム'
AMA, PRO = 'アマチュア（立ち技）', 'キック'
# (出す先のフォルダ, 日付, 大会名, 会場, 記事の番号…)
BOOK = [
    ('mh_shuken_ama', '2011-09-25', '蹴拳アマチュアファイト Vol.Ⅲ', G, '11028826413'),
    ('mh_shuken_ama', '2011-11-27', '蹴拳アマチュアファイト Vol.Ⅳ', G, '11093813155 11094260959'),
    ('mh_shuken_ama', '2012-03-04', '蹴拳アマチュアファイト Vol.Ⅴ', G, '11182623630 11182669113'),
    ('mh_shuken_ama', '2012-09-30', '蹴拳Ⅶアマチュアファイト', G, '11367453915 11367456949 11367482923 11367533358'),
    ('mh_shuken_ama', '2012-11-25', '蹴拳Ⅷアマチュアファイト', G, '11412496614 11412512638'),
    ('mh_shuken_ama', '2013-01-20', 'M-1×蹴拳合同アマチュア大会 一般の部', G, '11453037804 11453048207'),
    ('mh_shuken_ama', '2013-07-28', '蹴拳XIアマチュア大会', G, '11581539242 11581582787 11581662387'),
    ('mh_shuken_ama', '2013-09-01', '蹴拳XⅡアマチュア大会', G, '11604248957'),
    ('mh_ajak', '2013-11-24', 'All Japan アマチュアKick 3', G, '11711113886 11711150368'),
    ('mh_shuken_ama', '2014-02-23', '蹴拳16 アマチュア大会', O, '11779612346 11779652778 11779676693'),
    ('mh_shuken_ama', '2014-05-25', '蹴拳アマチュア大会（2014年5月25日）', O, '11860507286 11860827661'),
    ('mh_shuken_ama', '2014-09-28', '蹴拳20 アマチュア大会', O, '11931405899'),
    ('mh_shuken_ama', '2014-11-30', '蹴拳アマチュア大会（2014年11月30日）', O, '11958789284'),
    ('mh_shuken_ama', '2015-01-31', '蹴拳24 アマチュア大会', D, '11983793034 11983806848'),
    ('mh_shuken_ama', '2015-05-31', '蹴拳アマチュア大会（2015年5月31日）', O, '12033200041'),
    ('mh_shuken_ama', '2015-08-30', '蹴拳アマチュア大会（2015年8月30日）', O, '12067899657'),
    ('mh_shuken_ama', '2015-10-25', '蹴拳27 アマチュア大会', D, '12091728323 12091728935 12091729623'),
    ('mh_shuken_ama', '2015-12-06', '蹴拳28 アマチュア大会', O, '12103286473 12104947894'),
    ('mh_shuken_ama', '2016-02-11', '蹴拳30 アマチュア大会', D, '12127474340 12127474720 12127475620'),
    ('mh_shuken_ama', '2016-03-27', '蹴拳アマチュア大会（2016年3月27日）', O, '12143644376 12144188272'),
    ('mh_shuken_ama', '2016-05-01', '蹴拳31 アマチュア大会', D, '12155754063 12156025988'),
    ('mh_shuken_ama', '2016-10-16', '蹴拳32 アマチュア大会', D, '12210203824'),
    ('mh_shuken_ama', '2016-11-27', '蹴拳アマチュアグランプリ', O, '12223331041 12223921735'),
    ('mh_shuken_ama', '2017-01-29', '蹴拳34 アマチュア大会', D, '12242637019 12243354234'),
    ('mh_shuken_ama', '2017-03-12', '蹴拳アマチュア大会（2017年3月12日）', O, '12255625827'),
    ('mh_shuken_ama', '2017-04-30', '蹴拳35 アマチュア大会', D, '12271683968'),
    ('mh_shuken_ama', '2017-10-22', '蹴拳36 アマチュア大会', D, '12323635062 12323641755 12323645603'),
    ('mh_shuken_ama', '2018-04-29', '蹴拳38 アマチュア大会', '東京・新宿FACE', '12372528026 12373238505'),
    ('mh_shuken_ama', '2018-09-02', '蹴拳CONNECT アマチュア大会', O, '12402433883 12402491274 12402751468'),
    ('mh_shuken_ama', '2015-04-12', '新格闘技イベントFG アマチュア大会', '東京・代々木第二体育館', '12014848549'),
    ('mh_njkf_explosion31', '2022-05-21', 'NJKF EXPLOSION.31', '神奈川・カルッツかわさき', '12744493276 12744499629 12744503922'),
    
    
    
    ('mh_shuken', '2014-02-23', '蹴拳16 Legend of Daddy 5', O, '11780826763'), 
    ('mh_shuken', '2014-07-26', '蹴拳19', '長野・信州スカイパークメインアリーナ', '11901480726'), 
    
    ('mh_shuken', '2015-12-06', '蹴拳28', O, '12103918538'), 
]
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
MARK = '○×△'
HEAD = re.compile(r'^\W{0,4}第\s*(\d+)\s*(?:試合(?!\s*の?勝者)|(?=\s*\d+\s*(?:kg|[A-C]))|\s+(?=Jr))\s*(.*)$')
SKIP = re.compile(r'選手.*(?:おめでとう|勝利|敗|ファイト|突破|進出|残念)|おめでとう|ナイスファイト|^\[photo|ありがとう|応援|お疲れ')


def norm(s):
    s = unicodedata.normalize('NFKC', s).replace('️', '')
    s = re.sub(r'[◯〇◎⚪⭕]', '○', s)
    s = re.sub(r'[✕✖●☓❌]', '×', s)
    s = re.sub('[▲]', '△', s)
    return re.sub(r'\s+', ' ', s).strip()


def name(s):
    s = re.sub(r'\s*(?:※.*|\*.*)$', '', s).strip(' 　・')
    return re.sub(r'(?<=[一-龥ぁ-んァ-ヶ々ー])\s+(?=[一-龥ぁ-んァ-ヶ々])', '', s)


def gym(g):
    for p in re.split('/', g):
        p = re.sub(r'\)?※.*$', '', p).strip()
        if p and not re.search(r'\d位|王者|^タイ$|^中国$|^韓国$|準優勝|優勝|代表$|^フリー$', p):
            return p
    return ''


def result(t, w):
    """決まり手の文 → (method, round, time)。t は2人の行の間と後ろの文"""
    t = norm(t)
    r = re.search(r'(\d)\s*R', t)
    ko = re.search(r'T\s*KO|KO', t)
    tm = re.search(r'(\d)\s*(?:分|:|\'|´)\s*(\d\d)(?!\d)', t)
    s = [(int(a), int(b)) for a, b in re.findall(r'(?<![\d-])([0-3])\s*-\s*([0-3])(?![\d-])', t)]
    if ko and w != 'draw':
        rd = re.search(r'(\d)\s*R(?:\s*\d\s*(?:分|:|\'|´)\s*\d\d\s*秒?)?\s*(?:で)?\s*T?KO|T?KO\s*(?:勝ち|負け)?\s*\(?\s*(\d)\s*R', t) or r
        return ('TKO' if 'T' in ko[0] else 'KO'), (next((g for g in rd.groups() if g), '') if rd else ''), (f'{tm[1]}:{tm[2]}' if tm else '')
    if w == 'draw':
        return (f'判定{max(s[-1])}-{min(s[-1])}' if s and max(s[-1]) < 2 else '引き分け'), '', ''
    if re.search(r'反則|失格', t):
        return '反則', '', ''
    ex = '延長' in t
    if s and max(s[-1]) >= 2:
        return ('延長判定' if ex else '判定') + f'{max(s[-1])}-{min(s[-1])}', '', ''
    if tm and r and '判定' not in t:
        return 'KO' if 'KO' in t else '', r[1], f'{tm[1]}:{tm[2]}'
    j = [(int(a), int(b)) for a, b in re.findall(r'(?<!\d)(2\d|30)-(2\d|30)(?!\d)', t)]
    if len(j) == 3 and '判定' not in t:   # 判定の採点だけが書かれている
        a, b = sum(x > y for x, y in j), sum(x < y for x, y in j)
        if max(a, b) >= 2 and (w == '1') == (a > b):
            return f'判定{max(a, b)}-{min(a, b)}', '', ''
    return ('延長判定' if ex else '判定' if '判定' in t else ''), '', ''


def parse(txt):
    out, blk = [], None
    for x in txt.split('\n')[1:]:
        x = re.sub(r'^メインイベント(?=\s*70kg契約3分3R)', '第6試合 メインイベント ', norm(x))   # 蹴拳28 の一番上だけ番号が無い
        if not x:
            continue
        m = HEAD.match(x)
        if m:
            blk = {'no': m[1], 'head': m[2], 'L': []}
            out.append(blk)
        elif blk is not None:
            if re.match(r'^(?:ブログトップ|コメント|次回|【次回|ご来場|主催)', x):
                blk = None
                continue
            blk['L'].append(x)
    rows = []
    for b in out:
        f, rest = [], []
        head = b['head']
        L = []
        for x in b['L']:
            if re.search(r'VS', x) and not x.startswith('VS') and len(re.findall(r'\(', x)) >= 2:
                L += re.split(r'\s*VS\s*', x)
            else:
                L.append(x)
        for x in L:
            m = re.match(rf'^\s*([{MARK}])\s*([^()]+?)\s*(?:\((.*?)\)?)?\s*$', x)
            if m and len(m[2]) < 30:
                f.append([m[1], name(m[2]), m[3] or ''])
                continue
            m = re.match(r'^\((.*?)\)?$', x)
            if m and f and not f[-1][2]:
                f[-1][2] = m[1]
                continue
            if SKIP.search(x):
                continue
            rest.append(x)
        if not f and not rest:
            continue
        if len(f) == 1:   # 片方にだけ印が付いている試合：もう1人は「名前 (所属)」か、次の行が「(所属)」の行
            i1 = next(i for i, x in enumerate(L) if re.match(rf'^[{MARK}]', x))
            c = []
            for i, x in enumerate(L):
                m = re.match(r'^([^()]{2,24}?)\s*\(([^()]*)\)$', x)
                if SKIP.search(x) or re.match(rf'^[{MARK}(]', x):
                    continue
                if m and not re.search(r'判定|KO|kg|\dR', m[1]):
                    c.append((i, name(m[1]), m[2]))
                elif i + 1 < len(L) and re.match(r'^\([^()]*\)?$', L[i + 1]) and not re.search(r'判定|KO|kg|\dR', x) and len(x) < 24:
                    c.append((i, name(x), L[i + 1].strip('()')))
            if len(c) == 1:
                o = [{'○': '×', '×': '○', '△': '△'}[f[0][0]], c[0][1], c[0][2]]
                f = [o, f[0]] if c[0][0] < i1 else [f[0], o]
                if not f[0][2] or not f[1][2]:
                    f = f[:1]
        t = ' '.join(rest)
        if re.search(r'エキシ|勝敗[なし無]|中止|不戦', head + t):
            continue
        if len(f) != 2:
            print('  読めない', b['no'], head[:30], '|', ' / '.join(b['L'])[:110])
            continue
        k = f[0][0] + f[1][0]
        w = {'○×': '1', '×○': '2', '△△': 'draw'}.get(k)
        if not w or not f[0][1] or not f[1][1]:
            print('  印が合わない', b['no'], f)
            continue
        me, rd, tm = result(t, w)
        tt = re.sub(r'\s*(?:【.*|★)$', '', head)
        rows.append({'label': f"第{b['no']}試合", 'title': tt.strip(), 'fighter1': f[0][1], 'gym1': gym(f[0][2]), 'fighter2': f[1][1], 'gym2': gym(f[1][2]), 'winner': w, 'method': me, 'round': rd, 'time': tm, 'video': ''})
    return rows


def main():
    src = sys.argv[1]
    by = {}
    for folder, d, n, v, ids in BOOK:
        rows, seen = [], set()
        for k in ids.split():
            for r in parse(open(os.path.join(src, k + '.txt'), encoding='utf-8').read()):
                q = (r['fighter1'], r['fighter2'], r['title'])
                if q not in seen:
                    seen.add(q)
                    rows.append(r)
        sid = d.replace('-', '')
        rule = PRO if folder == 'mh_shuken' else AMA
        for r in rows:
            r['rule'] = rule
        rows.sort(key=lambda r: int(re.search(r'\d+', r['label'])[0]))
        by.setdefault(folder, []).append(({'sb_id': sid, 'date': d, 'name': n, 'venue': v, 'url': f'https://ameblo.jp/sgymstaff/entry-{ids.split()[0]}.html'}, rows))
        print('##', folder, d, n, len(rows))
        if '-v' in sys.argv:
            for r in rows:
                print('   ', r['label'], '|', r['title'], '|', r['fighter1'], f"<{r['gym1']}>", r['winner'], r['fighter2'], f"<{r['gym2']}>", '|', r['method'], r['round'], r['time'])
    if '--write' not in sys.argv:
        return
    for folder, evs in by.items():
        p = os.path.join(ROOT, 'data', folder)
        os.makedirs(p, exist_ok=True)
        for fn, cols, rs in (('events.tsv', EV, [e for e, r in evs if r]), ('bouts.tsv', BT, [dict(b, sb_id=e['sb_id'], match_no=str(i)) for e, r in evs for i, b in enumerate(r, 1)])):
            with open(os.path.join(p, fn), 'w', encoding='utf-8', newline='') as fp:
                w = csv.DictWriter(fp, cols, delimiter='\t', lineterminator='\n')
                w.writeheader()
                w.writerows(rs)
        print(folder, len(evs), sum(len(r) for e, r in evs))


if __name__ == '__main__':
    main()
