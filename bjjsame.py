"""柔術のローマ字の名前の選手ページのうち、姓と名の順番・大文字小文字・記号・長音の書き方だけが違う同じ人を見つける（作業H 2026-12-15 2回目）。

ASJJF・IBJJF などの公式結果は「Takayanagi Ryuuga」「Ryuuga Takayanagi」「KAKO TAKUTO」のように大会ごとに書き方が違い、別の選手ページに分かれていた。
同じ人とみなすのは、名前の書き方違いで、同じジムの入賞があり、帯（下がらない）・年齢の区分・男女・同じ大会の同じ区分に2人出ていない、がすべて合うときだけ。
"""
import collections, datetime, re, unicodedata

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
