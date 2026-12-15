"""同じ名前・同じ所属なのに選手ページが2つに分かれている選手を、自動で1つにつなぐ（117回目・2026-12-15）。

選手番号（f…）は総合の元の表の選手だけに付いていて、あとから入った試合（グラップリング・アマチュア・キック・柔術など）は
名前から作る番号（n…）のページになる。同じ名前というだけでは別の人のことがあるのでつながないが、
試合の所属（data/gyms.tsv など）まで同じなら同じ人とみなす（113回目に手でつないだときと同じ決め方）。大会や所属が足されるたびに毎回のビルドで行う。

つなぐ条件（全部）：
  1. 名前が同じ（空白・大文字小文字・異体字の違いだけ）で、書き方をそろえた所属が1つでも同じ。
     または、姓と名のある日本人の名前で、柔術でない同じ団体に続いた年（1年以内）に出ていて、所属が分からないか似ている
  2. 同じ日の試合が両方のページに無い（同じ日の別の大会に出ている人は別の人。柔術でない同じ大会に同じ所属で2試合以上出ている長い名前の人は同じ人。one_event）
  3. 海外の記録サイトの別々の選手に結ばれていない
  4. data/split_person.tsv で分けた名前でなく、どちらのページも data/bout_ids.tsv で別の人として決めたものでない
つなぐ範囲：漢字・かななどの長い名前（3字以上）は、小さい方のページのうち所属が合う試合と、柔術でない試合（試合の年が7年より離れているものは除く）。
  所属が合う試合が3割以上なら、柔術の試合も動かす。
短いリングネーム（「大貴」「武蔵」「MARI」など）は別の人のことが多いので、所属が合う試合だけ。
"""
import collections, re, unicodedata
from difflib import SequenceMatcher

from sdperson import rom

KOREAN = re.compile(r'^(キム|イ|パク|チェ|チョン|チョ|カン|ユン|チャン|イム|ハン|オ|ソ|シン|クォン|ファン|アン|ソン|ユ|ホン|コ|ムン|ヤン|ペ|ペク|ホ|ナム|シム|ノ|ハ|クァク|チャ|チュ|ウ|ミン)[・ ]')


def gymlike(a, b):
    """所属の書き方の違い（「マスタージャパン宇部」と「MASTER JAPAN UBE」、「真門」と「真門ジム」など）か"""
    if a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.6:
        return True
    x, y = rom(a), rom(b)
    return min(len(x), len(y)) >= 4 and (x in y or y in x or SequenceMatcher(None, x, y).ratio() >= 0.6)


def longname(n):
    """姓と名がありそうな名前か（短いリングネームは False）"""
    n = re.sub(r'[\s　]', '', n or '')
    if re.search(r'[一-龥々]', n):
        return len(n) >= 4 or (len(n) == 3 and len(re.findall(r'[一-龥々]', n)) >= 2)
    return len(n) >= 7 and bool(re.search(r'[・･]', n))


def namekey(nm, vkey):
    """同じ名前かを見る鍵。ローマ字の名前（2語以上）は、姓と名の順番・大文字小文字・アクセントの違いをならす（「Saito Akihiko」＝「Akihiko Saito」）"""
    a = unicodedata.normalize('NFKD', nm or '').encode('ascii', 'ignore').decode()
    if not re.search(r'[^\x00-\u024f’]', nm or ''):
        w = re.findall(r'[a-z]+', a.lower())
        if len(w) > 1 and sum(len(x) for x in w) >= 6:
            return 'L:' + ' '.join(sorted(w))
    return vkey(nm)


def gs_all(ps):
    return [x for x in ps if x[3]]


def one_event(rows, date, pro, bjj, pm, ps, days, same):
    """同じ日に両方のページに試合があっても同じ人と言えるか：どの日も同じ1つの大会（柔術でない）で、その大会での所属も同じで、その2つのページどうしの試合でない。
    1日に2試合以上するアマチュアの大会で、同じ人の1試合目と2試合目が別のページになっていた（石原慎之介・木村リオ・白井カディオなど。作業B 14回目）"""
    for d in days:
        a, b = [x for x in pm if date[x[0]] == d], [x for x in ps if date[x[0]] == d]
        if len({x[0] for x in a + b}) != 1 or pro[a[0][0]] in bjj:
            return False
        if {(x[0], x[1]) for x in a} & {(x[0], x[1]) for x in b}:
            return False
        if not {x[3] for x in a if x[3]} & {x[3] for x in b if x[3]}:
            return False
    return True


def link(ev, rows, vkey, gkey, skip_names=(), skip_ids=(), sdmap=None, bjj=()):
    """rows（大会番号→公開用の試合の行。1・3番目が選手番号、2・4番目が名前、16・17番目が所属）から、直す試合を出す。
    返すもの：{(大会番号, 行の順番, 1か2): 新しい選手番号}, 内わけ [(名前, 元, 先, 所属, 試合数)]"""
    sdmap = sdmap or {}
    memo = {}
    def keyof(n):
        if n not in memo:
            memo[n] = namekey(n, vkey)
        return memo[n]
    skip_names = {keyof(n) for n in skip_names}
    date = {e['event_id']: (e.get('date') or '')[:10] for e in ev}
    pro = {e['event_id']: e.get('promotion') or '' for e in ev}
    P = collections.defaultdict(list)   # 選手番号 → [(大会, 行, 側, 所属)]
    names = collections.defaultdict(collections.Counter)
    for eid, rs in rows.items():
        if eid not in date:
            continue
        for i, r in enumerate(rs):
            for k in (1, 2):
                fid, nm = r[2 * k - 1], r[2 * k]
                if not fid or not nm or '＆' in nm or '&' in nm:
                    continue
                P[fid].append((eid, i, k, gkey(r[15 + k]) if r[15 + k] else ''))
                names[keyof(nm)][fid] += 1
    out, log = {}, []
    for key, ids in sorted(names.items()):
        if len(ids) < 2 or len(key) < 2 or key in skip_names:
            continue
        ids = [i for i in ids if i not in skip_ids]
        ids.sort(key=lambda i: (not i.startswith('f'), -len(P[i]), i))
        moved = set()
        for a in range(len(ids)):
            m = ids[a]
            if m in moved:
                continue
            gm = collections.Counter(x[3] for x in P[m] if x[3])
            dm = {date[x[0]] for x in P[m]}
            ym = [int(d[:4]) for d in dm if d[:4].isdigit()]
            for s in ids[a + 1:] * 2:   # 1つつながると所属が増えて、次もつながることがあるので2回見る
                if s in moved or not ym or not P[s]:
                    continue
                if sdmap.get(m) and sdmap.get(s) and sdmap[m] != sdmap[s]:
                    continue
                same = {x[3] for x in P[s] if x[3]} & set(gm)
                nm = rows[P[s][0][0]][P[s][0][1]][2 * P[s][0][2]]
                both = dm & {date[x[0]] for x in P[s]}
                if both and not (same and longname(nm) and one_event(rows, date, pro, bjj, P[m], P[s], both, same)):
                    continue
                why = sorted(same)[0] if same else ''
                if not same:
                    ys = [int(date[x[0]][:4]) for x in P[s] if date[x[0]][:4].isdigit()]
                    pr = ({pro[x[0]] for x in P[s]} & {pro[x[0]] for x in P[m]}) - set(bjj)
                    gs = {x[3] for x in P[s] if x[3]}
                    if not (pr and ys and longname(nm) and re.search(r'[一-龥々]', nm) and not KOREAN.match(nm)
                            and min(abs(p - q) for p in ym for q in ys) <= 1
                            and (not gs or not gm or any(gymlike(p, q) for p in gs for q in gm))):
                        continue
                    why = '同じ団体：' + sorted(pr)[0]
                mv = []
                most = longname(nm) and (not gs_all(P[s]) or sum(x[3] in same for x in P[s]) >= 0.3 * len(P[s]))   # 3割以上の試合の所属が合えば、柔術の試合もまとめて動かす
                for x in P[s]:
                    y = date[x[0]][:4]
                    far = not y.isdigit() or not (min(ym) - 7 <= int(y) <= max(ym) + 7)
                    if x[3] in same or (longname(nm) and (most or pro[x[0]] not in bjj) and not far):
                        mv.append(x)
                if len(mv) == len(P[s]):
                    moved.add(s)
                if not mv:
                    continue
                for x in mv:
                    out[x[:3]] = m
                n0 = len(P[s])
                P[s] = [x for x in P[s] if x not in mv]
                P[m] += mv
                if longname(nm):
                    gm.update(x[3] for x in mv if x[3])
                dm |= {date[x[0]] for x in mv}
                ym += [int(date[x[0]][:4]) for x in mv if date[x[0]][:4].isdigit()]
                log.append((nm, s, m, why, f'{len(mv)}/{n0}'))
    return out, log


_RK = {'準々決勝': 10, '準決勝': 11, '決勝': 12}


def fix_rounds(rows):
    """柔術のトーナメント表の「MAT2-1・決勝」などの回戦の名前の直し。参加17人の区分の最初の1試合（1回戦の前の試合）が「決勝」、
    A・Bブロックの決勝も「決勝」になっていた（試合の数から回戦の名前を決めているため）。勝った選手が次に出た試合の回戦から決め直す。
    rows は1つの大会の公開用の試合の行（0番目が試合番号、5番目が勝者、9番目が区分、15番目がマット・回戦）。直した数を返す"""
    def later(x, r):   # x が r より後の試合か（同じマットならマットの中の番号、違えば試合番号）
        a, b = re.match(r'MAT(\d+)-(\d+)', x[15] or ''), re.match(r'MAT(\d+)-(\d+)', r[15] or '')
        if a and b and a[1] == b[1] and a[2] != b[2]:
            return int(a[2]) > int(b[2])
        return x[0] > r[0]
    div = collections.defaultdict(list)
    for r in rows:
        div[r[9]].append(r)
    n = 0
    for rs in div.values():
        for _ in range(3):
            for r in rs:
                lab = (r[15] or '').split('・')[-1]
                if lab not in _RK or r[5] not in (1, 2):
                    continue
                w = r[1] if r[5] == 1 else r[3]
                lo = r[3] if r[5] == 1 else r[1]
                late = [x for x in rs if x is not r and later(x, r)]
                if any(lo and lo in (x[1], x[3]) for x in late):   # 負けた選手がまた出る区分（参加3人の総当たりなど）は直さない
                    continue
                nxt = min((x for x in late if w and w in (x[1], x[3]) and '・' in (x[15] or '')), key=lambda x: x[0], default=None)
                if nxt is None:
                    continue
                lab2 = nxt[15].split('・')[-1]
                new = '1回戦' if re.fullmatch(r'\d+回戦', lab2) else \
                    {12: '準決勝', 11: '準々決勝', 10: '1回戦'}[_RK[lab2]] if lab2 in _RK and _RK[lab2] <= _RK[lab] else lab
                if new == '1回戦' and any(x is not r and not later(x, r) and {r[1], r[3]} & {x[1], x[3]} for x in rs):
                    new = '準決勝' if lab == '決勝' else lab   # 前に試合をしている2人なら、ブロックの決勝
                if new != lab:
                    r[15] = r[15][:-len(lab)] + new
                    n += 1
    return n
