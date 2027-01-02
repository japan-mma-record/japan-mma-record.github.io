"""柔術の選手ページで、同じ人なのに2つに分かれているかもしれない組を出す（作業H 2026-12-15 6回目）。

python3 build.py のあとに実行する（_site の選手・大会・入賞者を読むだけ。自動では直さない。出た組を目で見て、
カタカナの名前 ← ローマ字の名前 は data/en_links_manual.tsv、ローマ字どうし・カタカナどうしは data/same_person.tsv に書く）。

  python3 fetchers/bjj_same_candidates.py kana   … カタカナの名前のページと、音が同じローマ字の名前のページ（同じジム）。要 pykakasi
                                                   （「ジョアオ・ミヤオ」と「João Ricardo Bordignon Miyao」など。ポルトガル語の r/h・l/r・ti/チ などをそろえて比べる）
  python3 fetchers/bjj_same_candidates.py middle … 片方の名前の語が、もう片方の名前の語に全部入っているもの（同じジム。ミドルネームの有無）
  python3 fetchers/bjj_same_candidates.py final  … トーナメント表の決勝の勝ち負けと、入賞者の一覧の優勝・準優勝が違う区分（data/bjj_podium_conflicts.tsv に書く。
                                                   名前が違うだけの同じ人は data/bjj_same_page.tsv〔選手ページの名前どうし〕に、本当に食い違うものは公式で確かめる）
  python3 fetchers/bjj_same_candidates.py gym    … 読みが同じジムの名前（ローマ字とカタカナ・漢字）。要 pykakasi
  python3 fetchers/bjj_same_candidates.py spell  … ローマ字どうしで、つづりが少し違うだけの2ページ（同じジム。Rogerio Morino／Morino Rojerio など。作業10 2027-01-01）

どちらも、合わせたときに ①帯が下がらない ②生まれ年の幅が食い違わない（キッズとマスターなど） ③男女が合う ④階級が2つより離れない
⑤同じ大会に両方の名前で出ていない ものだけを出す。「middle」は、その語の入った名前の選手ページがサイトに5つより多いときは出さない（よくある名前）。
注意：data/same_person.tsv の to にローマ字の名前を書くときは、その名前が en_links.tsv で日本語の名前につながっていないことを確かめる。
"""
import collections, datetime, difflib, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, '_site')
JA = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
BELT = re.compile(r'((?:白|灰|黄|オレンジ|緑|青|紫|茶|黒)(?:/(?:白|灰|黄|オレンジ|緑|青|紫|茶|黒))*)帯')
RANK = {'白': 0, '灰': .3, '黄': .5, 'オレンジ': .7, '緑': .9, '青': 1, '紫': 2, '茶': 3, '黒': 4}
WT = ['ルースター', 'ライトフェザー', 'フェザー', 'ライト', 'ミドル', 'ミディアムヘビー', 'ヘビー', 'スーパーヘビー', 'ウルトラヘビー']
STOP = {'de', 'da', 'do', 'dos', 'das', 'jr', 'junior', 'filho', 'neto', 'del', 'la', 'van', 'von', 'al', 'el', 'bin', 'ii', 'iii'}


def ages(d):
    """区分 → (いちばん若い年, いちばん上の年)。分からなければ None"""
    if 'プレビギナー' in d:
        return None
    for pat, base in ((r'マイティーマイト(\d)', 3), (r'ピーウィー(\d)', 6), (r'ジュニア(\d)', 9), (r'(?<!ア)(?<!レ)ティーン(\d)', 12)):
        m = re.search(pat, d)
        if m:
            return (base + int(m[1]),) * 2
    for pat, r in ((r'トドラー|キンダー|プレミリン|マイティ', (3, 7)), (r'ピーウィー|ミリン', (6, 11)), (r'プレティーン', (7, 11)), (r'ジュニアティーン', (10, 13)),
                   (r'インファン', (9, 15)), (r'ティーン', (12, 15)), (r'ジュブナイル', (15, 18)), (r'キッズ\d', (3, 17))):
        if re.search(pat, d):
            return r
    m = re.search(r'マスター(\d)', d)
    if m:
        return {1: 29, 2: 34, 3: 39, 4: 44, 5: 49, 6: 54, 7: 59}.get(int(m[1]), 30), 99
    return (29, 99) if re.search('マスター|シニア', d) else (15, 99) if 'アダルト' in d else None


def day(s):
    return datetime.date.fromisoformat((s + '-07-01')[:10] if len(s) == 4 else s).toordinal()


def bad(rows):
    """帯が60日より後に下がる回数・生まれ年の食い違い・男女が両方あるか"""
    ev = sorted((day(p[1]), RANK[BELT.search(p[3])[1]]) for p in rows if BELT.search(p[3]) and '/' not in BELT.search(p[3])[1] and not re.search('グラップ|ノーギ', p[3]))
    n = hi = hd = 0
    for d, l in ev:
        n += l < hi and hi >= 1 and d - hd > 60
        if l > hi:
            hi, hd = l, d
    lo, up = 0, 9999
    for p in rows:
        r = ages(p[3])
        if r:
            y = int(p[1][:4])
            lo, up = max(lo, y - r[1] - 1), min(up, y - r[0] + 1)
    sx = {'女' in p[3] for p in rows if (ages(p[3]) or (0, 0))[1] > 15}
    return n, max(0, lo - up), len(sx) > 1


def weights(rows):
    o = []
    for p in rows:
        m = re.search('(' + '|'.join(sorted(WT, key=len, reverse=True)) + ')級', p[3])
        if m and (ages(p[3]) or (0, 0))[1] > 15:
            o.append((day(p[1]), WT.index(m[1])))
    return o


def fits(a, b):
    x, y, z = bad(a), bad(b), bad(a + b)
    if z[0] > x[0] + y[0] or z[1] > max(x[1], y[1]) or (z[2] and not (x[2] or y[2])) or {p[2] for p in a} & {p[2] for p in b}:
        return False
    A, B = weights(a), weights(b)
    return not A or not B or min((abs(i[0] - j[0]), abs(i[1] - j[1])) for i in A for j in B)[1] <= 2


def tk(t):
    return re.sub(r'[^a-z0-9ぁ-んァ-ヶー一-龥]', '', unicodedata.normalize('NFKC', t or '').lower())


def words(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return frozenset(x for x in re.findall('[a-z]+', s) if x not in STOP and len(x) >= 2)


def sound(s):
    """ポルトガル語・カタカナの音をそろえた骨組み"""
    s = re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode())
    for a, b in (('tsch', 'ch'), ('sch', 'sh'), ('ch', 'S'), ('sh', 'S'), ('x', 'S'), ('ph', 'f'), ('th', 't'), ('lh', 'r'), ('nh', 'n'), ('ge', 'je'), ('gi', 'ji'),
                 ('que', 'ke'), ('qui', 'ki'), ('qu', 'k'), ('ce', 'se'), ('ci', 'si'), ('c', 'k'), ('q', 'k'), ('rr', 'h'), ('tsu', 'tu'), ('dz', 'z'), ('j', 'z'),
                 ('v', 'b'), ('l', 'r'), ('w', 'u'), ('y', 'i'), ('ts', 't')):
        s = s.replace(a, b)
    s = re.sub('^[hr]', '', re.sub('^h', '', s))
    s = re.sub(r'(.)\1+', r'\1', s).replace('h', '').replace('f', 'b')
    s = re.sub('t(?=i)', 'S', s).replace('di', 'zi').replace('S', 's')
    return re.sub(r'm(?=[^aeiou]|$)', 'n', s)


def load():
    ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
    F = json.load(open(os.path.join(SITE, 'data', 'fighters.json'), encoding='utf-8'))
    by = collections.defaultdict(list)
    for fn in sorted(os.listdir(os.path.join(SITE, 'pd'))):
        e = ev.get(fn[:-5])
        for p in json.load(open(os.path.join(SITE, 'pd', fn), encoding='utf-8')) if e else ():
            if len(p) > 5 and p[5]:
                by[p[5]].append((p[5], e[1], e[0], p[0] or '', p[1], p[2] or '', p[3] or ''))
    return F, by


def ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def final():
    ev = {e[0]: e for e in json.load(open(os.path.join(SITE, 'data', 'events.json'), encoding='utf-8'))}
    B = json.load(open(os.path.join(SITE, 'data', 'bouts.json'), encoding='utf-8'))
    dk = lambda d: re.sub(r'[（(][^）)]*[）)]|\s', '', d or '')
    out = []
    for k, rows in B.items():
        fn = os.path.join(SITE, 'pd', k + '.json')
        if k not in ev or not os.path.exists(fn):
            continue
        P = collections.defaultdict(list)
        for p in json.load(open(fn, encoding='utf-8')):
            P[dk(p[0]), str(p[1])].append(p)
        for b in rows:
            lab = ' '.join(str(x or '') for x in b[12:16])
            if b[5] not in (1, 2) or '決勝' not in lab or re.search(r'準|[0-9/／]決勝|3位', lab) or not re.search('柔術|グラップ', b[11] or ''):
                continue
            # 表の区分名が「(準決勝1)」「(1回戦)」「(Aブロック)」「(決勝ラウンド)」の試合は、オープンクラスを分けた表の途中の試合で区分の決勝ではない（作業8 2027-01-03）
            if re.search(r'[（(](準決勝|[0-9０-９一二三四]回戦|\S?ブロック|決勝ラウンド)', b[9] or ''):
                continue
            for n, g, pl in ((1, 16, '1' if b[5] == 1 else '2'), (3, 17, '1' if b[5] == 2 else '2')):
                T = P.get((dk(b[9]), pl))
                # 公式が頭文字だけにしたキッズの名前（S. Kim など）は、同じ人でも番号が違うので出さない
                if T and b[n] not in {p[5] for p in T if len(p) > 5} and not any(re.match(r'[A-Z]\.? \S+$', p[2] or '') for p in T):
                    out.append([ev[k][1], ev[k][2], k, ev[k][3], b[9], pl, b[n + 1], b[g] if len(b) > g else '', '・'.join(p[2] for p in T), '・'.join(p[3] or '' for p in T)])
    out.sort()
    with open(os.path.join(ROOT, 'data', 'bjj_podium_conflicts.tsv'), 'w', encoding='utf-8') as f:
        f.write('\t'.join(('date', 'promotion', 'event_id', 'event', 'division', 'place', 'トーナメント表の選手', '所属', '入賞者の一覧の選手', '一覧の所属')) + '\n')
        for r in out:
            f.write('\t'.join(str(x).replace('\t', ' ') for x in r) + '\n')
    print(f'{len(out)}件 → data/bjj_podium_conflicts.tsv')


def main(mode):
    if mode == 'final':
        return final()
    F, by = load()
    gym = {f: {tk(p[6])[:8] for p in v if p[6] and tk(p[6]) not in ('other', 'free', 'フリー')} for f, v in by.items()}
    show = lambda f: f'{F[f][0]}（{len(by[f])}件 {min(p[1] for p in by[f])[:4]}〜{max(p[1] for p in by[f])[:4]} {by[f][-1][6]}）'
    if mode in ('kana', 'gym'):
        import pykakasi
        kk = pykakasi.kakasi()
        rom = lambda s: ''.join(x['hepburn'] for x in kk.convert(unicodedata.normalize('NFKC', s))).lower()
    n = 0
    if mode == 'gym':
        cnt = collections.Counter(p[6] for v in by.values() for p in v if p[6])
        pers = collections.defaultdict(set)
        for f, v in by.items():
            for p in v:
                pers[p[6]].add(f)

        def key(s):
            for a, b in (('ブラジリアン柔術', ' bjj '), ('柔術アカデミー', ' jiujitsu academy '), ('柔術', ' jiujitsu '), ('道場', ' dojo '), ('アカデミー', ' academy '),
                         ('総合格闘技', ''), ('ジャパン', ' japan '), ('チーム', ' team '), ('ジム', ' gym '), ('クラブ', ' club ')):
                s = s.replace(a, b)
            s = re.sub(r'brazilian jiu.?jitsu', 'bjj', rom(s))
            return sound(re.sub(r'jiu.?jitsu|jujitsu|jujutsu', 'jj', s))
        E = collections.defaultdict(list)
        for t in cnt:
            if not JA.search(t) and len(key(t)) >= 4:
                E[key(t)[:2]].append((key(t), t))
        for t in sorted(t for t in cnt if JA.search(t)):
            k = key(t)
            for k2, e in E[k[:2]] if len(k) >= 4 else ():
                if ratio(k, k2) >= 0.92:
                    n += 1
                    print(t, cnt[t], e, cnt[e], f'同じ選手{len(pers[t] & pers[e])}人', sep='\t')
    elif mode == 'spell':
        # ローマ字どうしで、つづりが少し違うだけの2ページ（Fernando Sellegato と Fernando Celegato など。姓と名の順番・長音・1字の書き違い）。
        # 所属がそのままの書き方で同じ・帯と年齢と階級が続く・同じ大会に両方が出ていないものだけ（作業10 2027-01-01 38回目）。出た組は目で見て data/bjj_same_page.tsv へ
        def nz(x):
            x = unicodedata.normalize('NFKD', x.lower()).encode('ascii', 'ignore').decode()
            for a1, b1 in (('ou', 'o'), ('oh', 'o'), ('uu', 'u'), ('shi', 'si'), ('chi', 'ti'), ('tsu', 'tu'), ('ge', 'je'), ('gi', 'ji'), ('ph', 'f'), ('y', 'i'), ('c', 'k'), ('ss', 's')):
                x = x.replace(a1, b1)
            return re.sub(r'(.)\1+', r'\1', x)
        def ed(x, y):
            d = list(range(len(y) + 1))
            for i, cx in enumerate(x, 1):
                p, d[0] = d[0], i
                for j, cy in enumerate(y, 1):
                    p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (cx != cy))
            return d[-1]
        R = {}
        for f, v in by.items():
            if f in F and f.startswith('n') and not JA.search(F[f][0]):
                w = sorted(nz(x) for x in re.findall(r"[A-Za-zÀ-ÿ'-]+", F[f][0]) if len(x) > 1)
                if len(w) >= 2 and len(''.join(w)) >= 8:
                    R[f] = w
        full = {f: {tk(p[6]) for p in v if p[6] and tk(p[6]) not in ('other', 'free', 'フリー')} for f, v in by.items()}
        if os.environ.get('SPELL_LOOSE'):   # 所属の頭8字が同じなら（「小川柔術」と「小川柔術碧南」など）。韓国・中国の名前（1字違いは別の人が多い）は出さない
            CJK = set('kim lee park choi jung jeong kang cho yoon jang lim han shin seo kwon song hwang ahn oh yoo jeon hong ko moon yang son bae baek heo nam noh ha '
                      'zhang wang li liu chen zhao huang zhou wu xu sun zhu hu guo he lin luo gao zheng liang xie tang deng feng cao peng zeng xiao tian dong pan yuan cai jiang yu du ye cheng wei su lu ding ren shen yao xiong jin'.split())
            full = {f: g for f, g in gym.items() if not any(nz(x) in {nz(c) for c in CJK} for x in re.findall(r'[A-Za-z]+', F[f][0] if f in F else ''))}
        gx = collections.defaultdict(set)
        for f in R:
            for g in full.get(f, ()):
                gx[g].add(f)
        seen = set()
        for g, fs in gx.items():
            fs = sorted(f for f in fs if f in full)
            if len(fs) > 3000:
                continue
            for i, a in enumerate(fs):
                for b in fs[i + 1:]:
                    if (a, b) in seen or len(R[a]) != len(R[b]):
                        continue
                    seen.add((a, b))
                    A, B = list(R[a]), list(R[b])
                    diff = []
                    for x in A:
                        if x in B:
                            B.remove(x)
                        else:
                            diff.append(x)
                    # SPELL_NDIFF=2 で、2語とも少し違う組も出す（Jeferson Hoshihara と Jefferson Noshihara など）
                    if len(diff) > int(os.environ.get('SPELL_NDIFF') or 1):
                        continue
                    if diff and any(min(len(x), len(y)) < 4 or ed(x, y) > (1 if len(x) < 7 else 2)
                                    for x, y in zip(sorted(diff), sorted(B, key=lambda y: min(ed(x, y) for x in diff)))):
                        continue
                    if fits(by[a], by[b]):
                        n += 1
                        print(a, show(a), b, show(b), sep='\t')
    elif mode == 'middle':
        K = {f: {w for w in {words(p[5]) for p in v if not JA.search(p[5])} if len(w) >= 2} for f, v in by.items()}
        ix = collections.defaultdict(set)
        for f, s in K.items():
            for k in s:
                for t in k:
                    ix[t].add(f)
        seen = set()
        for k in sorted({k for s in K.values() for k in s}, key=lambda x: (len(x), sorted(x))):
            S = sorted(f for f in set.intersection(*[ix[t] for t in k]) if any(k <= x for x in K[f]))
            if not 2 <= len(S) <= 5 or tuple(S) in seen or sum(bool(JA.search(F[f][0])) for f in S) > 1:
                continue
            seen.add(tuple(S))
            if all(gym[a] & gym[b] and fits(by[a], by[b]) for i, a in enumerate(S) for b in S[i + 1:]):
                n += 1
                print('\t'.join(show(f) for f in sorted(S, key=lambda f: (not JA.search(F[f][0]), -len(by[f])))))
    else:
        E = {}
        for f, v in by.items():
            w = [sound(x) for x in re.split(r'[\s.]+', v[0][5]) if len(x) > 1]
            if f in F and not JA.search(F[f][0]) and len(w) >= 2:
                E[f] = w
        gx = collections.defaultdict(set)
        for f in E:
            for g in gym[f]:
                gx[g].add(f)
        for f, v in by.items():
            if f not in F:
                continue
            if not re.fullmatch(r'[ァ-ヶー・･\s]+', F[f][0]):
                continue
            w = next(([t for t in re.split('[・･ 　]+', p[5]) if t] for p in v if JA.search(p[5]) and re.search('[・･ 　]', p[5])), [])
            w = [sound(rom(t)) for t in w]
            if len(w) < 2 or min(map(len, w)) < 2:
                continue
            for e in set().union(*[gx[g] for g in gym[f]]) if gym[f] else ():
                sc = [max(ratio(k, x) for x in E[e]) for k in w]
                if min(sc) < float(os.environ.get('KANA_MIN') or 0.8) or sum(sc) / len(sc) < float(os.environ.get('KANA_AVG') or 0.86) or len({max(range(len(E[e])), key=lambda i: ratio(k, E[e][i])) for k in w}) < 2:
                    continue
                if fits(v, by[e]):
                    n += 1
                    print(round(sum(sc) / len(sc), 2), show(f), show(e), sep='\t')
    print(f'{n}組', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'middle')
