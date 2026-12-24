"""名前の書き方の小さな違いで2つに分かれている選手ページの候補を出す（作業4 2026-12-24。調べもの用。自動では直さない）。

build のあとに実行する（_site を読むだけ。要 pykakasi）。
  python3 fetchers/page_variants.py bjj  … 柔術の選手ページ（試合・入賞）で、同じジムの
        ①ローマ字の1字違い・空白・ハイフン・姓名の順・ミドルネームの有無だけの違い（Nils Dahl / Nils Dahi、Ra Seung Yeob / Ra Seungyeob、Justin Nelson / Justin Lamar Nelson。ミドルネームの組は「Paulo Alexandre」のようなよくある名前・Jr. の付く親子に気をつける）
        ②カタカナの1字違い（ヴァグナー・タダ / ヴァギナー・タダ）
        ③20字で切れた名前（「Yamashita Rafael Hi..」）と、語の順番が違っても当てはまる切れていない名前（同じジムに1人だけ）
        を出す。帯・年齢の区分が食い違う組・同じ大会に両方の名前で出ている組・対戦している組は出さない。
        先頭の C は「2年以内に帯・年齢・階級が続く入賞・試合がある」。
  python3 fetchers/page_variants.py mma  … 総合・キックの選手ページで、同じ所属の1字違い・旧字・記号・カタカナの書き方違い（同じ日に両方の名前で出ていない・時期の間が3年以内）。
出た行を目で見て、柔術は data/bjj_same_page.tsv（ページの名前どうし）、総合・キックは data/bout_ids.tsv（試合ごと。同じ名前の別の人を巻き込まないため）に書く。
きょうだいらしい組（Kian / Ian、Shinpei / Shunpei など名前が別の語になるもの）・男女の名前（Kyle / Kyley）はつながない。
すでに data/bjj_same_page.tsv・split_person.tsv にある名前は出さない。
"""
import collections, contextlib, io, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'fetchers')]


def ed1(a, b):
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(b[:k] + b[k + 1:] == a for k in range(len(b)))


KANA = (('ヴァ', 'バ'), ('ヴィ', 'ビ'), ('ヴェ', 'ベ'), ('ヴォ', 'ボ'), ('ヴ', 'ブ'), ('ティ', 'チ'), ('ディ', 'ジ'), ('ドゥ', 'ド'), ('トゥ', 'ト'), ('ァ', 'ア'), ('ィ', 'イ'), ('ゥ', 'ウ'), ('ェ', 'エ'), ('ォ', 'オ'), ('ッ', ''), ('ャ', 'ヤ'), ('ュ', 'ユ'), ('ョ', 'ヨ'), ('ヅ', 'ズ'), ('ヂ', 'ジ'))
OLD = str.maketrans('髙﨑濵濱邊邉齋齊澤嶋廣櫻眞國德瀨惠曽凜栁嵜', '高崎浜浜辺辺斎斎沢島広桜真国徳瀬恵曾凛柳崎')


def norm(s):
    s = unicodedata.normalize('NFKC', s or '').translate(OLD).lower()
    s = re.sub(r'[\s・=＝･.\-ー－―‐~～〜_’\'"“”‘「」『』☆★♪!！?？♡♥※#＃*＊]', '', s)
    for a, b in KANA:
        s = s.replace(a, b)
    return s


def bjj():
    with contextlib.redirect_stdout(io.StringIO()):
        import bjj_romaji_pages as P
    import bjjsame
    F, rec, C, EL, NG, vs, JP = P.F, P.rec, P.C, P.EL, P.NG, P.vs, P.JP
    done = {l.split('\t')[0] for f in ('bjj_same_page.tsv', 'split_person.tsv') for l in open(os.path.join('data', f), encoding='utf-8')}
    rows = lambda i: [(i,) + (r[0], r[1], r[2], 1, '', r[3]) for r in rec[i]]
    cont = lambda a, b: bjjsame.close([(r[0], r[1], r[2]) for r in rec[a]], [(r[0], r[1], r[2]) for r in rec[b]])
    fits = lambda a, b: C.fits(rows(a), rows(b)) and (a, b) not in vs and (b, a) not in vs
    KATA = re.compile(r'^[ァ-ヶー・\s]+$')
    byg = collections.defaultdict(set)
    for i in rec:
        if i in F:
            for r in rec[i]:
                g = EL.canon(r[3])
                if g and g not in NG:
                    byg[g].add(i)
    seen = set()
    for g, ids in byg.items():
        ids = sorted(ids)
        if len(ids) > 1500:
            continue
        tk = {i: (' '.join(sorted(re.findall(r'[a-z]+', F[i][0].lower()))) if not JP.search(F[i][0]) else (norm(F[i][0]) if KATA.match(F[i][0]) else None)) for i in ids}
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a, b = ids[x], ids[y]
                ta, tb = tk[a], tk[b]
                if (a, b) in seen or not ta or not tb or F[a][0] in done or F[b][0] in done or F[a][0] == F[b][0]:
                    continue
                sa, sb = set(ta.split()), set(tb.split())
                same = ta == tb or (len(ta) >= (8 if ta.isascii() else 5) and ed1(ta, tb)) or (ta.isascii() and min(len(sa), len(sb)) >= 2 and (sa < sb or sb < sa))
                if not same or (ta.isascii() != tb.isascii()):
                    continue
                seen.add((a, b))
                if fits(a, b):
                    print('C' if cont(a, b) else '-', F[a][0], len(rec[a]), F[b][0], len(rec[b]), g, sep=' | ')
    # 20字で切れた名前
    tok = lambda s: re.findall(r'[a-z]+', s.lower())
    idx = collections.defaultdict(set)
    for i in rec:
        if i in F and not F[i][0].endswith('..'):
            for t in tok(F[i][0]):
                idx[t].add(i)
    for i in rec:
        if i not in F or not F[i][0].endswith('..') or F[i][0] in done:
            continue
        ts = tok(F[i][0][:-2])
        if len(ts) < 2:
            continue
        full, pre = ts[:-1], ts[-1]
        cand = set.intersection(*[idx[t] for t in full])
        cand = {j for j in cand if any(t.startswith(pre) for t in tok(F[j][0]))}
        gi = {EL.canon(r[3]) for r in rec[i]} - NG
        hit = [j for j in cand if gi & ({EL.canon(r[3]) for r in rec[j]} - NG)]
        if len(hit) == 1 and fits(i, hit[0]):
            print('切れた名前', F[i][0], len(rec[i]), F[hit[0]][0], len(rec[hit[0]]), sorted(gi)[:1], sep=' | ')


def mma():
    F = json.load(open('_site/data/fighters.json', encoding='utf-8'))
    ev = {e[0]: e for e in json.load(open('_site/data/events.json', encoding='utf-8'))}
    rec = collections.defaultdict(list)
    for k, bs in json.load(open('_site/data/bouts.json', encoding='utf-8')).items():
        e = ev.get(k)
        if not e:
            continue
        for b in bs:
            if re.search('柔術|グラップ|空手|ボクシング', str(b[11] or '')) or '帯' in str(b[9]):
                continue
            for n, g in ((1, 16), (3, 17)):
                if b[n]:
                    rec[b[n]].append((e[1], k, b[g] if len(b) > g else ''))
    done = {l.split('\t')[0] for l in open('data/split_person.tsv', encoding='utf-8')}
    byg = collections.defaultdict(set)
    for i, rs in rec.items():
        for r in rs:
            if norm(r[2]):
                byg[norm(r[2])].add(i)
    seen = set()
    for g, ids in byg.items():
        ids = sorted(i for i in ids if i in F)
        if len(ids) > 400:
            continue
        nm = {i: norm(F[i][0]) for i in ids}
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a, b = ids[x], ids[y]
                p, q = nm[a], nm[b]
                if (a, b) in seen or len(p) < 3 or len(q) < 3 or F[a][0] in done or F[b][0] in done or not (p == q or ed1(p, q)):
                    continue
                seen.add((a, b))
                da, db = {r[0] for r in rec[a]}, {r[0] for r in rec[b]}
                if da & db:
                    continue
                gap = min(abs(int(s[:4]) - int(t[:4])) for s in da for t in db if s[:4].isdigit() and t[:4].isdigit())
                if gap <= 3:
                    print(gap, F[a][0], a, len(rec[a]), F[b][0], b, len(rec[b]), g, min(da), max(da), min(db), max(db), sep=' | ')


if __name__ == '__main__':
    {'bjj': bjj, 'mma': mma}[sys.argv[1] if len(sys.argv) > 1 else 'bjj']()
