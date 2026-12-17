"""IBJJF の日本の大会の公式の全入賞者（data/auto/ibjjf_japan/podium.tsv、fetchers/ibjjf_japan.py）のうち、サイトに足りないものを選ぶ（作業D 2026-12-16 21回目）。build.py が使う。"""
import collections
import re
import unicodedata


def clean(n):
    """IBJJF の結果ページの、選手の登録の重複の印（「(repetido 216340)」「(REPETIDO 1) (DUPLICATED 1)」「(Repetido: 2)」「(repitido 3)」）を名前から外す（作業2 2026-12-17）"""
    return re.sub(r'\s*\(?\s*(?:DUPLICATED?|REP[EI]TIDO)\b[^()]*\)?', '', n or '', flags=re.I).strip()


def toks(s):
    return re.findall(r'[a-z]+', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())


def same(short, full):
    """公式の頭文字だけの名前（「K. Iketani」）と、トーナメント表の全部の名前（「Keiichi Iketani」）が同じ人か"""
    a, b = toks(short), toks(full)
    if sorted(a) == sorted(b):
        return True
    if len(a) < 2 or len(a[0]) != 1:
        return False
    rest = list(b)
    for x in a[1:]:
        if x not in rest:
            return False
        rest.remove(x)
    return any(x.startswith(a[0]) for x in rest)


def missing(official, have, bouts, div):
    """official＝その大会の公式の行、have＝サイトの入賞 [区分, 順位, 名前, …]、bouts＝(区分, 名前1, 名前2) の一覧、div＝区分を日本語にする関数。
    → 足す入賞 [区分, 順位, 名前, 所属]。区分と順位ごとに、公式の人数よりサイトが少ないときだけ、サイトに無い名前の分を足す"""
    bare = lambda d: re.sub(r'（[^（）]*(?:kg|lb)[^（）]*）$', '', d or '', flags=re.I)
    H, O, B = collections.defaultdict(list), collections.OrderedDict(), collections.defaultdict(set)
    for p in have:
        H[bare(p[0]), str(p[1])].append(p[2])
    for r in official:
        d = div(r['division'])
        O.setdefault((bare(d), str(r['place'])), []).append((d, clean(r['name_en']), r.get('team') or ''))
    for d, a, b in bouts:
        B[bare(div(d))] |= {x for x in (a, b) if x}
    out = []
    for k, v in O.items():
        lack = len(v) - len(H[k])
        if lack <= 0:
            continue
        new = [x for x in v if not any(same(x[1], h) for h in H[k])]
        if len(new) != lack:   # 漢字の名前などで、どれが足りないか決められない
            continue
        for d, n, t in new:
            c = [x for x in B[k[0]] if same(n, x)]
            out.append([d, k[1], c[0] if len(c) == 1 else n, t])
    return out
