"""このサイトの試合と、海外の記録サイトの試合（data/sherdog/）を突き合わせる。

使い方：python3 build.py の後に  pip install pykakasi && python3 fetchers/sherdog_match.py
書き出すもの：
  data/sherdog/bout_map.tsv    … event_id, match_no, sd_event, f1_url, f2_url, flip（1なら左右が逆）, score
  data/sherdog/fighter_map.tsv … fighter_id, url, votes（同じ人と分かった試合の数）
突き合わせ方（推測しない）：同じ日（海外の大会は日本時間にしてあるので前後1日）の試合で、
日本語の名前をローマ字にしたものと英字の名前（このサイトの英語表記も使う）がよく似ている組だけ。
2人とも似ている（合計1.5以上・どちらも0.6以上）か、片方がほぼ同じ（0.92以上）でもう片方も少し似ていて（0.4以上）、
その日のほかの組み合わせより明らかに高い（0.25以上の差）ときだけ同じ試合とする。
2回目：2人とも、ほかの試合（2試合以上）で同じ人と分かった選手で、その日にこの2人の試合が1つだけあるもの（score 列は id）。
3回目：同じ大会と分かっている大会の中の、まだ結びついていない試合どうしで、勝敗・R・時間がすべて同じで、
片方の名前がよく似ている（0.6以上）ものが1つだけのもの（score 列は same。外間＝Hokama のような読みの違い）。
1回目の続き：日本で開かれた大会で1回目に結びつかなかった試合だけ、あちらの選手ページのニックネーム（5文字以上。「Bushimasa」＝武士正、
「Tiger Jet Zen」＝タイガージェットゼン、ニックネーム＋姓「Sonic Takayama」＝ソニック・タカヤマ）も名前として比べる（score 列は nick。52回目）。
2回目・3回目・1回目の続きは fighter_map.tsv の数には入れない（1回目で分かった選手だけ）。
あちらとこのサイトで日付の違う大会は data/sherdog_event_dates.tsv（手で書く。sd_event, date, event_id, note）の日付で比べる。
名前では結びつかない試合（リングネームなど）は data/sherdog_bout_links.tsv（手で書く。sd_event, f1_url, f2_url, event_id, fighter1, fighter2, note。
fighter1 は f1_url の選手のこのサイトの名前）で結ぶ（score 列は manual）。
"""
import collections
import csv
import datetime
import difflib
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'sherdog')
S = os.path.join(ROOT, '_site', 'data')
_K = None


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def romaji(s):
    global _K
    if _K is None:
        import pykakasi
        _K = pykakasi.kakasi()
    return ''.join(x['hepburn'] for x in _K.convert(s))


def simp(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z]', '', s)
    for a, b in (('ou', 'o'), ('oo', 'o'), ('uu', 'u'), ('aa', 'a'), ('ii', 'i'), ('ee', 'e'), ('mb', 'nb'), ('mp', 'np'), ('mm', 'nm'),
                 ('jy', 'j'), ('sy', 'sh'), ('ty', 'ch'), ('si', 'shi'), ('ti', 'chi'), ('tu', 'tsu'), ('hu', 'fu'), ('v', 'b'), ('l', 'r')):
        s = s.replace(a, b)
    return re.sub(r'(.)\1+', r'\1', s)


def keys_ja(name, en):
    out = set()
    n = re.sub(r'[\s・･=＝“”"\'()（）]', ' ', name or '').strip()
    if n:
        if re.search(r'[ぁ-んァ-ヶ一-龥]', n):
            parts = [romaji(p) for p in n.split()] if ' ' in n else [romaji(n)]
            out.add(simp(''.join(parts)))
            out.add(simp(''.join(reversed(parts))))
        else:
            ps = n.split()
            out.add(simp(''.join(ps)))
            out.add(simp(''.join(reversed(ps))))
    if en:
        ps = en.split()
        out.add(simp(''.join(ps)))
        out.add(simp(''.join(reversed(ps))))
    return {k for k in out if k}


def keys_en(name):
    ps = (name or '').split()
    return {simp(''.join(ps)), simp(''.join(reversed(ps)))} - {''}


def sim(ka, kb):
    best = 0.0
    for a in ka:
        for b in kb:
            if a == b:
                return 1.0
            if (a in b or b in a) and min(len(a), len(b)) >= 6:
                best = max(best, 0.93)
            sm = difflib.SequenceMatcher(None, a, b)
            if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:   # 上限が今の最大以下なら計算しない（結果は同じ。速くするため・51回目）
                continue
            best = max(best, sm.ratio())
    return best



def kind(method, winner=''):
    """決まり手の種類（判定・一本・KO/TKO・反則・引き分け・無効）。英語・日本語のどちらでも。分からなければ空"""
    m = (method or '').lower()
    if winner in ('draw', 'd') or m.startswith(('draw', '引き分け', 'ドロー')):
        return 'draw'
    if winner == 'nc' or m.startswith(('no contest', 'nc', '無効', 'ノーコンテスト')):
        return 'nc'
    for k, pats in (('dq', ('disqualification', '反則', '失格')), ('dec', ('decision', '判定')),
                    ('sub', ('submission', 'technical submission', '一本', 'タップ')), ('ko', ('ko', 'tko', 'ko', 'tko', 'レフェリーストップ', 'ドクターストップ', '棄権', 'retirement'))):
        if m.startswith(pats) or any(m.startswith(x.upper()) for x in pats):
            return k
    return ''

def near(d):
    x = datetime.date.fromisoformat(d)
    return [d, (x - datetime.timedelta(days=1)).isoformat(), (x + datetime.timedelta(days=1)).isoformat()]


def drop_stray(out):
    """(残す行, 外す行)。行は [event_id, match_no, sd_event, f1_url, f2_url, flip, score]。"""
    a, b = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for r in out:
        a[r[0]][r[2]] += 1
        b[r[2]][r[0]] += 1
    stray = lambda r: isinstance(r[6], float) and r[6] < 1.6 and a[r[0]][r[2]] == 1 and (len(a[r[0]]) > 1 or len(b[r[2]]) > 1)
    return [r for r in out if not stray(r)], [r for r in out if stray(r)]


# MMA の試合として突き合わせるルールの値（空＝プロの MMA。「アマチュア（MMA）」「特別ルール」も、あちらでは MMA の試合として載っている。
# 2026-12-25 にこの2つの値を足したあと、DEEP JEWELS・DEEP IMPACT などの約230試合が突き合わせから外れ、
# 決まり手・R・時間の空きが増えた。作業5 2026-12-26）
MMA_RULES = ('', 'アマチュア（MMA）', '特別ルール')


def _mma(rule):
    return (rule or '') in MMA_RULES


def main():
    E = json.load(open(os.path.join(S, 'events.json'), encoding='utf-8'))
    B = json.load(open(os.path.join(S, 'bouts.json'), encoding='utf-8'))
    F = json.load(open(os.path.join(S, 'fighters.json'), encoding='utf-8'))
    sev = {r['url']: r for r in rows(os.path.join(D, 'events.tsv'))}
    # あちらとこのサイトで日付の違う大会（同じ会場・同じ試合で、日付だけ違うもの）は、data/sherdog_event_dates.tsv（手で書く）の日付で比べる（54回目）
    for r in rows(os.path.join(ROOT, 'data', 'sherdog_event_dates.tsv')):
        if r.get('sd_event') in sev and r.get('date'):
            sev[r['sd_event']] = dict(sev[r['sd_event']], date=r['date'])
    # 手で結んだ試合（data/sherdog_bout_links.tsv）のあちらの試合とこのサイトの試合は、1〜5回目の自動の突き合わせに使わない
    # （55回目：GLADIATOR 035 の HIROTO vs Hiroto Sasatani が、同じ日の修斗の 當間 vs 田中 に名前で当たっていた）
    links = rows(os.path.join(ROOT, 'data', 'sherdog_bout_links.tsv'))
    lfights = {(r['sd_event'], frozenset((r['f1_url'], r['f2_url']))) for r in links}
    lbouts = {(r['event_id'], frozenset((r['fighter1'], r['fighter2']))) for r in links}
    sday = collections.defaultdict(list)
    for f in rows(os.path.join(D, 'fights.tsv')):
        d = (sev.get(f['event_url']) or {}).get('date')
        if d and (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) not in lfights:
            sday[d].append(f)
    ours = collections.defaultdict(list)   # 日付 → (event_id, bout)
    for e in E:
        if e[0].startswith('sd'):   # あちらの記録から自動で足した大会（build.py の add_sherdog_only）は突き合わせない（66回目）
            continue
        for b in B.get(e[0], []):
            if _mma(b[11]) and (e[0], frozenset((b[2], b[4]))) not in lbouts:   # MMA の試合だけ
                ours[e[1]].append((e[0], b))
    kcache = {}
    # あちらの選手のニックネーム（「Bushimasa」＝武士正、「Tiger Jet Zen」＝タイガージェットゼン）もリングネームの選手の名前として比べる（52回目）
    nick = {r['url']: (r.get('nickname') or '').strip() for r in rows(os.path.join(D, 'fighters.tsv'))}
    scache = {}

    def keys_sd(url, name):
        if url not in scache:
            ks = set(keys_en(name))
            n = nick.get(url, '')
            if n and len(simp(n)) >= 5:
                ks |= keys_en(n)
                ps = (name or '').split()
                if len(ps) >= 2:   # 「ソニック・タカヤマ」＝ニックネーム＋姓
                    ks |= keys_en(n + ' ' + ps[-1])
            scache[url] = ks
        return scache[url]

    def kj(fid, name):
        k = (fid, name)
        if k not in kcache:
            en = (F.get(fid) or ['', ''])[1] if fid else ''
            kcache[k] = keys_ja(name, en)
        return kcache[k]
    out, votes = [], collections.defaultdict(collections.Counter)
    used = set()

    def first(f, cands, keyf, vote):
        s1, s2 = keyf(f['f1_url'], f['f1_name']), keyf(f['f2_url'], f['f2_name'])
        scored = []
        for eid, b in cands:
            k1, k2 = kj(b[1], b[2]), kj(b[3], b[4])
            a = (sim(k1, s1), sim(k2, s2))
            c = (sim(k1, s2), sim(k2, s1))
            flip = sum(c) > sum(a)
            p = c if flip else a
            scored.append((sum(p), min(p), max(p), flip, eid, b))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            return False
        tot, lo, hi, flip, eid, b = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0
        ok = (tot >= 1.5 and lo >= 0.6) or (hi >= 0.92 and lo >= 0.4)
        if ok and lo < 0.7 and not (lo >= 0.6 and tot >= 1.6):
            # 片方の名前だけがよく似ているとき、その選手がその日に2試合以上していれば（トーナメント）、相手の名前が少し似ているだけの別の試合に
            # 当たることがある（パンクラス256 の平山学 vs 木村孔明 が 平山学 vs AQ♂？＝中村 の試合に当たっていた）。決まり手の種類と R も同じときだけにする（51回目）
            q1 = sim(kj(b[1], b[2]), s2 if flip else s1)   # このサイトの左の選手の似かた
            q2 = sim(kj(b[3], b[4]), s1 if flip else s2)
            hn = b[2] if q1 >= q2 else b[4]   # よく似ているほうの選手の名前
            twice = sum(1 for x in scored if hn in (x[5][2], x[5][4])) >= 2
            if twice and (kind(f['method'], f['winner']) != kind(b[6], str(b[5] or '')) or (f['round'] and str(b[7] or '') and f['round'].strip() != str(b[7]).strip())):
                ok = False
        # 試合番号の無い大会（全部 0）があるので、試合番号だけでなく2人の名前でも区別する（2026-12-07。前は2試合目から突き合わせられていなかった）
        if not ok or tot - second < 0.25 or (eid, b[0], b[2], b[4]) in used:
            return False
        used.add((eid, b[0], b[2], b[4]))
        out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', round(tot, 3) if vote else 'nick'])
        if vote:
            u1, u2 = (f['f2_url'], f['f1_url']) if flip else (f['f1_url'], f['f2_url'])
            if b[1]:
                votes[b[1]][u1] += 1
            if b[3]:
                votes[b[3]][u2] += 1
        return True
    left = []
    for d, sfs in sorted(sday.items()):
        cands = []
        for dd in near(d):
            cands += ours.get(dd, [])
        if not cands:
            continue
        for f in sfs:
            if not first(f, cands, lambda u, n: keys_en(n), True):
                left.append((f, cands))
    # 1回目の続き：日本で開かれた大会で、名前では結びつかなかった試合だけ、あちらのニックネームも名前として比べる（score 列は nick。52回目）。
    # 「King」のような短い言葉や海外の大会では別の試合に当たるので使わない。fighter_map.tsv の数には入れない
    extra = 0
    for f, cands in left:
        if 'Japan' in ((sev.get(f['event_url']) or {}).get('location') or ''):
            extra += first(f, cands, keys_sd, False)
    print(f'1回目の続き（ニックネームで突き合わせた試合） {extra}')
    # 2回目：名前が似ていなくても（リングネーム・ひらがなの名前など）、2人とも「ほかの試合で同じ人と分かった選手」で、
    # その日（前後1日）にこの2人の試合がこのサイトに1つだけあるときは同じ試合とする（2026-12-07・50回目）。
    who = {}
    for fid, c in votes.items():
        (u, n), = c.most_common(1)
        if n >= 2 and (len(c) == 1 or n > sum(c.values()) / 2):
            who[fid] = u
    done = {(r[2], frozenset((r[3], r[4]))) for r in out}
    extra = 0
    for d, sfs in sorted(sday.items()):
        cands = []
        for dd in near(d):
            cands += ours.get(dd, [])
        for f in sfs:
            if (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) in done or f['f1_url'] == f['f2_url']:
                continue
            hits = []
            for eid, b in cands:
                u1, u2 = who.get(b[1]), who.get(b[3])
                if not u1 or not u2 or (eid, b[0], b[2], b[4]) in used:
                    continue
                if (u1, u2) == (f['f1_url'], f['f2_url']):
                    hits.append((eid, b, False))
                elif (u1, u2) == (f['f2_url'], f['f1_url']):
                    hits.append((eid, b, True))
            if len(hits) != 1:
                continue
            eid, b, flip = hits[0]
            used.add((eid, b[0], b[2], b[4]))
            out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', 'id'])
            extra += 1
    print(f'2回目（選手で突き合わせた試合） {extra}')
    # 名前の似かたが弱い（1.6未満）試合が、その大会でただ1つの組み合わせで、どちらかの大会がほかの大会と結びついているときは、別の試合に当たったものとして外す
    # （韓国の Black Combat の Victor Hugo vs Mitsuhiro Toma が、翌日の沖縄の GFC の 金城ルイ vs HIROTO に当たっていた。124回目）
    out, bad = drop_stray(out)
    print(f'ほかの大会と結びついている大会に1つだけ当たっていたので外した {len(bad)}', [(r[0], r[2], r[6]) for r in bad])
    # 3回目：同じ大会と分かっている（ほかの試合で結びついた）大会の中で、まだ結びついていない試合どうしのうち、
    # 勝敗・R・時間がすべて同じで、片方の選手の名前がよく似ている（0.6以上）試合が1つだけのときは同じ試合とする
    # （外間＝Hokama・東風＝Azuma のように読み方の違う名前の試合。2026-12-07・50回目）
    evmap = collections.defaultdict(collections.Counter)
    for r in out:
        evmap[r[2]][r[0]] += 1
    byev = collections.defaultdict(list)
    for e in E:
        for b in B.get(e[0], []):
            if _mma(b[11]) and (e[0], frozenset((b[2], b[4]))) not in lbouts:
                byev[e[0]].append(b)
    tm = lambda v: re.sub(r'^0(\d:)', r'\1', (v or '').strip())

    def secs(v):
        m = re.match(r'^(\d+):(\d\d)$', v or '')
        return int(m[1]) * 60 + int(m[2]) if m else -999
    done = {(r[2], frozenset((r[3], r[4]))) for r in out}
    extra = 0
    for d, sfs in sorted(sday.items()):
        for f in sfs:
            if (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) in done or not evmap.get(f['event_url']):
                continue
            fw = f['winner'] or ('nc' if kind(f['method']) == 'nc' else '')   # 勝者の欄が空で決まり手が「NC (Cut)」の試合（52回目）
            if not f['round'] or not tm(f['time']) or fw not in ('1', '2', 'draw', 'nc'):
                continue
            eid = evmap[f['event_url']].most_common(1)[0][0]
            s1, s2 = keys_sd(f['f1_url'], f['f1_name']), keys_sd(f['f2_url'], f['f2_name'])
            hits = []
            for b in byev.get(eid, []):
                if (eid, b[0], b[2], b[4]) in used:
                    continue
                if str(b[7] or '').strip() != f['round'].strip() or (tm(b[8]) and abs(secs(tm(b[8])) - secs(tm(f['time']))) > 5):   # このサイトの時間が空なら R だけで。時間は5秒までの違いはよい（51回目）
                    continue
                k1, k2 = kj(b[1], b[2]), kj(b[3], b[4])
                a = (sim(k1, s1), sim(k2, s2))
                c = (sim(k1, s2), sim(k2, s1))
                flip = max(c) > max(a)
                p = c if flip else a
                if max(p) < 0.6:
                    continue
                w = {'d': 'draw'}.get(str(b[5] or ''), str(b[5] or ''))   # このサイトの引き分けは d（2026-12-07・51回目。前は引き分けが結びつかなかった）
                want = fw
                if flip and want in ('1', '2'):
                    want = '2' if want == '1' else '1'
                if w != want:
                    continue
                hits.append((b, flip))
            if len(hits) != 1:
                continue
            b, flip = hits[0]
            used.add((eid, b[0], b[2], b[4]))
            out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', 'same'])
            extra += 1
    print(f'3回目（同じ大会の勝敗・R・時間で突き合わせた試合） {extra}')
    # 4回目：同じ大会と分かっている大会の中で、まだ結びついていない試合のうち、片方の選手が「ほかの試合で同じ人と分かった選手」で、
    # その選手のこの大会の結びついていない試合が両方に1つずつしかなく、相手（このサイト側）がまだ誰とも分かっていない選手で、
    # 勝敗が同じときは同じ試合とする（リングネーム・読みの違う相手。score 列は one。2026-12-07・51回目）
    done = {(r[2], frozenset((r[3], r[4]))) for r in out}
    known = set(who.values())
    rest = collections.defaultdict(list)
    for d, sfs in sorted(sday.items()):
        for f in sfs:
            if (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) in done or not evmap.get(f['event_url']):
                continue
            rest[f['event_url']].append(f)
    extra = 0
    for su, fs in rest.items():
        eid = evmap[su].most_common(1)[0][0]
        free = [b for b in byev.get(eid, []) if (eid, b[0], b[2], b[4]) not in used]
        for f in fs:
            if f['winner'] not in ('1', '2', 'draw', 'nc'):
                continue
            hits = []
            for side, url in ((1, f['f1_url']), (2, f['f2_url'])):
                other = f['f2_url'] if side == 1 else f['f1_url']
                if other in known:   # 相手があちらで分かっている選手なら 2回目の対象なので使わない
                    continue
                if sum(1 for g in fs if url in (g['f1_url'], g['f2_url'])) != 1:
                    continue
                for b in free:
                    for pos, (me, opp) in ((1, (b[1], b[3])), (2, (b[3], b[1]))):
                        if who.get(me) != url or (opp and opp in who):
                            continue
                        flip = pos != side
                        want = f['winner']
                        if flip and want in ('1', '2'):
                            want = '2' if want == '1' else '1'
                        w = {'d': 'draw'}.get(str(b[5] or ''), str(b[5] or ''))
                        if w != want:
                            continue
                        hits.append((b, flip, url))
            if len(hits) != 1:
                continue
            b, flip, url = hits[0]
            if sum(1 for g in free if url in (who.get(g[1]), who.get(g[3]))) != 1:
                continue
            used.add((eid, b[0], b[2], b[4]))
            free.remove(b)
            out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', 'one'])
            extra += 1
    print(f'4回目（片方の選手と勝敗で突き合わせた試合） {extra}')
    # 5回目：大会が結びついていなくても（同じ日にほかの団体の名前で載っている大会など）、片方の選手が「ほかの試合で同じ人と分かった選手」で、
    # その日（前後1日）にその選手の結びついていない試合があちらに1つ・このサイトに1つ（MMA）だけあり、勝敗が同じなら同じ試合とする。
    # このサイト側の相手がほかの人と分かっている選手なら使わない。決まり手の種類（判定・一本・KO/TKO など）と R も同じときだけ（score 列は day。2026-12-07・51回目）
    done = {(r[2], frozenset((r[3], r[4]))) for r in out}
    rest = collections.defaultdict(list)   # 日付 → まだ結びついていない試合
    for d, sfs in sday.items():
        for f in sfs:
            if (f['event_url'], frozenset((f['f1_url'], f['f2_url']))) not in done and f['f1_url'] != f['f2_url']:
                rest[d].append(f)
    extra = 0
    for d in sorted(rest):
        days = near(d)
        sf_near = [g for dd in days for g in rest.get(dd, [])]
        cands = [(eid, b) for dd in days for eid, b in ours.get(dd, []) if (eid, b[0], b[2], b[4]) not in used]
        for f in list(rest[d]):
            if f['winner'] not in ('1', '2', 'draw', 'nc'):
                continue
            hits = []
            for side, url in ((1, f['f1_url']), (2, f['f2_url'])):
                other = f['f2_url'] if side == 1 else f['f1_url']
                if sum(1 for g in sf_near if url in (g['f1_url'], g['f2_url'])) != 1:
                    continue
                mine = [(eid, b, pos) for eid, b in cands for pos, me in ((1, b[1]), (2, b[3])) if me and who.get(me) == url]
                if len(mine) != 1:
                    continue
                eid, b, pos = mine[0]
                opp = b[3] if pos == 1 else b[1]
                ou = who.get(opp) if opp else None
                if ou and ou != other and any(ou in (g['f1_url'], g['f2_url']) for g in sf_near):
                    continue
                flip = pos != side
                want = fw
                if flip and want in ('1', '2'):
                    want = '2' if want == '1' else '1'
                w = {'d': 'draw'}.get(str(b[5] or ''), str(b[5] or ''))
                if ou and ou != other:   # このサイト側の相手がほかの人と分かっている（同じ名前の別人の試合のおそれ）
                    continue
                k1, k2 = kind(f['method'], f['winner']), kind(b[6], str(b[5] or ''))
                if not k1 or not k2 or k1 != k2 or (f['round'] and str(b[7] or '') and f['round'].strip() != str(b[7]).strip()):
                    continue   # 決まり手の種類・R が違う（同じ名前の別人の試合のおそれ）
                if w == want:
                    hits.append((eid, b, flip))
            if len({(h[0], h[1][0], h[1][2], h[1][4]) for h in hits}) != 1:
                continue
            eid, b, flip = hits[0]
            used.add((eid, b[0], b[2], b[4]))
            cands = [c for c in cands if c[1] is not b]
            out.append([eid, b[0], f['event_url'], f['f1_url'], f['f2_url'], '1' if flip else '', 'day'])
            extra += 1
    print(f'5回目（その日の片方の選手と勝敗で突き合わせた試合） {extra}')
    # 手で結んだ試合（data/sherdog_bout_links.tsv）：リングネームなどで名前が似ておらず、その大会のほかの試合も結びついていないため上で結びつかない試合のうち、
    # 同じ日・同じ大会で勝敗・R・時間・決まり手の種類が同じと確かめたもの（score 列は manual。54回目）
    done = {(r[2], frozenset((r[3], r[4]))) for r in out}
    extra = 0
    for r in links:
        if (r['sd_event'], frozenset((r['f1_url'], r['f2_url']))) in done:
            continue
        hit = [b for b in B.get(r['event_id'], []) if _mma(b[11]) and {b[2], b[4]} == {r['fighter1'], r['fighter2']} and (r['event_id'], b[0], b[2], b[4]) not in used]
        if len(hit) != 1:
            print('手で結んだ試合が見つからない:', r['event_id'], r['fighter1'], r['fighter2'])
            continue
        b = hit[0]
        used.add((r['event_id'], b[0], b[2], b[4]))
        out.append([r['event_id'], b[0], r['sd_event'], r['f1_url'], r['f2_url'], '' if b[2] == r['fighter1'] else '1', 'manual'])
        extra += 1
    print(f'手で結んだ試合 {extra}')
    # 6回目（選手だけ）：あちらの大会ページを読んでいない大会（OKTAGON・KSW などの海外の大会。fights.tsv に無い）の試合を、あちらの選手ページの戦績
    # （fighters.tsv の record）から作り、このサイトの試合と名前で比べる。2人とも名前がよく似ていて（合計1.5以上・どちらも0.6以上）、その日のほかの組より
    # 明らかに高く（0.25以上の差）、勝敗も合うときだけ、選手の対応（fighter_map.tsv）にだけ足す（試合の対応 bout_map.tsv には足さない。値の上書きをしないため）。
    # まだ対応の無い選手だけ。あちらの選手番号がもうほかのページに付いているときは足さず、同じ人の候補として data/sherdog/record_pairs.tsv に出す
    # （片仮名の名前だけの海外の選手〔アコンヌ・ワンリス など〕が結ばれず、英字の名前の SNS が付かなかった。作業9 から・作業5 2026-12-26）
    rvotes = collections.defaultdict(collections.Counter)
    rseen = set()
    rday = collections.defaultdict(list)
    for r in rows(os.path.join(D, 'fighters.tsv')):
        for rr in (r.get('record') or '').split('¦'):
            p_ = rr.split('|')
            if len(p_) < 8 or p_[4] in sev or not re.fullmatch(r'\d{4}-\d\d-\d\d', p_[0]) or p_[1] not in ('win', 'loss'):
                continue
            k = (p_[4], frozenset((r['url'], p_[2])))
            if k in rseen or r['url'] == p_[2]:
                continue
            rseen.add(k)
            rday[p_[0]].append({'event_url': p_[4], 'f1_url': r['url'], 'f1_name': r.get('name') or '', 'f2_url': p_[2], 'f2_name': p_[3],
                                'winner': '1' if p_[1] == 'win' else '2'})
    for d, sfs in sorted(rday.items()):
        # まだ対応の無い選手（選手番号のある人）のいる試合だけ（全部と比べると何時間もかかる）
        cands = [c for dd in near(d) for c in ours.get(dd, []) if (c[0], c[1][0], c[1][2], c[1][4]) not in used and c[1][5] in (1, 2)
                 and ((c[1][1] and c[1][1] not in votes) or (c[1][3] and c[1][3] not in votes))]
        if not cands:
            continue
        for f in sfs:
            s1, s2 = keys_en(f['f1_name']), keys_en(f['f2_name'])
            scored, skipped = [], 0
            for eid, b in cands:
                k1, k2 = kj(b[1], b[2]), kj(b[3], b[4])
                x1 = sim(k1, s1)
                x2 = sim(k1, s2) if x1 < 0.6 else 0
                if x1 < 0.6 and x2 < 0.6:   # 左の選手がどちらの名前とも似ていなければ比べない（速くするため。その組の合計は 1.6 までなので、下の差はそれでも見る）
                    skipped = 1
                    continue
                a = (x1, sim(k2, s2))
                c = (x2 or sim(k1, s2), sim(k2, s1))
                flip = sum(c) > sum(a)
                q = c if flip else a
                scored.append((sum(q), min(q), flip, eid, b))
            if not scored:
                continue
            scored.sort(key=lambda x: -x[0])
            tot, lo, flip, eid, b = scored[0]
            second = max(scored[1][0] if len(scored) > 1 else 0, 1.6 if skipped else 0)
            if tot < 1.5 or lo < 0.6 or tot - second < 0.25:
                continue
            want = int(f['winner']) if not flip else 3 - int(f['winner'])
            if b[5] != want:
                continue
            u1, u2 = (f['f2_url'], f['f1_url']) if flip else (f['f1_url'], f['f2_url'])
            if b[1] and b[1] not in votes:
                rvotes[b[1]][u1] += 1
            if b[3] and b[3] not in votes:
                rvotes[b[3]][u2] += 1
    taken = collections.defaultdict(set)
    for fid, c in votes.items():
        (u, n), = c.most_common(1)
        if n >= 1 and (len(c) == 1 or n > sum(c.values()) / 2):
            taken[u].add(fid)
    radd, rpairs = {}, []
    for fid, c in sorted(rvotes.items()):
        if len(c) != 1:
            continue
        (u, n), = c.most_common(1)
        if taken.get(u):
            rpairs.append([fid, (F.get(fid) or [''])[0], u, ' '.join(sorted(taken[u])), ' '.join((F.get(x) or [''])[0] for x in sorted(taken[u])), n])
        else:
            radd[fid] = (u, n)
    dup = collections.Counter(u for u, n in radd.values())
    radd = {f: v for f, v in radd.items() if dup[v[0]] == 1}
    with open(os.path.join(D, 'record_pairs.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'name', 'url', 'other_ids', 'other_names', 'bouts'])
        w.writerows(rpairs)
    print(f'6回目（あちらの選手ページの戦績で、選手だけ結んだ） {len(radd)}人・ほかのページに付いている番号の候補 {len(rpairs)}組（data/sherdog/record_pairs.tsv）')
    with open(os.path.join(D, 'bout_map.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['event_id', 'match_no', 'sd_event', 'f1_url', 'f2_url', 'flip', 'score'])
        w.writerows(out)
    with open(os.path.join(D, 'fighter_map.tsv'), 'w', encoding='utf-8', newline='') as fp:
        w = csv.writer(fp, delimiter='\t', lineterminator='\n')
        w.writerow(['fighter_id', 'url', 'votes'])
        for fid, c in sorted(votes.items()):
            (u, n), = c.most_common(1)
            if n >= 1 and (len(c) == 1 or n > sum(c.values()) / 2):
                w.writerow([fid, u, n])
        for fid, (u, n) in sorted(radd.items()):
            w.writerow([fid, u, f'record{n}'])   # 6回目（数の欄は「record＋試合の数」）
    print(f'突き合わせた試合 {len(out)}・同じ人と分かった選手 {len(votes)}')


if __name__ == '__main__':
    main()
