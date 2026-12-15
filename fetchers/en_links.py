"""アルファベット表記の入賞者（ASJJF・IBJJF・SJJIF など）を、日本語名の選手につなぐ表を作る。

決まり（同じ人とみなすのは、フルネームと所属がどちらも合うときだけ）:
1. フルネームが同じ
   ・JBJJF の公式結果に「日本語名＋ローマ字」で載った選手は、そのローマ字と比べる。
   ・ローマ字が載っていない日本語名の選手は、名前の読み（JBJJF の公式結果で使われた読みと、漢字の読み）を
     ローマ字にして比べる（「石井晴」→ Ishii Haru）。
   ・姓と名の順番、大文字小文字、長音の書き方（Gotou/Goto、Yuuzirou/Yujiro、Ishii/Ishi など）の違いは同じとみなす。
   ・同じ所属に同じ読みの日本語名が2人以上いるときは、どちらか決められないのでつながない。
2. 所属が同じ … その選手が載ったどれかの所属と、読みを比べて同じ（「Tri-Force Ikebukuro」と「トライフォース池袋」）。
3. data/en_links_manual.tsv に書いた組み合わせ（本人や管理者が同一人物と確かめたもの）は、そのままつなぐ。

使い方: pip install pykakasi && python3 fetchers/en_links.py
  → data/en_links.tsv（promotion, name_en, team, name_ja, team_ja）を作り直す。
"""
import csv, collections, difflib, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, 'data')
JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')


def tsv(p):
    p = os.path.join(DATA, p)
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def name_key(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(sorted(re.findall(r'[a-z]+', s)))


_K = None
def rom(s):
    global _K
    if _K is None:
        import pykakasi
        _K = pykakasi.kakasi()
    s = unicodedata.normalize('NFKC', s or '')
    return ''.join(x['hepburn'] for x in _K.convert(s)).lower()


def rn(x):
    """ローマ字の書き方の違いをそろえる"""
    x = re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower())
    for a, b in (('zy', 'j'), ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('zi', 'ji'), ('di', 'ji'), ('du', 'zu'), ('tu', 'tsu'),
                 ('si', 'shi'), ('ti', 'chi'), ('hu', 'fu'), ('shhi', 'shi'), ('tsshu', 'tsu'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm')):
        x = x.replace(a, b)
    x = re.sub(r'o[uoh](?![aiueo])', 'o', x)
    x = re.sub(r'([aiue])\1', r'\1', x)
    x = re.sub(r'ei$', 'e', x)
    return x


WORDS = [(r'brazilian|burajirian', 'B'), (r'jiu-?jitsu|juu?ju?tsu|jiujitsu|juujitsu|jiujutsu', 'J'),
         (r'academy|akademii|akademi', 'A'), (r'doujou|dojo|doujyou', 'D'), (r'gracie|gureishii', 'G'),
         (r'barra|bahha|baha', 'b'), (r'team|chiimu', 'T'), (r'gym|jimu', 'M'), (r'club|kurabu', 'K'),
         (r'japan|japon|nippon|nihon', '')]


def team_key(s):
    s = re.sub(r'[^a-z]', '', rom(s))
    for a, b in WORDS:
        s = re.sub(a, b, s)
    s = s.replace('tch', 'C').replace('ch', 'C').replace('sh', 'S')
    s = re.sub(r'c(?=[eiy])', 's', s)
    for a, b in (('ck', 'k'), ('c', 'k'), ('l', 'r'), ('v', 'b'), ('ph', 'f'), ('th', 's'), ('x', 'ks'), ('q', 'k'),
                 ('tsu', 'ts'), ('si', 'shi'), ('z', 's'), ('j', 'd')):
        s = s.replace(a, b)
    s = re.sub(r'(?<=[a-z])h', '', s)
    s = re.sub(r'[aeiou]', '', s)
    return re.sub(r'(.)\1+', r'\1', s)


_TK = {}
def tk(s):
    if s not in _TK:
        _TK[s] = team_key(s)
    return _TK[s]


def same_team(a, b):
    x, y = tk(a), tk(b)
    if not x or not y:
        return False
    return x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85


def fedp(f):
    f = (f or '').upper()
    for k in ('ASJJF', 'SJJJF', 'IBJJF', 'JBJJF'):
        if k in f:
            return k.lower()
    return 'jbjjf'


def main():
    rows = []   # (promotion, name, team, name_en_of_jbjjf)
    for r in tsv('podium.tsv'):
        rows.append((r.get('promotion') or 'jbjjf', (r.get('name_ja') or '').strip(), (r.get('name_en') or '').strip(), (r.get('team') or '').strip()))
    fed = {r['tid']: fedp(r.get('federation')) for r in tsv('matchlog/tournaments.tsv')}
    for r in tsv('matchlog/podium.tsv'):
        n = (r.get('name') or '').strip()
        rows.append((fed.get(r['tid'], 'jbjjf'), n if JP.search(n) else '', '' if JP.search(n) else n, (r.get('team') or '').strip()))
    # 日本語名の選手：名前ごとに、使った所属と、JBJJF の公式結果に載ったローマ字
    jp = collections.defaultdict(lambda: {'teams': set(), 'en': set()})
    for p, ja, en, t in rows:
        if ja:
            k = re.sub(r'[\s　・･]', '', ja)
            if t:
                jp[k]['teams'].add(t)
            if en:
                jp[k]['en'].add(name_key(en))
    # 読みを覚える（日本語名とローマ字の両方が載った選手から、姓・名の漢字の読み）
    SUR, GIV = collections.defaultdict(set), collections.defaultdict(set)
    for k, v in jp.items():
        for en in v['en']:
            toks = en.split()
            if len(toks) != 2 or not re.fullmatch(r'[一-龥々ヶ]+', k):
                continue
            for i in range(1, len(k)):
                s, g = k[:i], k[i:]
                rs = rn(rom(s))
                for a, b in (toks, toks[::-1]):
                    if rn(a) == rs:
                        SUR[s].add(rn(a)); GIV[g].add(rn(b))
    def readings(k):
        out = set()
        if not re.fullmatch(r'[一-龥々ヶぁ-んァ-ヶー]+', k):
            return out
        for i in range(1, len(k)):
            s, g = k[:i], k[i:]
            ss = SUR.get(s, set()) | {rn(rom(s))}
            gg = GIV.get(g, set()) | {rn(rom(g))}
            for a in ss:
                for b in gg:
                    if a and b:
                        out.add(frozenset((a, b)) if a != b else frozenset((a,)))
        return out
    # 所属ごとに、日本語名の選手を引けるようにする
    by_team = collections.defaultdict(set)
    for k, v in jp.items():
        for t in v['teams']:
            by_team[t].add(k)
    tkeys = collections.defaultdict(set)
    for t in by_team:
        tkeys[tk(t)].add(t)
    def teams_like(t):
        x = tk(t)
        if not x:
            return set()
        hit = set(tkeys.get(x, set()))
        for y, ts in tkeys.items():
            if y != x and y[:2] == x[:2] and difflib.SequenceMatcher(None, x, y).ratio() >= 0.85:
                hit |= ts
        return hit
    RD = {}
    manual = collections.defaultdict(list)   # ローマ字の名前ごと（行が多くなっても速く引けるように。作業H 2026-12-15 2回目）
    for m in tsv('en_links_manual.tsv'):
        if m.get('name_en') and m.get('name_ja'):
            manual[name_key(m['name_en'])].append((re.compile(m.get('team') or '.', re.I), m['name_ja']))
    by_en = collections.defaultdict(set)
    for k, v in jp.items():
        for e in v['en']:
            by_en[e].add(k)
    out, st, tcache = {}, collections.Counter(), {}
    for p, ja, en, t in rows:
        if ja or not en:
            continue
        key = (p, re.sub(r'\s+', ' ', en).strip(), t)
        if key in out:
            continue
        nk = name_key(en)
        m = next((m for m in manual.get(nk, ()) if m[0].search(t or '')), None)
        if m:
            out[key] = (m[1], t); st['管理者が確かめた組み合わせ'] += 1; continue
        # 1) JBJJF の公式結果のローマ字が同じ
        cands = by_en.get(nk, set()) if nk else set()
        if len(cands) == 1:
            k = next(iter(cands))
            hit = next((x for x in sorted(jp[k]['teams']) if same_team(t, x)), None)
            if hit:
                out[key] = (k, hit); st['公式のローマ字と所属が同じ'] += 1; continue
        # 2) 同じ所属の日本語名の選手で、名前の読みが同じ人が1人だけ
        toks = [rn(x) for x in nk.split()]
        if len(toks) != 2 or not t:
            st['つながらない'] += 1; continue
        want = frozenset(toks) if toks[0] != toks[1] else frozenset(toks[:1])
        if t not in tcache:
            tcache[t] = teams_like(t)
        ks = set()
        for tt in tcache[t]:
            ks |= by_team[tt]
        hits = []
        for k in ks:
            if k not in RD:
                RD[k] = readings(k)
            if want in RD[k]:
                hits.append(k)
        if len(hits) == 1:
            k = hits[0]
            out[key] = (k, next((x for x in sorted(jp[k]['teams']) if x in tcache[t]), '')); st['読みと所属が同じ'] += 1
        else:
            st['つながらない' if not hits else '同じ所属に同じ読みが2人以上'] += 1
    with open(os.path.join(DATA, 'en_links.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'name_en', 'team', 'name_ja', 'team_ja'])
        for (p, n, t), (ja, tj) in sorted(out.items()):
            w.writerow([p, n, t, ja, tj])
    print(dict(st), '→', len(out), '通りの表記を data/en_links.tsv に書いた')


if __name__ == '__main__':
    main()
