#!/usr/bin/env python3
"""ボクシングの全日本新人王戦を JBC（日本ボクシングコミッション）の公式「試合報告書」の PDF から読む（作業2 2026-12-20）。

JBC の「試合結果」（https://jbc.or.jp/result/、2024年1月から）の各興行のページは試合報告書の PDF。
見出し（例「東日本新人王決勝」）に新人王とある興行は全試合、「○印=新人王戦西軍代表決定戦」のように
○印の決まりが書いてある興行は、回数の数字に丸（線で描いた円）がついた試合だけを新人王戦として読む。

  python3 fetchers/boxing_shinjinou_jbc.py parse <フォルダ> [<フォルダ>…]
      … textdump.yml で取った PDF（ファイル名は URL から）を読み、data/boxing_shinjinou/jbc.tsv を作る。
  python3 fetchers/boxing_shinjinou_jbc.py index <フォルダ>…
      … 全部の興行（新人王戦のない興行も）の日付・会場・見出し・対戦の一覧 data/boxing_shinjinou/jbc_cards.tsv を作る。
        2006年7月〜2023年12月は月ごとの PDF（https://jbc.or.jp/wp_jbc/wp-content/uploads/2024/{07,08,09}/YYMM.pdf）。
  python3 fetchers/boxing_shinjinou_jbc.py fill <フォルダ>…
      … 空の会場・所属・KO の時間を報告書の全試合から埋める表 data/boxing_shinjinou/jbc_fill.tsv を作る（merge・parse で当たる）。
  python3 fetchers/boxing_shinjinou_jbc.py merge
      … jbc.tsv を data/boxing_shinjinou/bouts.tsv に当てる（boxing_shinjinou.py の parse の最後でも同じことをする）。

当て方：同じ日・両方の選手の名前が同じ試合が bouts.tsv にあれば、会場が空のときだけ会場を入れる（勝敗などは変えない）。
片方の名前だけ同じ試合があれば、名前の字の違い（髙・高など）かもしれないので足さない。どちらも無ければ新しい試合として足す。
勝者・決まり手・R・時間・所属・階級は報告書に書いてあるものだけ。採点は3人のジャッジの点から「判定3-0」などにする。
"""
import csv, glob, os, re, sys, unicodedata, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'boxing_shinjinou')
COLS = ['date', 'venue', 'fighter1', 'fighter2', 'winner', 'method', 'round', 'time', 'weight', 'title', 'tnote', 'url', 'gym1', 'gym2', 'event']
WCLS = {'Mm': 'ミニマム', 'L.F': 'ライトフライ', 'F': 'フライ', 'S.F': 'スーパーフライ', 'B': 'バンタム', 'S.B': 'スーパーバンタム', 'Fe': 'フェザー',
        'S.Fe': 'スーパーフェザー', 'L': 'ライト', 'S.L': 'スーパーライト', 'W': 'ウェルター', 'S.W': 'スーパーウェルター', 'M': 'ミドル',
        'S.M': 'スーパーミドル', 'L.H': 'ライトヘビー', 'C': 'クルーザー', 'H': 'ヘビー'}
REGIONS = ('東日本', '西日本', '中日本', '西部日本')


VAR = str.maketrans('髙﨑栁濵邉邊斎齋𠮷德惠渕櫻瀨淸', '高崎柳浜辺辺斉斉吉徳恵淵桜瀬清')


def nk(s):
    """同じ人かを見る鍵（空白・中黒と、髙・高のような字の違いを無視する）。"""
    return re.sub(r'[\s\u3000・=＝]', '', s or '').translate(VAR)


def spans(page):
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                t = s['text'].strip()
                if t:
                    x0, y0, x1, y1 = s['bbox']
                    out.append((x0, y0, x1, s['size'], t))
    return out


def judge(sp, y):
    """3人のジャッジの点（赤-青）。"""
    res = []
    for jx in (703, 745, 787):
        nums = [(x, int(t)) for x, yy, x1, sz, t in sp if y - 14 <= yy <= y + 21 and re.fullmatch(r'\d{2,3}', t) and jx - 3 <= x <= jx + 20]
        nums.sort()
        if len(nums) == 2:
            res.append((nums[0][1], nums[1][1]))
    return res


def method_of(texts, win, scores):
    s = ' '.join(texts)
    m = re.search(r'(負傷判定|判定|TD|TKO|KO|反則|失格|引分|引き分け|無効|ノーコンテスト)\s*(\d+)?R?\s*(\d+)?\'?(\d+)?"?(終了)?', s)
    if not m:
        return None
    kind = m[1]
    rnd, tm = '', ''
    td = re.search(r'TD(?:前半|後半)?\s*(\d+)R\s*(\d+)\'(\d+)"', s)
    if td and win in ('1', '2') and len(scores) == 3:   # 負傷判定（途中で止まり、採点で勝敗を決めた試合）
        a = sum(x > y for x, y in scores)
        b = sum(y > x for x, y in scores)
        w, l = (a, b) if win == '1' else (b, a)
        return (f'負傷判定{w}-{l}', td[1], f'{int(td[2])}:{td[3]}') if w > l else None
    if kind in ('TKO', 'KO'):
        mr = re.search(r'(?:TKO|KO)\s*(\d+)R\s*(?:(\d+)\'(\d+)"|(終了))', s)
        if not mr:
            return None
        rnd = mr[1]
        if mr[4]:
            return kind + f'（{rnd}R終了）', rnd, ''
        tm = f'{int(mr[2])}:{mr[3]}'
        return kind, rnd, tm
    if kind in ('反則', '失格'):
        mr = re.search(r'(\d+)R', s)
        return '反則', mr[1] if mr else '', ''
    if kind in ('無効', 'ノーコンテスト'):
        return 'ノーコンテスト', '', ''
    if len(scores) != 3:
        return None
    r = sum(a > b for a, b in scores)
    b = sum(b > a for a, b in scores)
    pre = '負傷判定' if '負傷' in kind else '判定'
    if win == 'draw':
        if r == b == 0 and pre == '判定':
            return '引き分け', '', ''
        return f'引き分け（{pre}{max(r, b)}-{min(r, b)}）', '', ''
    w, l = (r, b) if win == '1' else (b, r)
    if w <= l:
        return None
    return f'{pre}{w}-{l}', '', ''


def col(sp, y, x0, x1, minsz=0, maxsz=99):
    c = [(yy, x, t) for x, yy, xe, sz, t in sp if y - 14 <= yy <= y + 21 and x0 <= x < x1 and minsz <= sz <= maxsz]
    c.sort()
    return [t for yy, x, t in c]


def events(path):
    """1つの PDF を興行ごとに分ける。月ごとにまとめた PDF（2011〜2023年の YYMM.pdf）は、報告書の番号「NO. 2018110401」が変わるところで分ける（作業2 2026-12-21）。"""
    import pymupdf
    doc = pymupdf.open(path)
    grp = []
    for page in doc:
        m = re.search(r'NO\.?\s*(\d{8,12})', page.get_text())
        k = m[1] if m else (grp[-1][0] if grp else '')
        if grp and grp[-1][0] == k:
            grp[-1][1].append(page)
        else:
            grp.append((k, [page]))
    if len({k for k, _ in grp}) < 2:   # 1興行だけの報告書（2024年から）
        grp = [('', [p for _, ps in grp for p in ps])]
    for k, pages in grp:
        yield read_pdf(path, pages)


def read_pdf(path, pages=None):
    if pages is None:
        import pymupdf
        pages = pymupdf.open(path)
    head, date, venue = [], '', ''
    bouts = []
    for pno, page in enumerate(pages):
        sp = spans(page)
        if pno == 0:
            for x, y, x1, sz, t in sp:
                m = re.match(r'(\d{4}) 年 (\d+) 月 (\d+) 日', t)
                if m and x < 60:
                    date = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
                if 85 <= x < 200 and 50 <= y < 62:
                    venue = t
                if 200 <= x < 650 and 35 <= y < 115 and sz >= 9:
                    head.append(t)
        # ○（線だけ・白で塗った円）だけを見る。灰色で塗った●は別の決まり（「●印=Ｃ級トーナメント」など）
        circles = [dr['rect'] for dr in page.get_drawings() if 38 <= dr['rect'].x0 <= 45 and 14 <= dr['rect'].width <= 22 and 14 <= dr['rect'].height <= 22
                   and (dr.get('fill') is None or min(dr['fill']) > 0.95)]
        dark = [dr['rect'] for dr in page.get_drawings() if 38 <= dr['rect'].x0 <= 45 and 14 <= dr['rect'].width <= 22 and 14 <= dr['rect'].height <= 22
                and dr.get('fill') is not None and min(dr['fill']) <= 0.95]
        for x, y, x1, sz, t in sp:
            if not (18 <= x <= 36 and sz >= 11 and re.fullmatch(r'\d{1,2}', t)):
                continue
            no = int(t)
            circ = any(c.y0 - 8 <= y <= c.y1 for c in circles)
            if any(c.y0 - 8 <= y <= c.y1 for c in dark):
                continue   # ●の試合（新人王戦でない別の決まり）は読まない
            rnds = col(sp, y, 44, 60, 11)
            cls = col(sp, y, 60, 87, 8)
            w1 = [1 for xx, yy, xe, sz2, tt in sp if y - 14 <= yy <= y + 21 and 78 <= xx < 108 and tt.startswith('勝')]
            w2 = [1 for xx, yy, xe, sz2, tt in sp if y - 14 <= yy <= y + 21 and 365 <= xx < 393 and tt.startswith('勝')]
            g1 = gym_of(sp, y, 85, 146)
            g2 = gym_of(sp, y, 370, 430)
            n1 = col(sp, y, 146, 220, 9.5)
            n2 = col(sp, y, 430, 505, 9.5)
            r1 = col(sp, y, 292, 360, 0, 9)
            r2 = col(sp, y, 578, 660, 0, 9)
            bouts.append(dict(no=no, circ=circ, rnds=''.join(rnds), cls=''.join(cls), w1=bool(w1), w2=bool(w2), g1=g1, g2=g2,
                              n1=''.join(n1), n2=''.join(n2), r1=r1, r2=r2, scores=judge(sp, y)))
    return date, venue, head, bouts


def gym_of(sp, y, x0, x1):
    """所属。長いジム名は小さい字（6pt など。「白井・具志堅スポーツ」）で書かれているので、ふつうの大きさで読めないときは小さい字も読む（作業2 2026-12-22）。"""
    for lo in (7.5, 3):
        g = ''.join(t if t in ('勝又', '勝輝') else t[1:] if t.startswith('勝') else t for t in col(sp, y, x0, x1, lo, 12.5) if t != '勝')
        if g.strip('※ '):
            return g
    return ''


def clean_name(s):
    s = s.replace('※', '').strip()
    if re.fullmatch(r'[\u3005\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ffー]+[ \u3000]+[\u3005\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ffー]+', s):
        s = re.sub(r'[ \u3000]+', '', s)
    return s


GYMFIX = {'O名駅HSHIMA': '名駅OHSHIMA', '竹原慎&二畑山隆則': '竹原慎二&畑山隆則', 'EBISUKs’BOX': "EBISU K's BOX", 'EBISUK’sBOX': "EBISU K's BOX", 'DANGANAOKI': 'DANGAN AOKI', '仲里ATS・UMI': '仲里・ATSUMI', 'Boy’s水戸': "Boy's水戸",
          'スペKース': 'スペースK', 'K大里NUCKLE': '大里KNUCKLE', 'R湘南YUJU': '湘南RYUJU', 'KW&': 'K&W', 'J関門APAN': '関門JAPAN', '竹原慎&二畑山隆則': '竹原&畑山'}   # 2行に分かれた所属の字の順が崩れて読めるもの


def clean_gym(s):
    s = unicodedata.normalize('NFKC', re.sub(r'[\s※]+', '', s)).replace('･', '・')
    return '' if re.search('級|宝石.*宝石', s) else GYMFIX.get(s, s)


def ven_of(v):
    v = re.sub(r'[（(][^（）()]*(?:開始|時)[^（）()]*[）)]?$', '', v).strip()
    v = re.sub(r'\d+:\d+開始$', '', v).strip()
    return '東京・後楽園ホール' if v == '後楽園ホール' else '大阪・' + v if v.startswith('堺市') else v


def month_url(f):
    """月ごとの PDF（…uploads_2024_08_1811_pdf.pdf）の URL。"""
    m = re.search(r'uploads_(\d{4})_(\d\d)_(\d{4}(?:_\d)?)_pdf', os.path.basename(f))
    if m:
        return f"https://jbc.or.jp/wp_jbc/wp-content/uploads/{m[1]}/{m[2]}/{m[3].replace('_', '-')}.pdf"
    m = re.fullmatch(r'https_jbc_or_jp_(\d{4})_e5_b9_b4(\d{1,2})_e6_9c_88_e5_88_86_\.pdf', os.path.basename(f))   # 一覧の「2007年01月分」のページそのものが PDF の月（作業2 2026-12-22）
    return f'https://jbc.or.jp/{m[1]}%e5%b9%b4{m[2]}%e6%9c%88%e5%88%86/' if m else ''


def index(srcs):
    """全部の興行の一覧 data/boxing_shinjinou/jbc_cards.tsv（date, venue, heading, url, fighters）。新人王戦の印が無くて読まなかった試合の会場を入れるのに使う。
    日本王座・OPBF・世界戦の会場や日付を確かめるのにも使える（作業2 2026-12-21）。"""
    out = {}
    for r in read_tsv(os.path.join(D, 'jbc_cards.tsv')):   # 前に読んだ興行は残して足す（作業2 2026-12-22）
        out[r['date'], r['venue'], r['fighters'].split('×')[0]] = [r[c] for c in ('date', 'venue', 'heading', 'url', 'fighters')]
    for s in srcs:
        for f in sorted(glob.glob(os.path.join(s, '*.pdf'))):
            for date, venue, head, bouts in events(f):
                if date and venue and bouts:
                    fs = '、'.join(f"{clean_name(b['n1'])}×{clean_name(b['n2'])}" for b in bouts)
                    out[date, ven_of(venue), fs.split('×')[0]] = [date, ven_of(venue), ' '.join(head), month_url(f), fs]
    with open(os.path.join(D, 'jbc_cards.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('date\tvenue\theading\turl\tfighters\n')
        for r in sorted(out.values()):
            fp.write('\t'.join(x.replace('\t', ' ') for x in r) + '\n')
    print('jbc_cards.tsv', len(out), '興行')


def parse(srcs):
    urls = {}
    for s in srcs:
        u = os.path.join(s, 'urls.tsv')
        if os.path.exists(u):
            for ln in open(u, encoding='utf-8'):
                p = ln.rstrip('\n').split('\t')
                if len(p) == 2:
                    urls[p[0]] = p[1]
    rows, skipped = [], 0
    for s in srcs:
        for f, (date, venue, head, bouts) in ((f, e) for f in sorted(glob.glob(os.path.join(s, '*.pdf'))) for e in events(f)):
            hs = ' '.join(head)
            if '新人王' not in hs:
                continue
            legend = re.search(r'○印\s*[=＝]\s*(\S+)', hs)
            whole = not legend
            hd = legend[1] if legend else hs
            rest = hs[:legend.start()] if legend else ''
            ms = re.search(r'新人王(?:戦)?\s*(準々決勝|準決勝|決勝)', rest)
            if ms and ms[1] not in hd:
                hd = hd.replace('新人王戦', '新人王') + ms[1]
            region = next((r for r in REGIONS if r in hd), '')
            if '西軍代表' in hd:
                stage, region, ev = '西軍代表決定戦', '全日本', '全日本新人王決定戦（西軍代表決定戦）'
            elif '全日本' in hd:
                stage, region, ev = '決定戦', '全日本', '全日本新人王決定戦'
            elif '対抗戦' in hd:
                rs = [r for r in ('中日本', '西日本', '西部日本') if r in hd]
                if len(rs) != 2:
                    print('?? 対抗戦の地区が読めない', date, venue, hs)
                    continue
                stage, region = '対抗戦', '・'.join(rs)
                ev = region + '新人王対抗戦'
            else:
                m = re.search(r'新人王(?:戦)?\s*(準々決勝|準決勝|決勝|予選|[1-4]回戦)', hd)
                if not region:
                    print('?? 見出しが読めない', date, venue, hs)
                    continue
                stage = m[1] if m else ''   # ○印だけで回戦が書いていない興行は「〇〇級新人王戦」とだけ書く
                if stage.endswith('回戦'):
                    stage = '予選'
                ev = region + '新人王'
            for b in bouts:
                if not whole and not b['circ']:
                    continue
                n1, n2 = clean_name(b['n1']), clean_name(b['n2'])
                if not n1 or not n2 or b['cls'] not in WCLS:
                    print('?? 選手か階級が読めない', date, b['no'], n1, n2, b['cls'])
                    skipped += 1
                    continue
                if b['w1'] and b['w2']:
                    skipped += 1
                    continue
                txt = ' '.join(b['r1'] + b['r2'])
                tn = ''
                adv = [n for n, r in ((n1, b['r1']), (n2, b['r2'])) if '勝者扱い' in ''.join(r)]
                td = re.search(r'TD(?:前半)?\s*(\d+)R\s*(\d+)\'(\d+)"', txt)
                if adv and not (b['w1'] or b['w2']) and len(adv) == 1 and td:
                    # 偶然のバッティングなどで続行できなくなった負傷引き分け（TD）で、規定で勝ち上がった選手（作業2 2026-12-21）
                    tn = f'規定により{adv[0]}の勝者扱い'
                    win = 'draw'
                    mt = ('引き分け（負傷）', td[1], f'{int(td[2])}:{td[3]}')
                elif adv and not (b['w1'] or b['w2']) and len(adv) == 1 and not re.search(r'TD|負傷', txt) and len(b['scores']) == 3:
                    tn = f'規定により{adv[0]}の勝者扱い'   # 判定の引き分けで、報告書に「判定」の字が無いもの
                    win = 'draw'
                    mt = method_of(['判定'], 'draw', b['scores'])
                elif adv and not (b['w1'] or b['w2']):   # 引き分けで、優勢点などの規定で勝ち上がった選手
                    if len(adv) != 1 or not re.search(r'判定', txt) or re.search(r'TD|負傷', txt):
                        print('?? 規定の勝ち上がりが読めない', date, b['no'], n1, n2, txt)
                        skipped += 1
                        continue
                    tn = f'規定により{adv[0]}の勝者扱い'
                    win = 'draw'
                    mt = method_of(['判定'], 'draw', b['scores'])
                elif b['w1'] or b['w2']:
                    win = '1' if b['w1'] else '2'
                    mt = method_of(b['r1'] if win == '1' else b['r2'], win, b['scores'])
                elif re.search(r'引分|引き分け|ドロー', txt):
                    win = 'draw'
                    mt = method_of(['判定'] if '判定' in txt or '引分' in txt else b['r1'] + b['r2'], 'draw', b['scores'])
                elif len(b['scores']) == 3 and max(sum(x > y for x, y in b['scores']), sum(y > x for x, y in b['scores'])) < 2:
                    win = 'draw'   # どちらにも「勝」が無く、採点が引き分け（勝ち上がった選手は報告書に書いていない）
                    mt = method_of(['判定'], 'draw', b['scores'])
                else:
                    print('?? 勝者が読めない', date, b['no'], n1, n2, txt)
                    skipped += 1
                    continue
                if not mt and win != 'draw' and not re.search(r'KO|TD|反則|失格|棄権|続行', txt):   # 「判定」の字が無く、採点だけ書いてある試合
                    mt = method_of(['判定'], win, b['scores'])
                if not mt:
                    print('?? 決まり手が読めない', date, b['no'], n1, n2, b['r1'], b['r2'], b['scores'])
                    skipped += 1
                    continue
                if mt[0].startswith(('判定', '引き分け')) and not mt[1] and re.fullmatch(r'\d{1,2}', b['rnds']):
                    mt = (mt[0], b['rnds'], '')   # 判定は決められた回数（ほかの新人王戦の行と同じ）
                w = WCLS[b['cls']]
                title = f"{region}{w}級新人王{stage or '戦'}"
                rows.append({'date': date, 'venue': ven_of(venue), 'fighter1': n1, 'fighter2': n2, 'winner': win, 'method': mt[0], 'round': mt[1], 'time': mt[2],
                             'weight': w + '級', 'title': title, 'tnote': tn, 'url': urls.get(os.path.basename(f)) or month_url(f) or 'https://jbc.or.jp/result/',
                             'gym1': clean_gym(b['g1']), 'gym2': clean_gym(b['g2']), 'event': f"{int(date[:4]) - (date[5:7] <= '02' and stage == '決定戦')}年度 {ev}"})   # 1・2月の決定戦（2021-02-21・2022-02-06）は前の年度
    new = {o['date'] for o in rows}   # 今回読んだ日は新しく書き、ほかの日の行は残す（全部の PDF がそろっていなくても作り足せるように）
    rows += [o for o in read_tsv(os.path.join(D, 'jbc.tsv')) if o['date'] not in new]
    seen, uniq = set(), []
    for o in rows:   # 同じ報告書を二度取ったときの重なりを消す
        k = (o['date'], frozenset((nk(o['fighter1']), nk(o['fighter2']))))
        if k not in seen:
            seen.add(k)
            uniq.append(o)
    rows = sorted(uniq, key=lambda o: (o['date'], o['fighter1']))
    with open(os.path.join(D, 'jbc.tsv'), 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in rows:
            fp.write('\t'.join(str(o[c]).replace('\t', ' ') for c in COLS) + '\n')
    print('JBC の報告書の新人王戦', len(rows), '試合', '読めずに外した', skipped)


FILL = ['date', 'fighter1', 'fighter2', 'winner', 'venue', 'method', 'round', 'time', 'gym1', 'gym2', 'url']


def fill(srcs):
    """bouts.tsv の空の会場・所属・KO の時間を、報告書の全試合（○印のない試合も）から埋める表 data/boxing_shinjinou/jbc_fill.tsv を作る（作業2 2026-12-22）。
    同じ日・両方の名前が同じ試合だけ。前からある行は残す。勝者が違う試合は出すだけで書かない。"""
    nm = {r['wrong']: r['right'] for r in read_tsv(os.path.join(D, 'names.tsv'))}
    need = {}
    for o in read_tsv(os.path.join(D, 'bouts.tsv')):
        if not o['venue'] or not o['gym1'] or not o['gym2'] or ('KO' in o['method'] and not o['time'] and '終了' not in o['method']):
            need[o['date'], frozenset((nk(o['fighter1']), nk(o['fighter2'])))] = o
    p = os.path.join(D, 'jbc_fill.tsv')
    out = {(r['date'], r['fighter1'], r['fighter2']): r for r in read_tsv(p)}
    for s in srcs:
        urls = {}
        if os.path.exists(os.path.join(s, 'urls.tsv')):
            urls = dict(ln.rstrip('\n').split('\t') for ln in open(os.path.join(s, 'urls.tsv'), encoding='utf-8'))
        for f in sorted(glob.glob(os.path.join(s, '*.pdf'))):
            for date, venue, head, bouts in events(f):
                for b in bouts:
                    n = [nm.get(x, x) for x in (clean_name(b['n1']), clean_name(b['n2']))]
                    o = need.get((date, frozenset((nk(n[0]), nk(n[1])))))
                    if not o or not all(n):
                        continue
                    sw = nk(n[0]) != nk(o['fighter1'])
                    win = '' if b['w1'] == b['w2'] else '1' if b['w1'] != sw else '2'
                    if win and win != o['winner']:
                        print('!! 勝者が報告書と違う', date, o['fighter1'], o['fighter2'], o['winner'], win)
                        continue
                    mt = (method_of(b['r1'] if b['w1'] else b['r2'], '1' if b['w1'] else '2', b['scores']) if win else None) or ('', '', '')
                    g = [clean_gym(b['g1']), clean_gym(b['g2'])]
                    if sw:
                        g.reverse()
                    r = {'date': date, 'fighter1': o['fighter1'], 'fighter2': o['fighter2'], 'winner': o['winner'], 'venue': ven_of(venue or ''),
                         'method': mt[0], 'round': mt[1], 'time': mt[2], 'gym1': g[0], 'gym2': g[1],
                         'url': urls.get(os.path.basename(f)) or month_url(f)}
                    out[date, o['fighter1'], o['fighter2']] = {c: (re.sub(r'\s+', ' ', r[c])).strip() for c in FILL}
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(FILL) + '\n')
        for k in sorted(out):
            fp.write('\t'.join(out[k][c] for c in FILL) + '\n')
    print('jbc_fill.tsv', len(out), '試合')


def apply_fill(out):
    """jbc_fill.tsv を当てる：空の会場・所属、時間の空の KO・TKO（決まり手・R・時間を公式の報告書に合わせる）。"""
    t = {(r['date'], frozenset((nk(r['fighter1']), nk(r['fighter2'])))): r for r in read_tsv(os.path.join(D, 'jbc_fill.tsv'))}
    n = {'会場': 0, '所属': 0, '時間': 0}
    for o in out:
        r = t.get((o['date'], frozenset((nk(o['fighter1']), nk(o['fighter2'])))))
        if not r:
            continue
        sw = nk(r['fighter1']) != nk(o['fighter1'])
        if not o['venue'] and r['venue']:
            o['venue'] = r['venue']
            n['会場'] += 1
        for c in '12':
            g = r['gym' + ({'1': '2', '2': '1'}[c] if sw else c)]
            if not o.get('gym' + c) and g:
                o['gym' + c] = g
                n['所属'] += 1
        w = {'1': '2', '2': '1'}.get(r['winner'], r['winner']) if sw else r['winner']
        if o['winner'] == w and 'KO' in o['method'] and not o['time'] and 'KO' in r['method'] and '終了' not in o['method'] and (r['time'] or '終了' in r['method']):
            o['method'], o['round'], o['time'] = r['method'], r['round'], r['time']
            n['時間'] += 1
    print('報告書の全試合の表（jbc_fill.tsv）から', n)


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as fp:
        return list(csv.DictReader(fp, delimiter='\t', quoting=csv.QUOTE_NONE))


def rename(rows):
    """名前の字の直し（data/boxing_shinjinou/names.tsv：wrong, right, source。名鑑の字の誤りは JBC の報告書の字に、
    JBC の報告書の本名は名鑑のリングネームにそろえる。作業2 2026-12-21）。"""
    nm = {r['wrong']: r['right'] for r in read_tsv(os.path.join(D, 'names.tsv'))}
    for o in rows:
        for c in ('fighter1', 'fighter2'):
            if o.get(c) in nm:
                o[c] = nm[o[c]]
    return rows


def apply(out, verbose=True, src='jbc.tsv'):
    """out（bouts.tsv の行）に jbc.tsv（src で別の同じ形の表も。boxing_shinjinou_tk.py の tk.tsv）を当てる。足した数・会場を入れた数を返す。"""
    jb = rename(read_tsv(os.path.join(D, src)))
    rename(out)
    byd = {}
    for o in out:
        byd.setdefault(o['date'], []).append(o)
    add, ven, near, tm, gy = 0, 0, 0, 0, 0
    if src == 'jbc.tsv':   # 報告書の見出しの地区が書き違い（九州の興行に「西日本新人王」など）の興行は、名鑑・記事の試合の多いほうの地区に合わせる（作業2 2026-12-21）
        grp = {}
        for j in jb:
            k = {nk(j['fighter1']), nk(j['fighter2'])}
            o = next((o for o in byd.get(j['date'], []) if {nk(o['fighter1']), nk(o['fighter2'])} == k), None)
            grp.setdefault((j['date'], j['venue'], j['event']), []).append((j, o['event'].split(' ', 1)[-1] if o else None))
        for (d, v, ev), lst in grp.items():
            c = [e for _, e in lst if e]
            e0 = ev.split(' ', 1)[-1]
            top = max(set(c), key=c.count) if c else e0
            if top != e0 and c.count(top) > c.count(e0) and '対抗戦' not in e0 + top and '決定戦' not in e0 + top:
                a, b = e0.replace('新人王', ''), top.replace('新人王', '')
                print('報告書の地区を直した', d, v, e0, '→', top, len(lst))
                for j, _ in lst:
                    j['event'], j['title'] = j['event'].replace(a, b), re.sub('^' + a, b, j['title'])
    spell = {}
    for o in out:   # 新しく足す行の名前の字は、すでにある行の書き方にそろえる（髙→高など。サイトで同じ人が二人にならないように）
        for c in ('fighter1', 'fighter2'):
            spell.setdefault(nk(o[c]), o[c])
    for j in jb:
        k = {nk(j['fighter1']), nk(j['fighter2'])}
        same = [o for o in byd.get(j['date'], []) if {nk(o['fighter1']), nk(o['fighter2'])} == k]
        if same:
            for o in same:
                wj = j['winner'] if nk(o['fighter1']) == nk(j['fighter1']) else {'1': '2', '2': '1'}.get(j['winner'], j['winner'])
                if o['winner'] != wj:
                    print('!! 勝敗が', src, 'と違う', j['date'], o['fighter1'], o['fighter2'], o['winner'], j['fighter1'], j['winner'])
                if not o['venue'] and j['venue']:
                    o['venue'] = j['venue']
                    ven += 1
                if o['winner'] == wj and not o['time'] and j['time'] and o['round'] == j['round'] and o['method'].split('（')[0] == j['method'].split('（')[0]:
                    o['time'] = j['time']   # 同じ決まり手・同じ R で時間が空なら報告書の時間を入れる（作業2 2026-12-21）
                    tm += 1
                if o['winner'] == wj and (not o['method'] or o['method'] == '判定' and j['method'].startswith('判定')):   # 決まり手が空・採点なしの判定を、くわしいほうに（作業2 2026-12-21）
                    o['method'] = j['method']
                    o['round'], o['time'] = o['round'] or j['round'], o['time'] or j['time']
                if src == 'jbc.tsv' and o['winner'] == wj:   # 階級・地区・回戦の大きな区分は公式の報告書に合わせる（作業2 2026-12-21）
                    if o['weight'] and j['weight'] and o['weight'] != j['weight']:
                        print('階級を報告書に合わせた', j['date'], o['fighter1'], o['fighter2'], o['weight'], '→', j['weight'])
                        o['title'], o['tnote'] = (o[c].replace(o['weight'], j['weight']) for c in ('title', 'tnote'))
                        o['weight'] = j['weight']
                    if o['event'].split(' ', 1)[-1] != j['event'].split(' ', 1)[-1]:
                        print('大会を報告書に合わせた', j['date'], o['fighter1'], o['fighter2'], o['title'], '→', j['title'])
                        o['event'], o['title'], o['tnote'] = j['event'], j['title'], j['tnote']
                if not o['weight'] and j['weight']:   # 階級の無い行（記事の備考に階級が無い）に階級を入れる
                    o['weight'], o['title'] = j['weight'], o['title'].replace('新人王', j['weight'] + '新人王', 1)
                sw = nk(o['fighter1']) != nk(j['fighter1'])
                for c in ('1', '2'):   # 所属が空なら報告書の所属を入れる（作業6 2026-12-21）
                    jg = j.get('gym' + ({'1': '2', '2': '1'}[c] if sw else c), '')
                    if not o['gym' + c] and jg:
                        o['gym' + c] = jg
                        gy += 1
            continue
        if any({nk(o['fighter1']), nk(o['fighter2'])} & k for o in byd.get(j['date'], [])):
            near += 1
            if verbose:
                print('片方の名前だけ同じ試合があるので足さない', j['date'], j['fighter1'], j['fighter2'])
            continue
        o = {c: j.get(c, '') or '' for c in COLS}
        for c in ('fighter1', 'fighter2'):
            o[c] = spell.get(nk(o[c]), o[c])
        out.append(o)
        byd.setdefault(o['date'], []).append(o)
        add += 1
    if src == 'jbc.tsv':
        apply_fill(out)
    print(src, 'から足した', add, '会場を入れた', ven, '時間を入れた', tm, '所属を入れた', gy, '名前の字が違うかもしれず足さない', near)
    return out


def fix_year(out):
    """同じ日・同じ地区の大会で「〇年度」が行ごとに違うもの（出典の書き方の揺れ）をそろえる（作業2 2026-12-21）。
    多い方にそろえる。同じ数なら、1980年より後は試合の日の年（新人王戦は春に始まる）にし、それより前はそのまま。"""
    from collections import Counter
    grp = {}
    for o in out:
        m = re.match(r'(\d{4})年度 (.+)$', o.get('event', ''))
        if m:
            grp.setdefault((o['date'], m[2]), []).append((o, m[1]))
    n = 0
    for (d, ev), lst in grp.items():
        c = Counter(y for o, y in lst).most_common()
        if len(c) < 2:
            continue
        if c[0][1] > c[1][1]:
            y = c[0][0]
        elif d[:4] > '1980':
            y = d[:4]
        else:
            continue
        for o, y0 in lst:
            if y0 != y:
                o['event'] = f'{y}年度 {ev}'
                n += 1
    print('年度をそろえた', n)
    return out


def merge():
    p = os.path.join(D, 'bouts.tsv')
    out = read_tsv(p)
    apply(out)
    fix_year(out)
    out.sort(key=lambda o: (o['date'], o['fighter1']))
    with open(p, 'w', encoding='utf-8', newline='') as fp:
        fp.write('\t'.join(COLS) + '\n')
        for o in out:
            fp.write('\t'.join(str(o.get(c, '') or '').replace('\t', ' ') for c in COLS) + '\n')


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'parse':
        parse(sys.argv[2:])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'index':
        index(sys.argv[2:])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'fill':
        fill(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == 'merge':
        merge()
    else:
        print(__doc__)
