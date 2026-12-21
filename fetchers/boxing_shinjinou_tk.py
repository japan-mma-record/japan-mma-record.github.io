#!/usr/bin/env python3
"""全日本新人王戦を「ボクシング新人王への道」（tk-box-hp.amebaownd.com。2019〜2021年度の新人王トーナメントの全試合を階級ごとに書いたページ）から読む（作業2 2026-12-21）。

  python3 fetchers/boxing_shinjinou_tk.py parse <フォルダ> [<フォルダ>…]
      … textdump.yml で取ったページ（https_tk_box_hp_amebaownd_com_posts_*.txt）を読み、data/boxing_shinjinou/tk.tsv を作る。
  python3 fetchers/boxing_shinjinou_tk.py merge
      … tk.tsv と day_venues.tsv を data/boxing_shinjinou/bouts.tsv に当てる（boxing_shinjinou.py の parse の最後でも同じことをする）。

tk.tsv の当て方は JBC の報告書（boxing_shinjinou_jbc.py の apply）と同じ：同じ日・同じ両選手なら会場・時間・所属の空きだけ入れ、
どちらの名前も無い試合だけを新しく足す。ページの勝敗・決まり手は書いてあるものだけ。棄権・中止・計量失格は試合にしない。
day_venues.tsv（date, event, venue, url, fighter, note）は、協会・ジム・本人のブログなどに会場が書いてある日の表。その日・その大会で会場が空の行にだけ入れる（fighter があればその選手の試合だけ）。
"""
import csv, glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxing_shinjinou_jbc as JB
D, COLS = JB.D, JB.COLS
Z = str.maketrans('０１２３４５６７８９－’”（）．', '0123456789-\'"().')
DAY = re.compile(r'^(20\d\d)年 ?(\d+)月 ?(\d+)日\s*(\S.*?)\s*\((\S+?[都府県])\)(.*)$')
HEAD = re.compile(r'^(東日本|西日本|中日本|西部日本|中日本・?西部日本|全日本)?新人王(戦西軍代表決定戦|決勝戦|対抗戦|戦)[\s\u3000]*\d回戦[\s\u3000]*(.+?級)')
MAN = re.compile(r'^([●○△])[\s\u3000]*(.+?)[\s\u3000]*\(([^()]+)\)')
VEN = {'後楽園ホール': '東京・後楽園ホール', '堺市産業振興センター': '大阪・堺市産業振興センター', 'グリーンツダジム': '大阪・グリーンツダジム'}


def name(s):
    p = [x for x in re.split(r'[\s\u3000]+', s) if x]
    return ''.join(p) if len(p) < 3 else ' '.join(p)


def lines(f):
    for l in open(f, encoding='utf-8', errors='replace'):
        l = re.sub(r'⟨[^⟩]*⟩', '', l).strip().translate(Z).replace('ウエルター', 'ウェルター').replace('準決勝戦', '準決勝')
        if l:
            yield l


def result(s, y):
    """(決まり手, R, 時間, 引き分けか)"""
    m = re.match(r'(KO|TKO)(\d)R終了', s)
    if m:
        return f'{m[1]}（{m[2]}R終了）', m[2], '', False
    m = re.match(r'(KO|TKO)(\d)(?:R|回)[\s\u3000]*(?:(\d+)[\'分])?[\s\u3000]*(\d+)["秒]', s)
    if m:
        return m[1], m[2], f'{int(m[3] or 0)}:{int(m[4]):02d}', False
    m = re.match(r'判定[\s\u3000]*(\d)-(\d)', s)
    if m:
        a, b = sorted((m[1], m[2]), reverse=True)
        return f'判定{a}-{b}', None, '', False
    m = re.match(r'引き分け[\s\u3000]*(\d)-(\d)', s)
    if m:
        a, b = sorted((m[1], m[2]), reverse=True)
        return ('引き分け' if (a, b) == ('0', '0') else f'引き分け（判定{a}-{b}）'), None, '', True
    m = re.match(r'TD(\d)R[\s\u3000]*(\d+)\'(\d+)"(.*)$', s)
    if m and 'ドロー' in m[4]:
        return '引き分け（負傷）', m[1], f'{int(m[2])}:{int(m[3]):02d}', True
    return None


def parse(srcs):
    out, seen = [], set()
    for f in sorted({f for s in srcs for f in glob.glob(os.path.join(s, '*tk_box_hp_amebaownd_com_posts_*.txt'))}):
        url = 'https://tk-box-hp.amebaownd.com/posts/' + re.search(r'posts_(\d+)', f)[1]
        ls = list(lines(f))
        ttl = next((l for l in ls if re.match(r'20\d\d年.*WORKS', l)), '')
        cur = None
        Y = re.match(r'(20\d\d)年', ttl)[1] if ttl else ''
        q = []
        for l in ls:
            m = DAY.match(l)
            if m:
                cur = ('%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])), VEN.get(m[4].strip(), m[4].strip()))
                l = m[6].strip()
                if not l:
                    q = []
                    continue
            elif re.match(r'20\d\d年 ?\d+月', l):
                print('日付の行が読めない', url, l)
                cur = None
            m = HEAD.match(l)
            if m:
                q = [m]
                rd = re.search(r'(\d)回戦', l)[1]
                continue
            if not q or not cur:
                continue
            q.append(l)
            men = [MAN.match(x) for x in q[1:]]
            men = [x for x in men if x]
            if l.startswith('※') and out and out[-1]['url'] == url and out[-1]['winner'] == 'draw' and re.search('優勢点|勝者扱い|優勝', l):
                for c in ('fighter1', 'fighter2'):
                    if JB.nk(out[-1][c]) in JB.nk(l):
                        out[-1]['tnote'] = f'規定により{out[-1][c]}の勝者扱い'
                q = [q[0]]
                continue
            if len(men) != 2 or len(q) < 4:
                continue
            res = next((r for r in (result(x, Y) for x in q[1:]) if r), None)
            h, a, b = q[0], men[0], men[1]
            q = [h]
            if not res:
                print('決まり手が読めない', url, cur, [x for x in (a[0], b[0])])
                continue
            draw = res[3]
            marks = a[1] + b[1]
            if draw and marks != '△△' or not draw and marks not in ('○●', '●○'):
                print('印と決まり手が合わない', url, marks, res)
                continue
            rg, st, w = h[1] or '全日本', h[2], h[3].replace('・', '').replace(' ', '').replace('\u3000', '')
            if st == '対抗戦':
                rg = '中日本・西部日本'
            if st == '戦西軍代表決定戦':
                title, ev = f'全日本{w}新人王西軍代表決定戦', f'{Y}年度 全日本新人王決定戦（西軍代表決定戦）'
            elif rg == '全日本':
                title, ev = f'全日本{w}新人王決定戦', f'{Y}年度 全日本新人王決定戦'
            else:
                title = f'{rg}{w}新人王' + {'決勝戦': '決勝', '対抗戦': '対抗戦', '戦': '戦'}[st]
                ev = f'{Y}年度 {rg}新人王' + ('対抗戦' if st == '対抗戦' else '')
            k = (cur[0], frozenset((JB.nk(name(a[2])), JB.nk(name(b[2])))))
            if k in seen:
                continue
            seen.add(k)
            out.append({'date': cur[0], 'venue': cur[1], 'fighter1': name(a[2]), 'fighter2': name(b[2]), 'winner': 'draw' if draw else '1' if a[1] == '○' else '2',
                        'method': res[0], 'round': res[1] or rd, 'time': res[2], 'weight': w, 'title': title, 'tnote': '', 'url': url,
                        'gym1': JB.clean_gym(a[3]), 'gym2': JB.clean_gym(b[3]), 'event': ev})
    out.sort(key=lambda o: (o['date'], o['title'], o['fighter1']))
    write('tk.tsv', out)
    print('tk.tsv', len(out))


def write(fn, rows):
    with open(os.path.join(D, fn), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def apply(out, verbose=True):
    for t in ('tk.tsv', 'boxon.tsv', 'boxnews.tsv'):   # boxon.tsv は boxing_shinjinou_boxon.py（2009〜2013年の結果の記事）、boxnews.tsv は boxnews.net などの月ごとの全試合の結果（2001〜2004年。作業7 2026-12-21）
        JB.apply(out, verbose, t)
    V = JB.read_tsv(os.path.join(D, 'day_venues.tsv'))
    n = 0
    for v in V:
        for o in out:
            if not o['venue'] and (o['date'], o['event']) == (v['date'], v['event']) and (not v['fighter'] or JB.nk(v['fighter']) in (JB.nk(o['fighter1']), JB.nk(o['fighter2']))):
                o['venue'] = v['venue']
                n += 1
    print('日ごとの会場の表（day_venues.tsv）から会場を入れた', n)
    NM = {r['wrong']: r['right'] for r in JB.read_tsv(os.path.join(D, 'names.tsv'))}
    cards = {}   # 新人王戦の印が無い興行の会場（JBC の報告書の対戦に両方の選手の名前があるとき）
    for c in JB.read_tsv(os.path.join(D, 'jbc_cards.tsv')) if os.path.exists(os.path.join(D, 'jbc_cards.tsv')) else []:
        for b in c['fighters'].split('、'):
            cards[c['date'], frozenset(JB.nk(NM.get(x, x)) for x in b.split('×'))] = c['venue']
    n = 0
    for o in out:
        k = (o['date'], frozenset((JB.nk(o['fighter1']), JB.nk(o['fighter2']))))
        if not o['venue'] and k in cards:
            o['venue'] = cards[k]
            n += 1
    print('JBC の興行の一覧から会場を入れた', n)
    import boxing_cards as BC   # 2001〜2006年の全試合の表（作業7 2026-12-21）
    BC.fill(out)
    # 決勝・決定戦・西軍代表決定戦・対抗戦は1つの興行なので、同じ日・同じ大会の決勝どうしで会場をそろえる
    fin = lambda o: re.search(r'(新人王決勝|決定戦|対抗戦)$', o['title'])
    known = {}
    for o in out:
        if o['venue'] and fin(o):
            known.setdefault((o['date'], o['event'], fin(o)[1]), set()).add(o['venue'])
    n = 0
    for o in out:
        if not o['venue'] and fin(o):
            v = known.get((o['date'], o['event'], fin(o)[1]), ())
            if len(v) == 1:
                o['venue'] = next(iter(v))
                n += 1
    print('同じ日の決勝どうしで会場をそろえた', n)
    for o in out:   # 同じ会場の書き方（半角・全角の括弧と空白）をそろえる
        o['venue'] = o['venue'].replace('(', '（').replace(')', '）').replace('\u3000', ' ')
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'parse':
        parse(sys.argv[2:])
    else:
        rows = JB.read_tsv(os.path.join(D, 'bouts.tsv'))
        a = len(rows)
        apply(rows)
        JB.fix_year(rows)
        rows.sort(key=lambda o: (o['date'], o['fighter1']))
        write('bouts.tsv', rows)
        print('bouts.tsv', a, '→', len(rows))
