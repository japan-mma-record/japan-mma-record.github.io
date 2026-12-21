"""試合の名前がローマ字のままの日本人選手（海外の記録サイトから入った試合）の漢字の名前を、取ったことのある記事から探す（作業6 2026-12-22）。

使い方（python3 build.py と python3 fetchers/gym_articles.py fetch のあと。pip install pykakasi）:
  python3 fetchers/kanji_from_articles.py [--no-history] [textdump のフォルダ…] > 候補.tsv
      textdump のフォルダは gym_articles.py と同じ（links=html、住所を並べた urls.txt を置く。livedoor_split.py の出力でもよい）。
読み方：サイトの選手の「漢字の名前とローマ字の名前」の組から、姓・名の漢字と読みの対応を作り、ローマ字の選手「Shota Saito」の読みに合う漢字の名前を、
  大会の45日前〜10日後の記事（または大会の出典の記事）から探す。その試合の相手の名前（相手もローマ字なら、その読みに合う漢字）が
  前後120字の中にあるとき（組）か、同じ大会のほかの選手が4人以上出てくる記事（一覧）だけ候補に出す。前後に漢字が続くときは〔 〕で出す。候補が2通り以上のときは「?」を付ける。
出る列：大会, 試合番号, ローマ字, 今の選手番号, 漢字, 相手, 記事の数, 組か一覧か, 住所, 記事のその場所の文
候補は必ず目で見て（写真の人・同じ読みの別の人・道場の名前でないか）、data/bout_ids.tsv（event_id, match_no, name, fighter_id, name_to, source）に書く。推測で入れない。
"""
import sys, os, re, json, collections, datetime, unicodedata
import csv
import gym_articles as ga
A = ga.args
REPO = ga.REPO
D = datetime.date.fromisoformat
rom0 = re.compile(r"([A-Za-z'-]+) ([A-Za-z'-]+)")
JP = r'[一-龥々〆ヶぁ-んァ-ヴー]'
V = {'髙': '高', '﨑': '崎', '濵': '浜', '濱': '浜', '邊': '辺', '邉': '辺', '齋': '斎', '齊': '斉', '澤': '沢', '櫻': '桜', '廣': '広', '國': '国', '眞': '真', '嶋': '島', '龍': '竜'}


def ro(s):
    """ローマ字の書き方の違い（長音・ou・oh・mb・si/shi など）をそろえる"""
    s = unicodedata.normalize('NFKD', s.lower())
    s = re.sub('[^a-z]', '', s)
    for x, y in (('ou', 'o'), ('oo', 'o'), ('oh', 'o'), ('uu', 'u'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm'), ('tch', 'cch'), ('sya', 'sha'), ('syu', 'shu'), ('syo', 'sho'),
                 ('zya', 'ja'), ('jya', 'ja'), ('jyu', 'ju'), ('jyo', 'jo'), ('tya', 'cha'), ('tyu', 'chu'), ('tyo', 'cho'), ('dz', 'z')):
        s = s.replace(x, y)
    s = re.sub('(?<![sc])hu', 'fu', s)
    s = re.sub('oh(?=[^aiueo]|$)', 'o', s)
    return s


def main(dirs, history):
    import pykakasi
    kk = pykakasi.kakasi()
    yomi = lambda s: ro(''.join(x['hepburn'] for x in kk.convert(s)))
    ev = json.load(open(f'{REPO}/_site/data/events.json'))
    bouts = json.load(open(f'{REPO}/_site/data/bouts.json'))
    F = json.load(open(f'{REPO}/_site/data/fighters.json'))
    S = json.load(open(f'{REPO}/data/site.json'))
    skip = set(S['bjj_promotions']) | set(S['grappling_promotions']) | {p for p in S['standup_promotions'] if p.startswith('boxing')} | {'kyokushin', 'shinkyokushin'}
    fam, giv = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for i, v in F.items():
        a, b = v[0] or '', v[1] or ''
        m = re.fullmatch(r'([A-Za-z\'-]+) ([A-Za-z\'-]+)', b)
        if not m or not re.fullmatch(JP + '{3,8}', a):
            continue
        for g, f in ((m[1], m[2]), (m[2], m[1])):
            for k in range(1, len(a)):
                x, y = a[:k], a[k:]
                yx, yy = yomi(x), yomi(y)
                if yx == ro(f) or yy == ro(g):   # どちらかの読みが辞書で確かめられる切り方だけ
                    fam[ro(f)][x] += 1
                    giv[ro(g)][y] += 1
    print('姓の読み', len(fam), '名の読み', len(giv), file=sys.stderr)
    # 辞書だけで読める姓・名も足す（サイトの漢字の名前を全部切ってみる。姓は5人以上に出る字の並びだけ）
    names = {v[0] for v in F.values() if re.fullmatch(JP + '{3,7}', v[0] or '')}
    pre = collections.Counter(a[:k] for a in names for k in range(1, len(a)))
    good = {x for x, c in pre.items() if c >= 5 and len(x) <= 4 and re.search('[一-龥]', x)}
    ym = {x: yomi(x) for x in good}
    rest = {a[k:] for a in names for k in range(1, len(a)) if a[:k] in good}
    for x in good:
        fam[ym[x]][x] += 1
    for y in rest:
        giv[yomi(y)][y] += 1
    for r in csv.DictReader(open(f'{REPO}/data/en_links.tsv', encoding='utf-8'), delimiter='\t'):   # ローマ字と漢字が並んで載っていた出典の組
        a, b = re.sub(r'[\s　]', '', r.get('name_ja') or r.get('ja') or ''), r.get('name_en') or r.get('en') or ''
        m = rom0.fullmatch(b)
        if m and re.fullmatch(JP + '{3,8}', a):
            for g, f in ((m[1], m[2]), (m[2], m[1])):
                for k in range(1, len(a)):
                    if yomi(a[:k]) == ro(f) or yomi(a[k:]) == ro(g):
                        fam[ro(f)][a[:k]] += 1
                        giv[ro(g)][a[k:]] += 1
    print('姓の読み', len(fam), '名の読み', len(giv), file=sys.stderr)
    fold = lambda s: ''.join(V.get(c, c) for c in unicodedata.normalize('NFKC', re.sub(r'[\s・]', '', s or '')))
    rom = re.compile(r"([A-Za-z'-]+) ([A-Za-z'-]+)$")
    want = collections.defaultdict(list)   # 漢字 -> [(大会, 番号, ローマ字)]
    byd, evs, src = collections.defaultdict(list), {}, collections.defaultdict(set)
    n = 0
    combos = {}
    for e in ev:
        if e[2] in skip or len(e[1]) != 10:
            continue
        L = []
        for b in bouts.get(e[0], []):
            for me, op in ((2, 4), (4, 2)):
                nm = b[me] or ''
                m = rom.match(nm)
                if not m or m[1] == m[2] or not b[op]:
                    continue
                if nm not in combos:
                    c = set()
                    for g, f in ((m[1], m[2]), (m[2], m[1])):
                        for x in fam.get(ro(f), ()):
                            for y in giv.get(ro(g), ()):
                                if 3 <= len(x + y) <= 8:
                                    c.add(fold(x + y))
                    combos[nm] = c
                if combos[nm]:
                    L.append((b, me, op))
        if L:
            n += len(L)
            evs[e[0]] = (e, L)
            for k in range(-45, 11):
                byd[(D(e[1]) + datetime.timedelta(k)).isoformat()].append(e[0])
            for u in e[5]:
                src[u].add(e[0])
    print('ローマ字の選手', n, '大会', len(evs), file=sys.stderr)
    hit = collections.defaultdict(lambda: collections.defaultdict(list))
    np = 0
    for u, d, how, t in ga.pages(dirs, history):
        c = set(byd.get(d, ())) | src.get(u.split('#')[0], set())
        if not c:
            continue
        np += 1
        t = unicodedata.normalize('NFKC', t)
        pos, buf = [], []
        for i, ch in enumerate(t):
            if ch in ' \t\r・':
                continue
            buf.append(V.get(ch, ch))
            pos.append(i)
        z = ''.join(buf)
        for k in c:
            e, L = evs[k]
            both = None
            for b, me, op in L:
                for x in combos[b[me]]:
                    i = z.find(x)
                    if i < 0:
                        continue
                    o = combos.get(b[op]) or ({fold(b[op])} if len(fold(b[op])) >= 2 else set())
                    kind, j = '', i
                    while j >= 0 and not kind:
                        w = z[max(0, j - 120):j] + '\n' + z[j + len(x):j + len(x) + 120]
                        if any(y in w for y in o):
                            kind, i = '組', j
                        j = z.find(x, j + 1)
                    if not kind:   # 相手が近くに無くても、同じ大会のほかの選手が4人以上出てくる記事（出場選手の一覧など）なら「一覧」
                        if both is None:
                            both = collections.Counter()
                            for q in bouts[k]:
                                for s in (2, 4):
                                    y = combos.get(q[s]) or ({fold(q[s])} if re.fullmatch(JP + '{3,}', fold(q[s])) else ())
                                    if any(v in z for v in y):
                                        both[q[s]] = 1
                        if len(set(both) - {b[me]}) >= 4:
                            kind = '一覧'
                    if kind:
                        a0, a1 = pos[i], pos[i + len(x) - 1] + 1
                        orig = t[a0:a1]
                        if (a0 and re.match('[一-龥々]', t[a0 - 1])) or re.match('[一-龥々]', t[a1:a1 + 1]):
                            orig = '〔' + (t[a0 - 1] if a0 and re.match('[一-龥々]', t[a0 - 1]) else '') + orig + (t[a1] if re.match('[一-龥々]', t[a1:a1 + 1]) else '') + '〕'   # 前後に漢字が続く（名前の一部だけかもしれない）
                        hit[(k, str(b[0] or ''), b[me], b[1 if me == 2 else 3], b[op])][re.sub(r'\s', '', orig)].append((u, re.sub(r'\s+', ' ', t[max(0, a0 - 45):a1 + 60]), kind))
    print('見た記事', np, '候補', len(hit), file=sys.stderr)
    for k, c in sorted(hit.items()):
        for x, L in sorted(c.items(), key=lambda y: -len(y[1])):
            print('\t'.join([k[0], k[1], k[2], k[3], ('?' if len({fold(y) for y in c}) > 1 else '') + x, k[4], str(len(L)), '組' if any(q[2] == '組' for q in L) else '一覧', *next((q[:2] for q in L if q[2] == '組'), L[0][:2])]))


if __name__ == '__main__':
    main([a for a in A if not a.startswith('--')], '--no-history' not in A)
