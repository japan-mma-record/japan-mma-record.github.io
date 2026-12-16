"""ナゴヤファイトフェス（NAGOYA FIGHT FES。名古屋の GSB／ストライキングチャレンジ事務局のアマチュアの立ち技大会）の全試合を、公式サイトの結果の PDF から自動で取り込む（作業E 17回目）。

読む所：https://www.nagoya-fightfes.jp/ の一覧の「20261122nff31.html」「20260125stc99.html」（日付・回・会場）と、そのページの結果の PDF（pdf/nff31dai1buresult.pdf など、第1部〜第3部）。
書く所：data/mh_nff/events.tsv・bouts.tsv（sb_id は回）。
PDF の形は2つ（字の位置で読む）：
  ・26〜29回：「第1試合」の見出し、ルールと階級の行、「名前 カナ ジム × 名前 カナ ジム」、その下に勝った方の側の「〇」と、決まり手（「3-0」「2R1:27TKO」）。
  ・30回〜：左の端に試合番号、ルールの3行、階級、「カナの下にジム」「名前 vs 名前」「カナの下にジム」、その下に「〇」と決まり手。
名前の後ろの①②（その日の何試合目か）は外す。「〇」が無い試合・両方に付いた試合は入れない（ログに出る）。総合・組み技の部があれば見出しのルールで分ける。

使い方: python3 fetchers/nff.py             新しい大会
        python3 fetchers/nff.py フォルダ     保存した PDFを読んで数を出す（調べもの用）
"""
import collections
import glob
import io
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k1_ama as A   # noqa: E402

OUT = os.path.join(A.ROOT, 'data', 'mh_nff')
BASE = 'https://www.nagoya-fightfes.jp/'
N = A.N
CIR = re.compile(r'[①-⑳]|\(\d\)$')


def name(ws):
    if len(ws) > 1 and any(re.search('[一-龥]', w['text']) for w in ws):   # 長いカナの読みが名前のマスにはみ出したもの
        y = max(w['y'] for w in ws)
        ws = [w for w in ws if not (re.fullmatch('[ァ-ヶー]{2,}', N(w['text'])) and w['y'] < y - 1.2)]
    s = CIR.sub('', ''.join(w['text'] for w in ws))
    s = N(s)
    if re.fullmatch(r'[A-Za-z .\'-]+', s):
        s = N(CIR.sub('', ' '.join(w['text'] for w in ws)))
    return s.strip()


def join(ws):
    """ジムのマスの字（2行に分かれていることがある）をつなぐ。1行の終わりで切れた日本語はそのままつなぐ"""
    L = []
    for w in sorted(ws, key=lambda w: (round(w['y'] / 4), w['x0'])):
        if L and abs(L[-1][0] - w['y']) < 4:
            L[-1][1].append(N(w['text']))
        else:
            L.append([w['y'], [N(w['text'])]])
    L = [' '.join(x) for _, x in L]
    s = ''
    for x in L:
        s += (' ' if s and re.search(r'[A-Za-z]$', s) and re.match(r'[A-Z]', x) and not re.search(r'[a-z]$', s) or s and re.search(r'[a-z]$', s) and re.match('[A-Z]', x) else '') + x
    return s.strip()


def result(s):
    s = N(s).replace(' ', '')
    r, t = re.search(r'(\d)R', s), re.search(r'(\d):(\d\d)', s)
    q = re.search(r'(\d)-(\d)', s)
    k = re.search(r'T?KO', s)
    ex = '延長' if re.search('延長|EX', s, re.I) else ''
    if k:
        return k[0], r[1] if r else '', '%s:%s' % t.groups() if t else ''
    if q:
        return ex + '判定%s-%s' % tuple(sorted(q.groups(), reverse=True)), '', ''
    for y in ('反則', '失格', '棄権', '一本', '判定', '優勢'):
        if y in s:
            return y, r[1] if r else '', '%s:%s' % t.groups() if t else ''
    return '', r[1] if r else '', '%s:%s' % t.groups() if t else ''


def full_time(rule, method):
    """判定・引き分けの試合の R・時間。結果の PDF の試合ごとのルール「1分30秒×2R（延長なし）」から。延長のあるルール（「延長1R」）と、延長があるか書いていないものは入れない"""
    s = re.sub(r'\s', '', N(rule))
    q = re.search(r'(\d)分(\d\d)?秒?[×xX*](\d)R[(（]延長な[しＬ]', s)
    if not q or not re.match(r'判定|引き分け', method):
        return '', ''
    return q[3], '%s:%s' % (q[1], q[2] or '00')


def parse_page(p):
    W = p.extract_words(x_tolerance=2, y_tolerance=2)
    for w in W:
        w['y'] = (w['top'] + w['bottom']) / 2
    W.sort(key=lambda w: (w['y'], w['x0']))
    vs = [w for w in W if w['text'] in ('×', 'vs', 'VS', '✕', 'Ｘ', 'x') and 270 < w['x0'] < 430]
    vs = [w for i, w in enumerate(vs) if i == 0 or w['y'] - vs[i - 1]['y'] > 30]
    out, bad = [], []

    def col(lo, hi):   # カナの列の左の端（ページごとに違う）。一番多いもの
        c = collections.Counter(round(min(x)) for x in ([w['x0'] for w in W if -13 < w['y'] - v['y'] < -8 and lo(v) < w['x0'] < hi(v)] for v in vs) if x)
        return c.most_common(1)[0][0] if c else 0
    if any(v['text'].lower() == 'vs' for v in vs):
        gl, gr = col(lambda v: 215, lambda v: v['x0']), col(lambda v: v['x0'] + 20, lambda v: 999)
    for v in vs:
        new = v['text'].lower() == 'vs'
        if new:
            no = next((w for w in W if w['x0'] < 24 and re.fullmatch(r'\d{1,3}', w['text']) and -3 < w['y'] - v['y'] < 22), None)
            rule = ' '.join(N(w['text']) for w in W if 24 < w['x0'] < 215 and -16 < w['y'] - v['y'] < -5)
            cls = ''.join(N(w['text']) for w in W if 212 < w['x0'] < gl - 3 and -14 < w['y'] - v['y'] < 16)
            F = [[w for w in W if a <= w['x0'] < b and -2.5 < w['y'] - v['y'] < 4.5] for a, b in ((gl + 35, v['x0'] - 1), (v['x0'] + 10, gr - 3))]
            G = [[w for w in W if a <= w['x0'] < b and 4.9 < w['y'] - v['y'] < 22] for a, b in ((gl - 3, gl + 62), (gr - 3, 999))]
            R = [w for w in W if 22 < w['y'] - v['y'] < 38]
        else:
            h = [w for w in W if -50 < w['y'] - v['y'] < -15]
            no = next((w for w in h if re.match(r'^第\d+試合', w['text'])), None)
            hy = no['y'] + 13 if no else v['y'] - 22
            rule = ' '.join(N(w['text']) for w in h if abs(w['y'] - hy) < 5 and w['x0'] < 290)
            cls = ''.join(N(w['text']) for w in h if abs(w['y'] - hy) < 5 and w['x0'] > 470)
            B = [w for w in W if -12 < w['y'] - v['y'] < 13 and w is not v]
            F = [[w for w in B if a <= w['x0'] < b] for a, b in ((0, 118), (296, 412))]
            G = [[w for w in B if a <= w['x0'] < b] for a, b in ((199, 284), (494, 600))]
            R = [w for w in W if 13 <= w['y'] - v['y'] < 30]
        f1, f2 = name(F[0]), name(F[1])
        g1, g2 = join(G[0]), join(G[1])
        mk = [w for w in R if A.mk(w['text']) in ('○', '△', '×')]
        rs = ' '.join(w['text'] for w in R if w not in mk)
        o = [w for w in mk if A.mk(w['text']) == '○']
        if re.search('中止|欠場|不戦|棄権|エキシ|ファイト無', N(rs) + rule):
            continue
        me = result(rs)
        win = ('1' if o[0]['x0'] < v['x0'] else '2') if len(o) == 1 else 'draw' if any(A.mk(w['text']) == '△' for w in mk) or re.search('ドロー|引', rs) else ''
        if not win and not o and re.search(r'1-1|0-0', N(rs)):
            win = 'draw'
        if not f1 or not f2 or not win:
            bad.append('%s %s %s | %s %s' % (no and no['text'], f1, f2, rs, len(o)))
            continue
        if win == 'draw':
            me = ('引き分け' + ('（%s）' % me[0] if '-' in me[0] else ''), '', '')
        if not me[1]:
            me = (me[0],) + full_time(rule, me[0])
        rule = re.sub(r'\s*\d分.*$', '', rule).strip()
        rl = 'MMA' if re.search('MMA|総合|DEEP', rule) else 'グラップリング' if 'グラップ' in rule else A.AMA
        out.append(dict(title=(rule + ' ' + cls).strip(), fighter1=f1, gym1=g1, fighter2=f2, gym2=g2, winner=win, method=me[0], round=me[1], time=me[2], rule=rl))
    return out, bad


def parse(data):
    import pdfplumber
    out, bad = [], []
    with pdfplumber.open(io.BytesIO(data)) as d:
        for p in d.pages:
            a, b = parse_page(p)
            out += a
            bad += b
    return out, bad


GYM = {'kstyle': 'K-style', 'tsジム': 'TSジム', 'tsgym': 'TSジム', 'neighborhood': 'NeighborHood', 'ネイバーフッド': 'NeighborHood', 'fightcareneighborhood': 'NeighborHood', 'teamtmt': 'TEAM TMT', 'チームtmt': 'TEAM TMT',
       'temmatmt': 'TEAM TMT', 'tematmt': 'TEAM TMT', 'tmt': 'TEAM TMT', 'teambeck': 'TEAM BECK', 'beck': 'TEAM BECK', 'リブート': 'REBOOT', 'reboot': 'REBOOT', 'ズーマー': 'ZOOMER', 'zoomer': 'ZOOMER',
       'ゼロワン': 'ZERO ONE GYM', 'ゼロワンジム': 'ZERO ONE GYM', 'zeroonegym': 'ZERO ONE GYM', 'トランキロ': 'トランキロキックボクシングジム', 'トランキロキックボクシング': 'トランキロキックボクシングジム',
       'ベルウッドジム': 'Bell Wood Gym', 'bellwood': 'Bell Wood Gym', 'bellwoodgym': 'Bell Wood Gym', 'エキポセロ': 'EQUIPO CERO', 'irena': 'IRENA GYM', 'irenagym': 'IRENA GYM', 'irenaキックボクシングジム': 'IRENA GYM',
       'ファイトサイエンス': 'FIGHT SCIENCE', 'fightscienc': 'FIGHT SCIENCE', 'マーシャルアーツ中津川': 'マーシャルアーツクラブ中津川', 'マーシャルアーツ中津川クラブ': 'マーシャルアーツクラブ中津川', 'ライジング己道海': 'ライジング己道会',
       'rising己道会': 'ライジング己道会', '寒天ファイトスピリッツ': '寒天ファイトスピリット', 'gfcgym': 'GFC', 'gfcジム': 'GFC', '西田キックボクシング': '西田キックボクシングジム', 'gos草津': 'GOS草津', 'モクシージム': 'MOXIE GYM',
       'イシツナmma': 'ISHITSUNA MMA', '禅道会駒ヶ根': '禅道会駒ヶ根道場', 'team侍': 'TEAM侍', 'teamsamurai': 'TEAM侍', 'comarade': 'COMRADE', 'プレイスフィットジム': 'PLACE FITNESS GYM', 'splash': 'スプラッシュ'}


def gyms(B):
    """同じジムの書き方違い（KANALOA-GYM・KANALOA―GYM・kANALOA-GYM など）をそろえる。大会ごとの PDF で書き方が違うため"""
    k = lambda g: re.sub(r'[\W_ー]', '', N(g)).lower()
    c = collections.defaultdict(collections.Counter)
    for rs in B.values():
        for r in rs:
            for g in (r['gym1'], r['gym2']):
                c[k(g)][g] += 1
    for rs in B.values():
        for r in rs:
            for q in ('gym1', 'gym2'):
                if r[q]:
                    r[q] = GYM.get(k(r[q])) or c[k(r[q])].most_common(1)[0][0]


def save(E, B):
    os.makedirs(OUT, exist_ok=True)
    order = sorted(E.values(), key=lambda e: e['date'])
    for f, h, rs in (('events.tsv', A.EVH, order), ('bouts.tsv', A.BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, f), 'w', encoding='utf-8', newline='') as o:
            o.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))


def main():
    E = {e['sb_id']: e for e in A.read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in A.read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    if len(sys.argv) > 1:
        for f in sorted(glob.glob(sys.argv[1] + '/*result*.pdf')):
            o, b = parse(open(f, 'rb').read())
            print(os.path.basename(f)[-28:-8], len(o), '試合 読めない', len(b), b[:4])
            for r in o[:int(sys.argv[2]) if len(sys.argv) > 2 else 0]:
                print('    ', r)
        return
    t = A.get(BASE).decode('utf-8', 'replace')
    P = {}
    for d, k in re.findall(r'(20\d{6})((?:nff|stc)\d+)\.html', t):
        P[k] = d
    if not P:
        sys.exit('公式の一覧が読めない')
    today = time.strftime('%Y%m%d', time.gmtime(time.time() + 9 * 3600))
    for n, d in sorted(P.items(), key=lambda z: z[1]):
        if d > today or n in E and len(B.get(n, [])) > 30:
            continue
        u = '%s%s%s.html' % (BASE, d, n)
        raw = A.get(u).decode('utf-8', 'replace')
        L = [x for x in dict.fromkeys(re.findall(r'href="(pdf/[^"]*result[^"]*\.pdf)"', raw)) if re.search(r'/%s(?!\d)' % n, x)]
        rows, bad = [], []
        for x in L or ['pdf/%sdai%dburesult.pdf' % (n, k) for k in (1, 2, 3)]:
            time.sleep(1)
            b = A.get(BASE + x, tries=1)
            if not b.startswith(b'%PDF'):
                continue
            o, g = parse(b)
            rows += o
            bad += g
        if not rows:
            print('結果の PDF がまだ無い', n, d)
            continue
        pg = '\n'.join(A.page_lines(raw))
        v = re.search(r'【会場】\s*([^\n]+)', pg) or re.search(r'会\s*場\s*[:：]\s*([^\n]+)', pg) or re.search(r'開催場所\s*\n([^\n]+)', pg)
        v = re.sub(r'\s*[（(].*$', '', v[1]).strip() if v else ''
        v = '愛知・' + v if v.startswith('若宮') else v
        print(d, n, v, len(rows), '試合 読めない', len(bad), bad[:8])
        E[n] = dict(sb_id=n, date='%s-%s-%s' % (d[:4], d[4:6], d[6:]), name='NAGOYA FIGHT FES Vol.%s（ナゴヤファイトフェス）' % n[3:] if n.startswith('nff') else 'STRIKING CHALLENGE %s' % n[3:], venue=v, url=u)
        B[n] = [dict(r, sb_id=n, match_no=str(i)) for i, r in enumerate(rows, 1)]
    gyms(B)
    save(E, B)


if __name__ == '__main__':
    main()
