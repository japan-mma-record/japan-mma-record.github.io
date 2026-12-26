"""ブラジルブログの「柔術プリースト」の記事（配信した試合の一覧：「■区分 決勝戦」「名前 / 所属 vs 名前 / 所属」）の漢字・カタカナの名前を、
公式結果（ASJJF・SJJIF・SJJJF・IBJJF・JJFJ・BJJ MATCH LOG の入賞。ローマ字の名前）の同じ大会・同じ区分の入賞者につなぐ候補を出す。（作業10 2026-12-26 17回目）

決勝戦に出た2人は、その区分の1位か2位。準決勝に出た2人は1〜3位。それより前の回戦は順位が分からないので使わない。
大会の日付：記事の中の「2/14 愛知県武道館」「12/20-21 …」「2019年2月10日…」の行（年は記事の日付から。記事より後の日付なら前の年）。
日付の行が無い記事は、記事の日付の400日前までの大会で、漢字の名前を1字ずつの読みで最後まで読める人（btb_links の Yomi.score が 1）だけ。
同じ大会・同じ区分（男女・帯・年齢・階級）・順位が合う人の中で、読みの近さが一番で、2番目と離れている人が1人だけのときだけ。

使い方（pip install pykakasi）:
  1. textdump.yml（links=1）で https://btbrasil.livedoor.biz/archives/cat_50244661.html?p={1-80} を取る（カテゴリの一覧のページに記事の本文が全部入っている）。
  2. python3 fetchers/priest_links.py <取ったフォルダ>
  → 標準出力に en_links_manual.tsv の形の行（もうつながっている人は出ない）。標準エラーに、合わなかった行。
"""
import collections, datetime, glob, os, re, sys, unicodedata
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'fetchers'))
import btb_links as B

JP = re.compile('[ぁ-んァ-ヶ一-龥]')
DIV = re.compile(r'^■?\s*(.+?)\s*(決勝戦|準決勝|決勝)(?:\s*/.*)?$')
ARTS = []
PHOTO = re.compile(r'^(?:⟨[^⟩]*⟩\s*)+')


def articles(folder):
    """[(住所, 記事の日付, 題, 行)]"""
    out = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.txt'))):
        lines = open(f, encoding='utf-8').read().split('\n')
        day, cur = None, None
        for x in lines:
            m = re.match(r'^(20\d\d)年(\d+)月(\d+)日$', x.strip())
            if m:
                day = datetime.date(*map(int, m.groups()))
                continue
            m = re.search(r'Permalink ⟨(https://btbrasil\.livedoor\.biz/archives/\d+\.html)⟩', x)
            if m and day:
                cur = out.setdefault(m[1], [day, '', []])
                continue
            if cur is not None:
                if x.startswith('【柔術プリースト】') and not cur[1]:
                    cur[1] = x
                cur[2].append(PHOTO.sub('', x).strip())
    return [(u, d, t, ls) for u, (d, t, ls) in out.items()]


def dates(line, art, title):
    """行の日付 → [日付]（なければ None）"""
    m = re.search(r'(20\d\d)年(\d+)月(\d+)日', line)
    if m:
        return [datetime.date(*map(int, m.groups()))]
    m = re.match(r'^(\d{1,2})/(\d{1,2})(?:\s*[（(][^）)]*[）)])?(?:\s*[-～〜]\s*(?:(\d{1,2})/)?(\d{1,2}))?(?:[\s　（(]|$)', line)
    if not m:
        return None
    mo, d1 = int(m[1]), int(m[2])
    d2 = int(m[4]) if m[4] else d1
    mo2 = int(m[3]) if m[3] else mo
    ys = re.findall(r'20\d\d', title)
    y = int(ys[-1]) if ys else art.year
    try:
        a = datetime.date(y, mo, d1)
        if not ys and a > art:
            y -= 1
            a = datetime.date(y, mo, d1)
        b = datetime.date(y + (1 if mo2 < mo else 0), mo2, d2)
    except ValueError:
        return None
    return [a + datetime.timedelta(i) for i in range((b - a).days + 1)][:6]


def person(s):
    """「名前 / 所属」「名前（所属）」「名前(所属) / Romaji(Team)」→ (名前, 所属)"""
    s = re.sub(r'^[○×●■◯◎△▲・\s]+', '', unicodedata.normalize('NFKC', s).strip())
    s = re.split(r'\s/\s(?=[A-Za-z][A-Za-z .\-\']+\()', s)[0]
    m = re.match(r'^(.+?)\s*\((.+)\)$', s)
    if m and JP.search(m[1]):
        return m[1].strip(), m[2].strip()
    if ' / ' in s:
        a, b = s.split(' / ', 1)
        return a.strip(), b.strip()
    return s, ''


def bouts(arts):
    """[(住所, 記事の日付, 大会の日付のリスト〔無ければ None〕, 区分, 順位の集合, 名前, 所属)]"""
    out = []
    for u, D, title, ls in arts:
        ev = None
        i = 0
        while i < len(ls):
            x = ls[i]
            d = dates(x, D, title) if len(x) < 60 else None
            if d:
                ev = d
            m = DIV.match(x)
            if m and i + 3 < len(ls) + 1:
                ys = [y for y in ls[i + 1:i + 8] if y]
                if len(ys) >= 3 and ys[1].lower() in ('vs', 'ｖｓ', 'vs.'):
                    pl = {'1', '2'} if m[2] != '準決勝' else {'1', '2', '3'}
                    for y in (ys[0], ys[2]):
                        nm, tm = person(y)
                        if JP.search(nm) and len(nm) <= 20:
                            out.append((u, D, ev, m[1].strip(), pl, nm, tm))
            i += 1
    return out


def links(bs, log=sys.stderr):
    Y = B.Yomi()
    day = B.events()
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    n = collections.Counter()
    T = {u: t for u, _, t, _ in ARTS}
    STOP = {'asjjf', 'sjjjf', 'sjjif', 'part', 'jiu', 'jitsu', 'open', 'championship', 'the', 'dumau', 'and', 'gi', 'no', 'kids', 'japan', 'international', 'pro'}
    def guess(u, D):
        """日付の行が無い記事：題の英字の語（大会名）がそろう、記事の日付の200日前までの大会の日付"""
        t = T.get(u, '').lower()
        w = set(re.findall('[a-z]{3,}', t)) - STOP
        y = re.findall('20\\d\\d', t)
        if not w:
            return None
        hit = []
        for k in range(0, 200):
            dd = D - datetime.timedelta(k)
            for _, name, _ in day.get(dd.isoformat(), []):
                nw = set(re.findall('[a-z]{3,}', name.lower()))
                if w <= nw and (not y or y[-1] in name):
                    hit.append(dd)
        return sorted(set(hit))[-2:] or None
    for u, D, ev, div, pl, nm, team in bs:
        c = B.canon(div)
        if not ev:
            ev = guess(u, D)
        ds = ev or [D - datetime.timedelta(k) for k in range(0, 400)]
        cand = []
        for dd in ds:
            for eng, _, prs in day.get(dd.isoformat(), []):
                for x in prs:
                    k = B.canon(x[0])
                    if x[1] in pl and k[:2] == c[:2] and (not c[3] or k[3] == c[3]) and (not c[2] or k[2] == c[2]) and (eng or k[4]) == c[4]:
                        cand.append(x)
        nm2 = re.sub(r'[\s・]', '', nm)
        if any(x[4].replace(' ', '').replace('・', '') == nm2 for x in cand):
            n['もう同じ名前'] += 1
            continue
        sc = sorted({(Y.score(nm, x[2]), x[2], x[3]) for x in cand if not x[4] and '..' not in x[2]}, reverse=True)
        need = (.86 if re.search('[一-龥]', nm) else .72) if ev else 1
        if not ev and not re.search('[一-龥]', nm):
            need = 2
        if sc and sc[0][0] >= need and (len(sc) < 2 or sc[1][1] == sc[0][1] or sc[1][0] < sc[0][0] - .15):
            n['候補'] += 1
            out[sc[0][1:]][nm2 if re.search('[一-龥]', nm) else nm].append((u, round(sc[0][0], 2), team))
        else:
            n['合わない'] += 1
            one = [x for x in sc if x[0] >= .4]
            if ev and re.search('[一-龥]', nm) and len({y[1] for y in sc}) == 1 and one:
                print('要確認', ev[0], div, nm, team, one[0][1], one[0][2], round(one[0][0], 2), u, file=log)
            print('合わない', D, ev and ev[0], div, sorted(pl), nm, team, [(round(a, 2), b, t) for a, b, t in sc[:3]], len(cand), file=log)
    print(dict(n), file=log)
    return out


def rows(out):
    r = []
    for row in B.safe(B.rows_of(out)):
        for (en, t), v in out.items():
            if en == row[0] and row[2] in v:
                us = v[row[2]]
                row[3] = f'同じ人（柔術プリーストの配信試合の一覧 {us[0][0]} の「{row[2]}（{us[0][2]}）」と、公式結果の同じ大会・同じ区分の決勝・準決勝に出た入賞者〔{t}〕。読みも同じ）作業10 2026-12-26 17回目'
                break
        r.append(row)
    return r


def main():
    arts = []
    for p in sys.argv[1:]:
        if p != '--pairs':
            arts += articles(p)
    if '--pairs' in sys.argv:
        o = pair_links(pairs(arts))
        for (en, t), v in sorted(o.items()):
            for ja, us in v.items():
                print(en, t, ja, us[0][0], us[0][1], len(v), sep='\t')
        return
    global ARTS
    ARTS = arts
    bs = bouts(arts)
    print('記事', len(arts), '試合の人', len(bs), '日付あり', sum(1 for b in bs if b[2]), file=sys.stderr)
    for r in rows(links(bs)):
        print('\t'.join(r))



# ---- 2つ目のやり方：公式のトーナメント表（data/auto/asjjf_bracket・asjjf_pdf・ibjjf_bracket）の試合と、2人の組で照らす（決勝・準決勝より前の回戦も使える）----
def bracket():
    """{日付: [(区分の canon, ノーギか, 選手1, 所属1, 選手2, 所属2, 大会番号)]}"""
    import csv, divja
    T = lambda p: list(csv.DictReader(open(os.path.join(HERE, 'data', p), encoding='utf-8'), delimiter='\t')) if os.path.exists(os.path.join(HERE, 'data', p)) else []
    out = collections.defaultdict(list)
    for d in ('auto/asjjf_bracket', 'auto/asjjf_pdf', 'auto/ibjjf_bracket'):
        ev = {r['event_id']: r for r in T(d + '/events.tsv')}
        gy = {(r['event_id'], r['match_no'], r['name']): r['gym'] for r in T(d + '/gyms.tsv')}
        for r in T(d + '/bouts.tsv'):
            e = ev.get(r['event_id'])
            if not e or not e.get('date'):
                continue
            ng = bool(re.search('no-?gi|ノーギ', e['name'], re.I))
            c = B.canon(divja.div_ja(r['weight']) or r['weight'])
            out[e['date']].append((c, ng, r['fighter1'], gy.get((r['event_id'], r['match_no'], r['fighter1']), ''), r['fighter2'], gy.get((r['event_id'], r['match_no'], r['fighter2']), ''), r['event_id']))
    return out


def pairs(arts):
    """[(住所, 大会の日付, 区分, 回戦, (名前A, 所属A), (名前B, 所属B))]（日付の分かる記事だけ）"""
    RD = re.compile(r'^■?\s*(.+?)\s*(決勝戦|準決勝|決勝|[０-９\d一二三四１-９]+回戦|準々決勝)(?:\s*/.*)?$')
    out = []
    for u, D, title, ls in arts:
        ev = None
        for i, x in enumerate(ls):
            d = dates(x, D, title) if len(x) < 60 else None
            if d:
                ev = d
            m = RD.match(x)
            if m and ev:
                ys = [y for y in ls[i + 1:i + 8] if y]
                if len(ys) >= 3 and ys[1].lower() in ('vs', 'ｖｓ', 'vs.'):
                    out.append((u, ev, m[1].strip(), m[2], person(ys[0]), person(ys[2]), 'ノーギ' in title or bool(re.search('no-?gi', title, re.I))))
    return out


def pair_links(ps, log=sys.stderr):
    import csv
    Y = B.Yomi()
    br = bracket()
    link = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(HERE, 'data', 'en_links.tsv'), encoding='utf-8'), delimiter='\t'):
        link[B.nkey(r['name_en'])].add(re.sub(r'[\s・]', '', r['name_ja']))
    def sc(ja, en):
        j = re.sub(r'[\s・]', '', ja)
        if j in link.get(B.nkey(en), ()):
            return 1.0
        return Y.score(ja, en) if JP.search(ja) else 0
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    n = collections.Counter()
    for u, ev, div, rnd, (a, ta), (b, tb), ng0 in ps:
        c = B.canon(div)
        ng = c[4] or ng0
        cand = []
        for dd in {x + datetime.timedelta(k) for x in ev for k in (-1, 0, 1)}:
            for k, ngb, f1, g1, f2, g2, eid in br.get(dd.isoformat(), []):
                if k[:2] == c[:2] and (not c[3] or k[3] == c[3]) and (not c[2] or k[2] == c[2]) and ngb == ng:
                    for (x1, h1), (x2, h2) in (((f1, g1), (f2, g2)), ((f2, g2), (f1, g1))):
                        s1, s2 = sc(a, x1), sc(b, x2)
                        cand.append((s1 + s2, min(s1, s2), max(s1, s2), (x1, h1, s1), (x2, h2, s2), eid))
        cand.sort(reverse=True)
        if not cand:
            n['表に試合なし'] += 1
            continue
        best = cand[0]
        sec = next((x for x in cand[1:] if {x[3][0], x[4][0]} != {best[3][0], best[4][0]}), None)
        if best[2] < .86 or best[1] < .45 or (sec and sec[0] > best[0] - .4):
            n['決まらない'] += 1
            continue
        n['試合が決まった'] += 1
        for (ja, tm), (en, h, s) in (((a, ta), best[3]), ((b, tb), best[4])):
            if s == 1.0 or not JP.search(ja) or (s < .5 and not re.search('[一-龥]', ja)):
                continue
            key = re.sub(r'[\s・]', '', ja) if re.search('[一-龥]', ja) else ja
            out[(en, h)][key].append((u, round(s, 2), tm))
            print('つなぐ', ev[0], div, rnd, ja, tm, '=', en, h, round(s, 2), '／相手', (b if ja == a else a), '=', (best[4] if ja == a else best[3])[0], best[5], file=log)
    print(dict(n), file=log)
    return out


if __name__ == '__main__':
    main()
