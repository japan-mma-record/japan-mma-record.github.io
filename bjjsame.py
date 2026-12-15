"""柔術のローマ字の名前の選手ページのうち、姓と名の順番・大文字小文字・記号・長音の書き方だけが違う同じ人を見つける（作業H 2026-12-15 2回目）。

ASJJF・IBJJF などの公式結果は「Takayanagi Ryuuga」「Ryuuga Takayanagi」「KAKO TAKUTO」のように大会ごとに書き方が違い、別の選手ページに分かれていた。
同じ人とみなすのは、名前の書き方違いで、同じジムの入賞があり、帯（下がらない）・年齢の区分・男女・同じ大会の同じ区分に2人出ていない、がすべて合うときだけ。
"""
import collections, re, unicodedata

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
    if re.search('キッズ|ティーン|プレ|ミリン|インファ|ピーウィー|マイティ|ジュニア|ユース|トドラー|キンダー', d):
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


def merge_map(pages, name, gkey):
    """pages: fid → 入賞の一覧 [日付, 大会id, 区分, 順位, 所属]、name: fid → 名前。{消える fid: 残る fid} を返す"""
    grp = collections.defaultdict(set)
    for f in pages:
        n = name.get(f) or ''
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
    cur = {f: list(pages[f]) for fs in grp.values() if len(fs) > 1 for f in fs}
    for k, fs in sorted(grp.items(), key=lambda x: (x[0][0] == 'v', x[0])):
        fs = {out.get(f, f) for f in fs}
        while len(fs) > 1:
            done = True
            o = sorted(fs, key=lambda f: (-len(cur[f]), (name.get(f) or '').isupper(), f))
            for i, a in enumerate(o):
                for b in o[i + 1:]:
                    if tm(a) & tm(b) and ok(cur[a] + cur[b]):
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
