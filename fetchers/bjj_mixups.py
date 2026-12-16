"""柔術の選手ページの「別の人の混ざり」と、二重の大会を見つける道具（作業H 2026-12-16 13回目）。

python3 build.py のあとに実行する（_site を読むだけ。自動では直さない）。出たものを目で見て、data/split_person.tsv・data/aliases.tsv などを直す。
  python3 fetchers/bjj_mixups.py same     … 同じ大会に、年代・帯・所属・階級が合わない区分で出ている人（同じ名前の親子・別人の混ざり）
  python3 fetchers/bjj_mixups.py day      … 同じ日に、離れた所の2つの大会に出ている人
  python3 fetchers/bjj_mixups.py reading  … 1つのページに、読みのまるで違うローマ字の名前が2つ以上あるもの（石川雄大＝Yudai と Takehiro など）。
                                            結婚して名字が変わった人・頭文字だけの名前も出る
  python3 fetchers/bjj_mixups.py alias    … 名前をそろえる表（aliases・same_person・bjj_same_page）の組のうち、直す前の名前で見ると、
                                            同じ日の同じ大会に別の帯・別の年代で出ているもの（宮崎元／山崎元、山本宏規／山本宏樹 など。まとめてはいけない組）
  python3 fetchers/bjj_mixups.py events   … 入賞者の半分以上が同じ2つの大会（同じ大会が別の名前で二重に入っている）。道着とノーギの組は正しい
"""
import collections, csv, difflib, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]
import bjj_same_candidates as C
import en_links as EL

JA = re.compile('[ぁ-んァ-ヶ一-龥]')
tsv = lambda p: list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))


def load():
    """選手 → [(日付, 大会id, 区分, 順位か勝敗, 出典の名前, 所属)]（柔術の団体だけ）"""
    J = lambda p: json.load(open(p, encoding='utf-8'))
    ev = {e[0]: e for e in J('_site/data/events.json')}
    F, bj = J('_site/data/fighters.json'), set(J('data/site.json')['bjj_promotions'])
    R = collections.defaultdict(list)
    for fn in os.listdir('_site/pd'):
        e = ev.get(fn[:-5])
        for p in J('_site/pd/' + fn) if e and e[2] in bj else ():
            if len(p) > 5 and p[5]:
                R[p[5]].append((e[1], e[0], p[0] or '', str(p[1]), p[2] or '', p[3] or ''))
    for k, bs in J('_site/data/bouts.json').items():
        if k in ev and ev[k][2] in bj:
            for b in bs:
                for n, g in ((1, 16), (3, 17)):
                    if b[n]:
                        R[b[n]].append((ev[k][1], k, b[9] or '', '○' if b[5] in (1, 2) and (b[5] == 1) == (n == 1) else '●', b[n + 1] or '', (b[g] if len(b) > g else '') or ''))
    return ev, F, R


def same(ev, F, R):
    for k, v in R.items():
        E = collections.defaultdict(set)
        for x in v:
            E[x[1]].add(x)
        for e, r in E.items():
            why = []
            a = [t for t in (C.ages(x[2]) for x in r) if t]
            if a and max(t[0] for t in a) - min(t[1] for t in a) > 1:
                why.append('年代')
            b = {C.RANK[m[1]] for m in (C.BELT.search(x[2]) for x in r) if m and '/' not in m[1]}
            if b and max(b) - min(b) >= 2:
                why.append('帯')
            w = [C.WT.index(m[1]) for m in (re.search('(' + '|'.join(sorted(C.WT, key=len, reverse=True)) + ')級', x[2]) for x in r) if m]
            if w and max(w) - min(w) >= 4:
                why.append('階級')
            D = collections.defaultdict(set)
            for x in r:
                if x[5]:
                    D[EL.canon(x[5])].add(re.sub('（.*?）', '', x[2]))
            if len(D) > 1 and any(not p & q and not any('オープン' in z or '団体' in z for z in p | q) for p in D.values() for q in D.values() if p is not q):
                why.append('所属')
            if why:
                print('・'.join(why), ev[e][1], ev[e][3][:40], F[k][0], k, sorted({(x[2], x[3], x[5]) for x in r})[:6], sep=' | ')


AREA = {'東京': '関東', '神奈川': '関東', '千葉': '関東', '埼玉': '関東', '群馬': '関東', '茨城': '関東', '栃木': '関東', '山梨': '関東', '静岡': '東海', '愛知': '東海',
        '岐阜': '東海', '三重': '東海', '大阪': '関西', '京都': '関西', '兵庫': '関西', '奈良': '関西', '滋賀': '関西', '和歌山': '関西'}
PREF = re.compile('東京|大阪|北海道|愛知|福岡|神奈川|千葉|埼玉|静岡|群馬|沖縄|京都|兵庫|広島|宮城|新潟|岐阜|三重|茨城|栃木|長野|岡山|山口|熊本|鹿児島|長崎|佐賀|大分|宮崎|香川|愛媛|徳島|高知|'
                  '石川|富山|福井|滋賀|奈良|和歌山|岩手|青森|秋田|山形|福島|山梨|島根|鳥取|フィリピン|グアム|韓国|台湾|中国|アメリカ|ブラジル|アブダビ')


def day(ev, F, R):
    for k, v in R.items():
        D = collections.defaultdict(dict)
        for x in v:
            m = PREF.search(ev[x[1]][4] or '') if len(x[0]) == 10 else None
            if m:
                D[x[0]].setdefault(AREA.get(m[0], m[0]), (ev[x[1]][3][:30], x[2], x[5]))
        for d, a in D.items():
            if len(a) > 1:
                print(d, F[k][0], k, a, sep=' | ')


def reading(ev, F, R):
    sk = lambda w: re.sub('ou', 'o', re.sub('(.)\\1+', r'\1', EL.rn(w)))
    for k, v in R.items():
        if not re.search('[一-龥]', F.get(k, [''])[0]):
            continue
        g = collections.defaultdict(list)
        for x in v:
            w = re.findall('[a-z]+', unicodedata.normalize('NFKD', x[4]).encode('ascii', 'ignore').decode().lower())
            if not JA.search(x[4]) and '..' not in x[4] and len(w) == 2 and min(map(len, w)) > 1:
                g[tuple(sorted(map(sk, w)))].append(x)
        ks, rt = list(g), lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
        bad = [(r, a, b) for i, a in enumerate(ks) for b in ks[:i] for r in [max(min(rt(a[0], b[p]), rt(a[1], b[1 - p])) for p in (0, 1))] if r < .6]
        if bad:
            r, a, b = min(bad)
            s = lambda q: f"{q[0][4]}（{len(q)}件 {q[0][0][:7]}〜{q[-1][0][:7]} {q[0][2]}→{q[-1][2]} {q[-1][5]}）"
            print(f'{r:.2f}', F[k][0], k, s(sorted(g[a])), s(sorted(g[b])), sep=' | ')


def alias(*_):
    key = lambda s: re.sub(r'[\s　・･]', '', s or '').lower()
    G = collections.defaultdict(set)
    for f in ('aliases', 'same_person', 'bjj_same_page'):
        for r in tsv(f'data/{f}.tsv'):
            a, b = key(r['name'].split('@')[0]), key((r['to'] or '').split('@')[0])
            if a and b and a != b:
                G[b] |= {a, b}
    want, O = set().union(*G.values()), collections.defaultdict(lambda: collections.defaultdict(set))
    T = {r['tid']: r['date'] for r in tsv('data/matchlog/tournaments.tsv')}
    for r in tsv('data/podium.tsv'):
        for n in {key(r['name_ja']), key(r['name_en'])} & want:
            O[n][r['date']].add((r['division'] or '', r['team'] or ''))
    for r in tsv('data/matchlog/podium.tsv'):
        if key(r['name']) in want:
            O[key(r['name'])][T.get(r['tid']) or ''].add((r['division'], r['team'] or ''))
    tr = {'white': '白', 'blue': '青', 'purple': '紫', 'brown': '茶', 'black': '黒'}
    belts = lambda v: {tr.get(x.lower(), x) for q in v for x in re.findall('白|青|紫|茶|黒|white|blue|purple|brown|black', q[0], re.I)}
    age = lambda v: {('M' + (re.search(r'(?:マスター|master)\s*(\d?)', q[0], re.I) or ' ')[1]) if re.search('マスター|master', q[0], re.I) else 'A' if re.search('アダルト|adult', q[0], re.I) else '子' for q in v}
    for t, ns in G.items():
        ns = sorted(ns)
        for i, a in enumerate(ns):
            for b in ns[:i]:
                for d in set(O[a]) & set(O[b]):
                    x, y = O[a][d], O[b][d]
                    if len(d) == 10 and ((belts(x) and belts(y) and not belts(x) & belts(y)) or not age(x) & age(y)):
                        print(d, '→' + t, a, sorted(x)[:3], b, sorted(y)[:3], sep=' | ')


def events(ev, F, R):
    E, I = collections.defaultdict(set), collections.defaultdict(set)
    for k, v in R.items():
        for x in v:
            if x[3].isdigit():
                t = (k, x[3], re.sub('（.*?）', '', x[2]))
                E[x[1]].add(t)
                I[t].add(x[1])
    P = collections.Counter((a, b) for s in I.values() if len(s) < 15 for a in s for b in s if a < b)
    for (a, b), c in P.most_common():
        m = min(len(E[a]), len(E[b]))
        if c >= 3 and c / m >= .5:
            print(f'{c}/{m}', *ev[a][1:4], a, len(E[a]), *ev[b][1:4], b, len(E[b]), sep=' | ')


if __name__ == '__main__':
    m = sys.argv[1] if len(sys.argv) > 1 else ''
    if m not in ('same', 'day', 'reading', 'alias', 'events'):
        sys.exit(__doc__)
    globals()[m](*(load() if m != 'alias' else ()))
