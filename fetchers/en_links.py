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
import csv, collections, difflib, json, os, re, sys, unicodedata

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
_GAL = None
_gk = lambda s: re.sub(r'[\s　・･.,\'’`\-‐ー]', '', unicodedata.normalize('NFKC', s or '')).lower()
def canon(s):
    """所属のそろえ先（data/gym_aliases.tsv。「Impacto Bjj Obu」→「IMPACTO JAPAN B.J.J」など。作業D 2026-12-15）"""
    global _GAL
    if _GAL is None:
        _GAL = {_gk(r['name']): r['to'].strip() for r in tsv('gym_aliases.tsv') if r.get('name') and r.get('to')}
    for _ in range(3):
        n = _GAL.get(_gk(s))
        if not n or n == s:
            break
        s = n
    return s


def tk(s):
    if s not in _TK:
        _TK[s] = team_key(s)
    return _TK[s]


def tks(s):
    """所属の読みの鍵（そのままの書き方と、そろえ先の書き方）"""
    return {x for x in (tk(s), tk(canon(s))) if x}


def same_team(a, b):
    return any(x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85 for x in tks(a) for y in tks(b))


def fedp(f):
    f = (f or '').upper()
    for k in ('ASJJF', 'SJJJF', 'IBJJF', 'JBJJF'):
        if k in f:
            return k.lower()
    return 'jbjjf'


def main():
    rows = []   # (promotion, name, team, name_en_of_jbjjf)
    for r in tsv('podium.tsv'):
        # name_ja の列にローマ字の名前が入っている出典（ブルテリアのブログなど）は、ローマ字の名前として扱う。日本語の名前のつもりで飛ばしていた（作業H 2026-12-15 3回目）
        ja, en = (r.get('name_ja') or '').strip(), (r.get('name_en') or '').strip()
        if ja and not JP.search(ja):
            ja, en = '', ja
        rows.append((r.get('promotion') or 'jbjjf', ja, en, (r.get('team') or '').strip()))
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
    # 入賞していない選手も：JBJJF などのトーナメント表・試合の記録（2021年〜）に「日本語名（所属）」で出た選手（作業D 2026-12-15）。
    # JBJJF では入賞が無く ASJJF で入賞している選手が、ローマ字のままだった
    bjj = {'jbjjf', 'ibjjf', 'asjjf', 'sjjjf', 'sjjif', 'jjfj'}
    try:
        bjj |= set(json.load(open(os.path.join(DATA, 'site.json'), encoding='utf-8')).get('bjj_promotions') or [])
    except (OSError, ValueError):
        pass
    evs = {r['event_id'] for p in ('core/events.tsv', 'auto/jbjjf/events.tsv', 'auto/jbjjf_small/events.tsv', 'bjj_reports/events.tsv') for r in tsv(p)
           if (r.get('promotion') or 'jbjjf') in bjj}
    nb = 0
    for p in ('gyms.tsv', 'auto/jbjjf/gyms.tsv', 'auto/jbjjf_small/gyms.tsv', 'bjj_reports/gyms.tsv'):
        for r in tsv(p):
            n, g = (r.get('name') or '').strip(), (r.get('gym') or '').strip()
            if p == 'gyms.tsv' and r.get('event_id') not in evs:
                continue
            k = re.sub(r'[\s　・･]', '', n)
            if JP.search(n) and g and len(k) >= 3:
                nb += k not in jp
                jp[k]['teams'].add(g)
    print('トーナメント表だけに出た日本語名の選手', nb)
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
        for x in tks(t):
            tkeys[x].add(t)
    def teams_like(t):
        hit = set()
        for x in tks(t):
            hit |= tkeys.get(x, set())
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
        if len(hits) > 1:
            # 同じ所属・同じ読みで、かな書きと漢字（「加藤チハヤ」と「加藤千早」）・字の形だけの違い（山﨑／山崎）は同じ選手なので、漢字の多い方・記録の所属の多い方にする（作業D 2026-12-15）
            kj = lambda x: len(re.findall(r'[一-龥々]', x))
            old = lambda x: x.translate(str.maketrans('﨑髙濵濱邉邊澤齋齊廣國眞德瀨惠', '崎高浜浜辺辺沢斎斎広国真徳瀬恵'))
            full = [h for h in hits if kj(h) == len(h)]
            part = [h for h in hits if kj(h) < len(h)]
            if len({old(h) for h in full}) == 1 and all(not re.search(r'[一-龥々]', h) or h[0] == full[0][0] for h in part):
                hits = [max(full, key=lambda h: (len(jp[h]['teams']), h))]
        if len(hits) == 1:
            k = hits[0]
            out[key] = (k, next((x for x in sorted(jp[k]['teams']) if x in tcache[t]), '')); st['読みと所属が同じ'] += 1
        else:
            if hits and os.environ.get('EN_DEBUG'):
                print('2人以上', en, t, hits)
            st['つながらない' if not hits else '同じ所属に同じ読みが2人以上'] += 1
    with open(os.path.join(DATA, 'en_links.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['promotion', 'name_en', 'team', 'name_ja', 'team_ja'])
        for (p, n, t), (ja, tj) in sorted(out.items()):
            w.writerow([p, n, t, ja, tj])
    print(dict(st), '→', len(out), '通りの表記を data/en_links.tsv に書いた')


if __name__ == '__main__':
    main()
