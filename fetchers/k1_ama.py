"""K-1アマチュア（キッズ・ジュニア・チャレンジ・マスターズ）の全試合を、K-1アマチュア公式の大会ページから自動で取り込む（作業E 17回目）。

読む所：https://img.k-1.co.jp/ama/event/番号（無い番号は日程のページが返る）。大会の番号は新しいほど大きい。
書く所：data/mh_k1_ama/events.tsv・bouts.tsv（build.py の mh_* の取り込みと同じ形。sb_id は大会の番号）。
  ・2020年3月まで：ページの「試合結果」に「○谷冨正宗［判定3-0］宮坂耕太郎×」の形で全試合がある（所属は無い）。かっこの形・見出しの形は大会ごとに違う。
  ・2020年9月から：区分ごとの PDF（/lib/uploads/amadata/番号/pdf_res….pdf）。
      ワンマッチの PDF：「第N試合 区分」の見出しと、選手2人の行（番号・名前・カナ・ジム・身長・年齢・都道府県・印）、あいだに［3P先取］［2-1］［KO］。点は赤-青（上の行-下の行）の順。
      トーナメントの PDF：線の太さで勝った方が分かる（読み方は fetchers/k1koshien_pdf.py と同じ）。決まり手は書かれていない。
  ・年齢・身長・都道府県・カナは取り込まない（見分けにだけ使う）。
  ・K-1甲子園・K-1カレッジの試合は、前から data/k1ama_koshien・k1ama_bracket・k1ama_college にあるので入れない。
  ・「欠場」「不戦」「失格」の試合、印や線から勝った方が決められない試合は入れない（ログに出る）。

  ・R・時間は結果に書かれていない。公式の「ルール対比表」（大会のページの「ルール対比表」の PDF。2020年8月11日〜2026年5月22日の6つの版と、2017年9月の実施要項）の
    ワンマッチの試合時間（延長なし）を、2017年9月からの大会の判定・引き分けの試合だけに入れる（full_time。作業B 18・20回目）。
    トーナメント（1R＋延長）、ポイント先取・KO・先取の点に届いた試合（途中で終わる）、別のルールの THE MASTERS・ミドル・グランド・プレステージファイトには入れない。

使い方: python3 fetchers/k1_ama.py          まだ読んでいない新しい大会だけ（終わって60日以内で試合の少ない大会は読み直す）
        python3 fetchers/k1_ama.py all      全部の番号を読み直す
        python3 fetchers/k1_ama.py 120 155  その番号だけ
"""
import csv
import datetime
import html
import io
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k1koshien as K   # noqa: E402
import k1koshien_pdf as P   # noqa: E402

ROOT = K.ROOT
OUT = os.path.join(ROOT, 'data', 'mh_k1_ama')
BASE = 'https://img.k-1.co.jp'
EVH, BTH = 'sb_id date name venue url'.split(), 'sb_id match_no label title fighter1 gym1 fighter2 gym2 winner method round time video rule'.split()
AMA = 'アマチュア（立ち技）'
RAD = str.maketrans('⺠⻁⻄⻘⻑⻩⻫⻯⻲⻤⻭⻨⻝⻣⻢⻆⻟⻞⻛⻜⻗⻌⻎⻏⻖', '民虎西青長黄斉竜亀鬼歯麦食骨馬角食食風飛雨辶辶阝阝')   # PDF の字の中の部首の字（NFKC では直らない）
KANA = re.compile(r'[ァ-ヶー・･=＝\-]+')
MK = '○×△'


def N(s):
    s = unicodedata.normalize('NFKC', s or '').translate(RAD)
    return re.sub(r'[‐‑‒–—−─]', '-', s)


def mk(s):
    return s.replace('〇', '○').replace('◯', '○').replace('◎', '○').replace('☓', '×').replace('✕', '×').replace('✖', '×').replace('╳', '×')


def method(m, w):
    """［］の中 → 決まり手。入れない試合（不戦・欠場など）は None"""
    m = re.sub(r'-+', '-', re.sub(r'\s+', '', N(m)))
    if re.search(r'不戦|欠場|失格|棄権|中止|オーバー|エキシ|没収', m):
        return None
    q = re.fullmatch(r'(再延長|再延|延長|延)?(?:判定)?(P)?(\d+)P?-P?(\d+)P?', m)
    if q:
        a, b = int(q[3]), int(q[4])
        if w == '2':
            a, b = b, a
        pt = q[2] or a + b > 3   # 判定は3人。足して4以上は点数
        s = ('再延長' if (q[1] or '').startswith('再') else '延長' if q[1] else '') + ('ポイント判定' if pt else '判定') + '%d-%d' % (a, b)
        return '引き分け（%s）' % s if w == 'draw' else s
    if m in ('P', 'ポイント'):
        return 'ポイント判定'
    q = re.fullmatch(r'P?(\d)P?先取', m)
    if q:
        return 'ポイント先取（%sポイント）' % q[1]
    if re.search(r'T?KO', m):
        k = re.search(r'T?KO', m)[0]
        return k + '（延長R）' if '延' in m else k
    if '反則' in m:
        return '反則'
    if w == 'draw':
        return '引き分け'
    return {'一本勝ち': '一本', '技あり': '技あり', '合わせ一本': '合わせ一本', '判定': '判定', '延長': '延長判定', '延長判定': '延長判定'}.get(m, m)


def clean_head(s):
    s = re.sub(r'\s+', ' ', N(s)).replace('kg', 'kg').replace('Kg', 'kg').replace('KG', 'kg')
    s = re.sub(r'^.*?第\s*\d+\s*試合\s*', '', s)
    s = re.sub(r'^[▼■◆●\s]+', '', s).replace('◆', '')
    s = re.sub(r'K-1\s*(?=キッズ|ジュニア|チャレンジ|マスターズ|一般|THE)', '', s)
    s = re.sub(r'\(小学生\)|\(中学生\)|\(一般\)|\(40歳以上\)', lambda m: '（' + m[0][1:-1] + '）', s).replace('~', '～')
    return re.sub(r'\s+', ' ', s).strip()


def nm(s):
    return re.sub(r'[\s　]+', '', N(s)) if re.search(r'[ぁ-んァ-ヶ一-龥]', s) else re.sub(r'\s+', ' ', N(s)).strip()


RULE_FROM = '2022-04-01'   # ルール対比表（2022年4月1日・11月1日・2023年2月1日〔https://img.k-1.co.jp/pdf/ama/rule_2023.pdf〕・rule_2025.pdf・202605_all.pdf。ワンマッチの時間はどれも同じ）。改正されたらここを直す
RULE = {'A': ('2', '2:00'), 'B': ('2', '1:30'), 'C': ('2', '1:00')}
# その前の版（第18回〔2017年9月3日〕の実施要項 https://www.k-1.co.jp/lib/uploads/amadata/29/pdf1YusLFrNk.pdf と、2020年8月11日・2021年9月3日の改正版。どれも同じ。作業B 20回目）
#   A 2分2R・B 1分30秒2R・C は一般とマスターズ 3分1R、中学生 2分1R、小学生 1分2R。先取の点は一般・マスターズ・中学生の C が7、小学生は技あり2回で KO
OLD_FROM = '2017-09-01'
OLD_C = {'一般': ('1', '3:00'), '中学生': ('1', '2:00'), '小学生': ('2', '1:00')}
# トーナメントは1R＋延長。「延長判定」と書き分けてある（延長の試合が十分にある）大会だけ、書いてない判定を本戦の時間にする
TOUR = ('2020-01-19', '2020-03-15')


def kind(title):
    """見出し → (一般／中学生／小学生, クラス)。決められないときは None"""
    t = N(title)
    if re.search(r'THE ?MASTERS|ミドル|グランド|プレステージ|甲子園|カレッジ|エキシ|[SAB]クラス.*[ABC]クラス', t):
        return None
    c = set(re.findall(r'([A-Z])クラス', t))
    k = {v for p, v in (('チャレンジ|マスターズ|一般', '一般'), ('ジュニア|中学', '中学生'), ('キッズ|小学', '小学生')) if re.search(p, t)}
    if len(c) != 1 or len(k) != 1 or c - set('ABC'):
        return None
    return k.pop(), c.pop()


def full_time(date, title, meth):
    """判定・引き分け → (R, 時間)。1R のクラスの KO・先取は R だけ。決められないときは ('', '')"""
    q, meth = kind(title or ''), meth or ''
    if not q or date < OLD_FROM:
        return '', ''
    who, c = q
    dec = re.match(r'判定|ポイント判定|引き分け', meth)
    if date in TOUR and 'トーナメント' in title:
        if not re.match(r'判定\d', meth) or re.search('3位', title):
            return '', ''
        return '1', '1:30' if who != '一般' else '3:00' if c == 'A' and re.search(r'(?<!準)(?<!準々)決勝', title) else '2:00'
    if 'ワンマッチ' not in title or 'トーナメント' in title:
        return '', ''
    pts = max(map(int, re.findall(r'\d+', meth.split('判定')[-1])), default=0) if dec else 0
    if date < RULE_FROM:
        if c != 'C':
            return RULE[c] if dec and not (who == '小学生' and 'ポイント' in meth and pts >= 2) else ('', '')
        if who == '小学生':
            return OLD_C[who] if dec and not ('ポイント' in meth and pts >= 2) else ('', '')
        if dec and pts < 7:
            return OLD_C[who]
        return ('1', '') if dec or re.match(r'T?KO$|ポイント先取', meth) else ('', '')
    if not dec:
        return '', ''
    if (who == '小学生' and (c == 'C' or date < '2026-05-22') and pts >= 3) or (who != '小学生' and c == 'C' and pts >= 5):
        return '', ''   # 先取の点（小学生3・一般と中学生の C クラス5）に届いた試合は、途中で終わっているかもしれない
    return RULE[c]


# ---- 2020年3月までのページ
LINE = re.compile(r'^([○×△])\s*(.+?)\s*[［\[（(〔]([^［\[（(]*?)[］\]）)〕]\s*(.+?)\s*([○×△])$')

DASH = re.compile(r'^([○×△])\s*([^○×△（(［\[]+?)\s*[-－ー―]\s*([○×△])\s*([^○×△（(［\[]+)$')   # 2014年12月・2015年2月：「×香村一吹－○斎須清春」


def parse_text(ls):
    """ページの行 → 試合の一覧（「試合結果」から、同じ結果がもう一度並ぶ所の前まで）"""
    i = next((n for n, x in enumerate(ls) if x.strip() == '試合結果' and any(LINE.match(mk(y.strip())) or DASH.match(mk(y.strip())) for y in ls[n:n + 12])), None)
    if i is None:
        return [], []
    top, sub, rd, out, bad = '', '', '', [], []
    for x in [z for y in ls[i + 1:] for z in re.split(r'(?<=[○×△])(?=[■▼◆])', y)]:
        x = mk(re.sub(r'^◎(?=.*(?:マッチ|トーナメント|クラス|級))', '■', x.strip()))
        if x == '試合結果' or x.startswith('優勝者を見る'):
            break
        if not x or re.fullmatch(r'[-‐―─ー=＝\s]+', x):
            continue
        m = LINE.match(re.sub(r'「([^」]*)」', r'[\1]', x)) or LINE.match(re.sub(r'([\]］])\s*([○×△])\s*([^○×△]+)$', r'\1\3\2', x))   # 「○大野悟［2-1］×塚原大介」も読む
        d = DASH.match(x) if not m else None
        if d:
            m = re.match(r'(.)\t(.*)\t()(.*)\t(.)', '%s\t%s\t%s\t%s' % (d[1], d[2], d[4], d[3]))
        if not m:
            y = re.sub(r'\s+', ' ', N(x))
            if re.match(r'^[▼■◆●]', y):
                top, sub, rd = y, '', ''
            elif re.match(r'^[<＜《].*[>＞》]$', y):
                if re.search(r'決勝|回戦', y):
                    rd = y.strip('<>＜＞《》 ')
                elif not re.search('結果', y):
                    top, sub, rd = y.strip('<>＜＞《》 '), '', ''
            elif re.search(r'クラス|年生|級|kg|トーナメント|ワンマッチ|回戦|決勝', y) and len(y) < 50 and not re.search(r'[○×]', y):
                if re.fullmatch(r'.{0,3}(?:決勝|回戦)(?:戦)?', y):
                    rd = y
                elif re.search(r'クラス', y) and (not re.match(r'^[ABCＡＢＣ]クラス', y) or re.search('チャレンジ|キッズ|ジュニア|マスターズ|一般', y)):
                    top, sub, rd = y, '', ''
                else:
                    sub, rd = y, ''
            elif re.search(r'[○×].*[○×]', y):
                bad.append(x)
            continue
        a, n1, r, n2, b = m.groups()
        h = clean_head(' '.join(z for z in (top, sub, rd) if z))
        w = {'○×': '1', '×○': '2', '△△': 'draw'}.get(a + b, '')
        me = method(r, w)
        if not w or me is None or re.search('甲子園|カレッジ', h):
            if not w and me is not None:
                bad.append(x)
            continue
        q = re.search(r'(\d+)-(\d+)$', me)
        if w in '12' and q and int(q[1]) < int(q[2]):   # 印と点が逆
            bad.append('印と点が逆 ' + x)
            w = ''
            me = re.sub(r'(\d+)-(\d+)$', r'\2-\1', me)
        out.append(dict(title=h, fighter1=nm(n1), gym1='', fighter2=nm(n2), gym2='', winner=w, method=me))
    return out, bad


# ---- 2020年9月からの PDF
def cells(ws):
    """選手の行の字（身長の前まで）→ (名前, ジム)。名前とカナの境目は、カナだけの字と、字の間の広さで決める"""
    T = [N(w['text']) for w in ws]
    gap = lambda i: ws[i]['x0'] - ws[i - 1]['x1'] if 0 < i < len(ws) else 99
    best = None
    for n in range(1, min(len(T), 6)):
        for m in range(1, min(len(T) - n, 6) + 1):
            if not all(KANA.fullmatch(x) for x in T[n:n + m]):
                break
            inner = sum(gap(i) for i in range(1, n + m) if i != n)
            s = min(gap(n), 60) + min(gap(n + m), 60) - inner + (25 if n == m else 0)
            if best is None or s > best[0]:
                best = (s, n, m)
    if not best:
        return None
    _, n, m = best
    return nm(' '.join(T[:n])), re.sub(r'\s+', ' ', ' '.join(T[n + m:])).strip()


def words(page, tol=1.5, k=1, x0=0):
    """ページの字。k 倍に広げ、左の端を x0 とした位置にする（2列の小さい表を、ふつうの大きさの1列の表と同じに読むため）"""
    W = page.extract_words(x_tolerance=tol, y_tolerance=2 / k)
    for w in W:
        w['x0'], w['x1'], w['top'], w['bottom'] = (w['x0'] - x0) * k, (w['x1'] - x0) * k, w['top'] * k, w['bottom'] * k
        w['y'] = (w['top'] + w['bottom']) / 2
        w['t'] = N(w['text'])
    return W


def small(page):
    """ワンマッチの表が2列（小さい字）のページ → 列ごとの字の一覧"""
    W = page.extract_words(x_tolerance=1, y_tolerance=1)
    C = [w for w in W if re.fullmatch(r'(?:[89]\d|1\d\d|20\d)(?:\.\d+)?cm', N(w['text']))]
    if not C or min(w['x0'] for w in C) > page.width * .33:
        return []
    n = 2
    h = sorted(w['bottom'] - w['top'] for w in C)[len(C) // 2]
    k, out = 9 / h, []
    for i in range(n):
        a, b = page.width * i / n, page.width * (i + 1) / n
        out.append([words(page.crop((a, 0, b, page.height)), t / k, k, a) for t in (1.5, 4, 8)])
    return [(page.width / n * k, c) for c in out]


def lines_of(page, W=None, width=0):
    W, width = (W, width) if W is not None else (words(page), page.width)
    fs, heads = [], []
    for c in W:
        if re.fullmatch(r'(?:[89]\d|1\d\d|20\d)(?:\.\d+)?cm', c['t']) and c['x0'] > width * .3:
            ws = sorted((w for w in W if abs(w['y'] - c['y']) < 3 and w['x0'] < c['x1']), key=lambda w: w['x0'])
            ws = [w for w in ws if w is not c and not re.fullmatch('[○〇◯◎×☓✕△]+', w['text'])]
            k = next((i for i, w in enumerate(ws) if re.fullmatch(r'\d{1,3}', w['t'])), None)
            if k is None or k > 1:   # 番号の無い表もある（2023年12月3日の大阪大会）
                k = -1
            r = cells(ws[k + 1:])
            row = [w for w in W if abs(w['y'] - c['y']) < 3 and w['x0'] < c['x1'] + width * .13]
            if r:
                fs.append(dict(y=c['y'], no=ws[k]['t'] if k >= 0 else '', name=r[0], school=r[1], x1=max(w['x1'] for w in row if not re.fullmatch(r'[\d.]+', w['t'])), hx=c['x1'],
                               raw=' '.join(w['t'] for w in row), out=any(re.search('欠場|棄権|失格', w['t']) for w in W if abs(w['y'] - c['y']) < 3)))
    seen = []
    for w in W:
        if re.search(r'◆|クラス|ワンマッチ|トーナメント', w['t']) and not any(abs(w['y'] - y) < 4 for y in seen) and not any(abs(w['y'] - f['y']) < 3 for f in fs):
            seen.append(w['y'])
            s = ' '.join(z['t'] for z in sorted((z for z in W if abs(z['y'] - w['y']) < 3), key=lambda z: z['x0']))
            if re.search(r'クラス|ワンマッチ|トーナメント|MASTERS', s):
                heads.append((w['y'], s))
    return W, sorted(fs, key=lambda f: f['y']), sorted(heads)


def one(W, fs, heads):
    """ワンマッチの表 → (試合の一覧, 読めなかったもの)"""
    out, bad = [], []
    for k, (y, h) in enumerate(heads):
        if 'ワンマッチ' not in h:
            continue
        y1 = heads[k + 1][0] if k + 1 < len(heads) else y + 90
        F = [f for f in fs if y < f['y'] < y1]
        B = [w for w in W if y + 4 < w['y'] < y1 - 4]
        s = ' '.join(w['t'] for w in B)
        hd = clean_head(h)
        if re.search('甲子園|カレッジ', hd):
            continue
        if len(F) != 2:
            bad.append('選手が2人でない: %s %s' % (hd, [f['name'] for f in F]))
            continue
        if re.search('欠場|不戦|失格|棄権|中止|消滅', s):
            continue
        ms = sorted(((w['y'], x) for w in B for x in mk(w['text']) if x in MK and (len(w['text']) < 8 or '[' in w['text'] or ']' in w['text'])), key=lambda z: z[0])
        mm = ['', '']
        if len(ms) == 2:
            mm = [ms[0][1], ms[1][1]]
        elif len(ms) == 1:
            mm[0 if abs(ms[0][0] - F[0]['y']) < abs(ms[0][0] - F[1]['y']) else 1] = ms[0][1]
        w = {'○×': '1', '×○': '2', '○': '1' if mm[0] else '2', '△△': 'draw', '△': 'draw', '×': '2' if mm[0] else '1'}.get(''.join(mm), '')
        r = [z for z in B if min(F[0]['y'], F[1]['y']) - 6 < z['y'] < max(F[0]['y'], F[1]['y']) + 6 and not any(abs(z['y'] - f['y']) < 1 and z['x0'] < f['hx'] for f in F)]
        q = re.search(r'\[(.*?)\]', ''.join(re.sub('[○×△]', '', mk(z['text'])) for z in sorted(r, key=lambda z: z['x0']) if not re.search(r'試合|cm|歳|[都道府県]$', z['t'])).replace('［', '[').replace('］', ']'))
        if not w:
            bad.append('印が読めない: %s %s %s' % (hd, [f['name'] for f in F], ms))
            continue
        me = method(q[1], w) if q else ''
        if me is None:
            continue
        no = re.search(r'第\s*(\d+)\s*試合', N(h))
        out.append(dict(no=float(no[1]) if no else 999, title=hd, fighter1=F[0]['name'], gym1=F[0]['school'], fighter2=F[1]['name'], gym2=F[1]['school'], winner=w, method=me))
    return out, bad


def parse_page(page):
    """PDF の1ページ → (試合の一覧, 読めなかったもの)"""
    out, bad = [], []
    for width, cand in small(page):   # 2列の表：字のつなぎ方を3通り試して、一番多く読めたものを使う
        r = max((one(*lines_of(page, W, width)) for W in cand), key=lambda z: len(z[0]) - .5 * len(z[1]))
        out += r[0]
        bad += r[1]
    if out:
        return out, bad
    W, fs, heads = lines_of(page)
    out, bad = one(W, fs, heads)
    if any('トーナメント' in h for _, h in heads):
        nums = [((w['x0'] + w['x1']) / 2, w['y'], w['t']) for w in W if re.fullmatch(r'[\d.]+', w['t'])]
        marks = [((w['x0'] + w['x1']) / 2, w['y'], w['t']) for w in W if re.search(r'欠場|棄権|不戦|失格', w['t'])]
        bs, _, nb = P.parse(page, rows=lambda p: (fs, heads, nums, marks)) if fs else ([], [], 0)
        for b in bs:
            hd = clean_head(b['head'])
            if 'ワンマッチ' in hd or re.search('甲子園|カレッジ', hd):
                continue
            if b['mark']:
                continue
            if not b['a'] or not b['b'] or not b['win']:
                if not any(z and z.get('out') for z in (b['a'], b['b'])):
                    bad.append('トーナメントの線: %s %s %s %s %s' % (hd, b['round'], b['a'] and b['a']['name'], b['b'] and b['b']['name'], b['win']))
                continue
            if b['a'].get('out') or b['b'].get('out'):   # 行に「欠場」がある選手の試合
                continue
            no = float(b['no']) if re.fullmatch(r'\d+(?:\.\d+)?', b['no']) else 999
            out.append(dict(no=no, title=re.sub(r'\s*トーナメント.*$', '', hd) + ' トーナメント ' + b['round'], fighter1=b['a']['name'], gym1=b['a']['school'], fighter2=b['b']['name'], gym2=b['b']['school'], winner=b['win'], method=''))
    return out, bad


def parse_pdf(data):
    import pdfplumber
    out, bad = [], []
    with pdfplumber.open(io.BytesIO(data)) as d:
        for p in d.pages:
            a, b = parse_page(p)
            out += a
            bad += b
    return out, bad


# ---- 大会のページ
def get(u, tries=3):
    import urllib.request
    for n in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0'}), timeout=60)
            return r.read()
        except Exception as e:
            print('読めない', u, e)
            time.sleep(5 * (n + 1))
    return b''


def page_lines(t):
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', t)
    t = re.sub(r'(?is)<a\b[^>]*?href=["\']?([^"\' >]+)[^>]*>(.*?)</a>', lambda m: m[2] + ' ⟨' + m[1] + '⟩ ', t)
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>|</section>', '\n', t)
    return [x.strip() for x in html.unescape(re.sub(r'<[^>]+>', '', t)).split('\n') if x.strip()]


def meta(ls, eid):
    """(大会名, 日付, 会場, PDF の一覧)。無い番号は日程のページが返るので None"""
    j = next((n for n, x in enumerate(ls) if 'share?url=/ama/event/%s&' % eid in x), None)
    if not j:
        return None
    name = ls[j - 1] if not ls[j].split('⟨')[0].strip() else ls[j].split('⟨')[0].strip()
    name = re.sub(r'^\S*?Presents\s+|^PERSONAL MITT PRESENTS\s+', '', name, flags=re.I)
    name = re.sub(r'^\d{4}年\d+月\d+日\([^)]*\)\s*|^\d+\.\d+\(.\)', '', unicodedata.normalize('NFKC', name).replace('~', '～')).strip()
    name = re.sub(r'^[「『](.*?)[」』](.*)$', r'\1\2', name)
    d = next((re.match(r'^(20\d\d)\.(\d\d)\.(\d\d)', x) for x in ls[j:j + 12] if re.match(r'^20\d\d\.\d\d\.\d\d', x)), None)
    v = next((ls[n + 1] for n in range(j, min(len(ls) - 1, j + 40)) if ls[n] == '会場'), '')
    v = re.sub(r'\s*[※(（].*$', '', re.sub(r'⟨.*$', '', v)).strip()
    pdf = []
    for x in ls[j:]:
        m = re.match(r'^(.*?)\s*🔗?\s*⟨(/lib/uploads/amadata/\S+?\.pdf)⟩', x)
        if m and m[2] not in [p[1] for p in pdf] and not re.search('スケジュール|ルール|要項|要綱|注意|案内|同意|計量', m[1]):
            pdf.append((m[1], m[2]))
    return name, '-'.join(d.groups()) if d else '', v, pdf


def read(p):
    try:
        with open(p, encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    except FileNotFoundError:
        return []


def event(eid, ls, fetch):
    m = meta(ls, eid)
    if not m:
        return None
    name, date, ven, pdf = m
    bs, bad = parse_text(ls)
    if not bs:
        for t, u in pdf:
            if '甲子園' in t or 'カレッジ' in t:
                continue
            d = fetch(BASE + u)
            if not d.startswith(b'%PDF'):
                bad.append('PDF が読めない ' + t)
                continue
            try:
                a, b = parse_pdf(d)
            except Exception as e:
                a, b = [], ['PDF が読めない %s %r' % (t, e)]
            print('   ', re.sub(r'\s+', ' ', t)[:40], len(a), '読めない' + str(len(b)) if b else '')
            bs += a
            bad += b
        bs.sort(key=lambda b: b['no'])
    seen, rows = set(), []
    for b in bs:
        k = (b['title'], frozenset((b['fighter1'], b['fighter2'])), b['fighter1'] if b['winner'] == '1' else b['fighter2'] if b['winner'] == '2' else '')
        if k in seen or b['fighter1'] == b['fighter2']:
            continue   # 同じ表が2つの PDF にあるとき
        seen.add(k)
        rows.append(dict(b, sb_id=eid, match_no=str(len(rows) + 1), label='', round='', time='', video='', rule=AMA))
    return dict(sb_id=eid, date=date, name=name, venue=ven, url='%s/ama/event/%s' % (BASE, eid)), rows, bad


def main():
    E = {e['sb_id']: e for e in read(os.path.join(OUT, 'events.tsv'))}
    B = {}
    for b in read(os.path.join(OUT, 'bouts.tsv')):
        B.setdefault(b['sb_id'], []).append(b)
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    last = max(map(int, E), default=0)
    if sys.argv[1:] == ['all']:
        ids = range(1, max(last, 168) + 15)
    elif sys.argv[1:]:
        ids = map(int, sys.argv[1:])
    else:
        ago = (datetime.date.fromisoformat(today) - datetime.timedelta(days=60)).isoformat()
        ids = [i for i in range(max(1, last - 12), last + 20) if str(i) not in E or E[str(i)]['date'] >= ago and len(B.get(str(i), [])) < 60]
    nread = 0
    for i in ids:
        i = str(i)
        time.sleep(.5)
        t = get('%s/ama/event/%s' % (BASE, i)).decode('utf-8', 'replace')
        nread += bool(t)
        ls = page_lines(t)
        m = meta(ls, i)
        if not m or not m[1] or m[1] > today or re.search('甲子園|カレッジ', m[0]):
            continue
        r = event(i, ls, lambda u: (time.sleep(.3), get(u))[1])
        e, rows, bad = r
        print(i, e['date'], e['name'], e['venue'], len(rows), '試合', '読めない %d' % len(bad) if bad else '')
        for x in bad[:12]:
            print('      !!', x)
        if not rows or len(rows) < .8 * len(B.get(i, [])):
            continue
        E[i], B[i] = e, rows
    if not nread:
        sys.exit('公式のページが読めない')
    for k, bs in B.items():
        for b in bs:
            if not b.get('round') and not b.get('time'):
                b['round'], b['time'] = full_time(E[k]['date'], b['title'], b['method'])
    os.makedirs(OUT, exist_ok=True)
    order = sorted(E.values(), key=lambda e: (e['date'], int(e['sb_id'])))
    for p, h, rs in (('events.tsv', EVH, order), ('bouts.tsv', BTH, [b for e in order for b in B.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(h) + '\n' + ''.join('\t'.join(re.sub(r'[\t\r\n]', ' ', str(r.get(k) or '')) for k in h) + '\n' for r in rs))
    print('大会', len(E), '試合', sum(map(len, B.values())))


if __name__ == '__main__':
    main()
