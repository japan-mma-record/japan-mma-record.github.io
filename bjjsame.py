"""柔術のローマ字の名前の選手ページのうち、姓と名の順番・大文字小文字・記号・長音の書き方だけが違う同じ人を見つける（作業H 2026-12-15 2回目）。

ASJJF・IBJJF などの公式結果は「Takayanagi Ryuuga」「Ryuuga Takayanagi」「KAKO TAKUTO」のように大会ごとに書き方が違い、別の選手ページに分かれていた。
同じ人とみなすのは、名前の書き方違いで、同じジムの入賞があり、帯（下がらない）・年齢の区分・男女・同じ大会の同じ区分に2人出ていない、がすべて合うときだけ。
"""
import bisect, collections, datetime, difflib, hashlib, itertools, re, unicodedata

JP = re.compile(r'[ぁ-んァ-ヶ一-龥々]')
BR = {'白': 0, '灰': 1, '黄': 2, 'オレンジ': 3, '緑': 4, '青': 5, '紫': 6, '茶': 7, '黒': 8}
MA = {'M1': 30, 'M2': 36, 'M3': 41, 'M4': 46, 'M5': 51, 'M6': 56, 'M7': 61}


def toks(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return sorted(re.findall(r'[a-z]+', s))


_JR = re.compile(r'(?:(?:[kstnhmrgzbpdyjwf]|sh|ch|ts|ky|sy|ty|cy|ny|hy|my|ry|gy|by|py|jy|zy)?[aiueo]h?|n|(?=kk|ss|tt|pp|tch)[kstp])+')


def vkey(t):
    """日本語のローマ字の名前だけ、長音・ヘボン式と訓令式の違いをそろえる（Syoutarou＝Shotaro）。日本語のつづりでなければそのまま"""
    if not all(_JR.fullmatch(x) for x in t):
        return None
    out = []
    for x in t:
        for a, b in (('zy', 'j'), ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('cy', 'ch'), ('zi', 'ji'), ('di', 'ji'), ('du', 'zu'), ('tu', 'tsu'),
                     ('si', 'shi'), ('ti', 'chi'), ('hu', 'fu'), ('shfu', 'shu'), ('chfu', 'chu'), ('tch', 'cch'), ('mb', 'nb'), ('mp', 'np')):
            x = x.replace(a, b)
        x = re.sub(r'o[uoh](?![aiueo])', 'o', x)
        x = re.sub(r'uu|uh(?![aiueo])', 'u', x)
        out.append(x)
    return tuple(sorted(out))


def belt(d):
    m = re.findall(r'(白|灰|黄|オレンジ|緑|青|紫|茶|黒)(?=[^級]*帯)', d)
    return m[-1] if m else ''


def age(d):
    if re.search('キッズ|ティーン|プレ(?!ビギナー)|ミリン|インファ|ピーウィー|マイティ|ジュニア|ユース|トドラー|キンダー', d):
        return 'K'
    if re.search('ジュブナイル|ジュベナイル', d):
        return 'J'
    m = re.search(r'マスター\s*(\d)', d)
    n = re.search(r'シニア\s*(\d)', d)   # 古い区分名：シニア1＝マスター2
    if n:
        return 'M%d' % min(7, int(n[1]) + 1)
    return 'M' + m[1] if m else 'M2' if 'シニア' in d else 'M1' if 'マスター' in d else 'A' if 'アダルト' in d else ''


def kidborn(date, d):
    """IBJJF の区分（ピーウィー1＝7歳・ジュニア2＝11歳・ジュブナイル1＝16歳 など）から出した生まれ年。分からなければ None（作業H 2026-12-16 13回目）"""
    for pat, base in ((r'マイティーマイト(\d)', 3), (r'ピーウィー(\d)', 6), (r'ジュニア(\d)', 9), (r'(?<!ア)(?<!レ)ティーン(\d)', 12), (r'ジュブナイル(\d)', 15)):
        m = re.search(pat, d or '')
        if m and (date or '')[:4].isdigit():
            return int(date[:4]) - base - int(m[1])
    return None


def ok(rows):
    """rows: (日付, 大会id, 区分, …)。1人の選手の入賞として無理がないか"""
    lo, hi, sx, bl, seen = 0, 9999, collections.Counter(), [], set()
    for r in rows:
        d, y = r[2], int(r[0][:4] or 0)
        a, b = age(d), belt(d)
        if a == 'K':
            lo = max(lo, y - 16)
        elif a == 'J':
            lo, hi = max(lo, y - 19), min(hi, y - 14)
        elif a == 'A':
            hi = min(hi, y - 15)
        elif a in MA:
            hi = min(hi, y - MA[a] + 1)
        if '女' in d:
            sx['F'] += 1
        elif a != 'K':
            sx['M'] += 1
        if b and '/' not in d.split(' ')[0] and not re.search('混合|ノーギ|グラップリング|ADCC', d):
            bl.append((r[0], BR[b]))
        if (r[1], d) in seen:
            return False
        seen.add((r[1], d))
    if lo > hi or (sx['F'] and sx['M'] and sx['F'] < 3 * sx['M']):
        return False
    top = None
    for dt, b in sorted(bl):
        if top and b < top[1] and dt > top[0] and top[1] >= 5:   # キッズの色帯のあとの白帯（大人・ジュブナイルになったとき、団体ごとの違い）はよくあるので見ない
            return False
        if top is None or b > top[1]:
            top = (dt, b)
    return True


_W = ['ルースター', 'ライトフェザー', 'フェザー', 'ライト級', 'ミドル級', 'ミディアムヘビー', 'ヘビー', 'スーパーヘビー', 'ウルトラ']
_AG = {'K': -2, 'J': -1, 'A': 0, 'M1': 1, 'M2': 2, 'M3': 3, 'M4': 4, 'M5': 5, 'M6': 6, 'M7': 7}


def _wt(d):
    d = d.split(' ', 1)[-1]
    for x in ('ライトフェザー', 'ミディアムヘビー', 'スーパーヘビー', 'ルースター', 'フェザー', 'ライト級', 'ミドル級', 'ウルトラ', 'ヘビー'):
        if x in d:
            return _W.index(x)
    return None


def _day(s):
    try:
        return datetime.date(int(s[:4]), int(s[5:7] or 6), int(s[8:10] or 15)).toordinal()
    except ValueError:
        return 0


def close(a, b):
    """2人の入賞の中に、2年以内・同じ帯か1つ違い・同じ年齢の区分か1つ違い・同じ階級か1つ違いの組があるか"""
    for x in a:
        bx, ax, wx = belt(x[2]), _AG.get(age(x[2])), _wt(x[2])
        if not bx or ax is None or wx is None:
            continue
        for y in b:
            by, ay, wy = belt(y[2]), _AG.get(age(y[2])), _wt(y[2])
            if by and ay is not None and wy is not None and abs(_day(x[0]) - _day(y[0])) <= 730 and \
                    abs(BR[bx] - BR[by]) <= 1 and abs(ax - ay) <= 1 and abs(wx - wy) <= 1:
                return True
    return False


def merge_map(pages, name, gkey, itaiji=None, keep=()):
    """pages: fid → 入賞の一覧 [日付, 大会id, 区分, 順位, 所属]、name: fid → 名前。{消える fid: 残る fid} を返す。
    日本語の名前は、空白と異体字（髙／高、﨑／崎、國／国。itaiji の表）だけが違うものをまとめる（作業H 2026-12-15 4回目）。
    選手番号のある選手（f…）は消さず、data/split_person.tsv で分けた人（keep）はまとめない"""
    grp = collections.defaultdict(set)
    for f in pages:
        n = name.get(f) or ''
        if itaiji and JP.search(n) and f not in keep:
            k = re.sub(r'[\s　・･]', '', unicodedata.normalize('NFKC', n)).translate(itaiji)
            if len(k) >= 3:
                grp[('j', k)].add(f)
            continue
        if not f.startswith('n') or JP.search(n):
            continue
        t = toks(n)
        if len(t) < 2 or len(''.join(t)) < 7:
            continue
        grp[tuple(t)].add(f)
        v = vkey(t)
        if v:
            grp[('v',) + v].add(f)
    out = {}
    GEN = re.compile(r'^(free|other|無所属|フリー|なし|none|no ?team|individual|independent)', re.I)
    teams = {}
    def tm(f):
        if f not in teams:
            teams[f] = {gkey(r[4]) for r in pages[f] if r[4] and not GEN.match(r[4])}
        return teams[f]
    # 名前の語（姓・名）がどれくらい多いか。ジムが違っても、珍しい名前（同じ名前の別の人がほとんどいないはずの名前）なら、
    # 帯・年齢・階級・時期が続いているときだけまとめる（同じつづりの名前は前から1つのページになっている。作業H 2026-12-15 4回目）
    freq, NN = collections.Counter(), 0
    for f in pages:
        n = name.get(f) or ''
        if not JP.search(n):
            NN += 1
            freq.update(set(vkey(toks(n)) or toks(n)))
    def rare(f):
        t = toks(name.get(f) or '')
        t = vkey(t) or t
        p = 100000.0
        for x in set(t):
            p *= freq[x] / max(1, NN)
        return p < 0.1
    nk0 = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
    cur = {f: list(pages[f]) for fs in grp.values() if len(fs) > 1 for f in fs}
    for k, fs in sorted(grp.items(), key=lambda x: (x[0][0] == 'v', x[0][0] == 'j', x[0])):
        fs = {out.get(f, f) for f in fs}
        while len(fs) > 1:
            done = True
            o = sorted(fs, key=lambda f: (f.startswith('n'), -len(cur[f]), (name.get(f) or '').isupper(), f))
            for i, a in enumerate(o):
                for b in o[i + 1:]:
                    if not b.startswith('n'):
                        continue
                    # data/split_person.tsv で分けた人：同じつづりのページどうしは、分けたのだからまとめない。つづりの順番などが違うページは、同じジムのときだけ（作業H 2026-12-16 13回目）
                    if (a in keep or b in keep) and (nk0(name.get(a)) == nk0(name.get(b)) or not tm(a) & tm(b)):
                        continue
                    if (tm(a) & tm(b) or (k[0] != 'j' and rare(a) and close(cur[a], cur[b]))) and ok(cur[a] + cur[b]):
                        cur[a] += cur[b]
                        teams[a] = tm(a) | tm(b)
                        for x, y in list(out.items()):
                            if y == b:
                                out[x] = a
                        out[b] = a
                        fs.discard(b)
                        done = False
                        break
                if not done:
                    break
            if done:
                break
    return out


# ---- トーナメント表の決勝と入賞者（作業H 2026-12-16 7回目） ----
# 同じ大会・同じ区分の「決勝の勝者＝優勝」「決勝で負けた選手＝準優勝」は同じ人。記事の試合はカタカナ（「クレイグ・ハッチソン」）、
# 公式の結果はローマ字（「Craig Hutchison」）と書き方が違い、2つの選手ページに分かれていたものをつなぐ。
_KANA = dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ',
                 'a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n '
                 'ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po v'.split()))
_SMALL = dict(zip('ァィゥェォャュョヮ', 'a i u e o ya yu yo wa'.split()))


def romaji(s):
    """カタカナ・ひらがなをローマ字にする。漢字が入っていれば None"""
    s = unicodedata.normalize('NFKC', s or '')
    s = ''.join(chr(ord(c) + 96) if 'ぁ' <= c <= 'ゖ' else c for c in s)
    out, dbl = '', False
    for c in s:
        if c in _KANA:
            r = _KANA[c]
            out += (r[0] if dbl else '') + r
            dbl = False
        elif c in _SMALL:
            r = _SMALL[c]
            if r[0] == 'y' and out.endswith('i'):
                out = out[:-1] + (r[1:] if out[:-1].endswith(('sh', 'ch', 'j')) else r)
            else:
                out = (out[:-1] if out and out[-1] in 'aiueo' else out) + r
        elif c == 'ッ':
            dbl = True
        elif c == 'ー':
            pass
        elif re.match(r'[一-龥々]', c):
            return None
        else:
            out += c
    return out


def _sound(s):
    """ポルトガル語・カタカナの音をそろえた骨組み（fetchers/bjj_same_candidates.py と同じ考え方）"""
    s = re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode())
    for a, b in (('tsch', 'ch'), ('sch', 'sh'), ('ch', 'S'), ('sh', 'S'), ('x', 'S'), ('ph', 'f'), ('th', 't'), ('lh', 'r'), ('nh', 'n'), ('ge', 'je'), ('gi', 'ji'),
                 ('que', 'ke'), ('qui', 'ki'), ('qu', 'k'), ('ce', 'se'), ('ci', 'si'), ('c', 'k'), ('q', 'k'), ('rr', 'h'), ('tsu', 'tu'), ('dz', 'z'), ('j', 'z'),
                 ('v', 'b'), ('l', 'r'), ('w', 'u'), ('y', 'i'), ('ts', 't')):
        s = s.replace(a, b)
    s = re.sub('^[hr]', '', re.sub('^h', '', s))
    s = re.sub(r'(.)\1+', r'\1', s).replace('h', '').replace('f', 'b')
    s = re.sub('t(?=i)', 'S', s).replace('di', 'zi').replace('S', 's')
    return re.sub(r'm(?=[^aeiou]|$)', 'n', s)


def alike(a, b):
    """名前の音の近さ（0〜1）。漢字の入った名前は比べない（0）"""
    a, b = romaji(a), romaji(b)
    if a is None or b is None:
        return 0
    A, B = ([x for x in map(_sound, re.split(r"[・･.,\s]+", s)) if x] for s in (a, b))
    if not A or not B:
        return 0
    rt = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
    r = max(rt(''.join(A), ''.join(B)), rt(''.join(sorted(A)), ''.join(sorted(B))))
    s, l = sorted((A, B), key=len)
    if len(s) > 1:
        if len(s) == 2:   # 2語の名前は、姓と名を別々の語に当てる
            m = max(([rt(s[0], x), rt(s[1], y)] for x, y in itertools.permutations(l, 2)), key=lambda v: (min(v), sum(v)))
            if min(m) < 0.61:   # 姓か名のどちらかがまるで違う（Takiguchi Akira と Takiguchi Haruki。きょうだいの取り違えの直しかもしれない）
                return 0
        else:
            m = [max(rt(x, y) for y in l) for x in s]
        r = max(r, sum(m) / len(m))
    return r


_dk = lambda d: re.sub(r'[（(][^）)]*[）)]|\s', '', d or '')


MANUAL_LOG = []   # finals() で手の行（bjj_same_page.tsv）が当たらなかった理由（名前, まとめ先, 理由, ページ）。build.py が _site/bjj_same_manual_skip.tsv に書く（作業5 2026-12-25）


def finals(bout_out, podium, pages, name, gkey, dates, keep=(), manual=(), splitnames=(), alt=None):
    """（1）同じ大会・同じ区分の同じ選手なのに、試合と入賞で選手ページの番号が違うもの：{(大会id, 試合の位置, 1か3): 入賞の番号}
    （2）同じ大会・同じ区分の試合と入賞から同じ人と分かる選手ページ：{消える番号: 残る番号}。
    同じ人とみなすのは、①決勝の勝者＝優勝・負けた選手＝準優勝 か ②その区分の試合だけにいる選手と、入賞だけにいる選手が、1人ずつ組になる、のどちらかで、
    名前の音が近く、ジムが同じもの。2つのページを合わせると帯や年齢に無理があるときは、ページはまとめず、その区分の試合だけを入賞の選手につなぐ。
    manual は手で確かめた組（data/bjj_same_page.tsv の [選手ページの名前, まとめ先の名前]）。音が似ていなくても（登録の名前と呼び名など）まとめる"""
    same, pairs = {}, []
    nk = lambda s: re.sub(r'[\s　・･]', '', unicodedata.normalize('NFKC', s or '')).lower()
    mask = lambda s: bool(re.match(r'[A-Z]\.? \S+$', s or ''))   # 公式が頭文字だけにしたキッズの名前はつながない

    def score(n1, g1, n2, g2):
        if mask(n1) or mask(n2):
            return 0
        g1, g2 = gkey(g1 or ''), gkey(g2 or '')
        s = alike(n1, n2)
        return s if s >= (0.8 if g1 == g2 or g1[:4] == g2[:4] else 0.86) else 0

    for k, rows in bout_out.items():
        if k not in podium or k not in dates:
            continue
        P = collections.defaultdict(list)
        for p in podium[k]:
            if len(p) > 5 and p[5]:
                P[_dk(p[0])].append(p)
        D = collections.defaultdict(list)
        for i, r in enumerate(rows):
            if '柔術' in (r[11] or '') or 'グラップ' in (r[11] or ''):
                D[_dk(r[9])].append((i, r))
        for d, L in D.items():
            T = P.get(d)
            if not T:
                continue
            at = {}   # この区分の試合での番号（同じ名前で直したあと）
            who = {}  # 番号 → (名前, 所属, [(試合の位置, 1か3)])
            for i, r in L:
                for n, o, g in ((1, 3, 16), (3, 1, 17)):
                    c = {p[5] for p in T if nk(p[2]) == nk(r[n + 1])}
                    f = r[n]
                    if len(c) == 1 and r[n + 1] and f not in c and r[o] not in c:
                        f = same[(k, i, n)] = next(iter(c))
                    at[(i, n)] = f
                    if f:
                        who.setdefault(f, (r[n + 1], r[g] if len(r) > g else '', []))[2].append((i, n))
            win = {p[5]: p for p in T}
            A, Z = [f for f in who if f not in win], [f for f in win if f not in who]
            got = set()
            for i, r in L:
                lab = ' '.join(str(x or '') for x in r[12:16])
                if '決勝' not in lab or re.search(r'準|[0-9/／]決勝|3位', lab) or r[5] not in (1, 2):
                    continue
                for n, pl in ((1, '1' if r[5] == 1 else '2'), (3, '1' if r[5] == 2 else '2')):
                    f, t = at[(i, n)], [p for p in T if str(p[1]) == pl]
                    if f in A and len(t) == 1 and t[0][5] in Z and score(who[f][0], who[f][1], t[0][2], t[0][3]):
                        got.add((f, t[0][5]))
            sc = {(a, z): score(who[a][0], who[a][1], win[z][2], win[z][3]) for a in A for z in Z}
            for (a, z), s in sc.items():
                if s and sum(1 for x in Z if sc[(a, x)]) == 1 and sum(1 for x in A if sc[(x, z)]) == 1:
                    got.add((a, z))
            for a, z in sorted(got):
                pairs.append((a, z, k, [(k, i, n) for i, n in who[a][2]]))
    cur = collections.defaultdict(dict)   # 選手 → {(大会id, 区分): 入賞・試合の行}
    want = {x for p in pairs for x in p[:2]}
    for f in want:
        for v in pages.get(f, ()):
            cur[f][(v[1], _dk(v[2]))] = [v[0], v[1], v[2], str(v[3])]
    for k, rows in bout_out.items():
        for r in rows:
            for n in (1, 3):
                if r[n] in want:
                    cur[r[n]].setdefault((k, _dk(r[9])), [dates.get(k, ''), k, r[9] or '', ''])
    out = {}
    byname = collections.defaultdict(list)
    for f, n in name.items():
        byname[n].append(f)
    # ページの名前がまだローマ字（このあと試合の名前に合わせて日本語にする）の選手は、試合の日本語の名前でも手の行（manual）に当てる
    # （山本啓介・東條裕：bout_ids.tsv で試合の名前だけ日本語にした f… のページ。作業5 2026-12-25）
    for f, ns in (alt or {}).items():
        for n in ns:
            if f not in byname[n]:
                byname[n].append(f)
    G = collections.defaultdict(set)
    # 同じ名前の別の人が3人以上いる名前は、「名前@所属」と書くと、その所属の試合・入賞があるページだけを指す（例：佐藤大樹@SENDAI → 佐藤大樹@アクシス。作業H 2026-12-16 12回目）
    _nm = lambda x: x.partition('@')[0] if x not in byname else x
    mids = {f for x in manual for n in x for f in byname.get(_nm(n), ())}
    for f in mids:
        G[f] |= {gkey(v[4]) for v in pages.get(f, ()) if v[4]}
    def mixed(rows):   # 1ページに帯・年齢の続かない2人以上がまざっているか（同じ日に別の大会・同じ年にキッズと大人・ok() で無理）
        dd, yy = collections.defaultdict(set), collections.defaultdict(set)
        for r in rows:
            dd[r[0]].add(r[1])
            yy[r[0][:4]].add('K' if age(r[2]) == 'K' else 'A' if age(r[2]) == 'A' or age(r[2]) in MA else '')
        return not ok(rows) or any(len(v) > 1 for v in dd.values()) or any({'K', 'A'} <= v for v in yy.values())
    MW = collections.defaultdict(list)   # mids の選手の入賞・柔術の試合（日付, 大会, 区分, ''）
    for f in mids:
        MW[f] += [[v[0], v[1], v[2], ''] for v in pages.get(f, ())]
    for k, rows in bout_out.items():
        for r in rows:
            for n, g in ((1, 16), (3, 17)):
                if r[n] in mids and len(r) > g and r[g]:
                    G[r[n]].add(gkey(r[g]))
                if r[n] in mids and ('柔術' in (r[11] or '') or 'グラップ' in (r[11] or '')):
                    MW[r[n]].append([dates.get(k, ''), k, r[9] or '', ''])
    gyms = lambda f: G[f]
    _NG = {gkey(x) for x in ('フリー', '無所属', 'Other', 'FREE', 'FREE & FREE', 'フリー&フリー')} | {''}
    def _gov(A, B):   # 所属の書き方が「SAW」と「SAW本部」のように、片方がもう片方を含むだけ違うもの（3字以上。濱本健司 → 浜本健司、渡邊智史 → 渡辺智史。作業5 2026-12-25）
        return any(len(p) >= 3 and len(q) >= 3 and (p in q or q in p) for p in A - _NG for q in B - _NG)
    # 同じ名前・同じ所属なのに、総合などの試合のページ（f…）と柔術の入賞のページ（n…）に分かれている人を1つにする（作業H 2026-12-16 9回目。約250人いた。
    # gymperson.py は試合だけをつなぐので、入賞のページが残っていた）。その名前のページがちょうど2つで、split_person.tsv で分けた名前でなく、帯・年齢に無理がなく、15年より離れていないときだけ
    nn = lambda s: nk(s).translate(str.maketrans('﨑髙濵濱邉邊澤齋齊廣國眞德瀨惠', '崎高浜浜辺辺沢斎斎広国真徳瀬恵'))
    cut = {nn(name[f]) for f in keep if name.get(f)} | {nn(x) for x in splitnames}
    two = collections.defaultdict(list)
    for f, n in name.items():
        if JP.search(n or '') and len(nn(n)) >= 3:
            two[nn(n)].append(f)
    two = {n: sorted(v) for n, v in two.items() if len(v) == 2 and n not in cut and len({f[0] for f in v}) == 2 and any(pages.get(f) for f in v)}
    mem = {f for v in two.values() for f in v}
    H, W, Y = collections.defaultdict(set), collections.defaultdict(list), collections.defaultdict(list)
    NOGYM = {gkey(x) for x in ('フリー', '無所属', 'Other', 'FREE')} | {''}
    for f in mem:
        for v in pages.get(f, ()):
            H[f].add(gkey(v[4] or ''))
            W[f].append([v[0], v[1], v[2], ''])
            Y[f].append(v[0][:4])
    for k, rows in bout_out.items():
        for r in rows:
            for n, g in ((1, 16), (3, 17)):
                if r[n] in mem:
                    H[r[n]].add(gkey(r[g] or '') if len(r) > g else '')
                    Y[r[n]].append((dates.get(k) or '')[:4])
                    if '柔術' in (r[11] or ''):
                        W[r[n]].append([dates.get(k, ''), k, r[9] or '', ''])
    for a, b in two.values():   # a が f…、b が n…
        ya, yb = ([int(y) for y in Y[f] if y.isdigit()] for f in (a, b))
        if (H[a] & H[b]) - NOGYM and ya and yb and min(abs(i - j) for i in ya for j in yb) <= 15 and ok(list({(v[1], _dk(v[2])): v for v in W[a] + W[b] if v[0]}.values())):
            out[b] = a
            cur[a].update({x: y for x, y in cur.get(b, {}).items() if x not in cur[a]})
    def pick(x):
        g = gkey(x.partition('@')[2]) if x not in byname else ''
        return [f for f in byname.get(_nm(x), ()) if not g or any(g in h for h in G[f])]
    skipped = []
    MANUAL_LOG.clear()
    for x, y in manual:
        at = '@' in x + y and x not in byname
        if not pick(x):
            MANUAL_LOG.append((x, y, 'name_no_page', ''))
        for a in pick(x):
            if at and '@' in x and mixed(list({(v[1], _dk(v[2])): v for v in MW[a] if v[0]}.values())):
                # 「名前@所属」の行で、その名前のページが帯・年齢の続かない2人以上のまざり（同じ名前のキッズと大人など）のときは、ページごとはまとめない
                # （Sasaki Takuto：大人の CARPE DIEM KURUME とキッズのアラバンカ。大人の分は build.py で分けたあとに佐々木拓斗へまとめる。作業5 2026-12-24）
                skipped.append((x, a))
                MANUAL_LOG.append((x, y, 'mixed', a))
                continue
            c = [f for f in pick(y) if f != a]
            # まとめ先（to）に選手番号（f…・n…）を書いた行は、その番号のページにまとめる（同じ名前のページが2つあって名前では決められないとき。
            # 山内雄輔→f08928 など。作業4 の受け箱 691。作業5 2027-01-01）
            _byid = bool(re.fullmatch(r'f\d+|n[0-9a-f]{9}', y.strip())) and y.strip() in name
            if _byid:
                c = [y.strip()] if y.strip() != a else []
            # まとめ先の名前のページが2つあっても、上でもう1つにまとめた（out）ものなら1つと数える
            # （北川成二：試合の f… と入賞だけの n… が上の「同じ名前・同じ所属の2ページ」でまとまる。Seiji Kitagawa → 北川成二。作業5 2026-12-25）
            _r = []
            for f in c:
                while f in out:
                    f = out[f]
                if f != a and f not in _r:
                    _r.append(f)
            c = _r
            c0 = c
            if not _byid and not at and (len(byname[x]) > 1 or len(c) > 1) and not (x == y and len(byname[x]) == 2):   # 同じ名前の別の人が分けてあるときは、所属の重なるページだけ（同じ名前のページが2つだけで、その2つをまとめると書いてあるときは、所属の書き方が違ってもまとめる。作業H 10回目）
                c = [f for f in c if gyms(f) & gyms(a)] or [f for f in c if _gov(gyms(f), gyms(a))]
            if not _byid and not c and a.startswith('n') and JP.search(x) and re.fullmatch(r'[A-Z][A-Z .\-]*', y.partition('@')[0].strip()):
                # まとめ先がリングネーム（TOMA・ISODA など）の選手番号（f…）のページで、そのページの試合が bout_ids.tsv で本名（x）にもなっているとき
                # （本名の名前でもリングネームでも同じ f… のページに当たる）は、総合と柔術で所属の書き方が違っても、そこへまとめる（作業4 の頼み。作業8 2026-12-27）
                c = [f for f in c0 if f.startswith('f') and f in byname.get(_nm(x), ())]
                if len(c) == 1:
                    MANUAL_LOG.append((x, y, 'to_f_ringname', a + ' ' + c[0]))
            if len(c) != 1:
                MANUAL_LOG.append((x, y, f'to_pages_{len(c)}', a + ' ' + ','.join(c)))
                continue
            b = c[0]
            while a in out:
                a = out[a]
            while b in out:
                b = out[b]
            if a == b:
                continue
            if a.startswith('f') and not b.startswith('f'):   # 番号のある選手のページを残す
                a, b = b, a
            if a.startswith('n'):
                out[a] = b
                cur[b].update({x: y for x, y in cur.get(a, {}).items() if x not in cur[b]})
            else:
                MANUAL_LOG.append((x, y, 'both_f', a + ' ' + b))
    for a, b, k, ix in pairs:
        a0, b0 = a, b
        while a in out:
            a = out[a]
        while b in out:
            b = out[b]
        if a == b or not name.get(a) or not name.get(b):
            continue
        u = dict(cur[a])
        clash = any(x in u and u[x][3] and y[3] and u[x][3] != y[3] for x, y in cur[b].items())   # 同じ区分で違う順位
        u.update({x: y for x, y in cur[b].items() if x not in u or not u[x][3]})
        if a0 in keep or b0 in keep or clash or not ok([v for v in u.values() if v[0]]):
            same.update((x, b0) for x in ix)
            continue
        a, b = sorted((a, b), key=lambda f: (f.startswith('n'), not JP.search(name[f]), -len(cur[f]), f))
        if not b.startswith('n'):
            same.update((x, b0) for x in ix)
            continue
        cur[a] = u
        out[b] = a
    for x in list(out):
        while out[x] in out:
            out[x] = out[out[x]]
    return same, out



def full_gyms(bout_out, podium, dates, gname, gkey):
    """ASJJF のトーナメント表の所属は長いと「Over Limit Jiu Jitsu Sa..」と途中で切れている。公式の結果の所属から元の名前を決める。
    {(大会id, 試合の位置, 16か17): 所属} と {切れた所属: 所属} を返す。
    決め方：①同じ大会の同じ選手の入賞の所属 ②同じ切れた所属の選手たちの①が9割以上同じ名前（2人以上）、または同じ頭の所属が1つだけ
    ③その選手のいちばん近い日の入賞の所属（①で出た名前か、同じ頭の所属のどれか）"""
    cut = lambda g: g.endswith('..')
    pt = collections.defaultdict(list)   # 選手 → [(日付, 大会id, 所属)]
    names = collections.Counter()
    for k, ps in podium.items():
        if k not in dates:
            continue
        for p in ps:
            g = gname((p[3] or '').strip())
            if len(p) > 5 and p[5] and g and not cut(g):
                pt[p[5]].append((_day(dates[k]), k, g))
                names[g] += 1
    low = sorted((unicodedata.normalize('NFKC', g).lower(), g) for g in names)

    def prefix(t):
        h = unicodedata.normalize('NFKC', t[:-2]).lower()
        i = bisect.bisect_left(low, (h, ''))
        o = {}
        while i < len(low) and low[i][0].startswith(h):
            o.setdefault(gkey(low[i][1]), low[i][1])
            i += 1
        return set(o.values())
    obs, at = collections.defaultdict(collections.Counter), []
    for k, rows in bout_out.items():
        if k not in dates:
            continue
        seen = set()
        for i, r in enumerate(rows):
            for n, g in ((1, 16), (3, 17)):
                t = gname((r[g] or '').strip()) if len(r) > g else ''
                if t and cut(t):
                    s = {x[2] for x in pt.get(r[n], ()) if x[1] == k}
                    f = next(iter(s)) if len(s) == 1 else ''
                    at.append((k, i, g, r[n], t, f))
                    if f and (r[n], t) not in seen:
                        seen.add((r[n], t))
                        obs[t][f] += 1
    pre = {t: prefix(t) for t in {x[4] for x in at} | {gname((p[3] or '').strip()) for ps in podium.values() for p in ps if (p[3] or '').strip().endswith('..')} if t.endswith('..')}
    best = {}
    for t, pr in pre.items():
        c = obs.get(t)
        if c:
            f, n = c.most_common(1)[0]
            if n >= 0.9 * sum(c.values()) and (n >= 2 or f in pr) and not (len(pr) > 1 and n < 5):
                best[t] = f
        elif len(pr) == 1:
            best[t] = next(iter(pr))
    out = {}
    for k, i, g, f, t, own in at:
        w = own or best.get(t)
        # 同じ大会に同じ名前の別の人が入賞していると、①がその人の所属になる（ヒロ柔術の佐藤匠の試合に、同じ大会の Satou Takumi の「ONE1」が付いていた）。
        # ほかの選手では9割以上が別の所属で、①の所属が切れた名前と同じ頭でもないときは、多いほうにする（作業H 2026-12-16 13回目）
        if own and best.get(t) and gkey(own) != gkey(best[t]) and own not in pre[t] and obs[t][own] * 10 <= obs[t][best[t]]:
            w = best[t]
        if not w:
            c = [(abs(d - _day(dates[k])), x) for d, _, x in pt.get(f, ()) if x in obs.get(t, ()) or x in pre[t]]
            w = min(c)[1] if c else ''
        if w:
            out[(k, i, g)] = w
    return out, best


_LV = re.compile(r'プレビギナー|ビギナー|アドバンス|エキスパート|エリート|プログレス|プロ|初級|中級|上級|クラス[A-D]|ジャケット|ネイキッド|デスマッチ|スーパーファイト|スタンド|グランド')


def _fits_div(a, b):
    """試合の区分 a の書き方が、入賞者の一覧の区分 b と食い違わない（a に無い帯・年代などが b にあるのはよい）"""
    n = lambda d: unicodedata.normalize('NFKC', d or '').replace('橙', 'オレンジ')
    a, b = n(a), n(b)
    ng = re.compile('ノーギ|グラップ')
    if (ng.search(a) and not ng.search(b)) or (a.startswith('女') or '女子' in a) and '女' not in b:
        return False
    x, y = age(a), age(b)
    kid = lambda d: set(re.findall('プレ・?ミリン|(?<!プレ)(?<!プレ・)ミリン|マイティ|ピーウィー|ジュニア|プレティーン|ティーン|ユース|インファン|ジュブナイル|ジュベニ', d.replace('インファント・ジュベニウ', 'インファント').replace('インファントジュブナイル', 'インファント')))
    if (x and y and x != y) or (x and not y) or (x == 'K' and kid(a) and kid(b) and not {k.replace('・', '') for k in kid(a)} & {k.replace('・', '') for k in kid(b)}):
        return False
    bl = lambda d: {c for m in re.findall(r'((?:(?:白|灰|黄|オレンジ|緑|青|紫|茶|黒)[/／・&]?)+)帯', d) for c in re.findall('白|灰|黄|オレンジ|緑|青|紫|茶|黒', m)}
    if bl(a) - bl(b):
        return False
    w = lambda d: 'OP' if re.search('オープン|アブソ|無差別', d) else _wt(d)
    if w(a) is not None and w(a) != w(b):
        return False
    kg = lambda d: {float(m) for m in re.findall(r'(\\d+(?:\\.\\d+)?)\\s*(?:kg|キロ)', d, re.I)}
    if w(b) is None and kg(a) and not kg(a) & kg(b):
        return False
    return not set(_LV.findall(a)) - set(_LV.findall(b))


def divisions(bout_out, podium, dates):
    """試合の区分の書き方が入賞者の一覧と違って、別の区分になっているもの（「黒帯 ライト級」と「アダルト黒帯 ライト級」、「-57kg」と「アダルト黒帯 ルースター級」など）を、
    決勝の2人がそのまま優勝・準優勝で、区分の書き方も食い違わないときに、入賞者の一覧の書き方にそろえる。{(大会id, 試合の位置): 区分}"""
    out = {}
    for k, rows in bout_out.items():
        if k not in podium or k not in dates:
            continue
        P, per = {}, collections.defaultdict(set)
        for p in podium[k]:
            P.setdefault(_dk(p[0]), p[0])
            if len(p) > 5 and p[5]:
                per[p[5]].add((_dk(p[0]), str(p[1])))
        fin = collections.defaultdict(list)
        for i, r in enumerate(rows):
            lab = ' '.join(str(x or '') for x in r[12:16])
            if r[5] in (1, 2) and '決勝' in lab and not re.search(r'準|[0-9/／]決勝|3位', lab) and _dk(r[9]) not in P and ('柔術' in (r[11] or '') or 'グラップ' in (r[11] or '')):
                w, l = (r[1], r[3]) if r[5] == 1 else (r[3], r[1])
                c = {d for d, x in per.get(w, ()) if x == '1'} & {d for d, x in per.get(l, ()) if x == '2'}
                c = {d for d in c if _fits_div(r[9], P[d])}
                fin[r[9]].append((i, P[next(iter(c))] if len(c) == 1 else ''))
        for d, v in fin.items():
            if len(v) == 1 and v[0][1] and re.search('[白灰黄緑青紫茶黒ジ]帯', d):   # その書き方の区分が1つだけなら、決勝より前の試合もそろえる
                out.update({(k, i): v[0][1] for i, r in enumerate(rows) if r[9] == d})
            else:
                out.update({(k, i): x for i, x in v if x})
    return out


_KA = (('プレ・?ミリン|トドラー', 3, 5), ('マイティ', 3, 7), ('キンダー', 4, 7), ('(?<!プレ)ミリン', 5, 8), ('ピーウィー', 6, 10), ('ユース', 6, 10), ('プレティーン', 8, 12),
       ('インファントジュブ', 12, 16), ('インファン', 8, 13), ('ジュニアティーン', 10, 14), ('ジュニア', 9, 13), ('ティーン', 12, 16), ('ジュブナイル|ジュベニ', 14, 19))


def _born(rows):
    """キッズの区分から、生まれ年の範囲に無理がないか（キンダーガーテンの子とジュニア2の子は別の人）"""
    lo, hi = 0, 9999
    for r in rows:
        y = int((r[0] or '0')[:4] or 0)
        for pat, a, b in _KA:
            if re.search(pat, r[2]):
                lo, hi = max(lo, y - b), min(hi, y - a)
                break
        else:
            m = re.search(r'キッズ(\d)', r[2])   # ASJJF のキッズ1（3〜4歳）〜6（14〜15歳）
            if m:
                a = int(m[1]) * 2
                lo, hi = max(lo, y - a - 4), min(hi, y - a + 1)
            elif age(r[2]) == 'A':
                hi = min(hi, y - 14)
    return lo <= hi


def strays(bout_out, pages, name, gkey, dates):
    """ローマ字の名前だけでつながっていた、同じ名前の別の人の試合を見つける（作業H 2026-12-16 10回目）。
    トーナメント表の試合は、同じ大会に同じ名前の入賞者が1人なら、その選手ページにつながる。ところが「Kondo Takuya」（マスター1黒帯・別のジム）の試合が
    マスター2青帯の近藤拓也（グレイシーバッハ）のページに付くように、入賞していない同じ名前の別の人が混ざっていた。
    試合の所属がそのページの入賞の所属のどれとも違い、しかも ①同じ大会に大人の違う帯で出ている ②その試合を足すと帯・年齢・男女に無理が出る、のどちらかのとき、
    その所属の試合をまとめて別の選手ページにする。{(大会id, 何番目, 1か3): 新しい番号}と{新しい番号: 名前}"""
    G = collections.defaultdict(list)
    for k, rows in bout_out.items():
        if k not in dates:
            continue
        for i, r in enumerate(rows):
            for n, g in ((1, 16), (3, 17)):
                if len(r) > 17 and r[n] in pages and r[g] and not r[g].endswith('..') and r[n + 1] and not JP.search(r[n + 1]) and '柔術' in (r[11] or ''):
                    G[(r[n], gkey(r[g]))].append((k, i, n, r[9] or '', r[n + 1]))

    def adult(d):
        b = belt(d)
        return b if b in ('白', '青', '紫', '茶', '黒') and '/' not in d.split(' ')[0] and age(d) != 'K' and not re.search('混合|ノーギ|グラップ|ADCC', d) else ''
    to, new = {}, {}
    for (f, g), v in G.items():
        P = pages.get(f) or []
        if not P or not g or re.match('(free|other|フリー|無所属)', g) or g in {gkey(p[4]) for p in P if len(p) > 4 and p[4]}:
            continue
        a = {(p[0], p[1], p[2] or '') for p in P}
        b = {(dates[k], k, d) for k, _, _, d, _ in v}
        day = any(x[1] == y[1] and adult(x[2]) and adult(y[2]) and adult(x[2]) != adult(y[2]) for x in b for y in a)
        if not day and (not ok([list(x) for x in a]) or not _born(a) or (ok([list(x) for x in sorted(a | b)]) and _born(a | b))):
            continue
        nm = v[0][4]
        fid = 'n' + hashlib.md5((' '.join(toks(nm)) + '@' + g).encode()).hexdigest()[:9]
        new[fid] = re.sub(r'\s+', ' ', nm).strip()
        for k, i, n, _, _ in v:
            to[(k, i, n)] = fid
    return to, new


def by_reading(bout_out, podium, pages, name, gkey, dates, keep=()):
    """ローマ字の名前だけの小さい選手ページ（5件以下）を、同じ読み（姓と名の順番・長音・ヘボン式と訓令式の違いは見ない）のローマ字で同じジムの試合・入賞がある選手のページにつなぐ。
    JBJJF の結果の「三浦健太郎」と ASJJF のトーナメント表の「Miura Kentaro」（どちらも同じジム）など。
    つなぎ先が1人に決まり、帯・年齢・男女に無理がなく、2年以内に帯・年齢・階級が続いていて、同じ大会に別々に出ていないときだけ。{消える番号: 残る番号}"""
    GEN = re.compile(r'^(free|other|無所属|フリー|なし|none|no ?team|individual|independent)', re.I)
    key, gy, ev = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(dict)

    def add(f, nm, g, k, d):
        if not f or k not in dates:
            return
        if nm and not JP.search(nm) and not re.match(r'[A-Z]\.? \S+$', nm):
            t = [x for x in toks(nm) if x not in ('jr', 'ii', 'iii', 'iv')]   # IBJJF は「Michael McInally」と「Michael J. McInally Jr.」のように、大会で Jr.・III の有無が変わる（作業H 12回目）
            if len(t) >= 2 and len(''.join(t)) >= 7 and min(map(len, t)) >= 2:
                key[f].add(vkey(t) or tuple(t))
        if g and not GEN.match(g) and not g.endswith('..'):
            gy[f].add(gkey(g))
        ev[f].setdefault((k, _dk(d)), [dates[k], k, d or '', ''])
    for k, ps in podium.items():
        for p in ps:
            if len(p) > 5:
                add(p[5], p[2], p[3] or '', k, p[0])
    for k, rows in bout_out.items():
        for r in rows:
            if len(r) > 17 and ('柔術' in (r[11] or '') or 'グラップ' in (r[11] or '')):
                add(r[1], r[2], r[16] or '', k, r[9])
                add(r[3], r[4], r[17] or '', k, r[9])
    at = collections.defaultdict(set)
    for f, ks in key.items():
        for t in ks:
            for g in gy[f]:
                at[(t, g)].add(f)
    out = {}
    for a in sorted(key, key=lambda f: (len(ev[f]), f)):
        if not a.startswith('n') or a in keep or JP.search(name.get(a) or '') or len(ev[a]) > 5 or a not in name:
            continue
        c = {out.get(f, f) for t in key[a] for g in gy[a] for f in at[(t, g)]} - {a}
        ja = {f for f in c if JP.search(name.get(f) or '')}
        c = ja or c
        if len(c) != 1:
            continue
        b = next(iter(c))
        if b not in name or (not ja and b not in keep and len(ev[b]) < len(ev[a])) or {x[0] for x in ev[a]} & {x[0] for x in ev[b]}:
            continue
        u = dict(ev[b])
        u.update(ev[a])
        if not ok(list(u.values())) or not _born(list(u.values())) or not close(list(ev[a].values()), list(ev[b].values())):
            continue
        for x, y in list(out.items()):
            if y == a:
                out[x] = b
        out[a] = b
        ev[b] = u
        gy[b] |= gy[a]
    return out


def full_name(cut, names):
    """ASJJF・SJJIF の結果は、名前が20字で切れている（「Dantas Lima Felipe ..」）。names の中から、切れる前の名前（Felipe Naoki Dantas Lima）を探す。{名前: 数} から多いもの"""
    t = re.findall(r'[a-z]+', unicodedata.normalize('NFKD', cut[:-2]).encode('ascii', 'ignore').decode().lower())
    if len(t) < 2:
        return ''
    whole = cut[:-2].endswith(' ')   # 空白のところで切れていれば、最後の語も切れていない
    best = []
    for n, c in names.items():
        if not n or n.endswith('..') or JP.search(n):
            continue
        u = re.findall(r'[a-z]+', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower())
        rest = list(u)
        try:
            for x in (t if whole else t[:-1]):
                rest.remove(x)
        except ValueError:
            continue
        if rest and (whole or any(x.startswith(t[-1]) for x in rest)):
            best.append((c, len(n), n))
    return max(best)[2] if best else ''


def cut_names(bout_out, podium, pages, name, gkey, dates, keep=()):
    """切れた名前（「..」で終わる）の選手ページの名前を、切れていない名前にする（作業H 2026-12-16 12回目）。
    戻り値：{消える番号: 残る番号}（切れる前の名前のページが同じジムに1人だけあり、帯・年齢・時期が続くもの）, {番号: 切れていない名前}"""
    nms, gy, rows = collections.defaultdict(collections.Counter), collections.defaultdict(set), collections.defaultdict(dict)
    for k, ps in podium.items():
        for p in ps:
            if len(p) > 5 and p[5] and k in dates:
                nms[p[5]][p[2] or ''] += 1
                gy[p[5]].add(gkey(p[3] or ''))
                rows[p[5]].setdefault((k, _dk(p[0])), [dates[k], k, p[0] or '', ''])
    for k, rs in bout_out.items():
        for r in rs:
            if len(r) > 17 and '柔術' in (r[11] or '') and k in dates:
                for n, g in ((1, 16), (3, 17)):
                    if r[n]:
                        nms[r[n]][r[n + 1] or ''] += 1
                        gy[r[n]].add(gkey(r[g] or ''))
                        rows[r[n]].setdefault((k, _dk(r[9])), [dates[k], k, r[9] or '', ''])
    bygym = collections.defaultdict(set)
    for f, gs in gy.items():
        for g in gs - {''}:
            bygym[g].add(f)
    out, full = {}, {}
    for f in sorted(nms):
        cuts = [n for n in nms[f] if n.endswith('..')]
        if not cuts or f not in name:
            continue
        if not name[f].endswith('..'):
            continue
        own = full_name(max(cuts, key=lambda n: nms[f][n]), nms[f])
        if own:
            full[f] = own
            continue
        if f in keep or not f.startswith('n'):
            continue
        c = {}
        for h in set().union(*(bygym[g] for g in gy[f] - {''})) - {f}:
            if h in name and h not in out:
                n = full_name(cuts[0], nms[h])
                if n and not {x[0] for x in rows[f]} & {x[0] for x in rows[h]}:
                    c[h] = n
        if len(c) == 1:
            h, n = next(iter(c.items()))
            u = dict(rows[h]); u.update(rows[f])
            if ok(list(u.values())) and _born(list(u.values())) and close(list(rows[f].values()), list(rows[h].values())):
                out[f] = h
                rows[h] = u
    return out, full
