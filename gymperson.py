"""同じ名前・同じ所属なのに選手ページが2つに分かれている選手を、自動で1つにつなぐ（117回目・2026-12-15）。

選手番号（f…）は総合の元の表の選手だけに付いていて、あとから入った試合（グラップリング・アマチュア・キック・柔術など）は
名前から作る番号（n…）のページになる。同じ名前というだけでは別の人のことがあるのでつながないが、
試合の所属（data/gyms.tsv など）まで同じなら同じ人とみなす（113回目に手でつないだときと同じ決め方）。大会や所属が足されるたびに毎回のビルドで行う。

つなぐ条件（全部）：
  1. 名前が同じ（空白・大文字小文字・異体字の違いだけ）で、書き方をそろえた所属が1つでも同じ。
     または、姓と名のある日本人の名前で、柔術でない同じ団体に続いた年（1年以内）に出ていて、所属が分からないか似ている
  2. 同じ日の試合が両方のページに無い（同じ日の別の大会に出ている人は別の人）
  3. 海外の記録サイトの別々の選手に結ばれていない
  4. data/split_person.tsv で分けた名前でなく、どちらのページも data/bout_ids.tsv で別の人として決めたものでない
つなぐ範囲：漢字・かななどの長い名前（3字以上）は、小さい方のページのうち所属が合う試合と、柔術でない試合（試合の年が7年より離れているものは除く）。
  所属が合う試合が3割以上なら、柔術の試合も動かす。
短いリングネーム（「大貴」「武蔵」「MARI」など）は別の人のことが多いので、所属が合う試合だけ。
"""
import collections, re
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


def gs_all(ps):
    return [x for x in ps if x[3]]


def link(ev, rows, vkey, gkey, skip_names=(), skip_ids=(), sdmap=None, bjj=()):
    """rows（大会番号→公開用の試合の行。1・3番目が選手番号、2・4番目が名前、16・17番目が所属）から、直す試合を出す。
    返すもの：{(大会番号, 行の順番, 1か2): 新しい選手番号}, 内わけ [(名前, 元, 先, 所属, 試合数)]"""
    sdmap = sdmap or {}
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
                names[vkey(nm)][fid] += 1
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
                if dm & {date[x[0]] for x in P[s]}:
                    continue
                nm = rows[P[s][0][0]][P[s][0][1]][2 * P[s][0][2]]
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
