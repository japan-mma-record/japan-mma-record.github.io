"""宮城のキックボクシングの大会「HARDCORE聖域」と、そのアマチュア大会「聖域チャレンジ」の公式サイトの試合結果を自動で取り込む（作業E 14回目）。

読む所：https://www.muay-thai-pck.com/sanctuary/result.php?page=年 （2011年の第1回から、年ごとに全大会の結果がある）
書く所：data/mh_seiiki/events.tsv・bouts.tsv（週刊ファイトなどの取り込み mh_* と同じ形。build.py の mh_* の決まり〔同じ日の大会に抜けた試合だけ足す〕を使う）。
毎週（.github/workflows/seiiki.yml）今年と去年のページだけ読み、大会（日付）ごとに入れ替える。大会の番号は日付。

同じ日の同じ会場のプロ（HARDCORE聖域）とアマ（聖域チャレンジ）は1つの大会にまとめる（eFight・BOUTREVIEW から前に入れた大会にアマの試合が混ざっているため）。
ページの形：「PAGE TOP↑」で記事が分かれ、次の行が「2026年11月29日（日） 聖域チャレンジ５１」。試合は
  第１試合 ／ 聖域チャレンジ　３０ｋｇ級　１分３０秒２Ｒ（ＳＤ１） ／ ×大月　心湊（ＰＣＫ総本部）おおつき　みなと ／ ｖｓ ／ ○木幡　なつめ（ＰＣＫ総本部） こわた　なつめ ／ 判定３-０　勝者・…
または1行の「○笠原　葵愁（ＰＣＫ総本部）　ｖｓ　青沼　怜（笹羅ジム）×」、2015年の Ⅴ だけは印の無い1行の後に「判定　○　３-０　×」。
中止になった大会（2020年3月・2021年3月）は試合が無いので入らない。
印：◎＝KO・TKO勝ち ○＝判定勝ち ×●＝負け △＝引き分け（決まり手の書かれた約480試合で、◎は全部 KO・TKO、○は全部 判定）。
印だけで決まり手の行が無い試合は、◎を「KO」、○を「判定」とする。不戦勝・エキシビション・印の無い試合は入れない。

使い方: python3 fetchers/seiiki.py [--all] [保存したページのファイル…]
"""
import csv
import datetime
import html as H
import os
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mh_seiiki')
LIST = 'https://www.muay-thai-pck.com/sanctuary/result.php?page=%d'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
EV = ['sb_id', 'date', 'name', 'venue', 'url']
BT = ['sb_id', 'match_no', 'label', 'title', 'fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time', 'video', 'rule']
DATE = re.compile(r'^(\d{4})年(\d+)月(\d+)日\(.\)\s*(.*)$')
MK = '◎○〇◯×✕●△▲'
FI = re.compile(r'^([%s])?[-\s]*([^()]{1,30}?)\s*\((.+?)(?:\)|$)(.*)$' % MK)
TWO = re.compile(r'^([%s])\s*([^()]{1,30}?)\s*\(([^()]+)\).*?vs\s*([^()]{1,30}?)\s*\(([^()]+)\)[^%s]*([%s])\s*(.*)$' % (MK, MK, MK), re.I)
BARE = re.compile(r'^([^()%s]{1,30}?)\s*\(([^()]+)\)\s*vs\s*([^()]{1,30}?)\s*\(([^()]+)\)\s*$' % MK)
DATEFIX = {('2018-10-14', 'FINAL'): '2018-11-18'}   # 公式のページの日付の書き間違い（BOUTREVIEW・笹羅ジムの結果は11月18日）
NAMEFIX = {('2011-11-23', '中嶋崇'): '中島崇', ('2011-11-23', '猿人NAOTO'): '菊地直人', ('2015-08-02', '駿友'): '高橋駿友', ('2024-04-21', '宮田瀬那'): 'Ayrton瀬那'}   # 前からある大会（eFight・BOUTREVIEW）の同じ試合と同じ名前にする
VENUE = [('アズテック', '宮城・アズテックミュージアム'), ('聖域コロシアム', '宮城・聖域コロシアム'), ('名取市体育館', '宮城・名取市体育館'), ('白石キューブ', '宮城・白石キューブ')]
VDAY = dict([(d, VENUE[0][1]) for d in '2011-11-23 2012-05-20 2012-11-18 2013-11-17 2017-11-19 2022-03-27 2023-04-23 2023-11-19 2024-04-21 2024-11-17 2025-04-20 2026-04-19'.split()] +
            [(d, VENUE[1][1]) for d in '2017-03-26 2018-06-17 2019-05-26 2021-09-12 2023-06-25 2024-07-07 2024-09-22 2025-07-06 2025-11-16 2026-02-22 2026-07-12 2026-11-29'.split()])   # ページに会場が無い大会（出場した笹羅ジムの試合結果 sasara-gym.jp/fight/ の会場）
RES = re.compile(r'判定|KO|引き?分け?|ドロー|不戦|失格|反則|棄権|無効|ストップ')
HEAD = re.compile(r'第\s*\d+\s*試合|級|契約|\dR|kg|マッチ|決定戦')


def lines(page):
    t = re.sub(r'(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->', '', page)
    t = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</dd>|</dt>', '\n', t)
    t = H.unescape(re.sub(r'<[^>]+>', '', t))
    return [x.strip() for x in t.split('\n') if x.strip()]


def z(s):
    s = unicodedata.normalize('NFKC', s.replace('～', '〜')).replace('‐', '-').replace('ー-', 'ー')
    return re.sub(r'\s+', ' ', s).strip()


def name(n):
    n = re.sub(r'["”“‘’\'](.+?)["”“‘’\']', r'“\1”', n.strip(' 　・:'))
    n = re.sub(r'(?<=[ァ-ヶー]) +(?=[ァ-ヶ])', '・', n)
    return re.sub(r'(?<=[一-龥㐀-䶿豈-﫿ぁ-んァ-ヶ々ー]) +(?=[一-龥㐀-䶿豈-﫿ぁ-んァ-ヶ々])', '', n)


def gym(g):
    g = re.split(r'[/／]', g)[0].strip()
    g = re.sub(r' *連闘会$', '連闘会', g)
    return '' if re.search(r'級|王者|\d位', g) else re.sub(r'(?i)^HOSOKAWA$', 'HOSOKAWAジム', g)


def method(r, w, m1, m2):
    """決まり手の行から（決まり手・R・時間・点の向き）"""
    rd = tm = ''
    win = m1 if w == '1' else m2
    pts = None
    if re.search('KO', r):
        k = 'TKO' if 'TKO' in r else 'KO'
        x = re.search(r'(\d)\s*R', r)
        rd = x[1] if x else ''
        x = re.search(r'(?:(\d)\s*(?:分|:))\s*(\d\d)(?:秒)?|(\d\d)\s*秒|(\d)\s*分(?!\d)', re.sub(r'\d分(?:\d+秒)?\s*\d\s*R', '', r))
        if rd and x:
            tm = '%d:%02d' % ((int(x[1]), int(x[2])) if x[1] else (0, int(x[3])) if x[3] else (int(x[4]), 0))
        if '延長' in r and not rd:
            k = '延長' + k
        return k, rd, tm, None
    for a, b in re.findall(r'(?<!\d)([0-3])\s*[-ー―–]\s*([0-3])(?!\d)', r):
        pts = (int(a), int(b))
        if '延長判定' in r and re.search(r'延長(?:戦)?判定\s*%s' % a, r):
            break
    ext = '延長' if re.search(r'延長(?:戦)?\s*(?:\dR\s*)?判定|延長', r) else ''
    p = '%d-%d' % (max(pts), min(pts)) if pts else ''
    if w == 'draw':
        return '引き分け' + ('（%s判定%s）' % (ext, p) if p else ''), rd, tm, None
    for a in ('失格', '反則', '棄権'):
        if a in r and not pts:
            return a, rd, tm, None
    if '判定' in r or pts:
        return ext + ('負傷' if '負傷' in r else '') + '判定' + p, rd, tm, pts
    return ('KO' if win == '◎' else '判定'), rd, tm, None


def parse(ls):
    """1年分のページを読み、[(日付, 題名, 会場, 試合の一覧)] を返す"""
    arts, cur = [], None
    start = True
    for x in ls:
        y = z(re.sub(r'\s*⟨[^⟩]*⟩\s*', '', x))
        if y.startswith('PAGE TOP'):
            start, cur = True, None
            continue
        m = DATE.match(y)
        if m and start and m[4] and not m[4].startswith('主催'):
            cur = ('%04d-%02d-%02d' % (int(m[1]), int(m[2]), int(m[3])), m[4].strip(), [])
            arts.append(cur)
            start = False
        elif cur and y:
            cur[2].append(y)
    out = []
    for d, nm, body in arts:
        for (bad, w), good in DATEFIX.items():
            if d == bad and w in nm:
                d = good
        ven = next((v for x in [nm] + body for k, v in VENUE if k in x and '次回' not in x), '') or VDAY.get(d, '')
        b2, i = [], 0
        while i < len(body):   # 「A（ジム） vs B（ジム）」／「判定 ○ 3-0 ×」の形を、印の付いた1行に直す
            m, r = BARE.match(body[i]), body[i + 1] if i + 1 < len(body) else ''
            ks = re.findall('[%s]' % MK, r)
            if m and len(ks) == 2:
                b2 += ['%s%s(%s) vs %s(%s)%s' % (ks[0], m[1], m[2], m[3], m[4], ks[1]), re.sub('[%s]' % MK, '', r)]
                i += 2
            else:
                b2.append(body[i])
                i += 1
        body = b2
        rows, head, sec, f, k = [], [], '', [], 0

        def flush(res):
            nonlocal f, head
            if len(f) == 2:
                (m1, n1, g1), (m2, n2, g2) = f
                t = re.sub(r'^\W*', '', ' '.join(head))
                t = re.sub(r'^.*?第\s*\d+\s*試合\s*[・:]?\s*', '', t).strip()
                r = ' '.join(res)
                W, L, D = '◎○〇◯', '×✕●', '△▲'
                w = 'draw' if m1 + m2 and all(m in D for m in m1 + m2) else '1' if m1 + '×' != '×' and m1 in W and m2 in L or not m1 and m2 and m2 in L else '2' if m2 and m2 in W and m1 in L or not m2 and m1 and m1 in L else ''
                if w in ('1', '2') and re.search('引き?分け', r) and not re.search('延長|本戦', r):   # 王者の引き分け防衛で、王者に○が付いているもの
                    w = 'draw'
                vw = re.search(r'勝者\s*[・:]?\s*([^\s(※]+)', r)
                if vw and w != 'draw':   # 「勝者・阿部」の名前で確かめる（印が無い試合は、これで勝者を決める）
                    hit = [k for k, n in (('1', n1), ('2', n2)) if name(n).strip('“').startswith(name(vw[1]).strip('“')[:3])]
                    if len(hit) == 1:
                        if w and w != hit[0]:
                            # 「※渡辺が…王者へ」と判定の点（上の選手から見た点）も見て、多い方にする
                            champ = re.search(r'※([^\sが]+)が\S*.*王者', r)
                            p = re.search(r'判定\s*([0-3])\s*-\s*([0-3])', r)
                            vote = [w, hit[0]]
                            if champ:
                                vote += [k for k, n in (('1', n1), ('2', n2)) if name(n).startswith(champ[1])]
                            if p and p[1] != p[2]:
                                vote.append('1' if p[1] > p[2] else '2')
                            a, b = vote.count('1'), vote.count('2')
                            print('印と「勝者・」が合わない', d, t, f, r, vote)
                            w = '1' if a > b else '2' if b > a else 'x'
                        elif not w and not m1 + m2:
                            w = hit[0]
                if '不戦' in r + t or re.search('エキシビ', t + sec):
                    pass
                elif not w:
                    if m1 + m2:
                        print('勝敗の印が合わない', d, t, f, r)
                else:
                    mt, rd, tm, pts = method(r, w, m1, m2)
                    w = '' if w == 'x' else w
                    if pts and w in ('1', '2') and (pts[0] > pts[1]) != (w == '1') and pts[0] != pts[1]:
                        print('点の向きが逆', d, t, f, r)
                    tt = t
                    lim = re.search(r'(\d)分\s*(?:(\d\d)秒)?\s*[×x]?\s*(\d)\s*R', t)
                    if lim and not rd and re.match('判定|引き分け', mt) and '延長' not in mt:
                        rd, tm = lim[3], '%s:%s' % (lim[1], lim[2] or '00')
                    ama = re.search(r'チャレンジ|challenge|アマ|キッズ|kid|セミ・?プロ', nm if not re.search(r'HARD|BRAVE|サンク|サンクチュアリ', nm, re.I) else tt + ' ' + sec, re.I)
                    rows.append(dict(title=tt, fighter1=name(n1), gym1=gym(g1), fighter2=name(n2), gym2=gym(g2), winner=w, method=mt, round=rd, time=tm, video='', label='',
                                     rule='アマチュア（立ち技）' if ama else 'キック', _res=r, _m=(m1, m2)))
                head = []
            f = []
        res = []
        x0, skip = '', False
        for k, x in enumerate(body):
            x0 = body[k - 1] if k else ''
            t2 = TWO.match(x)
            f1 = None if t2 else FI.match(x)
            if f1 and not f1[1]:   # 印の無い選手の行は「vs」の前か後だけ
                nx = body[k + 1] if k + 1 < len(body) else ''
                if not (re.match(r'(?i)^vs\W*$', nx) or re.match(r'(?i)^vs\W*$', x0)):
                    f1 = None
            if f1 and skip:   # 上の選手が読めなかった試合の下の選手
                skip = False
                continue
            if HEAD.search(x) and re.match(r'^\W*第\s*\d+\s*試合', x):
                skip = False
                if len(f) == 1:
                    f, res = [], []
            if t2:
                flush(res)
                res = []
                f = [(t2[1], t2[2], t2[3]), (t2[6], t2[4], t2[5])]
                if t2[7]:
                    res.append(t2[7])
                    if '不戦' in x:
                        res.append('不戦勝')
            elif f1:
                if len(f) == 2:
                    flush(res)
                    res = []
                if '不戦' in x:
                    res.append('不戦勝')
                f.append((f1[1] or '', f1[2], f1[3]))
            elif RES.search(x) and f and not re.match(r'^\W*第\s*\d+\s*試合|^[■▼<【]|^聖域(?!.*勝)', x):
                res.append(x)
            elif re.match(r'^(?:vs|VS)\W*$', x):
                if len(f) != 1:
                    print('読めない試合（上の選手）', d, x0, f)
                    f, res = [], []
                    skip = True
            elif re.match(r'^(?:vs|VS)\W*$', x0):
                print('読めない試合（下の選手）', d, x, f)
                f, res = [], []
            else:
                if len(f) == 2:
                    flush(res)
                    res = []
                if len(f) == 0 and HEAD.search(x) and not re.search(r'^[※(]|勝者|(?:王者|チャンピオン)(?:へ|に)', x):
                    if re.match(r'^\W*第\s*\d+\s*試合', x) or x[0] in '■<▼':
                        head = []
                    head = (head + [x])[-2:]
                elif re.search(r'アマチュア|オープニング|チャレンジ|Future|プロ', x) and not f:
                    sec = x
        flush(res)
        out.append((d, nm, ven, rows))
    return out


def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60)
    return r.read().decode('utf-8', 'replace')


def read(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def evname(n):
    n = re.sub(r'(?<=\d)ー(?=\d)|(?<=[a-z])ー', '-', n).replace('&', '＆')
    n = re.sub(r'\s*-\s*(?:1st|2nd|FINAL)\s*-?$|\s*-?\s*(?:1st|2nd|FINAL)-$', lambda m: '-' + m[0].strip(' -') + '-', n, flags=re.I)
    n = re.sub(r'(?i)HARD ?CORE ?聖域 ?', 'HARDCORE聖域', n)
    n = re.sub(r'(?i)聖域 ?(?:CHALLENGE?|チャレンジ)\s*', '聖域チャレンジ', n).replace('聖域〜サンクチュアリ〜', '聖域〜サンクチュアリ〜')
    n = re.sub(r'(?<=聖域チャレンジ)(X{0,1}(?:IX|IV|V?I{0,3}))(?=$|\W)', lambda m: str({'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10, 'XI': 11}.get(m[1], m[1])), n)
    return re.sub(r'\s*(?:聖域コロシアム大会|\(聖域コロシアム大会\))$', '', n).strip()


def build(pages):
    """同じ日の記事を1つの大会にまとめる"""
    day = {}
    for ls in pages:
        for a in parse(ls):
            day.setdefault(a[0], []).append(a)
    res = []
    for d, arts in sorted(day.items()):
        arts.sort(key=lambda a: bool(re.search(r'HARD|KICK', a[1], re.I)))   # アマが先、プロが後
        rows, seen, names, ven = [], set(), [], ''
        for _, nm, v, rs in arts:
            ven = ven or v
            if rs and evname(nm) not in names:
                names.insert(0, evname(nm))
            if not re.search(r'CHALLENGE|チャレンジ', nm, re.I) and len(rs) > 1:
                rs = rs[::-1]   # プロの大会はメインから順に書いてある
            for r in rs:
                r['fighter1'], r['fighter2'] = NAMEFIX.get((d, r['fighter1']), r['fighter1']), NAMEFIX.get((d, r['fighter2']), r['fighter2'])
                k = frozenset((r['fighter1'], r['fighter2']))
                if (k, r['title']) not in seen:
                    seen.add((k, r['title']))
                    rows.append(dict(r, match_no=str(len(rows) + 1)))
        if rows:
            i = d.replace('-', '')
            res.append(({'sb_id': i, 'date': d, 'name': '＆'.join(names), 'venue': ven, 'url': LIST % int(d[:4]) + '#' + i}, [dict(r, sb_id=i) for r in rows]))
    return res


def main():
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    if files:
        pages = [[x for x in open(p, encoding='utf-8').read().split('\n')] if p.endswith('.txt') else lines(open(p, encoding='utf-8', errors='replace').read()) for p in files]
    else:
        y = (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))).year
        pages = []
        for n in range(2011 if '--all' in sys.argv else y - 1, y + 1):
            pages.append(lines(get(LIST % n)))
            time.sleep(1)
    evs = {r['sb_id']: r for r in read(os.path.join(OUT, 'events.tsv'))}
    bts = {}
    for r in read(os.path.join(OUT, 'bouts.tsv')):
        bts.setdefault(r['sb_id'], []).append(r)
    got = 0
    today = (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))).strftime('%Y-%m-%d')
    for ev, rows in build(pages):
        if ev['date'] > today:
            continue
        if len(rows) < len(bts.get(ev['sb_id'], [])) * 0.8:   # ページの形が変わって読めなくなったときに、前の試合を消さない
            print('試合が読めない', ev)
            continue
        if ev['sb_id'] in evs and not ev['venue']:
            ev['venue'] = evs[ev['sb_id']]['venue']
        evs[ev['sb_id']], bts[ev['sb_id']] = ev, rows
        got += 1
        print(ev['date'], ev['name'], ev['venue'], len(rows))
    if not got:
        sys.exit('1つも読めなかった')
    os.makedirs(OUT, exist_ok=True)
    order = sorted(evs.values(), key=lambda e: e['date'])
    for p, cols, rs in (('events.tsv', EV, order), ('bouts.tsv', BT, [r for e in order for r in bts.get(e['sb_id'], [])])):
        with open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='') as f:
            f.write('\t'.join(cols) + '\n')
            for r in rs:
                f.write('\t'.join(re.sub(r'[\t\r\n]', ' ', r.get(c) or '') for c in cols) + '\n')


if __name__ == '__main__':
    main()
